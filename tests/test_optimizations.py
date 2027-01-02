"""性能优化专项回归测试：零子进程 Git 解析、节流/唤醒错峰、噪音过滤与 QML 懒卸载。"""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from desktop_drawer.utils.about_info import read_git_commit
from desktop_drawer.utils.logging_ctl import is_known_rinui_noise
from desktop_drawer.utils.throttler import Throttler, WakeGuard

_SRC_ROOT = Path(__file__).resolve().parents[1] / "src" / "desktop_drawer"


class OptimizationRegressionTests(unittest.TestCase):
    def test_read_git_commit_avoids_subprocess_for_branch_and_detached_head(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            git_dir = repo / ".git"
            (git_dir / "refs" / "heads").mkdir(parents=True)
            (git_dir / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
            (git_dir / "refs" / "heads" / "main").write_text(
                "abcdef1234567890abcdef1234567890abcdef12\n", encoding="utf-8"
            )

            with patch("desktop_drawer.utils.about_info.subprocess.check_output") as mock_sub:
                self.assertEqual(read_git_commit(repo), "abcdef1 (main)")
                mock_sub.assert_not_called()

            # detached HEAD 直接读取短哈希，同样不拉起子进程
            (git_dir / "HEAD").write_text(
                "9876543210fedcba9876543210fedcba98765432\n", encoding="utf-8"
            )
            with patch("desktop_drawer.utils.about_info.subprocess.check_output") as mock_sub:
                self.assertEqual(read_git_commit(repo), "9876543")
                mock_sub.assert_not_called()

            # 无 .git 目录时返回 release
            no_git = Path(td) / "packaged"
            no_git.mkdir()
            self.assertEqual(read_git_commit(no_git), "release")

    def test_throttler_and_wake_guard_stagger(self) -> None:
        now = [100.0]
        throttler = Throttler(min_interval_sec=5.0, clock=lambda: now[0])
        self.assertTrue(throttler.allow())
        now[0] = 102.0
        self.assertFalse(throttler.allow())
        now[0] = 105.0
        self.assertTrue(throttler.allow())

        guard = WakeGuard(expected_interval_sec=60.0, clock=lambda: now[0])
        now[0] += 62.0
        self.assertEqual(guard.check_stagger_ms("weather"), 0)
        # 模拟息屏休眠 10 分钟后唤醒，返回确定性错峰延迟
        now[0] += 600.0
        delay = guard.check_stagger_ms("weather")
        self.assertGreaterEqual(delay, 1200)
        self.assertLess(delay, 8000)

    def test_rinui_noise_filter_only_matches_known_harmless_warnings(self) -> None:
        self.assertTrue(
            is_known_rinui_noise(
                "file:///.../RinUI/components/DateAndTime/Calendar.qml:509: ReferenceError: date is not defined"
            )
        )
        self.assertTrue(
            is_known_rinui_noise(
                "QML DrawersPage: ScrollBar attached property must be attached to an object deriving from Flickable or ScrollView"
            )
        )
        self.assertTrue(
            is_known_rinui_noise(
                "RinUI/components/DateAndTime/CalendarDatePicker.qml:72: TypeError: Cannot read property 'height' of null"
            )
        )
        # 真实业务报错绝不能被误屏蔽
        self.assertFalse(is_known_rinui_noise("TypeError: Cannot read property 'cards' of undefined"))
        self.assertFalse(is_known_rinui_noise("DrawerDetailPage.qml:42: ReferenceError: ctrl is not defined"))

    def test_card_shell_and_settings_window_qml_optimizations(self) -> None:
        card_qml = (_SRC_ROOT / "window" / "qml" / "CardShell.qml").read_text(encoding="utf-8")
        self.assertIn("asynchronous: true", card_qml)
        self.assertIn("active: !root.hiddenCard && root.contentUrl !== \"\"", card_qml)
        self.assertIn("id: demoContentLoader", card_qml)

        settings_qml = (_SRC_ROOT / "window" / "qml" / "SettingsWindow.qml").read_text(encoding="utf-8")
        self.assertIn("drawerModel.setProperty(i, key, card[key])", settings_qml)
        self.assertIn("_lastPageCheckMs", settings_qml)

        detail_qml = (_SRC_ROOT / "window" / "qml" / "settings_pages" / "DrawerDetailPage.qml").read_text(
            encoding="utf-8"
        )
        self.assertIn("moduleLoaderDelay", detail_qml)

    def test_prerelease_update_checker_detects_beta_increments(self) -> None:
        from unittest.mock import patch

        from desktop_drawer.utils.about_info import _pick_latest_release, check_github_updates

        releases = [
            {"tag_name": "v0.1.0-beta.3", "draft": True, "prerelease": True, "html_url": "https://example/draft"},
            {"tag_name": "v0.1.0-beta.1", "draft": False, "prerelease": True, "html_url": "https://example/b1"},
            {"tag_name": "v0.1.0-beta.2", "draft": False, "prerelease": True, "html_url": "https://example/b2"},
        ]
        picked = _pick_latest_release(releases)
        self.assertEqual(picked, ("v0.1.0-beta.2", "https://example/b2"))

        with patch("desktop_drawer.utils.about_info._http_get_github_json", return_value=releases):
            res_old = check_github_updates(current_version="0.1.0-beta.1")
            self.assertTrue(res_old["ok"])
            self.assertTrue(res_old["has_update"])
            self.assertEqual(res_old["latest_label"], "v0.1.0-beta.2")

            res_same = check_github_updates(current_version="0.1.0-beta.2")
            self.assertTrue(res_same["ok"])
            self.assertFalse(res_same["has_update"])

    def test_shared_scheduler_periodic_wake_stagger_and_fault_isolation(self) -> None:
        from desktop_drawer.utils.scheduler import SharedScheduler

        now = [100.0]
        sched = SharedScheduler(clock=lambda: now[0], wake_threshold_sec=20.0)
        ran: list[str] = []

        def _boom() -> None:
            ran.append("boom")
            raise RuntimeError("isolated failure")

        sched.register("weather", 10.0, lambda: ran.append("weather"), run_immediately=True)
        sched.register("bad_task", 10.0, _boom, run_immediately=True)
        self.assertEqual(sched.task_names(), ["bad_task", "weather"])

        # 首次节拍执行正常任务并隔离异常任务
        executed = sched.tick()
        self.assertEqual(executed, ["weather"])
        self.assertEqual(ran, ["weather", "boom"])

        # 模拟息屏 60 秒后唤醒：开启 stagger_on_wake 的任务应被错峰推迟而不扎堆立执
        now[0] = 160.0
        executed_on_wake = sched.tick()
        self.assertEqual(executed_on_wake, [])

        # 错峰窗口过后恢复正常执行
        now[0] = 170.0
        executed_after = sched.tick()
        self.assertEqual(executed_after, ["weather"])

    def test_logging_writes_non_empty_file_when_enabled(self) -> None:
        import logging
        import tempfile

        from desktop_drawer.utils.logging_ctl import (
            close_logging,
            configure_logging,
            current_log_paths,
        )

        with tempfile.TemporaryDirectory() as td:
            logs_root = Path(td) / "logs"
            main_log, err_log = current_log_paths(logs_root)
            try:
                configure_logging(logs_root, disabled=True)
                self.assertFalse(main_log.exists())

                configure_logging(logs_root, disabled=False)
                logging.getLogger("desktop_drawer.test").warning("sample warning")
                self.assertTrue(main_log.is_file())
                self.assertGreater(main_log.stat().st_size, 0)
                self.assertTrue(err_log.is_file())
                self.assertGreater(err_log.stat().st_size, 0)
            finally:
                close_logging()

    def test_settings_dialog_lazy_and_destroy_on_close(self) -> None:
        dialog_py = (_SRC_ROOT / "window" / "settings_dialog.py").read_text(encoding="utf-8")
        app_py = (_SRC_ROOT / "app.py").read_text(encoding="utf-8")
        settings_qml = (_SRC_ROOT / "window" / "qml" / "SettingsWindow.qml").read_text(encoding="utf-8")

        self.assertIn("shared_engine=False", dialog_py)
        self.assertIn("def scheduleDestroy(", dialog_py)
        self.assertIn("def _destroy_window(", dialog_py)
        self.assertIn("qml_engine=window.qml_engine", app_py)
        self.assertIn("settingsHost.scheduleDestroy()", settings_qml)
        self.assertIn("def _capture_geometry(", dialog_py)
        self.assertIn("clamp_settings_geometry", dialog_py)

    def test_settings_window_geometry_persistence_and_clamping(self) -> None:
        import tempfile

        from tests.test_third_party_plugins import _ensure_qt_or_stub

        _ensure_qt_or_stub()
        # 补齐 stub 中的 QWindow 与 RinUI.Theme 以便纯 Python 环境直接导入纯逻辑函数
        import sys
        import types

        qt_gui = sys.modules.get("PySide6.QtGui")
        if qt_gui is not None and not hasattr(qt_gui, "QWindow"):
            qt_gui.QWindow = types.SimpleNamespace(Visibility=types.SimpleNamespace(Maximized=4))
        rinui_mod = sys.modules.get("RinUI")
        if rinui_mod is not None and not hasattr(rinui_mod, "Theme"):
            rinui_mod.Theme = types.SimpleNamespace(Dark="Dark", Light="Light")

        from desktop_drawer.window.settings_dialog import (
            clamp_settings_geometry,
            load_settings_geometry,
            save_settings_geometry,
        )

        with tempfile.TemporaryDirectory() as td:
            state_file = Path(td) / "settings_window_geometry.json"
            self.assertIsNone(load_settings_geometry(state_file))

            ok = save_settings_geometry(
                state_file,
                {"x": 120, "y": 80, "width": 1100, "height": 780, "maximized": False},
            )
            self.assertTrue(ok)
            loaded = load_settings_geometry(state_file)
            self.assertEqual(
                loaded,
                {"x": 120, "y": 80, "width": 1100, "height": 780, "maximized": False},
            )

            # 正常屏幕内原样恢复
            self.assertEqual(
                clamp_settings_geometry(loaded, (0, 0, 1920, 1040)),
                (120, 80, 1100, 780, False),
            )
            # 切到小分辨率屏幕时自动钳制在可见区域内
            x, y, w, h, maximized = clamp_settings_geometry(
                {"x": 1800, "y": 900, "width": 1500, "height": 1000, "maximized": True},
                (0, 0, 1280, 720),
            )
            self.assertEqual((w, h), (1280, 720))
            self.assertEqual((x, y), (0, 0))
            self.assertTrue(maximized)


if __name__ == "__main__":
    unittest.main()
