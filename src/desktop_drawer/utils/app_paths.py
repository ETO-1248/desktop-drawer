"""平台相关的应用目录解析与 Linux 用户数据引导。

- Windows：保持便携式布局，data/ 与 Plugin/ 位于 exe（冻结版）或仓库根目录（源码版）。
- Linux：遵循 XDG 目录规范，用户配置/插件放进 XDG_DATA_HOME，缓存与日志分别放进
  XDG_CACHE_HOME / XDG_STATE_HOME；首次运行会把随包默认 data/ 中缺失的配置复制到用户目录，
  不会覆盖用户已经修改过的文件。
"""

from __future__ import annotations

from dataclasses import dataclass
import logging
import os
from pathlib import Path
import shutil
import sys

logger = logging.getLogger(__name__)


def is_linux() -> bool:
    return sys.platform.startswith("linux")


def resolve_app_root() -> Path:
    """返回应用安装/源码根目录：冻结版取可执行文件所在目录，源码版取仓库根目录。"""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def _xdg_base(env_name: str, fallback_relative: str) -> Path:
    raw = os.environ.get(env_name, "").strip()
    if raw:
        candidate = Path(raw).expanduser()
        if candidate.is_absolute():
            return candidate
    return Path.home() / fallback_relative


@dataclass(frozen=True)
class AppPaths:
    """一次进程生命周期内使用的目录布局。"""

    app_root: Path
    data_root: Path
    cache_root: Path
    logs_root: Path
    plugin_root: Path
    defaults_root: Path


def resolve_app_paths() -> AppPaths:
    app_root = resolve_app_root()
    defaults_root = app_root / "data"
    if is_linux():
        user_root = _xdg_base("XDG_DATA_HOME", ".local/share") / "DeskDrawer"
        data_root = user_root / "data"
        cache_root = _xdg_base("XDG_CACHE_HOME", ".cache") / "DeskDrawer"
        state_root = _xdg_base("XDG_STATE_HOME", ".local/state") / "DeskDrawer"
        logs_root = state_root / "logs"
        plugin_root = user_root / "Plugin"
    else:
        data_root = app_root / "data"
        cache_root = app_root / ".cache"
        logs_root = app_root / "logs"
        plugin_root = app_root / "Plugin"
    return AppPaths(
        app_root=app_root,
        data_root=data_root,
        cache_root=cache_root,
        logs_root=logs_root,
        plugin_root=plugin_root,
        defaults_root=defaults_root,
    )


def _iter_default_files(defaults_root: Path):
    """遍历随包默认配置，跳过运行时才产生的用户数据。"""
    for entry in sorted(defaults_root.rglob("*")):
        rel = entry.relative_to(defaults_root)
        parts = rel.parts
        if not parts:
            continue
        if parts[0] == "plugins":
            continue
        if len(parts) >= 3 and parts[0] == "modules" and parts[1] == "launcher" and parts[2] == "shortcuts":
            continue
        if entry.is_file() and (entry.name.endswith((".bak", ".tmp")) or ".bak." in entry.name):
            continue
        yield entry, rel


def bootstrap_user_data(paths: AppPaths) -> None:
    """Linux 首次运行时把随包默认配置复制到 XDG 用户目录（只补缺失文件）。"""
    if not is_linux():
        return
    src = paths.defaults_root
    dst = paths.data_root
    if not src.is_dir() or src.resolve() == dst.resolve():
        return
    try:
        for entry, rel in _iter_default_files(src):
            target = dst / rel
            if entry.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            if target.exists():
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(entry, target)
    except OSError as exc:
        logger.warning("初始化用户配置目录失败: %s", exc)
