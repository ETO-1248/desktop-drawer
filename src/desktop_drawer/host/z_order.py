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


_CACHED_USER32: Any | None = None


def _get_win32_user32() -> Any | None:
    global _CACHED_USER32
    if sys.platform != "win32":
        return None
    if _CACHED_USER32 is not None:
        return _CACHED_USER32
    try:
        from ctypes import wintypes

        u32 = ctypes.WinDLL("user32", use_last_error=True)
        # 64 位 Windows 必须显式声明 HWND / LONG_PTR 参数与返回类型，
        # 否则 HWND_TOPMOST(-1) / HWND_NOTOPMOST(-2) 与高位句柄会被截断为 32 位 c_int 导致失效
        u32.SetWindowPos.argtypes = [
            wintypes.HWND,
            wintypes.HWND,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_uint,
        ]
        u32.SetWindowPos.restype = wintypes.BOOL

        for getter_name in ("GetWindowLongPtrW", "GetWindowLongW"):
            fn = getattr(u32, getter_name, None)
            if fn is not None:
                fn.argtypes = [wintypes.HWND, ctypes.c_int]
                fn.restype = ctypes.c_ssize_t
        for setter_name in ("SetWindowLongPtrW", "SetWindowLongW"):
            fn = getattr(u32, setter_name, None)
            if fn is not None:
                fn.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
                fn.restype = ctypes.c_ssize_t

        _CACHED_USER32 = u32
        return u32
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
            style_changed = new_style != ex_style
            if style_changed:
                _write_ex_style(api, win_hwnd, new_style)
            flags = SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_NOOWNERZORDER
            if style_changed:
                flags |= SWP_FRAMECHANGED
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
            style_changed = new_style != ex_style
            if style_changed:
                _write_ex_style(api, win_hwnd, new_style)
            flags = SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE
            if style_changed:
                flags |= SWP_FRAMECHANGED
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
        style_changed = new_style != ex_style
        if style_changed:
            _write_ex_style(api, win_hwnd, new_style)
        flags = SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE
        if style_changed:
            flags |= SWP_FRAMECHANGED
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


def _sync_qt_window_flags(qt_window: Any, desired: DesiredZOrderMode) -> None:
    """同步 Qt 层的置顶/置底窗口标志，防止 Qt 事件循环反过来覆盖 Win32 SetWindowPos。"""
    try:
        from PySide6.QtCore import Qt

        flags = qt_window.flags()
        new_flags = flags & ~Qt.WindowType.WindowStaysOnTopHint & ~Qt.WindowType.WindowStaysOnBottomHint
        if desired is DesiredZOrderMode.BACKGROUND:
            new_flags = new_flags | Qt.WindowType.WindowStaysOnBottomHint
        elif desired is DesiredZOrderMode.TOP:
            new_flags = new_flags | Qt.WindowType.WindowStaysOnTopHint
        if new_flags != flags:
            was_visible = bool(qt_window.isVisible()) if hasattr(qt_window, "isVisible") else False
            qt_window.setFlags(new_flags)
            if was_visible and hasattr(qt_window, "show"):
                qt_window.show()
    except Exception:
        pass


def apply_qt_window_z_order(
    qt_window: Any,
    mode: DesiredZOrderMode | str,
    *,
    user32: Any | None = None,
) -> ZOrderReport:
    """对 Qt QQuickWindow / QWindow 应用层级策略（先同步 Qt 标志，再执行 Win32 原生 SetWindowPos）。"""
    desired = normalize_z_order_mode(mode)
    if qt_window is None:
        return ZOrderReport(
            desired=desired,
            effective=EffectiveZOrderMode.FALLBACK_QT,
            ok=False,
            degraded=True,
            reason="window_is_none",
        )

    _sync_qt_window_flags(qt_window, desired)

    hwnd = 0
    try:
        win_id = qt_window.winId()
        if win_id is not None:
            hwnd = int(win_id)
    except Exception:
        hwnd = 0

    return apply_window_z_order(hwnd, desired, user32=user32)
