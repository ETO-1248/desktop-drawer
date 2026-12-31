"""DeskDrawer 原子持久化存储（防抖 + fsync + os.replace + 冲突保护）。

设计要点：
- 每次写入先落同目录临时文件并 fsync，再用 os.replace 原子替换，减少掉电/崩溃半截文件风险。
- 损坏文件读取时保留 .bak 备份并回退默认字典，交由 migrations.py / 总控提示修复。
- 外部文本编辑器改动权重最低：当宿主标记存在未保存草稿时拒载并上报冲突，绝不静默覆盖。
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
import json
import os
from pathlib import Path
import threading
import time
from typing import Any

from desktop_drawer.contracts.storage import SaveResult, SaveSource


@dataclass
class StoreSnapshot:
    """配置读取快照（附带校验与损坏状态）。"""

    data: dict[str, Any]
    corrupted: bool = False
    backup_path: Path | None = None
    error: str = ""


class AtomicJsonStore:
    """单份 JSON 文件的原子读写器（线程安全 + 可选防抖）。"""

    def __init__(
        self,
        path: Path,
        *,
        default_factory: Callable[[], dict[str, Any]],
        debounce_ms: int = 250,
        on_conflict: Callable[[SaveResult], None] | None = None,
    ) -> None:
        self.path = path
        self._default_factory = default_factory
        self._debounce_sec = max(0.0, debounce_ms / 1000.0)
        self._on_conflict = on_conflict

        self._lock = threading.RLock()
        self._timer: threading.Timer | None = None
        self._pending_data: dict[str, Any] | None = None
        self._pending_source: SaveSource = SaveSource.DRAWER_QUICK
        self._dirty_draft = False  # 总控未保存草稿标记（防外部编辑器静默覆盖）
        self._last_mtime_ns: int | None = None

    def set_draft_dirty(self, dirty: bool) -> None:
        """由总控窗口调用：标记当前是否存在未保存的内存草稿。"""
        with self._lock:
            self._dirty_draft = dirty

    def has_dirty_draft(self) -> bool:
        """查询当前是否存在未保存草稿。"""
        with self._lock:
            return self._dirty_draft

    def load(self) -> StoreSnapshot:
        """读取配置文件；若损坏则留存 .bak 并回退默认结构。"""
        with self._lock:
            if not self.path.exists():
                return StoreSnapshot(data=self._default_factory())

            try:
                raw_text = self.path.read_text(encoding="utf-8")
                parsed = json.loads(raw_text)
                if not isinstance(parsed, dict):
                    raise ValueError("配置文件根节点必须为 JSON 对象")
                self._last_mtime_ns = self.path.stat().st_mtime_ns
                return StoreSnapshot(data=parsed)
            except Exception as exc:
                backup = self._preserve_corrupted_backup()
                return StoreSnapshot(
                    data=self._default_factory(),
                    corrupted=True,
                    backup_path=backup,
                    error=str(exc),
                )

    def save(
        self,
        data: dict[str, Any],
        *,
        source: SaveSource = SaveSource.SETTINGS_HUB,
        immediate: bool = False,
        force_overwrite_draft: bool = False,
    ) -> SaveResult:
        """保存配置（支持防抖合并、冲突检测与立即落盘）。"""
        with self._lock:
            # 外部文本编辑器权重最低：存在未保存草稿且未显式强制覆盖时，拒绝静默覆盖
            if (
                source is SaveSource.EXTERNAL_EDITOR
                and self._dirty_draft
                and not force_overwrite_draft
            ):
                result = SaveResult(
                    ok=False,
                    path=self.path,
                    source=source,
                    conflict=True,
                    message="检测到总控存在未保存草稿，已阻止外部编辑器覆盖",
                )
                if self._on_conflict is not None:
                    self._on_conflict(result)
                return result

            payload = json.loads(json.dumps(data, ensure_ascii=False))
            self._pending_data = payload
            self._pending_source = source

            if immediate or self._debounce_sec == 0.0:
                self._cancel_timer_locked()
                return self._flush_locked()

            self._cancel_timer_locked()
            timer = threading.Timer(self._debounce_sec, self.flush)
            timer.daemon = True
            self._timer = timer
            timer.start()
            return SaveResult(
                ok=True,
                path=self.path,
                source=source,
                message="已加入防抖写入队列",
            )

    def flush(self) -> SaveResult:
        """立即刷盘（防抖定时器或关闭流程调用）。"""
        with self._lock:
            self._cancel_timer_locked()
            if self._pending_data is None:
                return SaveResult(
                    ok=True,
                    path=self.path,
                    source=self._pending_source,
                    message="无待写入变更",
                )
            return self._flush_locked()

    def check_external_change(self) -> bool:
        """检查磁盘文件是否被外部修改（低优先级同步/冲突提示用）。"""
        with self._lock:
            if not self.path.exists():
                return False
            current_ns = self.path.stat().st_mtime_ns
            if self._last_mtime_ns is None:
                self._last_mtime_ns = current_ns
                return False
            return current_ns != self._last_mtime_ns

    def _cancel_timer_locked(self) -> None:
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None

    def _flush_locked(self) -> SaveResult:
        data = self._pending_data
        source = self._pending_source
        self._pending_data = None

        if data is None:
            return SaveResult(ok=True, path=self.path, source=source, message="空载荷跳过")

        parent = self.path.parent
        parent.mkdir(parents=True, exist_ok=True)

        tmp_path = parent / f".{self.path.name}.{os.getpid()}.{time.monotonic_ns()}.tmp"
        serialized = json.dumps(data, ensure_ascii=False, indent=2) + "\n"

        try:
            with open(tmp_path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(serialized)
                fh.flush()
                os.fsync(fh.fileno())

            os.replace(tmp_path, self.path)
            self._last_mtime_ns = self.path.stat().st_mtime_ns

            # 常规保存（总控/抽屉快调）成功后清空草稿脏标记
            if source is not SaveSource.EXTERNAL_EDITOR:
                self._dirty_draft = False

            return SaveResult(
                ok=True,
                path=self.path,
                source=source,
                message="原子写入完成",
            )
        except Exception as exc:
            if tmp_path.exists():
                try:
                    tmp_path.unlink()
                except OSError:
                    pass
            return SaveResult(
                ok=False,
                path=self.path,
                source=source,
                message=f"原子写入失败: {exc}",
            )

    def _preserve_corrupted_backup(self) -> Path | None:
        """将损坏的配置文件备份为 .bak（不覆盖已有较新备份）。"""
        if not self.path.exists():
            return None
        backup = self.path.with_name(f"{self.path.name}.bak")
        try:
            if not backup.exists():
                os.replace(self.path, backup)
            else:
                stamp = time.strftime("%Y%m%d_%H%M%S")
                alt = self.path.with_name(f"{self.path.name}.{stamp}.bak")
                os.replace(self.path, alt)
                backup = alt
            return backup
        except OSError:
            return None
