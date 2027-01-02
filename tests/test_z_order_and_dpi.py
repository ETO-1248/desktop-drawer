"""窗口层级（Z-order）、多屏选择、DPI 几何计算与标语默认字号单元测试。"""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from desktop_drawer.contracts.storage import StorageRoots
from desktop_drawer.host.manager import HostManager
from desktop_drawer.host.z_order import (
    HWND_BOTTOM,
    HWND_NOTOPMOST,
    HWND_TOPMOST,
    WS_EX_NOACTIVATE,
    WS_EX_TOOLWINDOW,
    DesiredZOrderMode,
    EffectiveZOrderMode,
    apply_window_z_order,
    normalize_z_order_mode,
)
from desktop_drawer.modules.banner.model import DEFAULT_FONT_SIZE, normalize_banner_config
from desktop_drawer.window.dpi_utils import (
    ScreenDescriptor,
    compute_drawer_geometry,
    resolve_target_screen,
)


class _FakeUser32:
    def __init__(self, *, initial_style: int = 0, fail_set_pos: bool = False) -> None:
        self.style = initial_style
        self.fail_set_pos = fail_set_pos
        self.pos_calls: list[tuple[int, int, int]] = []

    def GetWindowLongPtrW(self, _hwnd: int, _index: int) -> int:
        return self.style

    def SetWindowLongPtrW(self, _hwnd: int, _index: int, style: int) -> int:
        prev = self.style
        self.style = style
        return prev

    def SetWindowPos(
        self,
        hwnd: int,
        insert_after: int,
        _x: int,
        _y: int,
        _cx: int,
        _cy: int,
        flags: int,
    ) -> int:
        self.pos_calls.append((hwnd, insert_after, flags))
        return 0 if self.fail_set_pos else 1


class ZOrderAndDpiTests(unittest.TestCase):
    def test_banner_default_font_size_is_15(self) -> None:
        self.assertEqual(DEFAULT_FONT_SIZE, 15)
        cfg = normalize_banner_config({})
        self.assertEqual(cfg["font_size"], 15)
        self.assertEqual(cfg["slides"][0]["font_size"], 15)

    def test_z_order_normalization_and_win32_modes(self) -> None:
        self.assertEqual(normalize_z_order_mode("background"), DesiredZOrderMode.BACKGROUND)
        self.assertEqual(normalize_z_order_mode("TOP"), DesiredZOrderMode.TOP)
        self.assertEqual(normalize_z_order_mode("invalid"), DesiredZOrderMode.BACKGROUND)

        # background 模式：应设置 TOOLWINDOW | NOACTIVATE 并压到底层 HWND_BOTTOM
        api_bg = _FakeUser32(initial_style=0)
        rep_bg = apply_window_z_order(12345, "background", user32=api_bg)
        self.assertTrue(rep_bg.ok)
        self.assertFalse(rep_bg.degraded)
        self.assertEqual(rep_bg.effective, EffectiveZOrderMode.WIN32_BACKGROUND)
        self.assertTrue(api_bg.style & WS_EX_TOOLWINDOW)
        self.assertTrue(api_bg.style & WS_EX_NOACTIVATE)
        self.assertEqual([c[1] for c in api_bg.pos_calls], [HWND_NOTOPMOST, HWND_BOTTOM])

        # top 模式：应移除 NOACTIVATE 并设 HWND_TOPMOST
        api_top = _FakeUser32(initial_style=WS_EX_NOACTIVATE)
        rep_top = apply_window_z_order(12345, "top", user32=api_top)
        self.assertTrue(rep_top.ok)
        self.assertEqual(rep_top.effective, EffectiveZOrderMode.WIN32_TOPMOST)
        self.assertFalse(api_top.style & WS_EX_NOACTIVATE)
        self.assertEqual(api_top.pos_calls[-1][1], HWND_TOPMOST)

        # normal 模式：设 HWND_NOTOPMOST
        api_norm = _FakeUser32(initial_style=WS_EX_NOACTIVATE)
        rep_norm = apply_window_z_order(12345, "normal", user32=api_norm)
        self.assertTrue(rep_norm.ok)
        self.assertEqual(rep_norm.effective, EffectiveZOrderMode.WIN32_NORMAL)
        self.assertEqual(api_norm.pos_calls[-1][1], HWND_NOTOPMOST)

        # Win32 失败时应优雅降级而非抛异常
        api_fail = _FakeUser32(fail_set_pos=True)
        rep_fail = apply_window_z_order(12345, "background", user32=api_fail)
        self.assertFalse(rep_fail.ok)
        self.assertTrue(rep_fail.degraded)
        self.assertEqual(rep_fail.effective, EffectiveZOrderMode.FALLBACK_QT)

    def test_multi_screen_resolution_fallback_and_negative_coords(self) -> None:
        left_secondary = ScreenDescriptor(
            key="HDMI-1",
            name="HDMI-1",
            x=-1920,
            y=0,
            width=1920,
            height=1080,
            avail_x=-1920,
            avail_y=0,
            avail_width=1920,
            avail_height=1040,
            dpr=1.5,
            is_primary=False,
        )
        primary = ScreenDescriptor(
            key="DP-1",
            name="DP-1",
            x=0,
            y=0,
            width=2560,
            height=1440,
            avail_x=0,
            avail_y=0,
            avail_width=2560,
            avail_height=1392,
            dpr=1.25,
            is_primary=True,
        )
        screens = [left_secondary, primary]

        # 空串默认选主屏
        self.assertEqual(resolve_target_screen("", screens), primary)
        # 显式指定副屏
        self.assertEqual(resolve_target_screen("HDMI-1", screens), left_secondary)
        # 拔屏（找不到目标屏）自动回退主屏
        self.assertEqual(resolve_target_screen("REMOVED-2", screens), primary)

        # 左侧负坐标副屏贴右侧边缘计算
        x, y, w, h = compute_drawer_geometry(left_secondary, window_width=350)
        self.assertEqual((x, y, w, h), (-1920 + 1920 - 350, 0, 350, 1040))
        self.assertEqual(left_secondary.scale_percent, 150)
        self.assertIn("150%", left_secondary.display_label())

    def test_controller_persists_z_order_and_target_screen(self) -> None:
        from test_third_party_plugins import _ensure_qt_or_stub

        _ensure_qt_or_stub()
        from desktop_drawer.window.drawer_window import DrawerUiController

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            roots = StorageRoots(
                data_root=root / "data",
                cache_root=root / ".cache",
                logs_root=root / "logs",
            )
            empty_off = root / "off"
            empty_off.mkdir()
            host = HostManager(roots, official_modules_dir=empty_off, third_party_plugin_dir=root / "Plugin")

            ctrl = DrawerUiController(host)
            try:
                self.assertEqual(ctrl.zOrderMode, "background")
                self.assertEqual(ctrl.targetScreen, "")
                ctrl.setZOrderMode("top")
                ctrl.setTargetScreen("HDMI-1")
                self.assertTrue(ctrl.dirty)
                self.assertTrue(ctrl.commitSave())
            finally:
                ctrl.dispose()

            ctrl2 = DrawerUiController(host)
            try:
                # 窗口层级默认固定为最底层（background），显示器选择持久恢复
                self.assertEqual(ctrl2.zOrderMode, "background")
                self.assertEqual(ctrl2.targetScreen, "HDMI-1")
            finally:
                ctrl2.dispose()


if __name__ == "__main__":
    unittest.main()
