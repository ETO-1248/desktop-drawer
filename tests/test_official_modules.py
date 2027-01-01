"""官方独立子包（clock / dday / banner / news / launcher）宿主集成与纯 Python 单测。"""

from __future__ import annotations

from datetime import date
from pathlib import Path
import tempfile
import unittest

from desktop_drawer.contracts.plugin import ConfigurablePlugin, DrawerPlugin, PluginSource
from desktop_drawer.contracts.storage import StorageRoots
from desktop_drawer.host.context import EventBus, HostContextImpl
from desktop_drawer.host.manager import HostManager
from desktop_drawer.modules.banner.model import is_safe_banner_url, normalize_banner_config
from desktop_drawer.modules.dday.model import format_dday_item, normalize_dday_config, parse_iso_date
from desktop_drawer.modules.launcher.model import (
    classify_target,
    normalize_launcher_config,
    validate_target,
)
from desktop_drawer.modules.news.model import normalize_news_config
from desktop_drawer.utils.i18n import LocaleManager

_SRC_ROOT = Path(__file__).resolve().parents[1] / "src" / "desktop_drawer"
_CORE_LOCALES = _SRC_ROOT / "locales"
_EXPECTED_MODULES = {"clock", "dday", "weather", "schedule", "banner", "news", "launcher"}


class OfficialModulesScanAndIsolationTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.base = Path(self._tmp.name)
        self.roots = StorageRoots(
            data_root=self.base / "data",
            cache_root=self.base / ".cache",
            logs_root=self.base / "logs",
        )
        self.host = HostManager(
            self.roots,
            official_modules_dir=_SRC_ROOT / "modules",
            third_party_plugin_dir=self.base / "Plugin",
        )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_scan_discovers_all_five_official_modules_without_tombstones(self) -> None:
        scan = self.host.scan()
        self.assertEqual(scan.tombstones, {})
        found_ids = {item.manifest.id for item in scan.plugins}
        self.assertTrue(_EXPECTED_MODULES.issubset(found_ids), f"Missing: {_EXPECTED_MODULES - found_ids}")

        locales = LocaleManager(_CORE_LOCALES, language="zh_CN")
        registered = self.host.register_locales(locales, scan)
        self.assertGreaterEqual(registered, len(_EXPECTED_MODULES))

        bus = EventBus()
        for discovered in scan.plugins:
            self.assertEqual(discovered.manifest.source, PluginSource.OFFICIAL)
            self.assertIsInstance(discovered.plugin, DrawerPlugin)
            self.assertIsInstance(discovered.plugin, ConfigurablePlugin)

            ctx = HostContextImpl(
                plugin_id=discovered.manifest.id,
                source=PluginSource.OFFICIAL,
                roots=self.roots,
                locale_manager=locales,
                event_bus=bus,
            )
            discovered.plugin.on_mount(ctx)
            draft = discovered.plugin.collect_settings_draft()
            self.assertIsInstance(draft, dict)
            ctx.save_config(draft, immediate=True)
            expected_path = self.roots.data_root / "modules" / discovered.manifest.id / "config.json"
            self.assertTrue(expected_path.is_file(), f"Missing config file {expected_path}")
            self.assertEqual(ctx.get_config(), draft)
            discovered.plugin.dispose()


class DdayModuleModelTest(unittest.TestCase):
    def test_dday_modes_and_date_diff(self) -> None:
        scan_locales = LocaleManager(_CORE_LOCALES, language="zh_CN")
        scan_locales.register_namespace("official:dday", _SRC_ROOT / "modules/dday/locales")
        def tr(k: str, **kw):
            return scan_locales.tr(k, namespace="official:dday", **kw)

        today = date(2027, 1, 1)
        future = format_dday_item(
            {"id": "a", "title": "高考", "target_date": "2027-01-19", "mode": "auto"},
            today,
            tr,
            show_target_date=True,
        )
        self.assertEqual(future.title, "距离 高考 还有")
        self.assertEqual(future.value_text, "18 天")
        self.assertEqual(future.subtitle, "2027-01-19")
        self.assertFalse(future.is_today)

        same = format_dday_item(
            {"id": "b", "title": "元旦", "target_date": "2027-01-01", "mode": "auto"},
            today,
            tr,
        )
        self.assertEqual(same.value_text, "就是今天")
        self.assertTrue(same.is_today)

        past = format_dday_item(
            {"id": "c", "title": "开学", "target_date": "2026-12-22", "mode": "auto"},
            today,
            tr,
        )
        self.assertEqual(past.title, "开学 已过去")
        self.assertEqual(past.value_text, "10 天")
        self.assertTrue(past.is_past)

        countdown_past = format_dday_item(
            {"id": "d", "title": "截止", "target_date": "2026-12-20", "mode": "countdown"},
            today,
            tr,
        )
        self.assertEqual(countdown_past.value_text, "就是今天")

    def test_dday_date_parsing_and_normalization(self) -> None:
        self.assertEqual(parse_iso_date("2027-06-07"), date(2027, 6, 7))
        self.assertIsNone(parse_iso_date("2027-13-40"))
        self.assertIsNone(parse_iso_date("not-a-date"))
        cfg = normalize_dday_config({"items": [{"id": "x", "target_date": "bad", "mode": "oops"}]})
        self.assertEqual(cfg["items"][0]["mode"], "auto")
        self.assertIsNotNone(parse_iso_date(cfg["items"][0]["target_date"]))


class BannerModuleModelTest(unittest.TestCase):
    def test_safe_url_filtering(self) -> None:
        self.assertTrue(is_safe_banner_url("https://example.com/docs"))
        self.assertTrue(is_safe_banner_url("http://localhost:8080"))
        self.assertFalse(is_safe_banner_url("javascript:alert(1)"))
        self.assertFalse(is_safe_banner_url("file:///C:/Windows/System32/cmd.exe"))
        self.assertFalse(is_safe_banner_url("cmd://calc"))

    def test_banner_config_clamping(self) -> None:
        cfg = normalize_banner_config(
            {
                "overflow_mode": "scroll",
                "font_size": 99,
                "rotate_interval_sec": 1,
                "color_preset": "unknown",
                "slides": ["**Hello**", {"id": "s2", "text": "*World*"}],
            }
        )
        self.assertEqual(cfg["overflow_mode"], "scroll")
        self.assertEqual(cfg["font_size"], 32)
        self.assertEqual(cfg["rotate_interval_sec"], 3)
        self.assertEqual(cfg["color_preset"], "theme")
        self.assertEqual(len(cfg["slides"]), 2)


class NewsAndLauncherModelTest(unittest.TestCase):
    def test_news_normalization(self) -> None:
        cfg = normalize_news_config(
            {"max_visible": 99, "items": [{"tag": " 通知 ", "text": "内容", "level": "bad"}]}
        )
        self.assertEqual(cfg["max_visible"], 6)
        self.assertEqual(cfg["items"][0]["tag"], "通知")
        self.assertEqual(cfg["items"][0]["level"], "info")

    def test_launcher_target_classification_and_validation(self) -> None:
        self.assertEqual(classify_target("https://github.com"), "uri")
        self.assertEqual(classify_target("ms-settings:display"), "uri")
        self.assertEqual(classify_target("C:\\Windows\\notepad.exe"), "path")
        self.assertEqual(classify_target("explorer.exe"), "command")

        self.assertEqual(validate_target("https://github.com"), (True, "uri"))
        self.assertEqual(validate_target("ms-settings:", platform_name="win32"), (True, "uri"))
        self.assertEqual(validate_target("ms-settings:", platform_name="linux"), (False, "uri"))
        self.assertEqual(validate_target("javascript:alert(1)"), (False, "uri"))
        self.assertEqual(validate_target("explorer.exe", platform_name="win32"), (True, "command"))
        self.assertEqual(validate_target("/definitely/missing/file.lnk"), (False, "path"))

        with tempfile.TemporaryDirectory() as tmp:
            existing = Path(tmp) / "demo.txt"
            existing.write_text("ok", encoding="utf-8")
            self.assertEqual(validate_target(str(existing)), (True, "path"))

        cfg = normalize_launcher_config({"columns": 10, "items": [{"label": "A", "target": "https://a.com"}]})
        self.assertEqual(cfg["columns"], 5)
        self.assertEqual(cfg["items"][0]["label"], "A")


if __name__ == "__main__":
    unittest.main()
