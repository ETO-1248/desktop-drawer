"""时间日期模块 QML 桥接对象（ClockBridge）。

- 精确到分时按下一整分边界触发刷新；精确到秒时按下一整秒触发刷新，避免无谓轮询。
- 所有配置草稿修改均通过 draftChanged 通知宿主刷新未保存状态，持久化由总控显式保存触发。
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from PySide6.QtCore import Property, QCoreApplication, QObject, QTimer, Signal, Slot

from desktop_drawer.contracts.plugin import HostContext

from .formatter import (
    DEFAULT_CLOCK_CONFIG,
    VALID_ALIGNMENTS,
    format_clock_state,
    normalize_clock_config,
)


class ClockBridge(QObject):
    """暴露给 clock widget.qml 与 settings.qml 的双向状态桥。"""

    displayChanged = Signal()
    configChanged = Signal()
    stringsChanged = Signal()
    draftChanged = Signal()

    def __init__(self, ctx: HostContext, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._ctx = ctx
        self._config: dict[str, Any] = normalize_clock_config(ctx.get_config())
        self._strings: dict[str, str] = self._collect_strings()

        self._year_month = ""
        self._time_text = ""
        self._ampm_text = ""
        self._lunar_text = ""
        self._date_week_text = ""

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._on_timeout)

        self._refresh_display()
        self._schedule_next_tick()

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

    def _refresh_display(self) -> None:
        state = format_clock_state(self._current_datetime(), self._config, self._ctx.tr)
        changed = (
            state.year_month != self._year_month
            or state.time_text != self._time_text
            or state.ampm_text != self._ampm_text
            or state.lunar_text != self._lunar_text
            or state.date_week_text != self._date_week_text
        )
        self._year_month = state.year_month
        self._time_text = state.time_text
        self._ampm_text = state.ampm_text
        self._lunar_text = state.lunar_text
        self._date_week_text = state.date_week_text
        if changed:
            self.displayChanged.emit()

    def _schedule_next_tick(self) -> None:
        if QCoreApplication.instance() is None:
            return
        now = self._current_datetime()
        if self._config["show_seconds"]:
            delay_ms = max(120, 1000 - (now.microsecond // 1000) + 20)
        else:
            remaining_sec = 60 - now.second
            delay_ms = max(250, remaining_sec * 1000 - (now.microsecond // 1000) + 40)
        self._timer.start(delay_ms)

    def _on_timeout(self) -> None:
        self._refresh_display()
        self._schedule_next_tick()

    def refresh_locale(self) -> None:
        """语言切换后刷新词条与日期/星期/农历文本。"""
        self._strings = self._collect_strings()
        self.stringsChanged.emit()
        self._refresh_display()

    def refresh_time(self) -> None:
        """时间来源或 NTP 偏移变化后立即刷新显示并重排定时器。"""
        self._refresh_display()
        self._schedule_next_tick()

    def collect_draft(self) -> dict[str, Any]:
        return dict(self._config)

    def apply_config(self, data: dict[str, Any] | None) -> None:
        normalized = normalize_clock_config(data if data is not None else DEFAULT_CLOCK_CONFIG)
        if normalized != self._config:
            self._config = normalized
            self.configChanged.emit()
        self._refresh_display()
        self._schedule_next_tick()

    def stop(self) -> None:
        self._timer.stop()

    # ---------- 展示只读属性 ----------
    @Property(str, notify=displayChanged)
    def yearMonth(self) -> str:
        return self._year_month

    @Property(str, notify=displayChanged)
    def timeText(self) -> str:
        return self._time_text

    @Property(str, notify=displayChanged)
    def ampmText(self) -> str:
        return self._ampm_text

    @Property(str, notify=displayChanged)
    def lunarText(self) -> str:
        return self._lunar_text

    @Property(str, notify=displayChanged)
    def dateWeekText(self) -> str:
        return self._date_week_text

    @Property("QVariantMap", notify=stringsChanged)
    def strings(self) -> dict[str, str]:
        return dict(self._strings)

    # ---------- 配置属性 ----------
    @Property(bool, notify=configChanged)
    def showSeconds(self) -> bool:
        return bool(self._config["show_seconds"])

    @Property(bool, notify=configChanged)
    def use24Hour(self) -> bool:
        return bool(self._config["use_24_hour"])

    @Property(bool, notify=configChanged)
    def showLunar(self) -> bool:
        return bool(self._config["show_lunar"])

    @Property(bool, notify=configChanged)
    def showYearMonth(self) -> bool:
        return bool(self._config["show_year_month"])

    @Property(bool, notify=configChanged)
    def showDateWeek(self) -> bool:
        return bool(self._config["show_date_week"])

    @Property(str, notify=configChanged)
    def alignment(self) -> str:
        return str(self._config["alignment"])

    # ---------- 总控草稿修改槽 ----------
    def _update_field(self, key: str, value: Any) -> None:
        if self._config.get(key) == value:
            return
        self._config[key] = value
        self.configChanged.emit()
        self._refresh_display()
        self._schedule_next_tick()
        self.draftChanged.emit()

    @Slot(bool)
    def setShowSeconds(self, enabled: bool) -> None:
        self._update_field("show_seconds", bool(enabled))

    @Slot(bool)
    def setUse24Hour(self, enabled: bool) -> None:
        self._update_field("use_24_hour", bool(enabled))

    @Slot(bool)
    def setShowLunar(self, enabled: bool) -> None:
        self._update_field("show_lunar", bool(enabled))

    @Slot(bool)
    def setShowYearMonth(self, enabled: bool) -> None:
        self._update_field("show_year_month", bool(enabled))

    @Slot(bool)
    def setShowDateWeek(self, enabled: bool) -> None:
        self._update_field("show_date_week", bool(enabled))

    @Slot(str)
    def setAlignment(self, value: str) -> None:
        if value not in VALID_ALIGNMENTS:
            return
        self._update_field("alignment", value)
