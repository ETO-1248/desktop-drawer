"""外观设置（透明度、配色预设、自定义颜色与逐抽屉背景图裁剪）单元测试。"""

from __future__ import annotations

import os
from pathlib import Path
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image

from tests.test_third_party_plugins import _ensure_qt_or_stub

_REPO_ROOT = Path(__file__).resolve().parents[1]
_QML_ROOT = _REPO_ROOT / "src" / "desktop_drawer" / "window" / "qml"


class AppearanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._has_real_qt = _ensure_qt_or_stub()

    def test_opacity_hex_and_preset_normalization(self) -> None:
        from desktop_drawer.utils.appearance import (
            DRAWER_COLOR_PRESETS,
            clamp_drawer_opacity,
            is_dark_hex_color,
            normalize_color_preset,
            normalize_hex_color,
            resolve_drawer_base_color,
        )

        self.assertEqual(clamp_drawer_opacity(0.05), 0.25)
        self.assertEqual(clamp_drawer_opacity(1.5), 1.0)
        self.assertEqual(clamp_drawer_opacity(0.78), 0.78)
        self.assertEqual(normalize_hex_color("#abc"), "#AABBCC")
        self.assertEqual(normalize_hex_color("1f2e3d"), "#1F2E3D")
        self.assertEqual(normalize_hex_color("invalid", fallback="#112233"), "#112233")
        self.assertEqual(len(DRAWER_COLOR_PRESETS), 13)  # default + 12 精选色
        self.assertEqual(normalize_color_preset("midnight_purple"), "midnight_purple")
        self.assertEqual(normalize_color_preset("unknown"), "default")
        self.assertEqual(resolve_drawer_base_color("default", "#123456"), "")
        self.assertEqual(resolve_drawer_base_color("midnight_purple", "#123456"), "#1E1E2E")
        self.assertEqual(resolve_drawer_base_color("cloud_white", "#123456"), "#F8F9FA")
        self.assertEqual(resolve_drawer_base_color("oat_milk", "#123456"), "#ECE4DB")
        self.assertEqual(resolve_drawer_base_color("custom", "#3a4b5c"), "#3A4B5C")

        # 感知亮度自动深浅字色判断：深色组 True（配浅字），浅色/莫兰迪组 False（配深字）
        for hex_dark in ("#121316", "#1E1E2E", "#1B222C", "#242424"):
            self.assertTrue(is_dark_hex_color(hex_dark), f"{hex_dark} 应判定为深色底")
        for hex_light in (
            "#F8F9FA", "#F5F3EF", "#EEF2F6", "#EBF1EE",
            "#D8E2DC", "#ECE4DB", "#D6CCC2", "#CBD5E1",
        ):
            self.assertFalse(is_dark_hex_color(hex_light), f"{hex_light} 应判定为浅色底")

    def test_crop_and_save_background_supports_png_jpg_and_rejects_gif(self) -> None:
        from desktop_drawer.utils.appearance import crop_and_save_background

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            src_png = root / "sample.png"
            Image.new("RGB", (400, 200), (40, 120, 200)).save(src_png, format="PNG")

            dest = root / "backgrounds" / "clock.png"
            ok, _msg = crop_and_save_background(
                src_png, dest, norm_x=0.25, norm_y=0.25, norm_w=0.5, norm_h=0.5
            )
            self.assertTrue(ok)
            self.assertTrue(dest.is_file())
            with Image.open(dest) as out_img:
                self.assertEqual(out_img.size, (200, 100))

            # GIF 已被显式排除，必须拒绝
            src_gif = root / "anim.gif"
            Image.new("RGB", (60, 60), (255, 0, 0)).save(src_gif, format="GIF")
            ok_gif, _ = crop_and_save_background(src_gif, root / "backgrounds" / "bad.png")
            self.assertFalse(ok_gif)

    def test_controller_appearance_persistence_and_background_crop_clear(self) -> None:
        from desktop_drawer.contracts.storage import StorageRoots
        from desktop_drawer.host.manager import HostManager
        from desktop_drawer.window.drawer_window import DrawerUiController

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            roots = StorageRoots(
                data_root=root / "data",
                cache_root=root / ".cache",
                logs_root=root / "logs",
            )
            empty_off = root / "empty_off"
            empty_off.mkdir()
            host = HostManager(roots, official_modules_dir=empty_off, third_party_plugin_dir=root / "Plugin")

            src_jpg = root / "wallpaper.jpg"
            Image.new("RGB", (300, 200), (90, 150, 210)).save(src_jpg, format="JPEG")

            ctrl = DrawerUiController(host)
            try:
                ctrl.setDrawerOpacity(0.72)
                ctrl.setDrawerCustomColor("#224466")
                self.assertEqual(ctrl.drawerOpacity, 0.72)
                self.assertEqual(ctrl.drawerColorPreset, "custom")
                self.assertEqual(ctrl.effectiveDrawerBaseColor, "#224466")
                self.assertEqual(ctrl.zOrderMode, "background")

                self.assertTrue(ctrl.applyDrawerBackgroundCrop("clock", str(src_jpg), 0.1, 0.1, 0.8, 0.8))
                self.assertIn("clock.png", ctrl.cardBackgroundUrl("clock"))
                self.assertTrue(ctrl.commitSave())
            finally:
                ctrl.dispose()

            # 重启后应完整恢复外观设置与背景图
            ctrl2 = DrawerUiController(host)
            try:
                self.assertEqual(ctrl2.drawerOpacity, 0.72)
                self.assertEqual(ctrl2.drawerColorPreset, "custom")
                self.assertEqual(ctrl2.drawerCustomColor, "#224466")
                self.assertIn("clock.png", ctrl2.cardBackgroundUrl("clock"))

                self.assertTrue(ctrl2.clearDrawerBackground("clock"))
                self.assertEqual(ctrl2.cardBackgroundUrl("clock"), "")
            finally:
                ctrl2.dispose()

    def test_appearance_qml_split_and_controls(self) -> None:
        settings_qml = (_QML_ROOT / "SettingsWindow.qml").read_text(encoding="utf-8")
        general_qml = (_QML_ROOT / "settings_pages" / "GeneralPage.qml").read_text(encoding="utf-8")
        appearance_qml = (_QML_ROOT / "settings_pages" / "AppearancePage.qml").read_text(encoding="utf-8")
        card_qml = (_QML_ROOT / "CardShell.qml").read_text(encoding="utf-8")
        theme_qml = (_QML_ROOT / "UiTheme.qml").read_text(encoding="utf-8")

        # 外观项位于时间与校时下方，且总控使用 FluentWindowBase + fastShell(anchors.fill: parent) + O(1) 页面缓存池
        self.assertIn("FluentWindowBase {", settings_qml)
        self.assertNotIn("anchors.fill: navigationView", settings_qml)
        self.assertIn("id: fastShell", settings_qml)
        self.assertIn("appearancePageUrl", settings_qml)
        self.assertLess(settings_qml.index("timeSyncPageUrl"), settings_qml.index("appearancePageUrl"))
        self.assertIn("CachedPageSlot", settings_qml)

        # 通用页和外观页都提供语言入口；通用页包含打开日志文件夹按钮
        self.assertIn("ctrl.setLanguage", general_qml)
        self.assertIn("ctrl.setLanguage", appearance_qml)
        self.assertIn("ctrl.openLogsFolder()", general_qml)
        self.assertNotIn("ctrl.setTheme", general_qml)
        self.assertNotIn("ctrl.setAppFont", general_qml)

        # 外观页包含透明度、3 组精选配色、彩色 RGB 滑块、颜色预览与裁剪弹窗；不再包含卡顿的 Canvas 轮盘和窗口层级项
        for token in (
            "ctrl.setDrawerOpacity",
            "ctrl.setDrawerColorPreset",
            "ctrl.setDrawerCustomColor",
            "ColorChannelSlider",
            "rgbCommitTimer",
            "cropDialogLoader",
            "ctrl.applyDrawerBackgroundCrop",
            "ctrl.clearDrawerBackground",
        ):
            self.assertIn(token, appearance_qml, f"AppearancePage.qml 缺少 {token}")
        self.assertNotIn("colorWheelCanvas", appearance_qml)
        self.assertNotIn("setZOrderMode", appearance_qml)

        # 抽屉背景图必须使用 layer 纹理源 + 圆角蒙版；UiTheme 必须具备感知亮度自动深浅字色
        self.assertIn("cardBgSource", card_qml)
        self.assertIn("cardBgMask", card_qml)
        self.assertIn("MultiEffect", card_qml)
        self.assertIn("surfaceDark", theme_qml)


if __name__ == "__main__":
    unittest.main()
