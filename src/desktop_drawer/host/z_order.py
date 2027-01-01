"""DeskDrawer 窗口层级（Z-order）与背景层驻留策略（Windows 原生 + 安全降级）。

设计要点：
- 拆出「期望模式（DesiredZOrderMode）」与「平台实际生效模式（EffectiveZOrderMode）」，
  任何 Win32 调用失败或非 Windows 平台均优雅降级并输出结构化 ZOrderReport，绝不阻断 UI。
- 默认 `background` 模式：不长期 `AlwaysOnTop`，设置 `WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE`
  并以 `HWND_BOTTOM` 压在普通窗口与全屏演示窗口之下，点击抽屉也不抢占前台焦点。
- 支持 `normal`（普通层级）与 `top`（仅当用户在总控显式开启置顶时生效）。
"""

from __future__ import annotations

import ctypes
from dataclasses import dataclass
from enum import Enum
import logging
import sys
from typing import Any

logger = logging.getLogger(__name__)

# Win32 常量（64 位安全）
GWL_EXSTYLE = -20
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000

HWND_TOP = 0
HWND_BOTTOM = 1
HWND_TOPMOST = -1
HWND_NOTOPMOST = -2

SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOZORDER = 0x0004
SWP_NOACTIVATE = 0x0010
SWP_FRAMECHANGED = 0x0020
SWP_NOOWNERZORDER = 0x0200


class DesiredZOrderMode(str, Enum):
    """用户/配置期望的窗口层级模式。"""

    BACKGROUND = "background"
    NORMAL = "normal"
    TOP = "top"


class EffectiveZOrderMode(str, Enum):
    """当前平台实际生效的层级策略（区分原生生效与降级回退）。"""

    WIN32_BACKGROUND = "win32_background"
    WIN32_NORMAL = "win32_normal"
    WIN32_TOPMOST = "win32_topmost"
    FALLBACK_QT = "fallback_qt"


@dataclass(frozen=True)
class ZOrderReport:
    """一次窗口层级应用的结果报告。"""

    desired: DesiredZOrderMode
    effective: EffectiveZOrderMode
    ok: bool
    degraded: bool = False
    reason: str = ""


def normalize_z_order_mode(raw: Any) -> DesiredZOrderMode:
    """将任意配置值安全归一化为合法的 DesiredZOrderMode（默认 background）。"""
    text = str(raw or "").strip().lower()
    for mode in DesiredZOrderMode:
        if mode.value == text:
            return mode
    return DesiredZOrderMode.BACKGROUND


def _get_win32_user32() -> Any | None:
    if sys.platform != "win32":
        return None
    try:
        return ctypes.windll.user32
    except Exception:
        return None


def _read_ex_style(user32: Any, hwnd: int) -> int:
    getter = getattr(user32, "GetWindowLongPtrW", None) or getattr(user32, "GetWindowLongW", None)
    if getter is None:
        return 0
    return int(getter(hwnd, GWL_EXSTYLE))


def _write_ex_style(user32: Any, hwnd: int, style: int) -> None:
    setter = getattr(user32, "SetWindowLongPtrW", None) or getattr(user32, "SetWindowLongW", None)
    if setter is not None:
        setter(hwnd, GWL_EXSTYLE, style)


def apply_window_z_order(
    hwnd: int | None,
    mode: DesiredZOrderMode | str,
    *,
    user32: Any | None = None,
) -> ZOrderReport:
    """将指定原生窗口句柄应用到目标 Z-order 层级。

    - ``user32`` 参数允许单元测试在非 Windows 环境注入 mock Win32 接口。
    """
    desired = normalize_z_order_mode(mode)
    if not hwnd or int(hwnd) <= 0:
        return ZOrderReport(
            desired=desired,
            effective=EffectiveZOrderMode.FALLBACK_QT,
            ok=False,
            degraded=True,
            reason="invalid_hwnd",
        )

    api = user32 if user32 is not None else _get_win32_user32()
    if api is None:
        return ZOrderReport(
            desired=desired,
            effective=EffectiveZOrderMode.FALLBACK_QT,
            ok=True,
            degraded=True,
            reason="non_win32_platform",
        )

    win_hwnd = int(hwnd)
    try:
        ex_style = _read_ex_style(api, win_hwnd)
        if desired is DesiredZOrderMode.BACKGROUND:
            new_style = ex_style | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE
            if new_style != ex_style:
                _write_ex_style(api, win_hwnd, new_style)
            flags = SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_NOOWNERZORDER
            # 先解除可能存在的 TOPMOST，再压入桌面底层
            api.SetWindowPos(win_hwnd, HWND_NOTOPMOST, 0, 0, 0, 0, flags)
            ok = bool(api.SetWindowPos(win_hwnd, HWND_BOTTOM, 0, 0, 0, 0, flags))
            if not ok:
                return ZOrderReport(
                    desired=desired,
                    effective=EffectiveZOrderMode.FALLBACK_QT,
                    ok=False,
                    degraded=True,
                    reason="set_window_pos_bottom_failed",
                )
            return ZOrderReport(
                desired=desired,
                effective=EffectiveZOrderMode.WIN32_BACKGROUND,
                ok=True,
                degraded=False,
            )

        if desired is DesiredZOrderMode.TOP:
            new_style = (ex_style | WS_EX_TOOLWINDOW) & ~WS_EX_NOACTIVATE
            if new_style != ex_style:
                _write_ex_style(api, win_hwnd, new_style)
            flags = SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE
            ok = bool(api.SetWindowPos(win_hwnd, HWND_TOPMOST, 0, 0, 0, 0, flags))
            if not ok:
                return ZOrderReport(
                    desired=desired,
                    effective=EffectiveZOrderMode.FALLBACK_QT,
                    ok=False,
                    degraded=True,
                    reason="set_window_pos_topmost_failed",
                )
            return ZOrderReport(
                desired=desired,
                effective=EffectiveZOrderMode.WIN32_TOPMOST,
                ok=True,
                degraded=False,
            )

        # DesiredZOrderMode.NORMAL
        new_style = (ex_style | WS_EX_TOOLWINDOW) & ~WS_EX_NOACTIVATE
        if new_style != ex_style:
            _write_ex_style(api, win_hwnd, new_style)
        flags = SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE
        ok = bool(api.SetWindowPos(win_hwnd, HWND_NOTOPMOST, 0, 0, 0, 0, flags))
        if not ok:
            return ZOrderReport(
                desired=desired,
                effective=EffectiveZOrderMode.FALLBACK_QT,
                ok=False,
                degraded=True,
                reason="set_window_pos_normal_failed",
            )
        return ZOrderReport(
            desired=desired,
            effective=EffectiveZOrderMode.WIN32_NORMAL,
            ok=True,
            degraded=False,
        )
    except Exception as exc:
        logger.warning("应用窗口层级 %s 失败，回退 Qt 默认层级: %s", desired.value, exc)
        return ZOrderReport(
            desired=desired,
            effective=EffectiveZOrderMode.FALLBACK_QT,
            ok=False,
            degraded=True,
            reason=str(exc),
        )


def apply_qt_window_z_order(
    qt_window: Any,
    mode: DesiredZOrderMode | str,
    *,
    user32: Any | None = None,
) -> ZOrderReport:
    """对 Qt QQuickWindow / QWindow 应用层级策略（优先 Win32 原生，同步 Qt 兜底标志）。"""
    desired = normalize_z_order_mode(mode)
    if qt_window is None:
        return ZOrderReport(
            desired=desired,
            effective=EffectiveZOrderMode.FALLBACK_QT,
            ok=False,
            degraded=True,
            reason="window_is_none",
        )
    hwnd = 0
    try:
        win_id = qt_window.winId()
        if win_id is not None:
            hwnd = int(win_id)
    except Exception:
        hwnd = 0

    report = apply_window_z_order(hwnd, desired, user32=user32)
    if report.degraded:
        # 非 Windows 或 Win32 失败时，尝试使用 Qt WindowFlags 兜底
        try:
            from PySide6.QtCore import Qt

            flags = qt_window.flags()
            flags = flags & ~Qt.WindowType.WindowStaysOnTopHint & ~Qt.WindowType.WindowStaysOnBottomHint
            if desired is DesiredZOrderMode.BACKGROUND:
                flags = flags | Qt.WindowType.WindowStaysOnBottomHint
            elif desired is DesiredZOrderMode.TOP:
                flags = flags | Qt.WindowType.WindowStaysOnTopHint
            qt_window.setFlags(flags)
        except Exception:
            pass
    return report
