"""底层工具（图标/鸿蒙字体、SNTP 校时、日志启停清理、开机自启）、模块增强与四语言词条完整性单测。"""

from __future__ import annotations

from datetime import timedelta
import json
import logging
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from desktop_drawer.modules.banner.model import normalize_banner_config
from desktop_drawer.modules.dday.model import normalize_dday_config
from desktop_drawer.modules.launcher.model import (
    cleanup_managed_shortcut,
    normalize_launcher_config,
    parse_icon_location,
    parse_url_shortcut_icon,
    pin_dropped_path,
    resolve_modern_win_app_aumid,
    url_or_path_to_local,
)
from desktop_drawer.modules.news.model import normalize_news_config
from desktop_drawer.utils.assets import (
    app_icon_url,
    bundled_font_files,
    icon_path,
    preferred_harmony_family,
)
from desktop_drawer.utils.autostart import build_launch_command, set_autostart_enabled
from desktop_drawer.utils.i18n import LocaleManager
from desktop_drawer.utils.logging_ctl import configure_logging, delete_logs
from desktop_drawer.utils.ntp_sync import (
    DEFAULT_NTP_SERVER,
    TIMEZONE_OFFSETS,
    _NTP_EPOCH_DELTA,
    current_datetime,
    format_sync_timestamp,
    format_tz_label,
    format_tz_option,
    query_ntp_offset,
)

_SRC_ROOT = Path(__file__).resolve().parents[1] / "src" / "desktop_drawer"
_LANGUAGES = ("zh_CN", "zh_TW", "ja_JP", "en_US")
_MODULES = ("clock", "dday", "weather", "schedule", "banner", "news", "launcher")


class AssetsAndFontsTest(unittest.TestCase):
    def test_bundled_icons_and_harmonyos_fonts_exist(self) -> None:
        self.assertTrue(icon_path("svg").is_file())
        self.assertTrue(icon_path("png").is_file())
        self.assertTrue(icon_path("ico").is_file())
        self.assertTrue(app_icon_url().startswith("file://"))

        fonts = bundled_font_files()
        self.assertEqual(len(fonts), 3)
        for font_file in fonts:
            self.assertEqual(font_file.read_bytes()[:4], b"\x00\x01\x00\x00")

    def test_preferred_harmony_family_selection(self) -> None:
        loaded = ["HarmonyOS Sans", "HarmonyOS Sans SC", "HarmonyOS Sans TC"]
        self.assertEqual(preferred_harmony_family("zh_CN", loaded), "HarmonyOS Sans SC")
        self.assertEqual(preferred_harmony_family("zh_TW", loaded), "HarmonyOS Sans TC")
        self.assertEqual(preferred_harmony_family("ja_JP", loaded), "HarmonyOS Sans SC")
        self.assertEqual(preferred_harmony_family("en_US", loaded), "HarmonyOS Sans SC")


class NtpSyncTest(unittest.TestCase):
    def test_default_server_and_timezone_helpers(self) -> None:
        self.assertEqual(DEFAULT_NTP_SERVER, "ntp.aliyun.com")
        self.assertEqual(format_tz_label(8), "UTC+8")
        self.assertEqual(format_tz_label(0), "UTC+0")
        self.assertEqual(format_tz_label(-5), "UTC-5")

    def test_current_datetime_applies_offset_and_tz_without_mutating_os_clock(self) -> None:
        # 2027-01-01 00:00:00 UTC + 120s offset in UTC+8 => 2027-01-01 08:02:00+08:00
        epoch = 1798761600.0
        dt = current_datetime("ntp", offset_sec=120.0, tz_offset_hours=8, now_epoch=epoch)
        self.assertEqual(dt.year, 2027)
        self.assertEqual(dt.month, 1)
        self.assertEqual(dt.day, 1)
        self.assertEqual(dt.hour, 8)
        self.assertEqual(dt.minute, 2)
        self.assertEqual(dt.utcoffset(), timedelta(hours=8))
        self.assertEqual(format_sync_timestamp(epoch, tz_offset_hours=8), "2027-01-01 08:00:00")

    def test_query_ntp_offset_parses_mock_sntp_packet(self) -> None:
        # 构造一个模拟服务器时钟比本地快 5.0 秒的 RFC 4330 SNTP 响应包
        base_epoch = 1798761600.0
        server_ntp_sec = int(base_epoch + 5.0) + _NTP_EPOCH_DELTA
        fake_packet = struct.pack("!12I", 0, 0, 0, 0, 0, 0, 0, 0, server_ntp_sec, 0, server_ntp_sec, 0)

        fake_sock = MagicMock()
        fake_sock.recvfrom.return_value = (fake_packet, ("127.0.0.1", 123))
        with (
            patch("desktop_drawer.utils.ntp_sync.socket.getaddrinfo", return_value=[(2, 2, 17, "", ("127.0.0.1", 123))]),
            patch("desktop_drawer.utils.ntp_sync.socket.socket", return_value=fake_sock),
            patch("desktop_drawer.utils.ntp_sync.time.time", side_effect=[base_epoch, base_epoch]),
        ):
            res = query_ntp_offset("ntp.aliyun.com", timeout=1.0)
        self.assertTrue(res.ok)
        self.assertAlmostEqual(res.offset_sec, 5.0, places=3)


class LoggingAndAutostartTest(unittest.TestCase):
    def test_logging_disable_and_delete(self) -> None:
        from desktop_drawer.utils.logging_ctl import current_log_paths

        with tempfile.TemporaryDirectory() as tmp:
            logs_dir = Path(tmp) / "logs"
            main_log, err_log = current_log_paths(logs_dir)
            configure_logging(logs_dir, disabled=False)
            log = logging.getLogger("desktop_drawer.test")
            log.info("hello log")
            log.warning("warn log")
            self.assertTrue(main_log.is_file())
            self.assertTrue(err_log.is_file())

            # 禁用日志后删除旧日志，且新日志不再生成文件
            configure_logging(logs_dir, disabled=True)
            removed = delete_logs(logs_dir, keep_disabled=True)
            self.assertGreaterEqual(removed, 2)
            self.assertFalse(main_log.exists())
            self.assertFalse(err_log.exists())
            log.info("should not be written")
            self.assertFalse(main_log.exists())

            # 恢复干净状态
            configure_logging(logs_dir, disabled=True)

    def test_autostart_helper_safe_fallback(self) -> None:
        cmd = build_launch_command()
        self.assertIn("desktop_drawer", cmd)
        ok, _msg = set_autostart_enabled(False)
        self.assertTrue(ok)


class UpgradedModulesModelTest(unittest.TestCase):
    def test_banner_per_slide_style_and_legacy_migration(self) -> None:
        cfg = normalize_banner_config(
            {
                "overflow_mode": "scroll",
                "font_size": 26,
                "color_preset": "amber",
                "slides": [
                    {"id": "s1", "text": "第一条"},
                    {"id": "s2", "text": "第二条", "overflow_mode": "wrap", "font_size": 16, "color_preset": "rose"},
                ],
            }
        )
        # 未指定单条样式时继承旧版顶层配置
        self.assertEqual(cfg["slides"][0]["overflow_mode"], "scroll")
        self.assertEqual(cfg["slides"][0]["font_size"], 26)
        self.assertEqual(cfg["slides"][0]["color_preset"], "amber")
        # 独立指定的条目保留各自样式
        self.assertEqual(cfg["slides"][1]["overflow_mode"], "wrap")
        self.assertEqual(cfg["slides"][1]["font_size"], 16)
        self.assertEqual(cfg["slides"][1]["color_preset"], "rose")

    def test_dday_and_news_rotation_intervals(self) -> None:
        dday = normalize_dday_config({"auto_rotate": True, "rotate_interval_sec": 86400})
        self.assertTrue(dday["auto_rotate"])
        self.assertEqual(dday["rotate_interval_sec"], 86400)
        dday_low = normalize_dday_config({"rotate_interval_sec": 1})
        self.assertEqual(dday_low["rotate_interval_sec"], 5)

        news = normalize_news_config({"auto_rotate": True, "rotate_interval_sec": 1800})
        self.assertTrue(news["auto_rotate"])
        self.assertEqual(news["rotate_interval_sec"], 1800)

    def test_launcher_drop_pin_shortcut_and_open_trigger(self) -> None:
        self.assertEqual(
            url_or_path_to_local("file:///C:/Users/Alice/Desktop/My%20App.lnk"),
            "C:/Users/Alice/Desktop/My App.lnk",
        )
        cfg = normalize_launcher_config({"open_trigger": "double", "items": []})
        self.assertEqual(cfg["open_trigger"], "double")
        cfg_bad = normalize_launcher_config({"open_trigger": "triple", "items": []})
        self.assertEqual(cfg_bad["open_trigger"], "single")

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            fake_lnk = base / "Whiteboard.lnk"
            fake_lnk.write_bytes(b"fake-lnk")
            sc_dir = base / "shortcuts"
            pinned = pin_dropped_path(fake_lnk.as_uri(), sc_dir)
            self.assertIsNotNone(pinned)
            assert pinned is not None
            self.assertEqual(pinned["label"], "Whiteboard")
            self.assertTrue(Path(pinned["shortcut_path"]).is_file())
            cleanup_managed_shortcut(pinned, sc_dir)
            self.assertFalse(Path(pinned["shortcut_path"]).exists())

    def test_launcher_exe_auto_creates_lnk_and_parses_icon_location(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            fake_exe = base / "MyApp.exe"
            fake_exe.write_bytes(b"MZ-fake")
            fake_ico = base / "app.ico"
            fake_ico.write_bytes(b"ico")
            sc_dir = base / "shortcuts"

            def _fake_create_lnk(target: str, lnk_path: Path) -> bool:
                lnk_path.write_text(f"TARGET={target}", encoding="utf-8")
                return True

            with patch("desktop_drawer.modules.launcher.model._create_windows_lnk", side_effect=_fake_create_lnk):
                pinned = pin_dropped_path(fake_exe.as_uri(), sc_dir)
            self.assertIsNotNone(pinned)
            assert pinned is not None
            self.assertEqual(pinned["label"], "MyApp")
            self.assertTrue(pinned["shortcut_path"].endswith(".lnk"))
            self.assertEqual(pinned["target"], pinned["shortcut_path"])
            self.assertTrue(Path(pinned["shortcut_path"]).is_file())
            self.assertIn("MyApp_", Path(pinned["shortcut_path"]).name)

            # IconLocation & .url 图标位置解析
            icon_file, icon_idx = parse_icon_location(f'"{fake_exe}", 2')
            self.assertEqual(icon_file, str(fake_exe))
            self.assertEqual(icon_idx, 2)

            url_file = base / "Site.url"
            url_file.write_text(f"[InternetShortcut]\nURL=https://example.com\nIconFile={fake_ico}\nIconIndex=0\n", encoding="utf-8")
            u_icon, u_idx = parse_url_shortcut_icon(str(url_file))
            self.assertEqual(u_icon, str(fake_ico))
            self.assertEqual(u_idx, 0)

    def test_launcher_modern_win11_aumid_mapping(self) -> None:
        self.assertIn("immersivecontrolpanel", resolve_modern_win_app_aumid({"target": "ms-settings:"}))
        self.assertIn("WindowsCalculator", resolve_modern_win_app_aumid({"target": "calc.exe"}))
        self.assertIn("WindowsNotepad", resolve_modern_win_app_aumid({"target": "notepad.exe"}))
        self.assertIn("Microsoft.Paint", resolve_modern_win_app_aumid({"target": "mspaint.exe"}))
        self.assertIn("WindowsNotepad", resolve_modern_win_app_aumid({"target": r"C:\Windows\System32\notepad.exe"}))
        self.assertEqual(resolve_modern_win_app_aumid({"target": r"C:\Apps\custom.exe"}), "")


class FourLocaleParityTest(unittest.TestCase):
    def test_core_and_all_modules_have_complete_four_locales(self) -> None:
        dirs = [_SRC_ROOT / "locales"] + [
            _SRC_ROOT / "modules" / mod / "locales" for mod in _MODULES
        ]
        for loc_dir in dirs:
            catalogs: dict[str, dict[str, str]] = {}
            for lang in _LANGUAGES:
                path = loc_dir / f"{lang}.json"
                self.assertTrue(path.is_file(), f"Missing locale file: {path}")
                data = json.loads(path.read_text(encoding="utf-8"))
                self.assertIsInstance(data, dict)
                catalogs[lang] = data
            base_keys = set(catalogs["zh_CN"].keys())
            for lang in _LANGUAGES:
                self.assertEqual(
                    set(catalogs[lang].keys()),
                    base_keys,
                    f"Key mismatch in {loc_dir / (lang + '.json')}",
                )

    def test_locale_manager_resolves_zh_tw_and_ja_jp(self) -> None:
        lm = LocaleManager(_SRC_ROOT / "locales", language="zh_TW")
        self.assertEqual(lm.locale, "zh_TW")
        self.assertEqual(lm.tr("settings.tab.general"), "一般")

        lm.set_language("ja_JP")
        self.assertEqual(lm.locale, "ja_JP")
        self.assertEqual(lm.tr("settings.tab.time"), "時刻と同期")

        lm_auto_hk = LocaleManager(_SRC_ROOT / "locales", language="auto", system_locale="zh_HK")
        self.assertEqual(lm_auto_hk.locale, "zh_TW")

    def test_timezone_options_have_iconic_regions_in_all_locales(self) -> None:
        for lang in _LANGUAGES:
            for offset in TIMEZONE_OFFSETS:
                opt = format_tz_option(offset, lang)
                prefix = format_tz_label(offset)
                self.assertTrue(opt.startswith(prefix), f"Missing UTC prefix in {lang} {offset}: {opt}")
                self.assertGreater(len(opt), len(prefix) + 2, f"Missing region name in {lang} {offset}: {opt}")
        self.assertIn("北京", format_tz_option(8, "zh_CN"))
        self.assertIn("東京", format_tz_option(9, "ja_JP"))
        self.assertIn("London", format_tz_option(0, "en_US"))

    def test_all_settings_comboboxes_use_scroll_wrapper(self) -> None:
        qml_files = list((_SRC_ROOT / "window" / "qml" / "settings_pages").glob("*.qml"))
        qml_files.extend(_SRC_ROOT.glob("modules/*/settings.qml"))
        for path in qml_files:
            content = path.read_text(encoding="utf-8")
            for idx, line in enumerate(content.splitlines(), start=1):
                stripped = line.strip()
                self.assertFalse(
                    stripped.startswith("ComboBox {"),
                    f"Raw ComboBox found in {path}:{idx}; use ScrollComboBox instead",
                )

    def test_global_font_wired_to_rinui_and_drawer_texts(self) -> None:
        settings_qml = (_SRC_ROOT / "window" / "qml" / "SettingsWindow.qml").read_text(encoding="utf-8")
        self.assertIn("Utils.fontFamily = ctrl.effectiveAppFont", settings_qml)

        drawer_qml = (_SRC_ROOT / "window" / "qml" / "DrawerWindow.qml").read_text(encoding="utf-8")
        self.assertIn("Rin.Utils.fontFamily = ctrl.effectiveAppFont", drawer_qml)

        targets = [
            _SRC_ROOT / "window" / "qml" / "CardShell.qml",
            _SRC_ROOT / "window" / "qml" / "MicroButton.qml",
            _SRC_ROOT / "window" / "qml" / "DemoCardContent.qml",
            *_SRC_ROOT.glob("modules/*/widget.qml"),
        ]
        for path in targets:
            text = path.read_text(encoding="utf-8")
            self.assertIn(
                "ctrl.effectiveAppFont",
                text,
                f"Drawer QML {path} does not bind ctrl.effectiveAppFont",
            )

    def test_settings_sliders_commit_on_release_and_height_persists_immediately(self) -> None:
        slider_files = [
            _SRC_ROOT / "window" / "qml" / "settings_pages" / "DrawerDetailPage.qml",
            _SRC_ROOT / "modules" / "schedule" / "settings.qml",
            _SRC_ROOT / "modules" / "news" / "settings.qml",
            _SRC_ROOT / "modules" / "banner" / "settings.qml",
            _SRC_ROOT / "modules" / "launcher" / "settings.qml",
        ]
        for path in slider_files:
            content = path.read_text(encoding="utf-8")
            self.assertIn("snapMode: Slider.SnapOnRelease", content, f"{path} missing SnapOnRelease")
            self.assertIn("onPressedChanged:", content, f"{path} missing commit-on-release handler")

        drawer_py = (_SRC_ROOT / "window" / "drawer_window.py").read_text(encoding="utf-8")
        self.assertIn("def _persist_size_override(", drawer_py)
        self.assertIn("SaveSource.DRAWER_QUICK", drawer_py)
        self.assertIn("cardHeightChanged = Signal(str, int)", drawer_py)
        self.assertIn("cardBehaviorChanged = Signal(str, str, \"QVariant\")", drawer_py)

    def test_safe_mode_silent_restart_crash_loop_and_exit_fallback(self) -> None:
        import json
        import os
        import subprocess
        from desktop_drawer.utils.safe_mode import (
            apply_safe_mode,
            attempt_silent_restart,
            handle_fatal_error,
            is_safe_mode_active,
            read_safe_mode_setting,
            reset_safe_restart_history,
        )

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            state_file = root / "safe_mode_state.json"
            self.assertFalse(read_safe_mode_setting(root))
            (root / "settings.json").write_text(json.dumps({"safe_mode": True}), encoding="utf-8")
            self.assertTrue(read_safe_mode_setting(root))

            reset_safe_restart_history(state_file)
            spawned: list[tuple[list[str], dict]] = []

            class _DummyProc:
                def poll(self):
                    return None

            def _fake_popen(cmd, **kwargs):
                spawned.append((cmd, kwargs))
                return _DummyProc()

            # 允许短时最多 2 次静默重启，第 3 次触发防循环保护返回 False
            self.assertTrue(
                attempt_silent_restart(state_file=state_file, max_restarts=2, window_sec=60.0, now=1000.0, spawner=_fake_popen)
            )
            self.assertTrue(
                attempt_silent_restart(state_file=state_file, max_restarts=2, window_sec=60.0, now=1005.0, spawner=_fake_popen)
            )
            self.assertFalse(
                attempt_silent_restart(state_file=state_file, max_restarts=2, window_sec=60.0, now=1010.0, spawner=_fake_popen)
            )
            self.assertEqual(len(spawned), 2)
            self.assertEqual(spawned[0][1]["stdout"], subprocess.DEVNULL)
            self.assertEqual(spawned[0][1]["stderr"], subprocess.DEVNULL)

            # 超过时间窗口后恢复重启额度；若拉起失败也应静默结束进程
            exited: list[int] = []

            def _failing_popen(_cmd, **_kwargs):
                raise OSError("spawn failed")

            apply_safe_mode(True, cache_root=root)
            self.assertTrue(is_safe_mode_active())
            handle_fatal_error(
                RuntimeError("boom"),
                state_file=state_file,
                exit_fn=lambda code: exited.append(code),
                spawner=_failing_popen,
            )
            self.assertEqual(exited, [0])

            apply_safe_mode(False)
            self.assertFalse(is_safe_mode_active())
            os.environ.pop("DESKDRAWER_SAFE_RESTARTS", None)

        general_qml = (_SRC_ROOT / "window" / "qml" / "settings_pages" / "GeneralPage.qml").read_text(encoding="utf-8")
        self.assertIn("ctrl.safeMode", general_qml)
        self.assertIn("ctrl.setSafeMode(checked)", general_qml)

    def test_about_page_github_icon_and_update_checker(self) -> None:
        from unittest.mock import patch
        from desktop_drawer.utils.about_info import (
            check_github_updates,
            read_license_text,
            third_party_projects,
        )
        from desktop_drawer.utils.assets import github_icon_url

        gh_url = github_icon_url()
        self.assertTrue(gh_url.endswith("github_icon.svg"))
        self.assertIn("MIT License", read_license_text())
        projects = third_party_projects()
        self.assertGreaterEqual(len(projects), 4)
        self.assertTrue(any(p["name"] == "RinUI" for p in projects))

        with patch(
            "desktop_drawer.utils.about_info._http_get_github_json",
            return_value={"tag_name": "v0.2.0", "html_url": "https://github.com/ETO-1248/desktop-drawer/releases/tag/v0.2.0"},
        ):
            rel_res = check_github_updates(channel="release", current_version="0.1.0")
            self.assertTrue(rel_res["ok"])
            self.assertTrue(rel_res["has_update"])
            self.assertEqual(rel_res["latest_label"], "v0.2.0")

        with patch(
            "desktop_drawer.utils.about_info._http_get_github_json",
            return_value={"sha": "abcdef1234567", "html_url": "https://github.com/ETO-1248/desktop-drawer/commit/abcdef1"},
        ):
            main_res = check_github_updates(channel="main", current_commit="1234567 (main)")
            self.assertTrue(main_res["ok"])
            self.assertTrue(main_res["has_update"])
            self.assertEqual(main_res["latest_label"], "abcdef1")

        about_qml = (_SRC_ROOT / "window" / "qml" / "settings_pages" / "AboutPage.qml").read_text(encoding="utf-8")
        self.assertIn("ctrl.githubIconUrl", about_qml)
        self.assertIn("ctrl.bilibiliUrl", about_qml)
        self.assertIn("ctrl.checkUpdatesNow()", about_qml)
        self.assertIn("openSourceExpanded", about_qml)
        self.assertNotIn("setUpdateChannel", about_qml)

        from desktop_drawer.utils.about_info import BILIBILI_URL, _parse_semver_tuple, read_app_version
        self.assertEqual(read_app_version(), "0.1.0-beta.2")
        self.assertEqual(BILIBILI_URL, "https://b23.tv/VaU04F1")
        self.assertLess(_parse_semver_tuple("v0.1.0-alpha.1"), _parse_semver_tuple("v0.1.0-beta.1"))
        self.assertLess(_parse_semver_tuple("v0.1.0-beta.1"), _parse_semver_tuple("v0.1.0-beta.2"))
        self.assertLess(_parse_semver_tuple("v0.1.0-beta.1"), _parse_semver_tuple("v0.1.0"))

    def test_settings_performance_and_memory_reclaim(self) -> None:
        detail_qml = (_SRC_ROOT / "window" / "qml" / "settings_pages" / "DrawerDetailPage.qml").read_text(encoding="utf-8")
        self.assertIn("asynchronous: true", detail_qml)
        self.assertIn("StackView.onRemoved:", detail_qml)
        self.assertIn("moduleSettingsLoader.active = false", detail_qml)

        settings_win_qml = (_SRC_ROOT / "window" / "qml" / "SettingsWindow.qml").read_text(encoding="utf-8")
        self.assertIn("settingsHost.reclaimMemory(fullReclaim)", settings_win_qml)
        self.assertIn("reclaimTimer.restart()", settings_win_qml)

        settings_dialog_py = (_SRC_ROOT / "window" / "settings_dialog.py").read_text(encoding="utf-8")
        self.assertIn("def reclaimMemory(", settings_dialog_py)
        self.assertIn("collectGarbage()", settings_dialog_py)
        self.assertIn("trimComponentCache()", settings_dialog_py)
        self.assertIn("releaseResources()", settings_dialog_py)

        combo_qml = (_SRC_ROOT / "window" / "qml" / "DeskDrawerUI" / "ScrollComboBox.qml").read_text(encoding="utf-8")
        self.assertNotIn("Component.onCompleted: _installScrollBar()", combo_qml)

        for rel in (
            "modules/dday/settings.qml",
            "modules/weather/settings.qml",
            "modules/schedule/settings.qml",
            "modules/launcher/settings.qml",
            "window/qml/settings_pages/AboutPage.qml",
        ):
            qml = (_SRC_ROOT / rel).read_text(encoding="utf-8")
            self.assertIn("sourceComponent: Dialog {", qml, msg=f"{rel} should lazy-load Dialogs")
            self.assertIn("onClosed:", qml, msg=f"{rel} should unload Dialog Loader on close")


if __name__ == "__main__":
    unittest.main()
