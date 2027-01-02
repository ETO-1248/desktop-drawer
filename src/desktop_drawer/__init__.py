"""DeskDrawer：面向教学大屏与 PC 桌面的右侧独立抽屉卡片组。"""

from __future__ import annotations

from importlib import metadata as _metadata
from pathlib import Path as _Path
import tomllib as _tomllib

_FALLBACK_VERSION = "0.1.0b2"


def _resolve_package_version() -> str:
    # 源码/可编辑安装模式优先直接读取 pyproject.toml，避免 .venv 旧 dist-info 缓存导致版本号滞后
    pyproject = _Path(__file__).resolve().parents[2] / "pyproject.toml"
    if pyproject.is_file():
        try:
            data = _tomllib.loads(pyproject.read_text(encoding="utf-8"))
            ver = str((data.get("project") or {}).get("version") or "").strip()
            if ver:
                return ver
        except Exception:
            pass
    try:
        return _metadata.version("DeskDrawer")
    except Exception:
        return _FALLBACK_VERSION


__version__ = _resolve_package_version()
