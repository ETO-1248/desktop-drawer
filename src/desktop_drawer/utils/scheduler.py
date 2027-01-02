"""DeskDrawer 统一共享调度器（收敛多模块定时器 + 息屏唤醒错峰防雪崩）。

设计要点：
- 用单一节拍驱动多个周期任务（分钟级刷新、状态轮询、缓存检查等），避免各模块散落大量独立 ``QTimer``。
- 内置 ``WakeGuard`` 息屏唤醒检测：检测到长时间休眠恢复时，按任务名确定性错峰推迟（jitter），
  避免所有网络/IO 刷新任务在唤醒瞬间扎堆并发。
- 纯 Python 驱动核心，支持 ``tick(now=...)`` 确定性单测；挂载 Qt 时可通过 ``attach_qtimer()`` 绑定单个 ``QTimer``。
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import logging
import time
from typing import Any, Callable

from desktop_drawer.utils.throttler import WakeGuard

logger = logging.getLogger(__name__)


@dataclass
class _ScheduledTask:
    name: str
    interval_sec: float
    callback: Callable[[], Any]
    next_run: float
    stagger_on_wake: bool = True
    max_wake_jitter_sec: float = 8.0


class SharedScheduler:
    """集中式周期任务调度器（单一时钟 + 唤醒错峰 + 异常隔离）。"""

    def __init__(
        self,
        *,
        clock: Callable[[], float] | None = None,
        wake_threshold_sec: float = 30.0,
    ) -> None:
        self._clock = clock or time.monotonic
        expected = max(1.0, float(wake_threshold_sec) / 2.5)
        self._wake_guard = WakeGuard(
            expected_interval_sec=expected,
            jump_multiplier=2.5,
            clock=self._clock,
        )
        self._tasks: dict[str, _ScheduledTask] = {}
        self._timer: Any = None

    def register(
        self,
        name: str,
        interval_sec: float,
        callback: Callable[[], Any],
        *,
        run_immediately: bool = False,
        stagger_on_wake: bool = True,
        max_wake_jitter_sec: float = 8.0,
    ) -> None:
        """注册或更新周期任务。"""
        clean = str(name or "").strip()
        if not clean:
            raise ValueError("任务名称不能为空")
        interval = max(0.5, float(interval_sec))
        now = self._clock()
        next_run = now if run_immediately else now + interval
        self._tasks[clean] = _ScheduledTask(
            name=clean,
            interval_sec=interval,
            callback=callback,
            next_run=next_run,
            stagger_on_wake=bool(stagger_on_wake),
            max_wake_jitter_sec=max(0.0, float(max_wake_jitter_sec)),
        )

    def unregister(self, name: str) -> bool:
        return self._tasks.pop(str(name or "").strip(), None) is not None

    def task_names(self) -> list[str]:
        return sorted(self._tasks.keys())

    @staticmethod
    def _deterministic_jitter(name: str, max_sec: float) -> float:
        if max_sec <= 0:
            return 0.0
        digest = hashlib.sha256(name.encode("utf-8")).digest()
        ratio = int.from_bytes(digest[:4], "big") / 0xFFFFFFFF
        return round(0.5 + ratio * max(0.0, max_sec - 0.5), 3)

    def tick(self, now: float | None = None) -> list[str]:
        """推进一次调度节拍，返回本次实际执行的任务名列表。"""
        ts = self._clock() if now is None else float(now)
        woke_up = self._wake_guard.check_stagger_ms("shared_scheduler") > 0
        executed: list[str] = []

        for task in list(self._tasks.values()):
            if ts < task.next_run:
                continue
            if woke_up and task.stagger_on_wake and task.max_wake_jitter_sec > 0:
                jitter = self._deterministic_jitter(task.name, task.max_wake_jitter_sec)
                task.next_run = ts + jitter
                continue
            task.next_run = ts + task.interval_sec
            try:
                task.callback()
                executed.append(task.name)
            except Exception as exc:
                logger.warning("共享调度任务 %s 执行失败（已隔离）: %s", task.name, exc)

        return executed

    def attach_qtimer(self, parent: Any = None, *, tick_ms: int = 1000) -> bool:
        """绑定单一 Qt QTimer 驱动共享调度器。"""
        if self._timer is not None:
            return True
        try:
            from PySide6.QtCore import QTimer

            timer = QTimer(parent)
            timer.setInterval(max(200, int(tick_ms)))
            timer.timeout.connect(self.tick)
            timer.start()
            self._timer = timer
            return True
        except Exception:
            return False

    def stop(self) -> None:
        if self._timer is not None:
            try:
                self._timer.stop()
            except Exception:
                pass
            self._timer = None
        self._tasks.clear()
