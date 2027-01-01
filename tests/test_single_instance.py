"""单实例防多开守卫测试：排他锁、二次拦截、重启交接等待、异常退出自动释放与安全模式联动。"""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import unittest


class SingleInstanceGuardTests(unittest.TestCase):
    def test_blocks_second_instance_and_reacquires_after_release(self) -> None:
        from desktop_drawer.utils.single_instance import SingleInstanceGuard, release_active_guard

        with tempfile.TemporaryDirectory() as td:
            cache_root = Path(td) / ".cache"
            g1 = SingleInstanceGuard(cache_root)
            g2 = SingleInstanceGuard(cache_root)
            try:
                self.assertTrue(g1.acquire())
                self.assertTrue(g1.is_primary)
                self.assertFalse(g2.acquire())
                self.assertFalse(g2.is_primary)

                # 通过全局 release_active_guard() 释放后，新实例应立即获得锁
                release_active_guard()
                self.assertFalse(g1.is_primary)
                self.assertTrue(g2.acquire())
                self.assertTrue(g2.is_primary)
            finally:
                g2.release()
                g1.release()

    def test_wait_ms_succeeds_during_restart_handoff(self) -> None:
        from desktop_drawer.utils.single_instance import SingleInstanceGuard

        with tempfile.TemporaryDirectory() as td:
            cache_root = Path(td) / ".cache"
            old_guard = SingleInstanceGuard(cache_root)
            new_guard = SingleInstanceGuard(cache_root)
            self.assertTrue(old_guard.acquire())

            def _delayed_release() -> None:
                time.sleep(0.12)
                old_guard.release()

            t = threading.Thread(target=_delayed_release, daemon=True)
            t.start()
            try:
                self.assertTrue(new_guard.acquire(wait_ms=1500, poll_interval_ms=25))
            finally:
                t.join(timeout=2.0)
                new_guard.release()
                old_guard.release()

    def test_separate_install_roots_do_not_block_each_other(self) -> None:
        from desktop_drawer.utils.single_instance import SingleInstanceGuard

        with tempfile.TemporaryDirectory() as td:
            g_a = SingleInstanceGuard(Path(td) / "inst_a" / ".cache")
            g_b = SingleInstanceGuard(Path(td) / "inst_b" / ".cache")
            try:
                self.assertTrue(g_a.acquire())
                self.assertTrue(g_b.acquire())
            finally:
                g_b.release()
                g_a.release()

    def test_lock_auto_releases_when_holder_process_exits(self) -> None:
        from desktop_drawer.utils.single_instance import SingleInstanceGuard

        with tempfile.TemporaryDirectory() as td:
            cache_root = Path(td) / ".cache"
            # 在独立子进程中持锁后直接退出（模拟崩溃/强杀），验证 OS 自动解锁
            code = (
                "from pathlib import Path; "
                "from desktop_drawer.utils.single_instance import SingleInstanceGuard; "
                f"g = SingleInstanceGuard(Path({str(cache_root)!r})); "
                "assert g.acquire()"
            )
            env = dict(**{"PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src")})
            res = subprocess.run(
                [sys.executable, "-c", code],
                env=env,
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(res.returncode, 0, res.stderr)

            guard = SingleInstanceGuard(cache_root)
            try:
                self.assertTrue(guard.acquire())
            finally:
                guard.release()

    def test_safe_mode_restart_releases_guard_and_passes_flag(self) -> None:
        from desktop_drawer.utils.safe_mode import attempt_silent_restart
        from desktop_drawer.utils.single_instance import RESTARTING_FLAG, SingleInstanceGuard

        with tempfile.TemporaryDirectory() as td:
            cache_root = Path(td) / ".cache"
            guard = SingleInstanceGuard(cache_root)
            self.assertTrue(guard.acquire())
            captured: list[list[str]] = []

            def _fake_spawner(cmd, **_kwargs):
                captured.append(list(cmd))
                # 在拉起子进程时旧锁必须已经释放
                probe = SingleInstanceGuard(cache_root)
                self.assertTrue(probe.acquire())
                probe.release()

                class _Proc:
                    def poll(self):
                        return None

                return _Proc()

            try:
                ok = attempt_silent_restart(
                    state_file=cache_root / "safe_state.json",
                    spawner=_fake_spawner,
                )
                self.assertTrue(ok)
                self.assertEqual(len(captured), 1)
                self.assertIn(RESTARTING_FLAG, captured[0])
            finally:
                guard.release()


if __name__ == "__main__":
    unittest.main()
