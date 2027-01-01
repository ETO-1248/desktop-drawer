"""DeskDrawer 节流器与息屏唤醒错峰平滑工具（零外部依赖）。

用途：
- ``Throttler``：限制高频事件/刷新在最小间隔内只触发一次，避免短时重复 IO 或网络请求风暴。
- ``WakeGuard``：基于 ``time.monotonic()`` 检测系统休眠/息屏唤醒后的时钟跳变，
  返回错峰延迟毫秒数，避免多个后台定时任务在唤醒瞬间扎堆打满 CPU 与网络。
"""

from __future__ import annotations

from collections.abc import Callable
import hashlib
import time


class Throttler:
    """时间窗口节流器（支持注入单调时钟便于单元测试）。"""

    def __init__(
        self,
        min_interval_sec: float,
        *,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self._min_interval = max(0.0, float(min_interval_sec))
        self._clock = clock if clock is not None else time.monotonic
        self._last_allowed: float | None = None

    def allow(self) -> bool:
        """若距离上次放行已超过最小间隔则返回 True 并记录时间，否则返回 False。"""
        now = self._clock()
        if self._last_allowed is None or (now - self._last_allowed) >= self._min_interval:
            self._last_allowed = now
            return True
        return False

    def reset(self) -> None:
        self._last_allowed = None


class WakeGuard:
    """息屏/休眠唤醒检测器：跳变时按任务名计算确定性错峰延迟，防止唤醒扎堆刷新。"""

    def __init__(
        self,
        expected_interval_sec: float,
        *,
        jump_multiplier: float = 2.5,
        max_stagger_ms: int = 8000,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self._expected = max(1.0, float(expected_interval_sec))
        self._jump_threshold = self._expected * max(1.5, float(jump_multiplier))
        self._max_stagger_ms = max(500, int(max_stagger_ms))
        self._clock = clock if clock is not None else time.monotonic
        self._last_tick = self._clock()

    def check_stagger_ms(self, task_name: str) -> int:
        """检查本次 tick 是否经历了休眠唤醒跳变；正常返回 0，唤醒跳变返回错峰延迟毫秒数。"""
        now = self._clock()
        elapsed = now - self._last_tick
        self._last_tick = now
        if elapsed <= self._jump_threshold:
            return 0
        # 按任务名做稳定哈希散列到 [1200, max_stagger_ms]，保证不同模块错开执行
        digest = hashlib.sha1(task_name.encode("utf-8")).digest()
        bucket = int.from_bytes(digest[:2], "big") % max(1, self._max_stagger_ms - 1200)
        return 1200 + bucket
