"""Linux freedesktop `.desktop` 快捷方式解析、图标查找与安全启动辅助。

- 只解析 `[Desktop Entry]` 组，不执行任何 shell。
- 启动 `.desktop` 时按 Exec 字段用 argv 形式直接拉起，不经过 `shell=True`。
- 图标查找遵循 XDG 目录（hicolor 优先，其次常见主题），找不到时由 Qt 主题回退。
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess

ICON_EXTENSIONS: tuple[str, ...] = (".png", ".svg", ".xpm")
_ICON_SIZES: tuple[str, ...] = (
    "256x256",
    "128x128",
    "64x64",
    "48x48",
    "32x32",
    "scalable",
)
_ICON_CONTEXTS: tuple[str, ...] = ("apps", "devices", "places", "categories", "mimetypes", "actions")
_FIELD_CODE_RE = re.compile(r"%[fFuUdDnNickvm]")


@dataclass(frozen=True)
class DesktopEntry:
    """`.desktop` 文件中启动器需要的字段。"""

    path: Path
    name: str
    exec_argv: tuple[str, ...]
    icon: str = ""
    workdir: str = ""
    terminal: bool = False
    try_exec: str = ""
    entry_type: str = ""


def _xdg_data_home() -> Path:
    raw = os.environ.get("XDG_DATA_HOME", "").strip()
    if raw:
        candidate = Path(raw).expanduser()
        if candidate.is_absolute():
            return candidate
    return Path.home() / ".local/share"


def _unescape_value(value: str) -> str:
    """处理 desktop 文件字符串值的常见反斜杠转义。"""
    out: list[str] = []
    i = 0
    mapping = {"s": " ", "n": "\n", "t": "\t", "r": "\r", "\\": "\\"}
    while i < len(value):
        ch = value[i]
        if ch == "\\" and i + 1 < len(value):
            nxt = value[i + 1]
            if nxt in mapping:
                out.append(mapping[nxt])
                i += 2
                continue
        out.append(ch)
        i += 1
    return "".join(out)


def _read_desktop_group(path: Path) -> dict[str, str]:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {}
    in_entry = False
    seen_entry = False
    data: dict[str, str] = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip()
            if section == "Desktop Entry":
                in_entry = True
                seen_entry = True
                continue
            if seen_entry:
                break
            in_entry = False
            continue
        if not in_entry or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if key and key not in data:
            data[key] = value.strip()
    return data


def _choose_name(data: dict[str, str], locale: str | None) -> str:
    keys: list[str] = []
    if locale:
        keys.append(f"Name[{locale}]")
        if "_" in locale:
            keys.append(f"Name[{locale.split('_')[0]}]")
    keys.append("Name")
    for key in keys:
        value = data.get(key)
        if value:
            return _unescape_value(value).strip()
    return ""


def desktop_exec_argv(exec_line: str) -> tuple[str, ...]:
    """把 Exec 字段转换为可直接交给 Popen 的 argv（去掉文件名占位符）。"""
    if not exec_line or not str(exec_line).strip():
        return ()
    text = _unescape_value(str(exec_line))
    text = text.replace("%%", "\x00PCT\x00")
    text = _FIELD_CODE_RE.sub("", text)
    text = text.replace("\x00PCT\x00", "%")
    try:
        argv = shlex.split(text, posix=True)
    except ValueError:
        return ()
    return tuple(part for part in argv if part)


def parse_desktop_entry(path: str | os.PathLike[str], *, locale: str | None = None) -> DesktopEntry | None:
    """解析一个 `.desktop` 文件；仅接受 Type=Application 的条目。"""
    file_path = Path(path).expanduser()
    data = _read_desktop_group(file_path)
    if not data:
        return None
    entry_type = data.get("Type", "").strip()
    if entry_type and entry_type != "Application":
        return None
    name = _choose_name(data, locale) or file_path.stem
    exec_line = data.get("Exec", "").strip()
    return DesktopEntry(
        path=file_path,
        name=name,
        exec_argv=desktop_exec_argv(exec_line),
        icon=_unescape_value(data.get("Icon", "").strip()),
        workdir=_unescape_value(data.get("Path", "").strip()),
        terminal=str(data.get("Terminal", "false")).strip().lower() in {"1", "true", "yes"},
        try_exec=_unescape_value(data.get("TryExec", "").strip()),
        entry_type=entry_type or "Application",
    )


def is_desktop_file(path: str | os.PathLike[str]) -> bool:
    return str(path).lower().endswith(".desktop")


def launch_desktop_entry(path: str | os.PathLike[str], *, spawner=None) -> tuple[bool, str]:
    """按 Exec 字段安全启动一个 `.desktop` 条目。"""
    entry = parse_desktop_entry(path)
    if entry is None:
        return False, "desktop_entry_invalid"
    argv = list(entry.exec_argv)
    if not argv:
        return False, "desktop_entry_no_exec"
    if entry.try_exec and shutil.which(entry.try_exec) is None:
        candidate = Path(entry.try_exec).expanduser()
        if not candidate.is_file():
            return False, "desktop_entry_try_exec_missing"

    if entry.terminal:
        terminal = os.environ.get("TERMINAL", "").strip() or shutil.which("x-terminal-emulator")
        if terminal:
            argv = [terminal, "-e", *argv]

    workdir = Path.home()
    if entry.workdir:
        candidate_dir = Path(os.path.expandvars(os.path.expanduser(entry.workdir)))
        if candidate_dir.is_dir():
            workdir = candidate_dir

    popen = spawner or subprocess.Popen
    try:
        popen(
            argv,
            cwd=str(workdir),
            shell=False,
            close_fds=True,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError as exc:
        return False, str(exc)
    return True, "ok"


@lru_cache(maxsize=128)
def _scan_icon_roots(icon_name: str) -> Path | None:
    roots: list[Path] = [
        _xdg_data_home() / "icons",
        Path.home() / ".icons",
        Path("/usr/local/share/icons"),
        Path("/usr/share/icons"),
        Path("/usr/local/share/pixmaps"),
        Path("/usr/share/pixmaps"),
    ]
    for root in roots:
        if not root.is_dir():
            continue
        if root.name == "pixmaps":
            for ext in ICON_EXTENSIONS:
                candidate = root / f"{icon_name}{ext}"
                if candidate.is_file():
                    return candidate
            continue
        theme_dirs = [root / "hicolor"]
        try:
            theme_dirs += sorted(p for p in root.iterdir() if p.is_dir() and p.name != "hicolor")
        except OSError:
            pass
        for theme_dir in theme_dirs:
            for size in _ICON_SIZES:
                for context in _ICON_CONTEXTS:
                    for ext in ICON_EXTENSIONS:
                        candidate = theme_dir / size / context / f"{icon_name}{ext}"
                        if candidate.is_file():
                            return candidate
    return None


def find_icon_path(icon_name: str) -> Path | None:
    """按名称或绝对路径查找图标文件（优先 PNG，其次 SVG/XPM）。"""
    name = str(icon_name or "").strip()
    if not name:
        return None
    candidate = Path(name).expanduser()
    if candidate.is_absolute():
        if candidate.is_file():
            return candidate
        for ext in ICON_EXTENSIONS:
            alt = candidate.with_suffix(ext)
            if alt.is_file():
                return alt
        return None
    if Path(name).suffix.lower() in ICON_EXTENSIONS:
        name = Path(name).stem
    return _scan_icon_roots(name)


@lru_cache(maxsize=64)
def _desktop_search_dirs() -> tuple[Path, ...]:
    data_home = _xdg_data_home()
    candidates = [
        data_home / "applications",
        Path.home() / ".local/share/applications",
        Path("/usr/local/share/applications"),
        Path("/usr/share/applications"),
        data_home / "flatpak/exports/share/applications",
        Path("/var/lib/flatpak/exports/share/applications"),
        Path("/var/lib/snapd/desktop/applications"),
    ]
    seen: set[Path] = set()
    out: list[Path] = []
    for path in candidates:
        try:
            resolved = path.resolve()
        except OSError:
            resolved = path
        if resolved in seen or not path.is_dir():
            continue
        seen.add(resolved)
        out.append(path)
    return tuple(out)


@lru_cache(maxsize=256)
def find_desktop_file_for_executable(executable: str) -> Path | None:
    """按可执行文件名/路径查找匹配的 `.desktop` 条目（用于取图标与显示名）。"""
    raw = str(executable or "").strip()
    if not raw:
        return None
    resolved = shutil.which(raw) if not os.path.isabs(raw) else raw
    if not resolved:
        return None
    exe_path = Path(resolved)
    names = {exe_path.name.lower()}
    try:
        names.add(exe_path.resolve().name.lower())
    except OSError:
        pass
    for directory in _desktop_search_dirs():
        try:
            files = sorted(directory.glob("*.desktop"))
        except OSError:
            continue
        for file_path in files:
            entry = parse_desktop_entry(file_path)
            if entry is None or not entry.exec_argv:
                continue
            first = entry.exec_argv[0]
            first_name = Path(first).name.lower()
            if first_name in names:
                return file_path
            if os.path.isabs(first):
                try:
                    if Path(first).resolve().name.lower() in names:
                        return file_path
                except OSError:
                    pass
    return None
