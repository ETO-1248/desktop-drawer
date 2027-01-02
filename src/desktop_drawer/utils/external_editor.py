"""DeskDrawer 外部文本编辑器兜底打开与磁盘内容指纹检测工具。

设计要点：
- 所有通过外部编辑器打开的路径必须严格校验位于 ``StorageRoots.data_root`` 之内，拒绝路径穿越。
- 打开动作不拼接 shell 命令，Windows 优先 ``os.startfile``，其余平台回退 ``QDesktopServices.openUrl``。
- 使用 SHA-256 文件内容指纹检测外部修改，避免文件系统时间戳精度误差与无内容改动误报。
"""

from __future__ import annotations

from collections.abc import Callable
import hashlib
import os
from pathlib import Path
import sys
from typing import Any

from desktop_drawer.contracts.plugin import PluginSource
from desktop_drawer.contracts.storage import SaveSource, StorageRoots
from desktop_drawer.persistence.atomic_store import AtomicJsonStore


def is_within_data_root(path: Path, data_root: Path) -> bool:
    """校验目标路径解析后严格位于 data_root 目录下（防止路径穿越与越权打开）。"""
    try:
        resolved_target = path.resolve()
        resolved_root = data_root.resolve()
        return resolved_target.is_relative_to(resolved_root)
    except Exception:
        return False


def resolve_config_target(
    roots: StorageRoots,
    target: str,
    *,
    source: PluginSource = PluginSource.OFFICIAL,
) -> Path:
    """将逻辑目标（'settings' / 'layout' / 组件 ID）解析为隔离配置文件路径。"""
    clean = str(target or "").strip()
    if not clean:
        raise ValueError("配置目标不能为空")
    if clean == "settings":
        candidate = roots.data_root / "settings.json"
    elif clean == "layout":
        candidate = roots.data_root / "layout.json"
    else:
        candidate = roots.config_path_for(source, clean)
    if not is_within_data_root(candidate, roots.data_root):
        raise ValueError(f"目标路径越出数据目录: {candidate}")
    return candidate


_FINGERPRINT_CACHE: dict[str, tuple[int, int, str]] = {}


def file_fingerprint(path: Path) -> str | None:
    """计算磁盘文件的 SHA-256 摘要（命中 mtime_ns+size 缓存时零读盘）；文件不存在时返回 None。"""
    try:
        st = path.stat()
        if not path.is_file():
            return None
        key = str(path.resolve())
        cached = _FINGERPRINT_CACHE.get(key)
        if cached is not None and cached[0] == st.st_mtime_ns and cached[1] == st.st_size:
            return cached[2]
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        _FINGERPRINT_CACHE[key] = (st.st_mtime_ns, st.st_size, digest)
        return digest
    except OSError:
        return None


def _default_open_path(path: Path) -> bool:
    if sys.platform == "win32" and hasattr(os, "startfile"):
        os.startfile(str(path))  # type: ignore[attr-defined]
        return True
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QDesktopServices

    return bool(QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))))


def open_config_in_editor(
    path: Path,
    *,
    data_root: Path,
    default_factory: Callable[[], dict[str, Any]] | None = None,
    opener: Callable[[Path], bool] | None = None,
) -> tuple[bool, str]:
    """校验路径后用系统默认文本编辑器打开配置文件（缺失时可按默认工厂先原子落盘）。"""
    if not is_within_data_root(path, data_root):
        return False, "路径校验失败：仅允许打开 data/ 目录内的配置文件"

    if not path.is_file():
        if default_factory is None:
            return False, f"配置文件尚不存在: {path.name}"
        try:
            store = AtomicJsonStore(path, default_factory=default_factory, debounce_ms=0)
            res = store.save(
                default_factory(),
                source=SaveSource.EXTERNAL_EDITOR,
                immediate=True,
            )
            if not res.ok:
                return False, f"创建默认配置文件失败: {res.message}"
        except Exception as exc:
            return False, f"创建默认配置文件失败: {exc}"

    try:
        fn = opener if opener is not None else _default_open_path
        ok = bool(fn(path))
        if not ok:
            return False, f"系统未能打开配置文件: {path.name}"
        return True, str(path)
    except Exception as exc:
        return False, f"打开配置文件失败: {exc}"
