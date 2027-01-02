"""日程 / 课表模块 QML 桥接对象（ScheduleBridge）。"""

from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
import threading
from typing import Any
import uuid

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot
from PySide6.QtWidgets import QFileDialog

from desktop_drawer.contracts.plugin import HostContext

from .model import (
    compute_week_number,
    dump_cses_yaml,
    export_classisland_profile,
    export_cses_schedule,
    get_day_plan_entries,
    import_ics_file,
    import_ics_url,
    import_schedule_file,
    merge_calendar_events,
    normalize_schedule_config,
    python_weekday_to_ci,
    resolve_day_schedule,
    slice_visible_entries,
    update_day_plan_entries,
)


class ScheduleBridge(QObject):
    """暴露给 schedule widget.qml 与 settings.qml 的实时课程状态、ClassIsland 课表与 .ics 日历管理桥。"""

    scheduleChanged = Signal()
    configChanged = Signal()
    editorChanged = Signal()
    stringsChanged = Signal()
    draftChanged = Signal()
    calendarSyncChanged = Signal()
    importFinished = Signal(bool, str)

    _icsUrlDone = Signal(bool, object, str)

    def __init__(self, ctx: HostContext, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._ctx = ctx
        self._config: dict[str, Any] = normalize_schedule_config(ctx.get_config())
        self._strings: dict[str, str] = self._collect_strings()

        now = self._now()
        self._edit_weekday: int = python_weekday_to_ci(now.weekday())
        self._edit_week_div: int = 0
        self._plan_name: str = ""
        self._week_number: int = 1
        self._entries: list[dict[str, Any]] = []
        self._active_index: int = 0
        self._all_done: bool = False
        self._calendar_syncing: bool = False

        self._icsUrlDone.connect(self._on_ics_url_done)

        self._timer = QTimer(self)
        self._timer.setInterval(15_000)
        self._timer.timeout.connect(self.refresh_now)
        self._timer.start()

        self.refresh_now()

    def _now(self) -> datetime:
        try:
            return self._ctx.now()
        except Exception:
            return datetime.now().astimezone()

    def _collect_strings(self) -> dict[str, str]:
        exporter = getattr(self._ctx, "export_strings", None)
        if callable(exporter):
            exported = exporter()
            if isinstance(exported, dict):
                return dict(exported)
        return {}

    def _tr(self, key: str, fallback: str = "", **kwargs: Any) -> str:
        val = self._ctx.tr(key, **kwargs)
        if val == key and fallback:
            try:
                return fallback.format(**kwargs)
            except Exception:
                return fallback
        return val

    def _format_badge(self, status: str, remaining_min: int, starts_in_min: int) -> str:
        if status == "current":
            return self._tr("schedule.badge.remaining", "{m} min left", m=remaining_min)
        if status == "next":
            if starts_in_min >= 60:
                hrs = starts_in_min // 60
                mins = starts_in_min % 60
                if mins > 0:
                    return self._tr("schedule.badge.inHoursMin", "in {h}h {m}m", h=hrs, m=mins)
                return self._tr("schedule.badge.inHours", "in {h}h", h=hrs)
            return self._tr("schedule.badge.inMin", "in {m}m", m=starts_in_min)
        return ""

    def refresh_now(self) -> None:
        now = self._now()
        plan_name, week_num, entries = resolve_day_schedule(self._config, now)
        hide_finished = bool(self._config.get("hide_finished", False))
        show_teacher = bool(self._config.get("show_teacher", True))
        max_visible = int(self._config.get("max_visible", 0))
        all_day_text = self._tr("schedule.allDay", "All day")

        payload: list[dict[str, Any]] = []
        for entry in entries:
            if hide_finished and entry.status == "done":
                continue
            start_label = all_day_text if entry.is_all_day else entry.start
            time_range = all_day_text if entry.is_all_day else f"{entry.start} - {entry.end}"
            payload.append(
                {
                    "start": start_label,
                    "end": entry.end,
                    "timeRange": time_range,
                    "subject": entry.subject,
                    "initial": entry.initial,
                    "teacher": entry.teacher if show_teacher else "",
                    "isBreak": entry.is_break,
                    "isOutdoor": entry.is_outdoor,
                    "isCalendar": entry.is_calendar,
                    "isAllDay": entry.is_all_day,
                    "status": entry.status,
                    "progress": entry.progress,
                    "badge": self._format_badge(entry.status, entry.remaining_min, entry.starts_in_min),
                }
            )

        visible_payload, visible_active_idx = slice_visible_entries(payload, max_visible)
        self._plan_name = plan_name
        self._week_number = week_num
        self._entries = visible_payload
        self._active_index = visible_active_idx
        self._all_done = bool(entries) and all(e.status == "done" for e in entries)
        self.scheduleChanged.emit()

    def _on_ics_url_done(self, ok: bool, payload: object, detail: str) -> None:
        self._calendar_syncing = False
        self.calendarSyncChanged.emit()
        if ok and isinstance(payload, tuple) and len(payload) == 2:
            updated_cfg, count = payload
            self._config = updated_cfg
            self.configChanged.emit()
            self.refresh_now()
            self.draftChanged.emit()
            msg = self._tr("schedule.settings.calendarImportOk", "Imported {n} calendar events", n=count)
            self.importFinished.emit(True, msg)
        else:
            msg = self._tr("schedule.settings.calendarImportFailed", "Calendar import failed")
            self.importFinished.emit(False, f"{msg}: {detail}" if detail else msg)

    def refresh_locale(self) -> None:
        self._strings = self._collect_strings()
        self.stringsChanged.emit()
        self.refresh_now()

    def collect_draft(self) -> dict[str, Any]:
        return normalize_schedule_config(self._config)

    def apply_config(self, data: dict[str, Any] | None) -> None:
        self._config = normalize_schedule_config(data)
        self.configChanged.emit()
        self.editorChanged.emit()
        self.refresh_now()

    def stop(self) -> None:
        self._timer.stop()

    # ---------- 供 QML 读取的实时状态属性 ----------
    @Property("QVariantMap", notify=stringsChanged)
    def strings(self) -> dict[str, str]:
        return dict(self._strings)

    @Property("QVariantList", notify=scheduleChanged)
    def todayEntries(self) -> list[dict[str, Any]]:
        return list(self._entries)

    @Property(int, notify=scheduleChanged)
    def activeIndex(self) -> int:
        return self._active_index

    @Property(bool, notify=scheduleChanged)
    def allDone(self) -> bool:
        return self._all_done

    @Property(str, notify=scheduleChanged)
    def headerText(self) -> str:
        week_label = self._tr("schedule.weekNum", "Week {n}", n=self._week_number)
        cycle = max(1, int(self._config.get("week_cycle_total", 2)))
        if cycle == 2:
            parity_key = "schedule.weekOdd" if (self._week_number % 2 == 1) else "schedule.weekEven"
            week_label = f"{week_label} · {self._tr(parity_key, '')}"
        if self._plan_name:
            return f"{self._plan_name} · {week_label}"
        return week_label

    # ---------- 配置属性 ----------
    @Property(str, notify=configChanged)
    def profileName(self) -> str:
        return str(self._config.get("profile_name") or "")

    @Property(str, notify=configChanged)
    def profileSummary(self) -> str:
        plans = len(self._config.get("class_plans") or {})
        subjects = len(self._config.get("subjects") or {})
        return self._tr(
            "schedule.settings.summary",
            "{plans} plans · {subjects} subjects",
            plans=plans,
            subjects=subjects,
        )

    @Property(str, notify=configChanged)
    def semesterStart(self) -> str:
        return str(self._config.get("semester_start") or "")

    @Property(int, notify=configChanged)
    def weekCycleTotal(self) -> int:
        return int(self._config.get("week_cycle_total", 2))

    @Property(str, notify=configChanged)
    def currentWeekSummary(self) -> str:
        wk = compute_week_number(self._now().date(), self.semesterStart)
        cycle = max(1, self.weekCycleTotal)
        slot = ((wk - 1) % cycle) + 1
        base = self._tr("schedule.weekNum", "Week {n}", n=wk)
        if cycle == 2:
            tag = self._tr("schedule.weekOdd" if slot == 1 else "schedule.weekEven", "")
            return f"{base} · {tag}"
        if cycle > 2:
            return f"{base} · {slot}/{cycle}"
        return base

    @Property(bool, notify=configChanged)
    def showBreaks(self) -> bool:
        return bool(self._config.get("show_breaks", False))

    @Property(bool, notify=configChanged)
    def showTeacher(self) -> bool:
        return bool(self._config.get("show_teacher", True))

    @Property(bool, notify=configChanged)
    def hideFinished(self) -> bool:
        return bool(self._config.get("hide_finished", False))

    @Property(int, notify=configChanged)
    def maxVisible(self) -> int:
        return int(self._config.get("max_visible", 0))

    @Property(bool, notify=configChanged)
    def showCalendarEvents(self) -> bool:
        return bool(self._config.get("show_calendar_events", True))

    @Property(int, notify=configChanged)
    def calendarEventCount(self) -> int:
        return len(self._config.get("calendar_events") or [])

    @Property(str, notify=configChanged)
    def calendarSummary(self) -> str:
        cnt = self.calendarEventCount
        if cnt <= 0:
            return self._tr("schedule.settings.calendarEmptySummary", "Supports standard .ics calendars")
        return self._tr("schedule.settings.calendarCountSummary", "{n} calendar events", n=cnt)

    @Property(str, notify=configChanged)
    def calendarUrl(self) -> str:
        return str(self._config.get("calendar_url") or "")

    @Property(bool, notify=calendarSyncChanged)
    def calendarSyncing(self) -> bool:
        return self._calendar_syncing

    @Property("QVariantList", notify=configChanged)
    def calendarEvents(self) -> list[dict[str, Any]]:
        events = list(self._config.get("calendar_events") or [])
        today_iso = self._now().date().isoformat()
        # 优先展示今天及以后的日程（以及带重复规则的日程），最多展示 40 条保持设置页流畅
        upcoming = [ev for ev in events if ev.get("rrule") or ev.get("end_date", ev.get("date", "")) >= today_iso]
        display = upcoming[:40] if upcoming else events[-40:]
        all_day_label = self._tr("schedule.allDay", "All day")
        repeat_label = self._tr("schedule.settings.repeating", "Repeating")
        out: list[dict[str, Any]] = []
        for ev in display:
            time_text = all_day_label if ev.get("all_day") else f"{ev.get('start', '')}-{ev.get('end', '')}"
            date_text = ev["date"] if ev.get("end_date", ev["date"]) == ev["date"] else f"{ev['date']} ~ {ev['end_date']}"
            meta_parts = [date_text, time_text]
            if ev.get("location"):
                meta_parts.append(str(ev["location"]))
            if ev.get("rrule"):
                meta_parts.append(repeat_label)
            out.append(
                {
                    "id": ev["id"],
                    "title": ev["title"],
                    "date": ev["date"],
                    "meta": "  ·  ".join(meta_parts),
                    "source": ev.get("source", ""),
                }
            )
        return out

    # ---------- 每日课表编辑器属性 ----------
    @Property(int, notify=editorChanged)
    def editWeekday(self) -> int:
        return self._edit_weekday

    @Property(int, notify=editorChanged)
    def editWeekDiv(self) -> int:
        return self._edit_week_div

    @Property("QVariantList", notify=editorChanged)
    def editorEntries(self) -> list[dict[str, Any]]:
        rows = get_day_plan_entries(self._config, self._edit_weekday, self._edit_week_div)
        out: list[dict[str, Any]] = []
        for idx, row in enumerate(rows):
            out.append({**row, "index": idx})
        return out

    # ---------- 设置变更与 ClassIsland 导入/导出槽 ----------
    @Slot(str)
    def setSemesterStart(self, iso_date: str) -> None:
        clean = str(iso_date or "").strip()
        if not clean or clean == self._config.get("semester_start"):
            return
        self._config["semester_start"] = clean
        self._config = normalize_schedule_config(self._config)
        self.configChanged.emit()
        self.refresh_now()
        self.draftChanged.emit()

    @Slot(int)
    def setWeekCycleTotal(self, total: int) -> None:
        clamped = max(1, min(4, int(total)))
        if clamped == self._config.get("week_cycle_total"):
            return
        self._config["week_cycle_total"] = clamped
        if self._edit_week_div > clamped:
            self._edit_week_div = 0
        self.configChanged.emit()
        self.editorChanged.emit()
        self.refresh_now()
        self.draftChanged.emit()

    @Slot(bool)
    def setShowBreaks(self, enabled: bool) -> None:
        val = bool(enabled)
        if val == self._config.get("show_breaks"):
            return
        self._config["show_breaks"] = val
        self.configChanged.emit()
        self.refresh_now()
        self.draftChanged.emit()

    @Slot(bool)
    def setShowTeacher(self, enabled: bool) -> None:
        val = bool(enabled)
        if val == self._config.get("show_teacher"):
            return
        self._config["show_teacher"] = val
        self.configChanged.emit()
        self.refresh_now()
        self.draftChanged.emit()

    @Slot(bool)
    def setHideFinished(self, enabled: bool) -> None:
        val = bool(enabled)
        if val == self._config.get("hide_finished"):
            return
        self._config["hide_finished"] = val
        self.configChanged.emit()
        self.refresh_now()
        self.draftChanged.emit()

    @Slot(int)
    def setMaxVisible(self, count: int) -> None:
        clamped = max(0, min(12, int(count)))
        if clamped == self._config.get("max_visible", 0):
            return
        self._config["max_visible"] = clamped
        self.configChanged.emit()
        self.refresh_now()
        self.draftChanged.emit()

    @Slot(int)
    def setEditWeekday(self, wd: int) -> None:
        clamped = int(wd) % 7
        if clamped == self._edit_weekday:
            return
        self._edit_weekday = clamped
        self.editorChanged.emit()

    @Slot(int)
    def setEditWeekDiv(self, wdiv: int) -> None:
        clamped = max(0, min(self.weekCycleTotal, int(wdiv)))
        if clamped == self._edit_week_div:
            return
        self._edit_week_div = clamped
        self.editorChanged.emit()

    def _commit_editor_rows(self, rows: list[dict[str, Any]]) -> None:
        day_keys = [
            "schedule.day.sun",
            "schedule.day.mon",
            "schedule.day.tue",
            "schedule.day.wed",
            "schedule.day.thu",
            "schedule.day.fri",
            "schedule.day.sat",
        ]
        day_label = self._tr(day_keys[self._edit_weekday % 7], f"Day {self._edit_weekday}")
        self._config = update_day_plan_entries(
            self._config,
            self._edit_weekday,
            self._edit_week_div,
            rows,
            day_label=day_label,
        )
        self.configChanged.emit()
        self.editorChanged.emit()
        self.refresh_now()
        self.draftChanged.emit()

    @Slot()
    def addClassRow(self) -> None:
        rows = get_day_plan_entries(self._config, self._edit_weekday, self._edit_week_div)
        if rows:
            last_end = rows[-1]["end"]
            hh, mm = [int(x) for x in last_end.split(":")]
            start_min = min(23 * 60, hh * 60 + mm + 10)
            end_min = min(23 * 60 + 55, start_min + 45)
            start_str = f"{start_min // 60:02d}:{start_min % 60:02d}"
            end_str = f"{end_min // 60:02d}:{end_min % 60:02d}"
        else:
            start_str, end_str = "08:00", "08:45"
        rows.append(
            {
                "start": start_str,
                "end": end_str,
                "subject": self._tr("schedule.settings.newSubject", "New class"),
                "teacher": "",
            }
        )
        self._commit_editor_rows(rows)

    @Slot(int, str, str, str, str)
    def updateClassRow(self, index: int, start: str, end: str, subject: str, teacher: str) -> None:
        rows = get_day_plan_entries(self._config, self._edit_weekday, self._edit_week_div)
        if not (0 <= index < len(rows)):
            return
        rows[index] = {
            "start": start,
            "end": end,
            "subject": subject,
            "teacher": teacher,
        }
        self._commit_editor_rows(rows)

    @Slot(int, int)
    def moveClassRow(self, index: int, delta: int) -> None:
        rows = get_day_plan_entries(self._config, self._edit_weekday, self._edit_week_div)
        target = index + int(delta)
        if not (0 <= index < len(rows) and 0 <= target < len(rows)):
            return
        rows[index], rows[target] = rows[target], rows[index]
        self._commit_editor_rows(rows)

    @Slot(int)
    def removeClassRow(self, index: int) -> None:
        rows = get_day_plan_entries(self._config, self._edit_weekday, self._edit_week_div)
        if not (0 <= index < len(rows)):
            return
        rows.pop(index)
        self._commit_editor_rows(rows)

    @Slot(bool)
    def setShowCalendarEvents(self, enabled: bool) -> None:
        val = bool(enabled)
        if val == self._config.get("show_calendar_events", True):
            return
        self._config["show_calendar_events"] = val
        self.configChanged.emit()
        self.refresh_now()
        self.draftChanged.emit()

    @Slot(str, str, str, str, bool, str)
    def addCalendarEvent(
        self,
        title: str,
        date_iso: str,
        start_hm: str,
        end_hm: str,
        all_day: bool,
        location: str,
    ) -> None:
        clean_title = str(title or "").strip()
        if not clean_title:
            return
        ev = {
            "id": str(uuid.uuid4()),
            "title": clean_title,
            "date": str(date_iso or "").strip() or self._now().date().isoformat(),
            "end_date": str(date_iso or "").strip() or self._now().date().isoformat(),
            "all_day": bool(all_day),
            "start": "" if all_day else str(start_hm or "09:00").strip(),
            "end": "" if all_day else str(end_hm or "10:00").strip(),
            "location": str(location or "").strip(),
            "rrule": "",
            "exdates": [],
            "source": "manual",
        }
        updated, count = merge_calendar_events(self._config, [ev])
        if count > 0:
            self._config = updated
            self.configChanged.emit()
            self.refresh_now()
            self.draftChanged.emit()

    @Slot(str)
    def removeCalendarEvent(self, event_id: str) -> None:
        eid = str(event_id or "").strip()
        if not eid:
            return
        cur = list(self._config.get("calendar_events") or [])
        filtered = [ev for ev in cur if ev.get("id") != eid]
        if len(filtered) == len(cur):
            return
        self._config = normalize_schedule_config({**self._config, "calendar_events": filtered})
        self.configChanged.emit()
        self.refresh_now()
        self.draftChanged.emit()

    @Slot()
    def clearCalendarEvents(self) -> None:
        if not (self._config.get("calendar_events") or []):
            return
        self._config = normalize_schedule_config({**self._config, "calendar_events": []})
        self.configChanged.emit()
        self.refresh_now()
        self.draftChanged.emit()

    @Slot(result=bool)
    def importCalendarFile(self) -> bool:
        """弹出文件选择器导入标准 iCalendar (.ics) 日历日程。"""
        title = self._tr("schedule.settings.importCalendarDialogTitle", "Import iCalendar (.ics)")
        path, _filter = QFileDialog.getOpenFileName(
            None,
            title,
            "",
            "iCalendar Files (*.ics);;All Files (*.*)",
        )
        if not path:
            return False
        try:
            updated, count = import_ics_file(path, base_config=self._config)
            self._config = updated
            self.configChanged.emit()
            self.refresh_now()
            self.draftChanged.emit()
            msg = self._tr("schedule.settings.calendarImportOk", "Imported {n} calendar events", n=count)
            self.importFinished.emit(True, msg)
            return True
        except Exception as exc:
            self._ctx.log("warning", "导入 .ics 日历失败", path=path, detail=str(exc))
            msg = self._tr("schedule.settings.calendarImportFailed", "Calendar import failed")
            self.importFinished.emit(False, f"{msg}: {exc}")
            return False

    @Slot(str)
    def syncCalendarUrl(self, url: str) -> None:
        """异步拉取网络 .ics / webcal:// 订阅日历并合并到日程中。"""
        clean = str(url or "").strip()
        if not clean or self._calendar_syncing:
            return
        self._calendar_syncing = True
        self.calendarSyncChanged.emit()
        base_copy = dict(self._config)

        def _worker() -> None:
            try:
                res = import_ics_url(clean, base_config=base_copy, timeout=10.0)
                self._icsUrlDone.emit(True, res, "")
            except Exception as exc:
                self._icsUrlDone.emit(False, None, str(exc))

        threading.Thread(target=_worker, name="deskdrawer-ics-sync", daemon=True).start()

    @Slot(result=bool)
    def importClassIslandFile(self) -> bool:
        """弹出文件选择器导入 CSES (.yaml/.yml/.json)、ClassIsland Profile (.json) 或 iCalendar (.ics)。"""
        title = self._tr("schedule.settings.importDialogTitle", "Import CSES / Timetable / ICS")
        path, _filter = QFileDialog.getOpenFileName(
            None,
            title,
            "",
            "CSES & Schedule (*.yaml *.yml *.json *.ics);;CSES Timetable (*.yaml *.yml *.json);;ClassIsland Profile (*.json);;iCalendar (*.ics);;All Files (*.*)",
        )
        if not path:
            return False
        try:
            imported, fmt = import_schedule_file(path, base_config=self._config)
            self._config = imported
            self.configChanged.emit()
            self.editorChanged.emit()
            self.refresh_now()
            self.draftChanged.emit()
            msg = self._tr("schedule.settings.importOk", "Imported ({fmt})", fmt=fmt)
            self.importFinished.emit(True, msg)
            return True
        except Exception as exc:
            self._ctx.log("warning", "导入课表失败", path=path, detail=str(exc))
            msg = self._tr("schedule.settings.importFailed", "Import failed")
            self.importFinished.emit(False, f"{msg}: {exc}")
            return False

    @Slot(result=bool)
    def exportClassIslandFile(self) -> bool:
        """默认将当前课表导出为标准 CSES (.yaml) 文件（选择 .json 时仍兼容导出 ClassIsland Profile）。"""
        title = self._tr("schedule.settings.exportDialogTitle", "Export CSES Timetable (.yaml)")
        default_name = f"{self.profileName or 'DeskDrawer'}.yaml"
        path, _filter = QFileDialog.getSaveFileName(
            None,
            title,
            default_name,
            "CSES Timetable (*.yaml *.yml);;ClassIsland Profile (*.json)",
        )
        if not path:
            return False
        try:
            target = Path(path)
            if target.suffix.lower() == ".json":
                payload = export_classisland_profile(self._config)
                target.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            else:
                cses = export_cses_schedule(self._config)
                target.write_text(dump_cses_yaml(cses), encoding="utf-8")
            msg = self._tr("schedule.settings.exportOk", "Exported CSES timetable (.yaml)")
            self.importFinished.emit(True, msg)
            return True
        except Exception as exc:
            self._ctx.log("warning", "导出 CSES 课表失败", path=path, detail=str(exc))
            msg = self._tr("schedule.settings.exportFailed", "Export failed")
            self.importFinished.emit(False, f"{msg}: {exc}")
            return False
