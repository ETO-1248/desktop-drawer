"""启动器模块的配置规范化、目标合法性检测与安全启动器（纯 Python）。"""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Any
from urllib.parse import urlparse
import uuid

_ALLOWED_URI_SCHEMES: frozenset[str] = frozenset({"http", "https", "ms-settings", "mailto"})
_WINDOWS_BUILTIN_COMMANDS: frozenset[str] = frozenset(
    {"explorer", "explorer.exe", "taskmgr", "taskmgr.exe", "calc", "calc.exe", "notepad", "notepad.exe", "mspaint", "mspaint.exe", "wt", "wt.exe"}
)


def default_launcher_config(default_items: list[dict[str, str]] | None = None) -> dict[str, Any]:
    seed = default_items or [
        {"id": "tile-1", "label": "资源管理器", "target": "explorer.exe", "icon_override": ""},
        {"id": "tile-2", "label": "系统设置", "target": "ms-settings:", "icon_override": ""},
        {"id": "tile-3", "label": "任务管理器", "target": "taskmgr.exe", "icon_override": ""},
        {"id": "tile-4", "label": "计算器", "target": "calc.exe", "icon_override": ""},
        {"id": "tile-5", "label": "记事本", "target": "notepad.exe", "icon_override": ""},
        {"id": "tile-6", "label": "画图", "target": "mspaint.exe", "icon_override": ""},
        {"id": "tile-7", "label": "用户目录", "target": "~", "icon_override": ""},
        {"id": "tile-8", "label": "项目主页", "target": "https://github.com/ETO-1248/desktop-drawer", "icon_override": ""},
    ]
    return {
        "schema_version": 1,
        "columns": 4,
        "items": [dict(item) for item in seed],
    }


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

    # command
    plat = platform_name or sys.platform
    if shutil.which(text) is not None:
        return True, "command"
    if plat.startswith("win") and text.lower() in _WINDOWS_BUILTIN_COMMANDS:
        return True, "command"
    return False, "command"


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

        # command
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
                    "icon_override": str(entry.get("icon_override") or "").strip(),
                }
            )

    if not items and raw_items is None:
        items = list(defaults["items"])

    return {
        "schema_version": 1,
        "columns": columns,
        "items": items,
    }
