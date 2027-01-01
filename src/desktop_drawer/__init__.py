"""DeskDrawer：面向教学大屏与 PC 桌面的右侧独立抽屉卡片组。"""

from __future__ import annotations

from importlib import metadata as _metadata

_FALLBACK_VERSION = "0.1.0b1"

try:
    __version__ = _metadata.version("DeskDrawer")
except Exception:
    __version__ = _FALLBACK_VERSION
