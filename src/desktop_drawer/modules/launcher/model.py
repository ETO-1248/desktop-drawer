"""启动器模块的配置规范化、快捷方式管理、目标检测与安全启动器（纯 Python）。"""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Any
from urllib.parse import unquote, urlparse
import uuid

from .linux_desktop import (
    is_desktop_file,
    launch_desktop_entry,
    parse_desktop_entry,
)

VALID_OPEN_TRIGGERS: tuple[str, ...] = ("single", "double")
_ALLOWED_URI_SCHEMES: frozenset[str] = frozenset({"http", "https", "file", "mailto"})
_WINDOWS_BUILTIN_COMMANDS: frozenset[str] = frozenset(
    {
        "explorer",
        "explorer.exe",
        "taskmgr",
        "taskmgr.exe",
        "calc",
        "calc.exe",
        "notepad",
        "notepad.exe",
        "mspaint",
        "mspaint.exe",
        "wt",
        "wt.exe",
    }
)


def default_launcher_config(default_items: list[dict[str, str]] | None = None) -> dict[str, Any]:
    if default_items is None and sys.platform.startswith("linux"):
        default_items = [
            {"id": "tile-1", "label": "文件管理器", "target": "~", "shortcut_path": "", "icon_override": ""},
            {"id": "tile-2", "label": "终端", "target": "x-terminal-emulator", "shortcut_path": "", "icon_override": ""},
            {"id": "tile-3", "label": "问题反馈", "target": "https://github.com/ETO-1248/desktop-drawer/issues", "shortcut_path": "", "icon_override": ""},
            {"id": "tile-4", "label": "项目主页", "target": "https://github.com/ETO-1248/desktop-drawer", "shortcut_path": "", "icon_override": ""},
        ]
    seed = default_items or [
        {"id": "tile-1", "label": "资源管理器", "target": "explorer.exe", "shortcut_path": "", "icon_override": ""},
        {"id": "tile-2", "label": "系统设置", "target": "ms-settings:", "shortcut_path": "", "icon_override": ""},
        {"id": "tile-3", "label": "任务管理器", "target": "taskmgr.exe", "shortcut_path": "", "icon_override": ""},
        {"id": "tile-4", "label": "计算器", "target": "calc.exe", "shortcut_path": "", "icon_override": ""},
        {"id": "tile-5", "label": "记事本", "target": "notepad.exe", "shortcut_path": "", "icon_override": ""},
        {"id": "tile-6", "label": "画图", "target": "mspaint.exe", "shortcut_path": "", "icon_override": ""},
        {"id": "tile-7", "label": "用户目录", "target": "~", "shortcut_path": "", "icon_override": ""},
        {"id": "tile-8", "label": "项目主页", "target": "https://github.com/ETO-1248/desktop-drawer", "shortcut_path": "", "icon_override": ""},
    ]
    return {
        "schema_version": 2,
        "columns": 4,
        "open_trigger": "single",
        "items": [dict(item) for item in seed],
    }


def localized_default_items(tr) -> list[dict[str, str]]:
    """返回当前平台的开箱默认磁贴（Windows 保留原有系统入口，Linux 使用 freedesktop 入口）。"""
    if sys.platform.startswith("linux"):
        return [
            {
                "id": "tile-1",
                "label": tr("launcher.default.linux.files"),
                "target": "~",
                "shortcut_path": "",
                "icon_override": "",
            },
            {
                "id": "tile-2",
                "label": tr("launcher.default.linux.terminal"),
                "target": "x-terminal-emulator",
                "shortcut_path": "",
                "icon_override": "",
            },
            {
                "id": "tile-3",
                "label": tr("launcher.default.linux.issues"),
                "target": "https://github.com/ETO-1248/desktop-drawer/issues",
                "shortcut_path": "",
                "icon_override": "",
            },
            {
                "id": "tile-4",
                "label": tr("launcher.default.8"),
                "target": "https://github.com/ETO-1248/desktop-drawer",
                "shortcut_path": "",
                "icon_override": "",
            },
        ]
    return [
        {"id": "tile-1", "label": tr("launcher.default.1"), "target": "explorer.exe", "shortcut_path": "", "icon_override": ""},
        {"id": "tile-2", "label": tr("launcher.default.2"), "target": "ms-settings:", "shortcut_path": "", "icon_override": ""},
        {"id": "tile-3", "label": tr("launcher.default.3"), "target": "taskmgr.exe", "shortcut_path": "", "icon_override": ""},
        {"id": "tile-4", "label": tr("launcher.default.4"), "target": "calc.exe", "shortcut_path": "", "icon_override": ""},
        {"id": "tile-5", "label": tr("launcher.default.5"), "target": "notepad.exe", "shortcut_path": "", "icon_override": ""},
        {"id": "tile-6", "label": tr("launcher.default.6"), "target": "mspaint.exe", "shortcut_path": "", "icon_override": ""},
        {"id": "tile-7", "label": tr("launcher.default.7"), "target": "~", "shortcut_path": "", "icon_override": ""},
        {"id": "tile-8", "label": tr("launcher.default.8"), "target": "https://github.com/ETO-1248/desktop-drawer", "shortcut_path": "", "icon_override": ""},
    ]


def url_or_path_to_local(raw: str) -> str:
    """将拖拽得到的 file:/// URL 或本地路径还原为干净的本地路径字符串。"""
    text = str(raw or "").strip()
    if not text:
        return ""
    if text.lower().startswith("file://"):
        parsed = urlparse(text)
        path_str = unquote(parsed.path or "")
        # Windows 下 file:///C:/Users/... 解析后 path 为 /C:/Users/...
        if len(path_str) >= 3 and path_str[0] == "/" and path_str[2] == ":":
            path_str = path_str[1:]
        if parsed.netloc and parsed.netloc.lower() != "localhost":
            path_str = f"//{parsed.netloc}{path_str}"
        return path_str
    return text


def derive_label_for_path(path_str: str) -> str:
    """根据拖入文件/快捷方式路径生成友好的默认显示名称。"""
    clean = path_str.rstrip("/\\")
    if not clean:
        return "快捷方式"
    p = Path(clean)
    suffix = p.suffix.lower()
    if suffix in {".lnk", ".url", ".desktop", ".exe", ".bat", ".cmd", ".appref-ms"}:
        return p.stem or p.name or "快捷方式"
    return p.name or p.stem or "快捷方式"


def _safe_shortcut_stem(label: str, fallback: str) -> str:
    """将显示名称净化为安全的跨平台快捷方式文件名前缀。"""
    bad = '<>:"/\\|?*'
    cleaned = "".join("_" if (ch in bad or ord(ch) < 32) else ch for ch in (label or "").strip())
    cleaned = cleaned.strip(". ")
    return (cleaned[:40] or fallback)


def _create_windows_lnk(target_path: str, lnk_path: Path) -> bool:
    """在 Windows 下为应用程序本体/文件/文件夹创建标准 .lnk 快捷方式（COM 优先，PowerShell 兜底）。"""
    if sys.platform != "win32":
        return False

    norm_target = os.path.normpath(str(Path(target_path).resolve()))
    norm_lnk = os.path.normpath(str(lnk_path.resolve()))
    src = Path(norm_target)
    work_dir = os.path.normpath(str(src.parent if src.is_file() else src))
    icon_loc = f"{norm_target},0" if src.suffix.lower() in {".exe", ".ico", ".dll"} else ""

    # 路径 1：进程内 WScript.Shell COM（最快，无子进程）
    try:
        try:
            import pythoncom  # type: ignore[import-not-found]

            pythoncom.CoInitialize()
        except Exception:
            pass
        import win32com.client  # type: ignore[import-not-found]

        shell = win32com.client.Dispatch("WScript.Shell")
        shortcut = shell.CreateShortcut(norm_lnk)
        shortcut.TargetPath = norm_target
        shortcut.WorkingDirectory = work_dir
        if icon_loc:
            shortcut.IconLocation = icon_loc
        shortcut.Save()
        if Path(norm_lnk).is_file():
            return True
    except Exception:
        pass

    # 路径 2：系统内置 PowerShell WScript.Shell 兜底（环境变量传参，彻底规避路径转义与中文编码问题）
    try:
        env = os.environ.copy()
        env["DD_LNK_PATH"] = norm_lnk
        env["DD_LNK_TARGET"] = norm_target
        env["DD_LNK_WORKDIR"] = work_dir
        env["DD_LNK_ICON"] = icon_loc
        script = (
            "$ws = New-Object -ComObject WScript.Shell; "
            "$sc = $ws.CreateShortcut($env:DD_LNK_PATH); "
            "$sc.TargetPath = $env:DD_LNK_TARGET; "
            "$sc.WorkingDirectory = $env:DD_LNK_WORKDIR; "
            "if ($env:DD_LNK_ICON) { $sc.IconLocation = $env:DD_LNK_ICON }; "
            "$sc.Save()"
        )
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        res = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-Command", script],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=6,
            creationflags=creationflags,
            check=False,
        )
        return res.returncode == 0 and Path(norm_lnk).is_file()
    except Exception:
        return False


def parse_icon_location(raw: str) -> tuple[str, int]:
    """解析 Windows 快捷方式 IconLocation 字符串（如 'C:\\App\\app.exe,0' 或 'imageres.dll,-109'）。"""
    text = str(raw or "").strip()
    if not text:
        return "", 0
    idx = 0
    if "," in text:
        left, right = text.rsplit(",", 1)
        try:
            idx = int(right.strip())
            text = left.strip()
        except ValueError:
            pass
    text = text.strip().strip('"')
    if not text:
        return "", 0
    expanded = os.path.expandvars(os.path.expanduser(text))
    p = Path(expanded)
    if p.exists():
        return str(p), idx
    # 处理仅写文件名（如 shell32.dll / imageres.dll）的情况
    found = shutil.which(expanded)
    if found:
        return found, idx
    sys_root = os.environ.get("SystemRoot", "")
    if sys_root:
        sys32 = Path(sys_root) / "System32" / expanded
        if sys32.is_file():
            return str(sys32), idx
    return "", 0


def parse_url_shortcut_icon(url_path: str) -> tuple[str, int]:
    """解析 Windows .url 互联网快捷方式中的 IconFile 与 IconIndex。"""
    p = Path(url_path)
    if not p.is_file():
        return "", 0
    icon_file = ""
    icon_index = 0
    try:
        content = p.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return "", 0
    for line in content.splitlines():
        stripped = line.strip()
        if "=" not in stripped:
            continue
        k, v = stripped.split("=", 1)
        key = k.strip().lower()
        val = v.strip()
        if key == "iconfile":
            icon_file = val
        elif key == "iconindex":
            try:
                icon_index = int(val)
            except ValueError:
                icon_index = 0
    if not icon_file:
        return "", 0
    return parse_icon_location(f"{icon_file},{icon_index}")


def resolve_windows_shortcut(lnk_path: str) -> tuple[str, str, int]:
    """解析 Windows .lnk 快捷方式，返回 (target_path, icon_file, icon_index) 以供无小箭头提取原图标。"""
    if sys.platform != "win32" or not lnk_path or not Path(lnk_path).is_file():
        return "", "", 0
    norm_lnk = os.path.normpath(str(Path(lnk_path).resolve()))
    raw_target = ""
    raw_icon = ""

    # 路径 1：进程内 WScript.Shell COM
    try:
        try:
            import pythoncom  # type: ignore[import-not-found]

            pythoncom.CoInitialize()
        except Exception:
            pass
        import win32com.client  # type: ignore[import-not-found]

        shell = win32com.client.Dispatch("WScript.Shell")
        sc = shell.CreateShortcut(norm_lnk)
        raw_target = str(getattr(sc, "TargetPath", "") or "").strip()
        raw_icon = str(getattr(sc, "IconLocation", "") or "").strip()
    except Exception:
        # 路径 2：PowerShell 兜底
        try:
            env = os.environ.copy()
            env["DD_LNK_PATH"] = norm_lnk
            script = (
                "$ws = New-Object -ComObject WScript.Shell; "
                "$sc = $ws.CreateShortcut($env:DD_LNK_PATH); "
                "Write-Output $sc.TargetPath; "
                "Write-Output $sc.IconLocation"
            )
            creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            res = subprocess.run(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-Command", script],
                env=env,
                capture_output=True,
                text=True,
                timeout=5,
                creationflags=creationflags,
                check=False,
            )
            if res.returncode == 0:
                lines = [ln.strip() for ln in res.stdout.splitlines()]
                if len(lines) >= 1:
                    raw_target = lines[0]
                if len(lines) >= 2:
                    raw_icon = lines[1]
        except Exception:
            return "", "", 0

    target_path = ""
    if raw_target:
        expanded_t = os.path.expandvars(os.path.expanduser(raw_target.strip('"')))
        if Path(expanded_t).exists():
            target_path = expanded_t

    icon_file, icon_index = parse_icon_location(raw_icon)
    return target_path, icon_file, icon_index


def pin_dropped_path(
    raw_url_or_path: str,
    shortcuts_dir: Path,
) -> dict[str, str] | None:
    """将拖入的应用程序本体、文件、文件夹或快捷方式固定到用户快捷方式目录，返回新磁贴条目。"""
    local = url_or_path_to_local(raw_url_or_path)
    if not local:
        return None
    src = Path(os.path.expandvars(os.path.expanduser(local)))
    if not src.exists():
        # 若本身是 http/https 外链也允许直接拖入固定
        parsed = urlparse(local)
        if parsed.scheme.lower() in {"http", "https"} and parsed.netloc:
            return {
                "id": uuid.uuid4().hex[:8],
                "label": parsed.netloc,
                "target": local,
                "shortcut_path": "",
                "icon_override": "",
            }
        return None

    item_id = uuid.uuid4().hex[:8]
    label = derive_label_for_path(str(src))
    safe_stem = _safe_shortcut_stem(label, item_id)
    shortcut_path = ""
    effective_target = str(src)

    try:
        shortcuts_dir.mkdir(parents=True, exist_ok=True)
        suffix = src.suffix.lower()
        if suffix == ".desktop" and sys.platform.startswith("linux") and src.is_file():
            dest = shortcuts_dir / f"{safe_stem}_{item_id}.desktop"
            shutil.copy2(src, dest)
            entry = parse_desktop_entry(dest)
            if entry is not None and entry.name:
                label = entry.name
            shortcut_path = str(dest)
            effective_target = str(dest)
        elif suffix in {".lnk", ".url"} and src.is_file():
            dest = shortcuts_dir / f"{safe_stem}_{item_id}{suffix}"
            shutil.copy2(src, dest)
            shortcut_path = str(dest)
            effective_target = str(dest)
        else:
            dest_lnk = shortcuts_dir / f"{safe_stem}_{item_id}.lnk"
            if _create_windows_lnk(str(src), dest_lnk):
                shortcut_path = str(dest_lnk)
                effective_target = str(dest_lnk)
    except OSError:
        shortcut_path = ""

    return {
        "id": item_id,
        "label": label,
        "target": effective_target,
        "shortcut_path": shortcut_path,
        "icon_override": "",
    }


def cleanup_managed_shortcut(item: dict[str, Any], shortcuts_dir: Path) -> None:
    """移除磁贴时同步清理托管在 shortcuts 目录下的快捷方式文件。"""
    raw_sc = str(item.get("shortcut_path") or "").strip()
    if not raw_sc:
        return
    try:
        sc_path = Path(raw_sc).resolve()
        sc_root = shortcuts_dir.resolve()
        if sc_path.is_file() and sc_path.is_relative_to(sc_root):
            sc_path.unlink()
    except Exception:
        pass


def classify_target(target: str) -> str:
    """判定目标类型：empty / uri / path / command。"""
    text = str(target or "").strip()
    if not text:
        return "empty"
    if text.startswith("ms-settings:"):
        return "uri"
    parsed = urlparse(text)
    if parsed.scheme and len(parsed.scheme) > 1:
        return "uri"
    if (
        text.startswith(("~", "/", "\\", "."))
        or (len(text) >= 2 and text[1] == ":")
        or "/" in text
        or "\\" in text
    ):
        return "path"
    return "command"


def validate_target(target: str, *, platform_name: str | None = None) -> tuple[bool, str]:
    """校验启动目标是否有效（不执行目标，仅检查格式/路径/可执行性）。"""
    text = str(target or "").strip()
    plat = platform_name or sys.platform
    kind = classify_target(text)
    if kind == "empty":
        return False, "empty"

    if kind == "uri":
        if text.startswith("ms-settings:"):
            return plat.startswith("win"), "uri"
        parsed = urlparse(text)
        scheme = parsed.scheme.lower()
        if scheme not in _ALLOWED_URI_SCHEMES:
            return False, "uri"
        if scheme in {"http", "https"}:
            return bool(parsed.netloc), "uri"
        return True, "uri"

    if kind == "path":
        expanded = os.path.expandvars(os.path.expanduser(text))
        if not Path(expanded).exists():
            return False, "path"
        if plat.startswith("linux") and is_desktop_file(expanded):
            entry = parse_desktop_entry(expanded)
            if entry is None or not entry.exec_argv:
                return False, "path"
            if entry.try_exec:
                candidate = Path(entry.try_exec).expanduser()
                if shutil.which(entry.try_exec) is None and not candidate.is_file():
                    return False, "path"
        return True, "path"

    if shutil.which(text) is not None:
        return True, "command"
    if plat.startswith("win") and text.lower() in _WINDOWS_BUILTIN_COMMANDS:
        return True, "command"
    return False, "command"


_MODERN_WIN11_AUMIDS: dict[str, str] = {
    "ms-settings:": "windows.immersivecontrolpanel_cw5n1h2txyewy!microsoft.windows.immersivecontrolpanel",
    "calc": "Microsoft.WindowsCalculator_8wekyb3d8bbwe!App",
    "calc.exe": "Microsoft.WindowsCalculator_8wekyb3d8bbwe!App",
    "notepad": "Microsoft.WindowsNotepad_8wekyb3d8bbwe!App",
    "notepad.exe": "Microsoft.WindowsNotepad_8wekyb3d8bbwe!App",
    "mspaint": "Microsoft.Paint_8wekyb3d8bbwe!App",
    "mspaint.exe": "Microsoft.Paint_8wekyb3d8bbwe!App",
    "wt": "Microsoft.WindowsTerminal_8wekyb3d8bbwe!App",
    "wt.exe": "Microsoft.WindowsTerminal_8wekyb3d8bbwe!App",
}


def resolve_modern_win_app_aumid(item: dict[str, Any]) -> str:
    """将 Windows 11 系统自带现代应用（设置/计算器/记事本/画图/终端）映射到官方 AUMID，以提取新版 Fluent 图标。"""
    target = str(item.get("target") or "").strip().lower()
    if not target:
        return ""
    if target.startswith("ms-settings:"):
        return _MODERN_WIN11_AUMIDS["ms-settings:"]
    if target in _MODERN_WIN11_AUMIDS:
        return _MODERN_WIN11_AUMIDS[target]
    # 若路径直接指向 System32 下的旧版 stub（如 C:\Windows\System32\calc.exe / notepad.exe），同样优先取 Win11 现代图标
    norm = target.replace("\\", "/")
    if "/system32/" in norm or "/syswow64/" in norm:
        name = Path(norm).name
        if name in _MODERN_WIN11_AUMIDS:
            return _MODERN_WIN11_AUMIDS[name]
    return ""


def resolve_icon_source_path(item: dict[str, Any]) -> str:
    """解析可用于提取原文件图标的本地路径（优先托管快捷方式 / 目标路径 / 可执行命令）。"""
    shortcut_path = str(item.get("shortcut_path") or "").strip()
    if shortcut_path and Path(shortcut_path).exists():
        return shortcut_path
    target = str(item.get("target") or "").strip()
    kind = classify_target(target)
    if kind == "path":
        expanded = os.path.expandvars(os.path.expanduser(target))
        if Path(expanded).exists():
            return expanded
    elif kind == "command":
        found = shutil.which(target)
        if found:
            return found
    return ""


def launch_target(target: str) -> tuple[bool, str]:
    """安全启动文件、文件夹、快捷方式、安全协议或系统命令（禁用 shell=True）。"""
    text = str(target or "").strip()
    valid, kind = validate_target(text)
    if not valid:
        return False, f"无效启动目标 ({kind}): {text}"

    try:
        if kind == "uri":
            if sys.platform.startswith("win") and hasattr(os, "startfile"):
                os.startfile(text)  # type: ignore[attr-defined]
                return True, "ok"
            from PySide6.QtCore import QUrl
            from PySide6.QtGui import QDesktopServices

            return bool(QDesktopServices.openUrl(QUrl(text))), "ok"

        if kind == "path":
            expanded = os.path.expandvars(os.path.expanduser(text))
            if sys.platform.startswith("win") and hasattr(os, "startfile"):
                os.startfile(expanded)  # type: ignore[attr-defined]
                return True, "ok"
            if sys.platform.startswith("linux"):
                path_obj = Path(expanded)
                if is_desktop_file(expanded):
                    return launch_desktop_entry(expanded)
                if path_obj.is_file() and os.access(expanded, os.X_OK):
                    try:
                        subprocess.Popen(
                            [expanded],
                            cwd=str(path_obj.parent),
                            shell=False,
                            close_fds=True,
                            stdin=subprocess.DEVNULL,
                            start_new_session=True,
                        )
                        return True, "ok"
                    except OSError as exc:
                        return False, str(exc)
            from PySide6.QtCore import QUrl
            from PySide6.QtGui import QDesktopServices

            return bool(QDesktopServices.openUrl(QUrl.fromLocalFile(expanded))), "ok"

        resolved = shutil.which(text) or text
        subprocess.Popen([resolved], shell=False)
        return True, "ok"
    except Exception as exc:
        return False, str(exc)


def normalize_launcher_config(
    raw: dict[str, Any] | None,
    *,
    default_items: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    defaults = default_launcher_config(default_items=default_items)
    source = raw if isinstance(raw, dict) else {}

    try:
        columns = max(2, min(5, int(source.get("columns", 4))))
    except (TypeError, ValueError):
        columns = 4

    open_trigger = str(source.get("open_trigger") or "single")
    if open_trigger not in VALID_OPEN_TRIGGERS:
        open_trigger = "single"

    raw_items = source.get("items")
    items: list[dict[str, str]] = []
    seen_ids: set[str] = set()
    if isinstance(raw_items, list):
        for entry in raw_items:
            if not isinstance(entry, dict):
                continue
            item_id = str(entry.get("id") or "").strip() or uuid.uuid4().hex[:8]
            while item_id in seen_ids:
                item_id = uuid.uuid4().hex[:8]
            seen_ids.add(item_id)
            items.append(
                {
                    "id": item_id,
                    "label": str(entry.get("label") or "").strip() or "快捷方式",
                    "target": str(entry.get("target") or "").strip(),
                    "shortcut_path": str(entry.get("shortcut_path") or "").strip(),
                    "icon_override": str(entry.get("icon_override") or "").strip(),
                }
            )

    if not items and raw_items is None:
        items = [dict(it) for it in defaults["items"]]

    return {
        "schema_version": 2,
        "columns": columns,
        "open_trigger": open_trigger,
        "items": items,
    }
