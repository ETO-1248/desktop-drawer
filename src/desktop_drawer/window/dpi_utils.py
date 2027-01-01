"""DeskDrawer 多屏枚举、目标屏幕选择与 DPI 变化贴边几何计算工具。

设计要点：
- 统一以逻辑像素（Qt device-independent coordinates）计算抽屉右侧贴边矩形，
  自动适配多显示器负坐标（左侧副屏）、任务栏避让（availableGeometry）与不同 DPI 缩放比。
- 当用户指定的屏幕被拔除或不可用时，自动安全回退到主显示器，再回退到首个可用屏幕。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ScreenDescriptor:
    """单个显示器的只读几何与 DPI 快照。"""

    key: str
    name: str
    x: int
    y: int
    width: int
    height: int
    avail_x: int
    avail_y: int
    avail_width: int
    avail_height: int
    dpr: float = 1.0
    is_primary: bool = False

    @property
    def scale_percent(self) -> int:
        return max(50, int(round(self.dpr * 100)))

    def display_label(self, primary_tag: str = "Primary") -> str:
        prefix = f"{primary_tag} · " if self.is_primary else ""
        return f"{prefix}{self.name} ({self.width}×{self.height} · {self.scale_percent}%)"

    def to_qml_dict(self, primary_tag: str = "Primary") -> dict[str, Any]:
        return {
            "key": self.key,
            "name": self.name,
            "isPrimary": self.is_primary,
            "width": self.width,
            "height": self.height,
            "scalePercent": self.scale_percent,
            "label": self.display_label(primary_tag=primary_tag),
        }


def describe_qscreen(screen: Any, *, is_primary: bool = False, index: int = 0) -> ScreenDescriptor | None:
    """从 Qt QScreen 对象提取 ScreenDescriptor（无 Qt 环境下亦可传入 duck-typed 对象）。"""
    if screen is None:
        return None
    try:
        geo = screen.geometry()
        avail = screen.availableGeometry()
        raw_name = str(screen.name() or "").strip()
        name = raw_name or f"Display {index + 1}"
        dpr = float(screen.devicePixelRatio()) if hasattr(screen, "devicePixelRatio") else 1.0
        if dpr <= 0:
            dpr = 1.0
        return ScreenDescriptor(
            key=name,
            name=name,
            x=int(geo.x()),
            y=int(geo.y()),
            width=max(1, int(geo.width())),
            height=max(1, int(geo.height())),
            avail_x=int(avail.x()),
            avail_y=int(avail.y()),
            avail_width=max(1, int(avail.width())),
            avail_height=max(1, int(avail.height())),
            dpr=dpr,
            is_primary=bool(is_primary),
        )
    except Exception:
        return None


def list_screens() -> list[ScreenDescriptor]:
    """枚举当前系统所有可用显示器（无 Qt 环境下返回空列表）。"""
    try:
        from PySide6.QtGui import QGuiApplication

        primary = QGuiApplication.primaryScreen()
        screens = list(QGuiApplication.screens() or [])
        result: list[ScreenDescriptor] = []
        for idx, scr in enumerate(screens):
            desc = describe_qscreen(scr, is_primary=(scr is primary), index=idx)
            if desc is not None:
                result.append(desc)
        return result
    except Exception:
        return []


def resolve_target_screen(
    preferred_key: str,
    screens: list[ScreenDescriptor] | tuple[ScreenDescriptor, ...],
) -> ScreenDescriptor | None:
    """根据配置键选出目标显示器：空串/'primary' 选主屏；指定屏失联时自动回退主屏。"""
    if not screens:
        return None
    clean = str(preferred_key or "").strip()
    if clean and clean.lower() != "primary":
        for scr in screens:
            if scr.key == clean or scr.name == clean:
                return scr
    for scr in screens:
        if scr.is_primary:
            return scr
    return screens[0]


def resolve_qscreen(preferred_key: str) -> Any | None:
    """返回匹配配置键的 Qt QScreen 实例（用于绑定屏幕 DPI/几何变化信号）。"""
    try:
        from PySide6.QtGui import QGuiApplication

        primary = QGuiApplication.primaryScreen()
        screens = list(QGuiApplication.screens() or [])
        clean = str(preferred_key or "").strip()
        if clean and clean.lower() != "primary":
            for scr in screens:
                if str(scr.name() or "").strip() == clean:
                    return scr
        if primary is not None:
            return primary
        return screens[0] if screens else None
    except Exception:
        return None


def compute_drawer_geometry(
    screen: ScreenDescriptor,
    *,
    window_width: int = 350,
    min_width: int = 260,
) -> tuple[int, int, int, int]:
    """计算目标屏幕右侧满高贴边矩形 (x, y, width, height)，自动避开任务栏并防越界。"""
    avail_w = max(1, int(screen.avail_width))
    avail_h = max(1, int(screen.avail_height))
    width = min(max(int(window_width), 1), avail_w)
    if avail_w >= min_width:
        width = max(min(int(window_width), avail_w), min_width)
    x = int(screen.avail_x) + avail_w - width
    y = int(screen.avail_y)
    return x, y, width, avail_h
