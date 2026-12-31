"""官方时间日期独立子包（modules/clock/）与宿主扫描/上下文集成测试（无 Qt 依赖）。"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import tempfile
import unittest

from desktop_drawer.contracts.plugin import ConfigurablePlugin, DrawerPlugin, PluginSource
from desktop_drawer.contracts.storage import StorageRoots
from desktop_drawer.host.context import EventBus, HostContextImpl
from desktop_drawer.host.manager import HostManager
from desktop_drawer.modules.clock.formatter import (
    DEFAULT_CLOCK_CONFIG,
    format_clock_state,
    normalize_clock_config,
)
from desktop_drawer.modules.clock.lunar import format_lunar_date
from desktop_drawer.utils.i18n import LocaleManager

_SRC_ROOT = Path(__file__).resolve().parents[1] / "src" / "desktop_drawer"
_CORE_LOCALES = _SRC_ROOT / "locales"


class ClockLunarTest(unittest.TestCase):
    def test_known_lunar_dates(self) -> None:
        self.assertEqual(format_lunar_date(datetime(2025, 1, 29)), "农历 正月初一")
        self.assertEqual(format_lunar_date(datetime(2026, 2, 17)), "农历 正月初一")
        self.assertEqual(format_lunar_date(datetime(2026, 12, 31)), "农历 冬月廿三")
        self.assertEqual(format_lunar_date(datetime(2027, 1, 1)), "农历 冬月廿四")
        self.assertEqual(format_lunar_date(datetime(2027, 1, 20)), "农历 腊月十三")
        self.assertEqual(
            format_lunar_date(datetime(2027, 1, 20), prefix="農曆", traditional=True),
            "農曆 臘月十三",
        )
        self.assertEqual(format_lunar_date(datetime(2027, 2, 6)), "农历 正月初一")
        self.assertEqual(format_lunar_date(datetime(2028, 1, 26)), "农历 正月初一")

    def test_out_of_range_returns_empty(self) -> None:
        self.assertEqual(format_lunar_date(datetime(2019, 12, 31)), "")
        self.assertEqual(format_lunar_date(datetime(2045, 5, 1)), "")


class ClockHostAndFormatterTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        base = Path(self._tmp.name)
        self.roots = StorageRoots(
            data_root=base / "data",
            cache_root=base / ".cache",
            logs_root=base / "logs",
        )
        self.host = HostManager(
            self.roots,
            official_modules_dir=_SRC_ROOT / "modules",
            third_party_plugin_dir=base / "Plugin",
        )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_host_scans_and_registers_clock_subpackage(self) -> None:
        scan = self.host.scan()
        self.assertEqual(scan.tombstones, {})
        by_id = {item.manifest.id: item for item in scan.plugins}
        self.assertIn("clock", by_id)

        discovered = by_id["clock"]
        self.assertEqual(discovered.manifest.source, PluginSource.OFFICIAL)
        self.assertIsInstance(discovered.plugin, DrawerPlugin)
        self.assertIsInstance(discovered.plugin, ConfigurablePlugin)

        locales = LocaleManager(_CORE_LOCALES, language="zh_CN")
        registered = self.host.register_locales(locales, scan)
        self.assertGreaterEqual(registered, 1)

        bus = EventBus()
        ctx = HostContextImpl(
            plugin_id="clock",
            source=PluginSource.OFFICIAL,
            roots=self.roots,
            locale_manager=locales,
            event_bus=bus,
        )
        discovered.plugin.on_mount(ctx)
        self.assertEqual(ctx.tr("clock.settings.showSeconds"), "精确到秒")

        # 验证配置隔离持久化到 data/modules/clock/config.json
        draft = normalize_clock_config({"show_seconds": True, "show_lunar": False, "alignment": "center"})
        ctx.save_config(draft, immediate=True)
        self.assertTrue((self.roots.data_root / "modules" / "clock" / "config.json").is_file())
        loaded = normalize_clock_config(ctx.get_config())
        self.assertTrue(loaded["show_seconds"])
        self.assertFalse(loaded["show_lunar"])
        self.assertEqual(loaded["alignment"], "center")

        discovered.plugin.dispose()

    def test_formatter_zh_and_en_variants(self) -> None:
        scan = self.host.scan()
        locales = LocaleManager(_CORE_LOCALES, language="zh_CN")
        self.host.register_locales(locales, scan)
        ctx = HostContextImpl(
            plugin_id="clock",
            source=PluginSource.OFFICIAL,
            roots=self.roots,
            locale_manager=locales,
            event_bus=EventBus(),
        )

        # 参考图用例：2027-01-01 12:29:08 周五
        dt = datetime(2027, 1, 1, 12, 29, 8)
        zh_default = format_clock_state(dt, DEFAULT_CLOCK_CONFIG, ctx.tr)
        self.assertEqual(zh_default.year_month, "2027年1月")
        self.assertEqual(zh_default.time_text, "12:29")
        self.assertEqual(zh_default.ampm_text, "")
        self.assertEqual(zh_default.lunar_text, "农历 冬月廿四")
        self.assertEqual(zh_default.date_week_text, "1日 周五")

        # 精确到秒 + 12小时制 + 关闭农历
        dt_pm = datetime(2027, 1, 1, 15, 5, 9)
        zh_12h_sec = format_clock_state(
            dt_pm,
            {"show_seconds": True, "use_24_hour": False, "show_lunar": False},
            ctx.tr,
        )
        self.assertEqual(zh_12h_sec.time_text, "03:05:09")
        self.assertEqual(zh_12h_sec.ampm_text, "下午")
        self.assertEqual(zh_12h_sec.lunar_text, "")

        # 切换繁體中文与日本語
        locales.set_language("zh_TW")
        tw_state = format_clock_state(datetime(2027, 1, 20, 9, 30, 0), DEFAULT_CLOCK_CONFIG, ctx.tr)
        self.assertEqual(tw_state.lunar_text, "農曆 臘月十三")
        self.assertEqual(tw_state.date_week_text, "20日 週三")

        locales.set_language("ja_JP")
        ja_state = format_clock_state(datetime(2027, 1, 1, 15, 5, 9), {"use_24_hour": False, "show_lunar": False}, ctx.tr)
        self.assertEqual(ja_state.ampm_text, "午後")
        self.assertEqual(ja_state.date_week_text, "1日 金")

        # 切换英文
        locales.set_language("en_US")
        en_midnight = format_clock_state(
            datetime(2027, 1, 1, 0, 7, 3),
            {"show_seconds": True, "use_24_hour": False, "show_lunar": False},
            ctx.tr,
        )
        self.assertEqual(en_midnight.year_month, "Jan 2027")
        self.assertEqual(en_midnight.time_text, "12:07:03")
        self.assertEqual(en_midnight.ampm_text, "AM")
        self.assertEqual(en_midnight.date_week_text, "1 Fri")

    def test_normalize_rejects_invalid_alignment(self) -> None:
        cfg = normalize_clock_config({"alignment": "diagonal", "show_seconds": 1})
        self.assertEqual(cfg["alignment"], "right")
        self.assertTrue(cfg["show_seconds"])


if __name__ == "__main__":
    unittest.main()
