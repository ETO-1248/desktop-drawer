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

VALID_OPEN_TRIGGERS: tuple[str, ...] = ("single", "double")
_ALLOWED_URI_SCHEMES: frozenset[str] = frozenset({"http", "https", "ms-settings", "mailto"})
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
    if suffix in {".lnk", ".url", ".exe", ".bat", ".cmd", ".appref-ms"}:
        return p.stem or p.name or "快捷方式"
    return p.name or p.stem or "快捷方式"


def _create_windows_lnk(target_path: str, lnk_path: Path) -> bool:
    """在 Windows 下通过 WScript.Shell 创建标准 .lnk 快捷方式。"""
    if sys.platform != "win32":
        return False
    try:
        import win32com.client  # type: ignore[import-not-found]

        shell = win32com.client.Dispatch("WScript.Shell")
        shortcut = shell.CreateShortcut(str(lnk_path))
        shortcut.TargetPath = target_path
        src = Path(target_path)
        if src.is_file():
            shortcut.WorkingDirectory = str(src.parent)
        elif src.is_dir():
            shortcut.WorkingDirectory = str(src)
        shortcut.Save()
        return lnk_path.is_file()
    except Exception:
        return False


def pin_dropped_path(
    raw_url_or_path: str,
    shortcuts_dir: Path,
) -> dict[str, str] | None:
    """将拖入的文件/文件夹/快捷方式固定到用户快捷方式目录，返回新磁贴条目。"""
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
    shortcut_path = ""
    effective_target = str(src)

    try:
        shortcuts_dir.mkdir(parents=True, exist_ok=True)
        suffix = src.suffix.lower()
        if suffix in {".lnk", ".url"} and src.is_file():
            dest = shortcuts_dir / f"{item_id}{suffix}"
            shutil.copy2(src, dest)
            shortcut_path = str(dest)
            effective_target = str(dest)
        else:
            dest_lnk = shortcuts_dir / f"{item_id}.lnk"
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
    kind = classify_target(text)
    if kind == "empty":
        return False, "empty"

    if kind == "uri":
        if text.startswith("ms-settings:"):
            return True, "uri"
        parsed = urlparse(text)
        scheme = parsed.scheme.lower()
        if scheme not in _ALLOWED_URI_SCHEMES:
            return False, "uri"
        if scheme in {"http", "https"}:
            return bool(parsed.netloc), "uri"
        return True, "uri"

    if kind == "path":
        expanded = os.path.expandvars(os.path.expanduser(text))
        return Path(expanded).exists(), "path"

    plat = platform_name or sys.platform
    if shutil.which(text) is not None:
        return True, "command"
    if plat.startswith("win") and text.lower() in _WINDOWS_BUILTIN_COMMANDS:
        return True, "command"
    return False, "command"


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
