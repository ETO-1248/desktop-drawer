"""倒计日模块 QML 桥接对象（DdayBridge）。

- 跨午夜单次定时器自动刷新天数，无需高频轮询。
- 支持多事件增删改、切换当前展示事件、正/倒数模式与可配置轮换周期（5s - 24h）。
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any
import uuid

from PySide6.QtCore import Property, QCoreApplication, QObject, QTimer, Signal, Slot

from desktop_drawer.contracts.plugin import HostContext

from .model import (
    VALID_MODES,
    format_dday_item,
    normalize_dday_config,
    parse_iso_date,
)


class DdayBridge(QObject):
    """暴露给 dday widget.qml 与 settings.qml 的状态桥。"""

    displayChanged = Signal()
    configChanged = Signal()
    stringsChanged = Signal()
    draftChanged = Signal()

    def __init__(self, ctx: HostContext, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._ctx = ctx
        self._config: dict[str, Any] = normalize_dday_config(
            ctx.get_config(), today=self._current_datetime().date()
        )
        self._strings: dict[str, str] = self._collect_strings()

        self._title_text = ""
        self._value_text = ""
        self._subtitle_text = ""
        self._is_today = False
        self._is_past = False

        self._midnight_timer = QTimer(self)
        self._midnight_timer.setSingleShot(True)
        self._midnight_timer.timeout.connect(self._on_midnight)

        self._rotate_timer = QTimer(self)
        self._rotate_timer.timeout.connect(self.nextEvent)

        self._refresh_display()
        self._schedule_midnight()
        self._sync_rotate_timer()

    def _collect_strings(self) -> dict[str, str]:
        exporter = getattr(self._ctx, "export_strings", None)
        if callable(exporter):
            exported = exporter()
            if isinstance(exported, dict):
                return dict(exported)
        return {}

    def _current_datetime(self) -> datetime:
        try:
            return datetime.fromisoformat(self._ctx.now_iso())
        except Exception:
            return datetime.now().astimezone()

    def _active_item(self) -> dict[str, Any]:
        active_id = self._config["active_id"]
        for item in self._config["items"]:
            if item["id"] == active_id:
                return item
        return self._config["items"][0]

    def _refresh_display(self) -> None:
        state = format_dday_item(
            self._active_item(),
            self._current_datetime(),
            self._ctx.tr,
            show_target_date=bool(self._config["show_target_date"]),
        )
        self._title_text = state.title
        self._value_text = state.value_text
        self._subtitle_text = state.subtitle
        self._is_today = state.is_today
        self._is_past = state.is_past
        self.displayChanged.emit()

    def _schedule_midnight(self) -> None:
        if QCoreApplication.instance() is None:
            return
        now = self._current_datetime()
        next_day = (now + timedelta(days=1)).replace(hour=0, minute=0, second=1, microsecond=0)
        delay_ms = max(1000, int((next_day - now).total_seconds() * 1000))
        self._midnight_timer.start(delay_ms)

    def _sync_rotate_timer(self) -> None:
        if QCoreApplication.instance() is None:
            return
        if self._config["auto_rotate"] and len(self._config["items"]) > 1:
            interval_ms = max(5000, min(86_400_000, int(self._config["rotate_interval_sec"]) * 1000))
            self._rotate_timer.start(interval_ms)
        else:
            self._rotate_timer.stop()

    def _on_midnight(self) -> None:
        self._refresh_display()
        self._schedule_midnight()

    def refresh_locale(self) -> None:
        self._strings = self._collect_strings()
        self.stringsChanged.emit()
        self._refresh_display()
        self.configChanged.emit()

    def refresh_time(self) -> None:
        self._refresh_display()
        self._schedule_midnight()
        self.configChanged.emit()

    def collect_draft(self) -> dict[str, Any]:
        return {
            **self._config,
            "items": [dict(item) for item in self._config["items"]],
        }

    def apply_config(self, data: dict[str, Any] | None) -> None:
        normalized = normalize_dday_config(data, today=self._current_datetime().date())
        self._config = normalized
        self.configChanged.emit()
        self._refresh_display()
        self._sync_rotate_timer()

    def stop(self) -> None:
        self._midnight_timer.stop()
        self._rotate_timer.stop()

    # ---------- 展示属性 ----------
    @Property(str, notify=displayChanged)
    def titleText(self) -> str:
        return self._title_text

    @Property(str, notify=displayChanged)
    def valueText(self) -> str:
        return self._value_text

    @Property(str, notify=displayChanged)
    def subtitleText(self) -> str:
        return self._subtitle_text

    @Property(bool, notify=displayChanged)
    def isToday(self) -> bool:
        return self._is_today

    @Property(bool, notify=displayChanged)
    def isPast(self) -> bool:
        return self._is_past

    @Property("QVariantMap", notify=stringsChanged)
    def strings(self) -> dict[str, str]:
        return dict(self._strings)

    # ---------- 配置属性 ----------
    @Property(str, notify=configChanged)
    def activeId(self) -> str:
        return str(self._config["active_id"])

    @Property(str, notify=configChanged)
    def activeTitle(self) -> str:
        item = self._active_item()
        return str(item["title"]) if item["title"] else self._ctx.tr("dday.defaultTitle")

    @Property(str, notify=configChanged)
    def activeRawTitle(self) -> str:
        return str(self._active_item()["title"])

    @Property(str, notify=configChanged)
    def activeTargetDate(self) -> str:
        return str(self._active_item()["target_date"])

    @Property(str, notify=configChanged)
    def activeMode(self) -> str:
        return str(self._active_item()["mode"])

    @Property(bool, notify=configChanged)
    def showTargetDate(self) -> bool:
        return bool(self._config["show_target_date"])

    @Property(bool, notify=configChanged)
    def autoRotate(self) -> bool:
        return bool(self._config["auto_rotate"])

    @Property(int, notify=configChanged)
    def rotateIntervalSec(self) -> int:
        return int(self._config["rotate_interval_sec"])

    @Property(int, notify=configChanged)
    def eventCount(self) -> int:
        return len(self._config["items"])

    @Property("QVariantList", notify=configChanged)
    def items(self) -> list[dict[str, Any]]:
        today = self._current_datetime()
        out: list[dict[str, Any]] = []
        for item in self._config["items"]:
            state = format_dday_item(item, today, self._ctx.tr, show_target_date=True)
            out.append(
                {
                    "id": item["id"],
                    "title": item["title"] or self._ctx.tr("dday.defaultTitle"),
                    "targetDate": item["target_date"],
                    "mode": item["mode"],
                    "previewValue": state.value_text,
                    "active": item["id"] == self._config["active_id"],
                }
            )
        return out

    # ---------- 交互与总控草稿槽 ----------
    @Slot()
    def nextEvent(self) -> None:
        items = self._config["items"]
        if len(items) <= 1:
            return
        ids = [it["id"] for it in items]
        idx = ids.index(self._config["active_id"]) if self._config["active_id"] in ids else 0
        self._config["active_id"] = ids[(idx + 1) % len(ids)]
        self.configChanged.emit()
        self._refresh_display()

    @Slot()
    def prevEvent(self) -> None:
        items = self._config["items"]
        if len(items) <= 1:
            return
        ids = [it["id"] for it in items]
        idx = ids.index(self._config["active_id"]) if self._config["active_id"] in ids else 0
        self._config["active_id"] = ids[(idx - 1) % len(ids)]
        self.configChanged.emit()
        self._refresh_display()

    @Slot(str)
    def selectEvent(self, item_id: str) -> None:
        if any(it["id"] == item_id for it in self._config["items"]):
            if self._config["active_id"] != item_id:
                self._config["active_id"] = item_id
                self.configChanged.emit()
                self._refresh_display()
                self.draftChanged.emit()

    @Slot(str)
    def setActiveTitle(self, title: str) -> None:
        item = self._active_item()
        clean = str(title).strip()
        if item["title"] == clean:
            return
        item["title"] = clean
        self.configChanged.emit()
        self._refresh_display()
        self.draftChanged.emit()

    @Slot(str, result=bool)
    def setActiveTargetDate(self, raw_date: str) -> bool:
        parsed = parse_iso_date(raw_date)
        if parsed is None:
            return False
        iso = parsed.isoformat()
        item = self._active_item()
        if item["target_date"] == iso:
            return True
        item["target_date"] = iso
        self.configChanged.emit()
        self._refresh_display()
        self.draftChanged.emit()
        return True

    @Slot(str)
    def setActiveMode(self, mode: str) -> None:
        if mode not in VALID_MODES:
            return
        item = self._active_item()
        if item["mode"] == mode:
            return
        item["mode"] = mode
        self.configChanged.emit()
        self._refresh_display()
        self.draftChanged.emit()

    @Slot(bool)
    def setShowTargetDate(self, enabled: bool) -> None:
        val = bool(enabled)
        if self._config["show_target_date"] == val:
            return
        self._config["show_target_date"] = val
        self.configChanged.emit()
        self._refresh_display()
        self.draftChanged.emit()

    @Slot(bool)
    def setAutoRotate(self, enabled: bool) -> None:
        val = bool(enabled)
        if self._config["auto_rotate"] == val:
            return
        self._config["auto_rotate"] = val
        self.configChanged.emit()
        self._sync_rotate_timer()
        self.draftChanged.emit()

    @Slot(int)
    def setRotateIntervalSec(self, seconds: int) -> None:
        clamped = max(5, min(86400, int(seconds)))
        if self._config["rotate_interval_sec"] == clamped:
            return
        self._config["rotate_interval_sec"] = clamped
        self.configChanged.emit()
        self._sync_rotate_timer()
        self.draftChanged.emit()

    @Slot(str, str)
    def addEvent(self, title: str, raw_date: str) -> None:
        self.addEventWithMode(title, raw_date, "auto")

    @Slot(str, str, str)
    def addEventWithMode(self, title: str, raw_date: str, mode: str) -> None:
        parsed = parse_iso_date(raw_date)
        target = parsed.isoformat() if parsed is not None else (
            self._current_datetime().date() + timedelta(days=30)
        ).isoformat()
        clean_mode = mode if mode in VALID_MODES else "auto"
        new_id = uuid.uuid4().hex[:8]
        self._config["items"].append(
            {
                "id": new_id,
                "title": str(title or "").strip() or self._ctx.tr("dday.defaultTitle"),
                "target_date": target,
                "mode": clean_mode,
            }
        )
        self._config["active_id"] = new_id
        self.configChanged.emit()
        self._refresh_display()
        self._sync_rotate_timer()
        self.draftChanged.emit()

    @Slot(str)
    def removeEvent(self, item_id: str) -> None:
        items = self._config["items"]
        if len(items) <= 1:
            return
        remaining = [it for it in items if it["id"] != item_id]
        if len(remaining) == len(items):
            return
        self._config["items"] = remaining
        if self._config["active_id"] == item_id:
            self._config["active_id"] = remaining[0]["id"]
        self.configChanged.emit()
        self._refresh_display()
        self._sync_rotate_timer()
        self.draftChanged.emit()
