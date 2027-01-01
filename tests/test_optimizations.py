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


if __name__ == "__main__":
    unittest.main()
