"""日程 / 课表模块核心模型：原生兼容 ClassIsland（v1/v2 Profile JSON）与 CSES（JSON/YAML）课表格式。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
import json
from pathlib import Path
import re
from typing import Any
import uuid

from .ics_parser import (
    calendar_event_matches_date,
    fetch_ics_url,
    normalize_calendar_event,
    parse_ics_text,
)

_EMPTY_GUID = "00000000-0000-0000-0000-000000000000"
_DEFAULT_GROUP_GUID = "00000000-0000-0000-0000-000000000001"
_TIME_HHMM_RE = re.compile(r"(\d{1,2}):(\d{2})(?::(\d{2}))?")


@dataclass(frozen=True, slots=True)
class ScheduleEntryView:
    """渲染到抽屉卡片的单条课程/课间/日历日程状态。"""

    start: str
    end: str
    subject: str
    initial: str
    teacher: str
    is_break: bool
    is_outdoor: bool
    status: str  # "current" | "next" | "upcoming" | "done" | "allday"
    progress: float
    remaining_min: int
    starts_in_min: int
    is_calendar: bool = False
    is_all_day: bool = False


def python_weekday_to_ci(py_weekday: int) -> int:
    """将 Python weekday（周一=0..周日=6）转换为 ClassIsland/C# DayOfWeek（周日=0, 周一=1..周六=6）。"""
    return (int(py_weekday) + 1) % 7


def parse_time_to_seconds(raw: Any) -> int | None:
    """解析 ClassIsland v1 ISO 时间（如 2024-09-01T08:00:00）或 v2 TimeSpan（08:00:00 / 08:00）为当日秒数。"""
    if raw is None:
        return None
    text = str(raw).strip()
    if not text:
        return None
    # ClassIsland v1 常见 ISO 日期时间：截取 T 后的时间段
    if "T" in text:
        text = text.split("T", 1)[1]
    elif " " in text and ":" in text:
        text = text.split(" ", 1)[1]
    m = _TIME_HHMM_RE.search(text)
    if not m:
        return None
    hh = max(0, min(23, int(m.group(1))))
    mm = max(0, min(59, int(m.group(2))))
    ss = max(0, min(59, int(m.group(3) or 0)))
    return hh * 3600 + mm * 60 + ss


def format_seconds_hhmm(sec: int) -> str:
    clamped = max(0, min(86399, int(sec)))
    hh = clamped // 3600
    mm = (clamped % 3600) // 60
    return f"{hh:02d}:{mm:02d}"


def format_seconds_hhmmss(sec: int) -> str:
    clamped = max(0, min(86399, int(sec)))
    hh = clamped // 3600
    mm = (clamped % 3600) // 60
    ss = clamped % 60
    return f"{hh:02d}:{mm:02d}:{ss:02d}"


def normalize_hhmm(raw: str, fallback: str = "08:00") -> str:
    sec = parse_time_to_seconds(raw)
    if sec is None:
        return fallback
    return format_seconds_hhmm(sec)


def _new_guid() -> str:
    return str(uuid.uuid4())


def _is_valid_guid(raw: Any) -> bool:
    text = str(raw or "").strip()
    return bool(text) and text != _EMPTY_GUID


def compute_week_number(today: date, semester_start_iso: str) -> int:
    """按开学日期计算当前处于第几教学周（>= 1）。"""
    try:
        start = date.fromisoformat(str(semester_start_iso or "").strip())
    except ValueError:
        return 1
    delta_days = (today - start).days
    if delta_days < 0:
        return 1
    return (delta_days // 7) + 1


def default_schedule_config() -> dict[str, Any]:
    """生成开箱可用的示例课表（内部即采用 ClassIsland 兼容结构）。"""
    sub_cn = "11111111-1111-4111-8111-111111111101"
    sub_math = "11111111-1111-4111-8111-111111111102"
    sub_en = "11111111-1111-4111-8111-111111111103"
    sub_phy = "11111111-1111-4111-8111-111111111104"
    sub_chem = "11111111-1111-4111-8111-111111111105"
    sub_pe = "11111111-1111-4111-8111-111111111106"
    tl_std = "22222222-2222-4222-8222-222222222201"

    subjects = {
        sub_cn: {"name": "语文", "initial": "语", "teacher": "", "is_outdoor": False},
        sub_math: {"name": "数学", "initial": "数", "teacher": "", "is_outdoor": False},
        sub_en: {"name": "英语", "initial": "英", "teacher": "", "is_outdoor": False},
        sub_phy: {"name": "物理", "initial": "物", "teacher": "", "is_outdoor": False},
        sub_chem: {"name": "化学", "initial": "化", "teacher": "", "is_outdoor": False},
        sub_pe: {"name": "体育", "initial": "体", "teacher": "", "is_outdoor": True},
    }
    time_layouts = {
        tl_std: {
            "name": "默认作息",
            "items": [
                {"start": "08:00", "end": "08:45", "time_type": 0, "break_name": "", "default_class_id": "", "is_hide_default": False},
                {"start": "08:45", "end": "08:55", "time_type": 1, "break_name": "课间休息", "default_class_id": "", "is_hide_default": False},
                {"start": "08:55", "end": "09:40", "time_type": 0, "break_name": "", "default_class_id": "", "is_hide_default": False},
                {"start": "09:40", "end": "10:00", "time_type": 1, "break_name": "大课间", "default_class_id": "", "is_hide_default": False},
                {"start": "10:00", "end": "10:45", "time_type": 0, "break_name": "", "default_class_id": "", "is_hide_default": False},
                {"start": "10:45", "end": "10:55", "time_type": 1, "break_name": "课间休息", "default_class_id": "", "is_hide_default": False},
                {"start": "10:55", "end": "11:40", "time_type": 0, "break_name": "", "default_class_id": "", "is_hide_default": False},
                {"start": "14:00", "end": "14:45", "time_type": 0, "break_name": "", "default_class_id": "", "is_hide_default": False},
                {"start": "14:55", "end": "15:40", "time_type": 0, "break_name": "", "default_class_id": "", "is_hide_default": False},
            ],
        }
    }

    week_plans = {
        1: ("周一课表", [sub_cn, sub_math, sub_en, sub_phy, sub_chem, sub_pe]),
        2: ("周二课表", [sub_math, sub_en, sub_cn, sub_chem, sub_phy, sub_cn]),
        3: ("周三课表", [sub_en, sub_cn, sub_math, sub_phy, sub_pe, sub_chem]),
        4: ("周四课表", [sub_math, sub_phy, sub_cn, sub_en, sub_chem, sub_math]),
        5: ("周五课表", [sub_cn, sub_en, sub_math, sub_chem, sub_phy, sub_pe]),
    }
    class_plans: dict[str, dict[str, Any]] = {}
    for wd, (plan_name, sub_ids) in week_plans.items():
        pid = f"33333333-3333-4333-8333-33333333330{wd}"
        class_plans[pid] = {
            "name": plan_name,
            "time_layout_id": tl_std,
            "week_day": wd,
            "week_count_div": 0,
            "week_count_div_total": 2,
            "is_enabled": True,
            "associated_group": _DEFAULT_GROUP_GUID,
            "classes": [{"subject_id": sid, "is_enabled": True, "is_changed": False} for sid in sub_ids],
        }

    return {
        "schema_version": 1,
        "schedule_format": "cses",
        "profile_name": "默认课表",
        "semester_start": f"{date.today().year}-09-01",
        "week_cycle_total": 2,
        "show_breaks": False,
        "show_teacher": True,
        "hide_finished": False,
        "max_visible": 0,
        "show_calendar_events": True,
        "calendar_url": "",
        "calendar_events": [],
        "selected_group_id": _DEFAULT_GROUP_GUID,
        "subjects": subjects,
        "time_layouts": time_layouts,
        "class_plans": class_plans,
    }


def normalize_schedule_config(raw: dict[str, Any] | None) -> dict[str, Any]:
    """规范化日程/课表配置，保证所有字段与引用合法（默认采用 CSES 标准，兼容 ClassIsland 导入）。"""
    if not isinstance(raw, dict) or not raw:
        return default_schedule_config()

    # 若直接传入了原始 CSES 结构或 ClassIsland Profile JSON，自动转换
    if isinstance(raw.get("schedules"), list):
        return import_cses_schedule(raw)
    if "ClassPlans" in raw and "TimeLayouts" in raw:
        return import_classisland_profile(raw)

    defaults = default_schedule_config()
    profile_name = str(raw.get("profile_name") or "").strip() or defaults["profile_name"]
    semester_start = str(raw.get("semester_start") or "").strip() or defaults["semester_start"]
    try:
        date.fromisoformat(semester_start)
    except ValueError:
        semester_start = defaults["semester_start"]

    try:
        week_cycle_total = max(1, min(4, int(raw.get("week_cycle_total", 2))))
    except (TypeError, ValueError):
        week_cycle_total = 2

    show_breaks = bool(raw.get("show_breaks", False))
    show_teacher = bool(raw.get("show_teacher", True))
    hide_finished = bool(raw.get("hide_finished", False))
    try:
        max_visible = max(0, min(12, int(raw.get("max_visible", 0))))
    except (TypeError, ValueError):
        max_visible = 0
    show_calendar_events = bool(raw.get("show_calendar_events", True))
    calendar_url = str(raw.get("calendar_url") or "").strip()
    calendar_events: list[dict[str, Any]] = []
    raw_cal = raw.get("calendar_events")
    if isinstance(raw_cal, list):
        for item in raw_cal:
            ev = normalize_calendar_event(item)
            if ev is not None:
                calendar_events.append(ev)
    calendar_events.sort(key=lambda e: (e["date"], e["start"], e["title"]))
    selected_group_id = str(raw.get("selected_group_id") or _DEFAULT_GROUP_GUID).strip() or _DEFAULT_GROUP_GUID

    raw_subjects = raw.get("subjects")
    subjects: dict[str, dict[str, Any]] = {}
    if isinstance(raw_subjects, dict):
        for sid, sdata in raw_subjects.items():
            if not isinstance(sdata, dict):
                continue
            name = str(sdata.get("name") or "").strip()
            if not name:
                continue
            initial = str(sdata.get("initial") or "").strip() or name[0]
            subjects[str(sid)] = {
                "name": name,
                "initial": initial,
                "teacher": str(sdata.get("teacher") or "").strip(),
                "is_outdoor": bool(sdata.get("is_outdoor", False)),
            }

    raw_layouts = raw.get("time_layouts")
    time_layouts: dict[str, dict[str, Any]] = {}
    if isinstance(raw_layouts, dict):
        for lid, ldata in raw_layouts.items():
            if not isinstance(ldata, dict):
                continue
            items_out: list[dict[str, Any]] = []
            for item in ldata.get("items") or []:
                if not isinstance(item, dict):
                    continue
                start_sec = parse_time_to_seconds(item.get("start"))
                end_sec = parse_time_to_seconds(item.get("end"))
                if start_sec is None:
                    continue
                if end_sec is None or end_sec < start_sec:
                    end_sec = min(86399, start_sec + 45 * 60)
                try:
                    t_type = int(item.get("time_type", 0))
                except (TypeError, ValueError):
                    t_type = 0
                items_out.append(
                    {
                        "start": format_seconds_hhmm(start_sec),
                        "end": format_seconds_hhmm(end_sec),
                        "time_type": t_type if t_type in (0, 1, 2, 3) else 0,
                        "break_name": str(item.get("break_name") or "").strip(),
                        "default_class_id": str(item.get("default_class_id") or "").strip(),
                        "is_hide_default": bool(item.get("is_hide_default", False)),
                    }
                )
            time_layouts[str(lid)] = {
                "name": str(ldata.get("name") or "").strip() or "时间表",
                "items": items_out,
            }

    raw_plans = raw.get("class_plans")
    class_plans: dict[str, dict[str, Any]] = {}
    if isinstance(raw_plans, dict):
        for pid, pdata in raw_plans.items():
            if not isinstance(pdata, dict):
                continue
            tl_id = str(pdata.get("time_layout_id") or "").strip()
            if tl_id not in time_layouts:
                continue
            try:
                wd = int(pdata.get("week_day", 1)) % 7
            except (TypeError, ValueError):
                wd = 1
            try:
                w_total = max(1, min(4, int(pdata.get("week_count_div_total", week_cycle_total))))
            except (TypeError, ValueError):
                w_total = week_cycle_total
            try:
                w_div = max(0, min(w_total, int(pdata.get("week_count_div", 0))))
            except (TypeError, ValueError):
                w_div = 0
            classes_out: list[dict[str, Any]] = []
            for ci in pdata.get("classes") or []:
                if not isinstance(ci, dict):
                    continue
                classes_out.append(
                    {
                        "subject_id": str(ci.get("subject_id") or "").strip(),
                        "is_enabled": bool(ci.get("is_enabled", True)),
                        "is_changed": bool(ci.get("is_changed", False)),
                    }
                )
            class_plans[str(pid)] = {
                "name": str(pdata.get("name") or "").strip() or "课表",
                "time_layout_id": tl_id,
                "week_day": wd,
                "week_count_div": w_div,
                "week_count_div_total": w_total,
                "is_enabled": bool(pdata.get("is_enabled", True)),
                "associated_group": str(pdata.get("associated_group") or _DEFAULT_GROUP_GUID).strip()
                or _DEFAULT_GROUP_GUID,
                "classes": classes_out,
            }

    if raw_plans is None and raw_layouts is None and raw_subjects is None:
        return {
            **defaults,
            "show_breaks": show_breaks,
            "show_teacher": show_teacher,
            "hide_finished": hide_finished,
            "max_visible": max_visible,
            "show_calendar_events": show_calendar_events,
            "calendar_url": calendar_url,
            "calendar_events": calendar_events,
        }

    return {
        "schema_version": 1,
        "profile_name": profile_name,
        "semester_start": semester_start,
        "week_cycle_total": week_cycle_total,
        "show_breaks": show_breaks,
        "show_teacher": show_teacher,
        "hide_finished": hide_finished,
        "max_visible": max_visible,
        "show_calendar_events": show_calendar_events,
        "calendar_url": calendar_url,
        "calendar_events": calendar_events,
        "selected_group_id": selected_group_id,
        "subjects": subjects,
        "time_layouts": time_layouts,
        "class_plans": class_plans,
    }


def merge_calendar_events(
    config: dict[str, Any] | None,
    new_events: list[dict[str, Any]],
    *,
    replace_source: str = "",
) -> tuple[dict[str, Any], int]:
    """合并新导入的日历日程到配置中（按来源替换与 ID 去重），返回 (新配置, 有效导入条数)。"""
    cfg = normalize_schedule_config(config)
    existing = list(cfg.get("calendar_events") or [])
    if replace_source:
        existing = [ev for ev in existing if ev.get("source") != replace_source]

    by_key: dict[tuple[str, str, str], dict[str, Any]] = {}
    for ev in existing:
        by_key[(ev["id"], ev["date"], ev["start"])] = ev

    valid_count = 0
    for raw in new_events:
        norm = normalize_calendar_event(raw)
        if norm is None:
            continue
        by_key[(norm["id"], norm["date"], norm["start"])] = norm
        valid_count += 1

    merged = sorted(by_key.values(), key=lambda e: (e["date"], e["start"], e["title"]))
    updated = normalize_schedule_config({**cfg, "calendar_events": merged, "show_calendar_events": True})
    return updated, valid_count


def slice_visible_entries(entries: list[dict[str, Any]], max_visible: int) -> tuple[list[dict[str, Any]], int]:
    """按最多一次性显示数量截取日程窗口（优先从当前进行中/下一节开始展示），返回 (切片列表, 新的 activeIndex)。"""
    limit = max(0, int(max_visible))
    active_idx = next(
        (i for i, item in enumerate(entries) if item.get("status") in ("current", "next")),
        -1,
    )
    if active_idx < 0:
        active_idx = next(
            (i for i, item in enumerate(entries) if item.get("status") == "allday"),
            -1,
        )
    if limit <= 0 or len(entries) <= limit:
        return list(entries), max(0, active_idx)

    if active_idx >= 0:
        start = min(active_idx, len(entries) - limit)
        sliced = entries[start : start + limit]
        return sliced, active_idx - start

    # 全部已结束时展示末尾 limit 条
    return entries[-limit:], 0


def _ci_get(d: dict[str, Any], *keys: str, default: Any = None) -> Any:
    for k in keys:
        if k in d:
            return d[k]
    lower = {str(k).lower(): v for k, v in d.items()}
    for k in keys:
        if k.lower() in lower:
            return lower[k.lower()]
    return default


def import_classisland_profile(
    data: dict[str, Any],
    *,
    base_config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """解析标准 ClassIsland Profile JSON（兼容 v1 StartSecond 与 v2 StartTime）。"""
    if not isinstance(data, dict):
        raise ValueError("Invalid ClassIsland profile JSON")

    base = normalize_schedule_config(base_config) if base_config else default_schedule_config()
    profile_name = str(_ci_get(data, "Name", default="") or "").strip() or "ClassIsland 课表"
    selected_group = str(_ci_get(data, "SelectedClassPlanGroupId", default="") or "").strip() or _DEFAULT_GROUP_GUID

    raw_subjects = _ci_get(data, "Subjects", default={}) or {}
    subjects: dict[str, dict[str, Any]] = {}
    if isinstance(raw_subjects, dict):
        for sid, sobj in raw_subjects.items():
            if not isinstance(sobj, dict):
                continue
            name = str(_ci_get(sobj, "Name", default="") or "").strip()
            if not name:
                continue
            initial = str(_ci_get(sobj, "Initial", default="") or "").strip() or name[0]
            teacher = str(_ci_get(sobj, "TeacherName", default="") or "").strip()
            is_outdoor = bool(_ci_get(sobj, "IsOutDoor", "IsOutdoor", default=False))
            subjects[str(sid)] = {
                "name": name,
                "initial": initial,
                "teacher": teacher,
                "is_outdoor": is_outdoor,
            }

    raw_layouts = _ci_get(data, "TimeLayouts", default={}) or {}
    time_layouts: dict[str, dict[str, Any]] = {}
    if isinstance(raw_layouts, dict):
        for lid, lobj in raw_layouts.items():
            if not isinstance(lobj, dict):
                continue
            if bool(_ci_get(lobj, "IsOverlay", default=False)):
                continue
            raw_items = _ci_get(lobj, "Layouts", default=[]) or []
            items: list[dict[str, Any]] = []
            for item in raw_items:
                if not isinstance(item, dict):
                    continue
                # v2 优先 StartTime / EndTime，v1 回退 StartSecond / EndSecond
                start_sec = parse_time_to_seconds(_ci_get(item, "StartTime", "StartSecond"))
                end_sec = parse_time_to_seconds(_ci_get(item, "EndTime", "EndSecond"))
                if start_sec is None:
                    continue
                if end_sec is None or end_sec < start_sec:
                    end_sec = start_sec
                try:
                    t_type = int(_ci_get(item, "TimeType", default=0))
                except (TypeError, ValueError):
                    t_type = 0
                default_cid = str(_ci_get(item, "DefaultClassId", default="") or "").strip()
                if not _is_valid_guid(default_cid):
                    default_cid = ""
                items.append(
                    {
                        "start": format_seconds_hhmm(start_sec),
                        "end": format_seconds_hhmm(end_sec),
                        "time_type": t_type if t_type in (0, 1, 2, 3) else 0,
                        "break_name": str(_ci_get(item, "BreakName", default="") or "").strip(),
                        "default_class_id": default_cid,
                        "is_hide_default": bool(_ci_get(item, "IsHideDefault", default=False)),
                    }
                )
            time_layouts[str(lid)] = {
                "name": str(_ci_get(lobj, "Name", default="") or "").strip() or "时间表",
                "items": items,
            }

    raw_plans = _ci_get(data, "ClassPlans", default={}) or {}
    class_plans: dict[str, dict[str, Any]] = {}
    max_div_total = 2
    if isinstance(raw_plans, dict):
        for pid, pobj in raw_plans.items():
            if not isinstance(pobj, dict):
                continue
            if bool(_ci_get(pobj, "IsOverlay", default=False)):
                continue
            tl_id = str(_ci_get(pobj, "TimeLayoutId", default="") or "").strip()
            if tl_id not in time_layouts:
                continue
            rule = _ci_get(pobj, "TimeRule", default={}) or {}
            try:
                wd = int(_ci_get(rule, "WeekDay", default=1)) % 7
            except (TypeError, ValueError):
                wd = 1
            try:
                w_total = max(1, min(4, int(_ci_get(rule, "WeekCountDivTotal", default=2))))
            except (TypeError, ValueError):
                w_total = 2
            try:
                w_div = max(0, min(w_total, int(_ci_get(rule, "WeekCountDiv", default=0))))
            except (TypeError, ValueError):
                w_div = 0
            max_div_total = max(max_div_total, w_total)
            assoc_group = str(_ci_get(pobj, "AssociatedGroup", default="") or "").strip() or _DEFAULT_GROUP_GUID
            is_enabled = bool(_ci_get(pobj, "IsEnabled", default=True))

            classes_out: list[dict[str, Any]] = []
            for ci in _ci_get(pobj, "Classes", default=[]) or []:
                if not isinstance(ci, dict):
                    continue
                sid = str(_ci_get(ci, "SubjectId", default="") or "").strip()
                if not _is_valid_guid(sid):
                    sid = ""
                classes_out.append(
                    {
                        "subject_id": sid,
                        "is_enabled": bool(_ci_get(ci, "IsEnabled", default=True)),
                        "is_changed": bool(_ci_get(ci, "IsChangedClass", default=False)),
                    }
                )

            class_plans[str(pid)] = {
                "name": str(_ci_get(pobj, "Name", default="") or "").strip() or "课表",
                "time_layout_id": tl_id,
                "week_day": wd,
                "week_count_div": w_div,
                "week_count_div_total": w_total,
                "is_enabled": is_enabled,
                "associated_group": assoc_group,
                "classes": classes_out,
            }

    if not time_layouts and not class_plans:
        raise ValueError("ClassIsland profile contains no valid TimeLayouts or ClassPlans")

    return normalize_schedule_config(
        {
            **base,
            "profile_name": profile_name,
            "week_cycle_total": max_div_total,
            "selected_group_id": selected_group,
            "subjects": subjects,
            "time_layouts": time_layouts,
            "class_plans": class_plans,
        }
    )


def export_classisland_profile(config: dict[str, Any]) -> dict[str, Any]:
    """将当前课表导出为标准 ClassIsland Profile JSON（同时写入 StartTime 与 StartSecond 兼容 v1/v2）。"""
    cfg = normalize_schedule_config(config)
    ci_subjects: dict[str, dict[str, Any]] = {}
    for sid, s in cfg["subjects"].items():
        ci_subjects[sid] = {
            "Name": s["name"],
            "Initial": s["initial"],
            "TeacherName": s["teacher"],
            "IsOutDoor": bool(s.get("is_outdoor", False)),
            "AttachedObjects": {},
        }

    ci_layouts: dict[str, dict[str, Any]] = {}
    for lid, tl in cfg["time_layouts"].items():
        layouts_arr = []
        for item in tl["items"]:
            s_sec = parse_time_to_seconds(item["start"]) or 0
            e_sec = parse_time_to_seconds(item["end"]) or s_sec
            s_hms = format_seconds_hhmmss(s_sec)
            e_hms = format_seconds_hhmmss(e_sec)
            layouts_arr.append(
                {
                    "StartTime": s_hms,
                    "EndTime": e_hms,
                    "StartSecond": f"2024-09-01T{s_hms}",
                    "EndSecond": f"2024-09-01T{e_hms}",
                    "TimeType": int(item["time_type"]),
                    "IsHideDefault": bool(item.get("is_hide_default", False)),
                    "DefaultClassId": item.get("default_class_id") or _EMPTY_GUID,
                    "BreakName": item.get("break_name") or "",
                    "AttachedObjects": {},
                }
            )
        ci_layouts[lid] = {
            "Name": tl["name"],
            "Layouts": layouts_arr,
            "IsOverlay": False,
            "AttachedObjects": {},
        }

    ci_plans: dict[str, dict[str, Any]] = {}
    for pid, cp in cfg["class_plans"].items():
        ci_plans[pid] = {
            "Name": cp["name"],
            "TimeLayoutId": cp["time_layout_id"],
            "TimeRule": {
                "WeekDay": int(cp["week_day"]),
                "WeekCountDiv": int(cp["week_count_div"]),
                "WeekCountDivTotal": int(cp["week_count_div_total"]),
            },
            "Classes": [
                {
                    "SubjectId": ci.get("subject_id") or _EMPTY_GUID,
                    "IsEnabled": bool(ci.get("is_enabled", True)),
                    "IsChangedClass": bool(ci.get("is_changed", False)),
                    "AttachedObjects": {},
                }
                for ci in cp["classes"]
            ],
            "IsEnabled": bool(cp.get("is_enabled", True)),
            "IsOverlay": False,
            "AssociatedGroup": cp.get("associated_group") or _DEFAULT_GROUP_GUID,
            "AttachedObjects": {},
        }

    group_id = cfg.get("selected_group_id") or _DEFAULT_GROUP_GUID
    return {
        "Name": cfg["profile_name"],
        "TimeLayouts": ci_layouts,
        "ClassPlans": ci_plans,
        "Subjects": ci_subjects,
        "ClassPlanGroups": {
            group_id: {
                "Name": "默认课表组",
                "IsGlobal": False,
            }
        },
        "SelectedClassPlanGroupId": group_id,
        "IsOverlayClassPlanEnabled": False,
    }


def _parse_simple_cses_yaml(text: str) -> dict[str, Any]:
    """轻量纯 Python CSES YAML 解析器（无 PyYAML 依赖时兜底）。"""
    result: dict[str, Any] = {"subjects": [], "schedules": []}
    section = ""
    current_subject: dict[str, Any] | None = None
    current_schedule: dict[str, Any] | None = None
    current_class: dict[str, Any] | None = None
    in_classes = False

    def _clean_val(v: str) -> str:
        s = v.strip()
        if len(s) >= 2 and s[0] == s[-1] and s[0] in ('"', "'"):
            return s[1:-1]
        return s

    for raw_line in text.splitlines():
        if not raw_line.strip() or raw_line.lstrip().startswith("#"):
            continue
        indent = len(raw_line) - len(raw_line.lstrip(" "))
        stripped = raw_line.strip()

        if indent == 0 and ":" in stripped:
            key, val = stripped.split(":", 1)
            k = key.strip()
            v = _clean_val(val)
            in_classes = False
            if k in ("subjects", "schedules"):
                section = k
            elif k == "version":
                result["version"] = v
            continue

        if section == "subjects":
            if stripped.startswith("- "):
                current_subject = {}
                result["subjects"].append(current_subject)
                rest = stripped[2:].strip()
                if ":" in rest:
                    k, v = rest.split(":", 1)
                    current_subject[k.strip()] = _clean_val(v)
            elif current_subject is not None and ":" in stripped:
                k, v = stripped.split(":", 1)
                current_subject[k.strip()] = _clean_val(v)
        elif section == "schedules":
            if indent <= 2 and stripped.startswith("- "):
                current_schedule = {"classes": []}
                result["schedules"].append(current_schedule)
                current_class = None
                in_classes = False
                rest = stripped[2:].strip()
                if ":" in rest:
                    k, v = rest.split(":", 1)
                    current_schedule[k.strip()] = _clean_val(v)
            elif current_schedule is not None:
                if stripped.startswith("classes:"):
                    in_classes = True
                    current_class = None
                elif in_classes and stripped.startswith("- "):
                    current_class = {}
                    current_schedule["classes"].append(current_class)
                    rest = stripped[2:].strip()
                    if ":" in rest:
                        k, v = rest.split(":", 1)
                        current_class[k.strip()] = _clean_val(v)
                elif in_classes and current_class is not None and indent >= 6 and ":" in stripped:
                    k, v = stripped.split(":", 1)
                    current_class[k.strip()] = _clean_val(v)
                elif ":" in stripped:
                    in_classes = False
                    k, v = stripped.split(":", 1)
                    current_schedule[k.strip()] = _clean_val(v)

    return result


def import_cses_schedule(
    data: dict[str, Any],
    *,
    profile_name: str = "CSES 课表",
    base_config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """将标准 CSES（Course Schedule Exchange Schema）转为 ClassIsland 兼容课表结构。"""
    if not isinstance(data, dict) or not isinstance(data.get("schedules"), list):
        raise ValueError("Invalid CSES schedule format")

    base = normalize_schedule_config(base_config) if base_config else default_schedule_config()
    subjects: dict[str, dict[str, Any]] = {}
    name_to_sid: dict[str, str] = {}

    def _ensure_subject(name: str, initial: str = "", teacher: str = "") -> str:
        clean = str(name or "").strip()
        if not clean:
            return ""
        if clean in name_to_sid:
            sid = name_to_sid[clean]
            if teacher and not subjects[sid]["teacher"]:
                subjects[sid]["teacher"] = teacher
            if initial and not subjects[sid]["initial"]:
                subjects[sid]["initial"] = initial
            return sid
        sid = _new_guid()
        name_to_sid[clean] = sid
        subjects[sid] = {
            "name": clean,
            "initial": str(initial or "").strip() or clean[0],
            "teacher": str(teacher or "").strip(),
            "is_outdoor": False,
        }
        return sid

    for subj in data.get("subjects") or []:
        if not isinstance(subj, dict):
            continue
        _ensure_subject(
            str(subj.get("name") or ""),
            str(subj.get("simplified_name") or ""),
            str(subj.get("teacher") or ""),
        )

    time_layouts: dict[str, dict[str, Any]] = {}
    sig_to_lid: dict[tuple[tuple[str, str], ...], str] = {}
    class_plans: dict[str, dict[str, Any]] = {}

    for sched in data.get("schedules") or []:
        if not isinstance(sched, dict):
            continue
        raw_classes = sched.get("classes") or []
        if not isinstance(raw_classes, list) or not raw_classes:
            continue

        pairs: list[tuple[str, str, str]] = []
        for cls in raw_classes:
            if not isinstance(cls, dict):
                continue
            s_sec = parse_time_to_seconds(cls.get("start_time"))
            e_sec = parse_time_to_seconds(cls.get("end_time"))
            if s_sec is None:
                continue
            if e_sec is None or e_sec < s_sec:
                e_sec = min(86399, s_sec + 45 * 60)
            subj_name = str(cls.get("subject") or "").strip()
            sid = _ensure_subject(subj_name)
            pairs.append((format_seconds_hhmm(s_sec), format_seconds_hhmm(e_sec), sid))

        if not pairs:
            continue

        sig = tuple((s, e) for s, e, _ in pairs)
        if sig in sig_to_lid:
            lid = sig_to_lid[sig]
        else:
            lid = _new_guid()
            sig_to_lid[sig] = lid
            time_layouts[lid] = {
                "name": str(sched.get("name") or "").strip() or f"作息 {len(time_layouts) + 1}",
                "items": [
                    {
                        "start": s,
                        "end": e,
                        "time_type": 0,
                        "break_name": "",
                        "default_class_id": "",
                        "is_hide_default": False,
                    }
                    for s, e, _ in pairs
                ],
            }

        # CSES enable_day: 1=周一..7=周日 -> ClassIsland WeekDay: 0=周日, 1=周一..6=周六
        try:
            enable_day = int(sched.get("enable_day", 1))
        except (TypeError, ValueError):
            enable_day = 1
        ci_wd = 0 if enable_day == 7 else max(0, min(6, enable_day))

        weeks_raw = str(sched.get("weeks") or "all").strip().lower()
        if weeks_raw == "odd":
            w_div = 1
        elif weeks_raw == "even":
            w_div = 2
        else:
            w_div = 0

        pid = _new_guid()
        class_plans[pid] = {
            "name": str(sched.get("name") or "").strip() or f"课表 {len(class_plans) + 1}",
            "time_layout_id": lid,
            "week_day": ci_wd,
            "week_count_div": w_div,
            "week_count_div_total": 2,
            "is_enabled": True,
            "associated_group": _DEFAULT_GROUP_GUID,
            "classes": [{"subject_id": sid, "is_enabled": True, "is_changed": False} for _, _, sid in pairs],
        }

    if not class_plans:
        raise ValueError("CSES file contains no valid schedules")

    return normalize_schedule_config(
        {
            **base,
            "schedule_format": "cses",
            "profile_name": profile_name,
            "week_cycle_total": 2,
            "selected_group_id": _DEFAULT_GROUP_GUID,
            "subjects": subjects,
            "time_layouts": time_layouts,
            "class_plans": class_plans,
        }
    )


def _yaml_scalar(value: Any) -> str:
    """将标量值安全格式化为 CSES YAML 字符串（零第三方依赖）。"""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    text = str(value or "")
    if text == "":
        return '""'
    needs_quote = (
        text.strip() != text
        or any(ch in text for ch in (":", "#", "\n", "\r", '"', "'", "[", "]", "{", "}", ",", "&", "*", "!", "|", ">", "%", "@", "`"))
        or text.lower() in ("true", "false", "null", "yes", "no", "on", "off")
    )
    if needs_quote:
        escaped = text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
        return f'"{escaped}"'
    return text


def export_cses_schedule(config: dict[str, Any]) -> dict[str, Any]:
    """将当前课表导出为标准 CSES（Course/Class Schedule Exchange Schema v1）字典结构。"""
    cfg = normalize_schedule_config(config)
    subjects_map = cfg["subjects"]
    time_layouts = cfg["time_layouts"]
    class_plans = cfg["class_plans"]

    cses_subjects: list[dict[str, Any]] = []
    seen_names: set[str] = set()
    for subj in subjects_map.values():
        name = str(subj.get("name") or "").strip()
        if not name or name in seen_names:
            continue
        seen_names.add(name)
        entry: dict[str, Any] = {"name": name}
        initial = str(subj.get("initial") or "").strip()
        if initial:
            entry["simplified_name"] = initial
        teacher = str(subj.get("teacher") or "").strip()
        if teacher:
            entry["teacher"] = teacher
        cses_subjects.append(entry)

    cses_schedules: list[dict[str, Any]] = []
    for plan in class_plans.values():
        if not plan.get("is_enabled", True):
            continue
        layout = time_layouts.get(plan.get("time_layout_id", ""))
        if not layout:
            continue
        lesson_slots = [item for item in layout.get("items", []) if item.get("time_type", 0) == 0]
        plan_classes = plan.get("classes", [])
        classes_out: list[dict[str, Any]] = []
        for idx, slot in enumerate(lesson_slots):
            if idx >= len(plan_classes):
                break
            cls = plan_classes[idx]
            if not cls.get("is_enabled", True):
                continue
            sid = str(cls.get("subject_id") or "")
            subj = subjects_map.get(sid)
            if not subj:
                continue
            start_hhmm = str(slot.get("start") or "08:00")
            end_hhmm = str(slot.get("end") or "08:45")
            start_str = start_hhmm if len(start_hhmm) >= 8 else f"{start_hhmm}:00"
            end_str = end_hhmm if len(end_hhmm) >= 8 else f"{end_hhmm}:00"
            classes_out.append(
                {
                    "subject": str(subj.get("name") or ""),
                    "start_time": start_str,
                    "end_time": end_str,
                }
            )
        if not classes_out:
            continue

        # 内部 week_day (0=周日, 1=周一..6=周六) -> CSES enable_day (1=周一..7=周日)
        ci_wd = int(plan.get("week_day", 1))
        enable_day = 7 if ci_wd == 0 else max(1, min(6, ci_wd))

        w_div = int(plan.get("week_count_div", 0))
        if w_div == 1:
            weeks = "odd"
        elif w_div == 2:
            weeks = "even"
        else:
            weeks = "all"

        cses_schedules.append(
            {
                "name": str(plan.get("name") or f"课表 {len(cses_schedules) + 1}"),
                "enable_day": enable_day,
                "weeks": weeks,
                "classes": classes_out,
            }
        )

    return {
        "version": 1,
        "subjects": cses_subjects,
        "schedules": cses_schedules,
    }


def dump_cses_yaml(cses: dict[str, Any]) -> str:
    """将标准 CSES 字典序列化为标准 .yaml 文本（与 SmartTeachCN / CSES-org 规范兼容）。"""
    lines: list[str] = [f"version: {int(cses.get('version', 1))}"]
    lines.append("subjects:")
    subjects = cses.get("subjects") or []
    if not subjects:
        lines[-1] = "subjects: []"
    else:
        for subj in subjects:
            lines.append(f"  - name: {_yaml_scalar(subj.get('name', ''))}")
            if subj.get("simplified_name"):
                lines.append(f"    simplified_name: {_yaml_scalar(subj['simplified_name'])}")
            if subj.get("teacher"):
                lines.append(f"    teacher: {_yaml_scalar(subj['teacher'])}")
            if subj.get("room"):
                lines.append(f"    room: {_yaml_scalar(subj['room'])}")

    lines.append("schedules:")
    schedules = cses.get("schedules") or []
    if not schedules:
        lines[-1] = "schedules: []"
    else:
        for sched in schedules:
            lines.append(f"  - name: {_yaml_scalar(sched.get('name', ''))}")
            lines.append(f"    enable_day: {int(sched.get('enable_day', 1))}")
            lines.append(f"    weeks: {_yaml_scalar(sched.get('weeks', 'all'))}")
            classes = sched.get("classes") or []
            if not classes:
                lines.append("    classes: []")
            else:
                lines.append("    classes:")
                for cls in classes:
                    lines.append(f"      - subject: {_yaml_scalar(cls.get('subject', ''))}")
                    lines.append(f"        start_time: {_yaml_scalar(cls.get('start_time', '08:00:00'))}")
                    lines.append(f"        end_time: {_yaml_scalar(cls.get('end_time', '08:45:00'))}")

    return "\n".join(lines) + "\n"


def import_ics_file(
    file_path: str | Path,
    *,
    base_config: dict[str, Any] | None = None,
    local_tz: Any = None,
) -> tuple[dict[str, Any], int]:
    """导入标准 iCalendar (.ics) 日历文件，返回 (合并后的配置, 导入事件条数)。"""
    p = Path(file_path)
    raw = p.read_bytes()
    try:
        raw_text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raw_text = raw.decode("gb18030", errors="replace")
    events = parse_ics_text(raw_text, source=p.name, local_tz=local_tz)
    if not events:
        raise ValueError("No valid VEVENT entries found in .ics file")
    return merge_calendar_events(base_config, events, replace_source=p.name)


def import_ics_url(
    url: str,
    *,
    base_config: dict[str, Any] | None = None,
    timeout: float = 10.0,
    local_tz: Any = None,
) -> tuple[dict[str, Any], int]:
    """从网络 iCalendar (.ics / webcal://) 订阅地址拉取并合并日程。"""
    clean_url = str(url or "").strip()
    raw_text = fetch_ics_url(clean_url, timeout=timeout)
    events = parse_ics_text(raw_text, source=clean_url, local_tz=local_tz)
    if not events:
        raise ValueError("No valid VEVENT entries found in calendar URL")
    updated, count = merge_calendar_events(base_config, events, replace_source=clean_url)
    updated["calendar_url"] = clean_url
    return normalize_schedule_config(updated), count


def import_schedule_file(
    file_path: str | Path,
    *,
    base_config: dict[str, Any] | None = None,
    local_tz: Any = None,
) -> tuple[dict[str, Any], str]:
    """自动识别并导入 ClassIsland Profile JSON、CSES (JSON/YAML) 或 iCalendar (.ics) 文件，返回 (规范化配置, 格式名)。"""
    p = Path(file_path)
    raw_bytes = p.read_bytes()
    try:
        raw_text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        raw_text = raw_bytes.decode("gb18030", errors="replace")
    suffix = p.suffix.lower()

    if suffix == ".ics" or "BEGIN:VCALENDAR" in raw_text[:2048].upper() or "BEGIN:VEVENT" in raw_text[:2048].upper():
        events = parse_ics_text(raw_text, source=p.name, local_tz=local_tz)
        if not events:
            raise ValueError("No valid VEVENT entries found in .ics file")
        cfg, count = merge_calendar_events(base_config, events, replace_source=p.name)
        return cfg, f"iCalendar ({count})"

    parsed: Any = None
    if suffix in (".yaml", ".yml"):
        try:
            import yaml  # type: ignore[import-not-found]

            parsed = yaml.safe_load(raw_text)
        except ImportError:
            parsed = _parse_simple_cses_yaml(raw_text)
    else:
        try:
            parsed = json.loads(raw_text)
        except json.JSONDecodeError:
            # 允许扩展名非 .yaml 但内容是 CSES YAML 的文件
            parsed = _parse_simple_cses_yaml(raw_text)

    if not isinstance(parsed, dict):
        raise ValueError("Unsupported schedule file root structure")

    if "ClassPlans" in parsed or "TimeLayouts" in parsed:
        cfg = import_classisland_profile(parsed, base_config=base_config)
        if cfg["profile_name"] == "ClassIsland 课表" and p.stem:
            cfg["profile_name"] = p.stem
        return cfg, "ClassIsland"

    if "schedules" in parsed:
        return import_cses_schedule(parsed, profile_name=p.stem or "CSES 课表", base_config=base_config), "CSES"

    # 兼容直接导入已保存的 DeskDrawer schedule config.json
    if "class_plans" in parsed and "time_layouts" in parsed:
        return normalize_schedule_config(parsed), "DeskDrawer"

    raise ValueError("Unrecognized timetable format (expected ClassIsland JSON, CSES JSON/YAML, or iCalendar .ics)")


def select_class_plan(
    config: dict[str, Any],
    week_day: int,
    week_div: int,
) -> tuple[str, dict[str, Any]] | None:
    """按星期与单双/多周轮换规则挑选当前最匹配的 ClassPlan。"""
    cfg = normalize_schedule_config(config)
    selected_group = cfg.get("selected_group_id") or _DEFAULT_GROUP_GUID
    candidates: list[tuple[int, str, dict[str, Any]]] = []

    for pid, plan in cfg["class_plans"].items():
        if not plan.get("is_enabled", True):
            continue
        if int(plan.get("week_day", -1)) != int(week_day):
            continue
        p_total = max(1, int(plan.get("week_count_div_total", cfg["week_cycle_total"])))
        p_div = int(plan.get("week_count_div", 0))
        effective_div = ((max(1, week_div) - 1) % p_total) + 1
        if p_div != 0 and p_div != effective_div:
            continue

        # 评分优先级：精确匹配周次 > 通用每周；当前课表组 > 默认组 > 其他组
        score = 0
        if p_div == effective_div and p_div != 0:
            score += 20
        elif p_div == 0:
            score += 10
        assoc = str(plan.get("associated_group") or _DEFAULT_GROUP_GUID)
        if assoc == selected_group:
            score += 5
        elif assoc == _DEFAULT_GROUP_GUID:
            score += 2
        candidates.append((score, pid, plan))

    if not candidates:
        return None
    candidates.sort(key=lambda row: row[0], reverse=True)
    return candidates[0][1], candidates[0][2]


def resolve_day_schedule(
    config: dict[str, Any],
    now_dt: datetime,
    *,
    override_weekday: int | None = None,
    override_week_div: int | None = None,
) -> tuple[str, int, list[ScheduleEntryView]]:
    """计算指定时刻的今日课程与日历日程实时状态，返回 (课表名称, 当前教学周数, 合并条目列表)。"""
    cfg = normalize_schedule_config(config)
    today_date = now_dt.date()
    week_num = compute_week_number(today_date, cfg["semester_start"])
    cycle_total = max(1, int(cfg["week_cycle_total"]))
    week_div = override_week_div if override_week_div is not None else (((week_num - 1) % cycle_total) + 1)
    week_day = override_weekday if override_weekday is not None else python_weekday_to_ci(now_dt.weekday())

    plan_name = ""
    raw_rows: list[tuple[int, int, str, str, str, bool, bool, bool]] = []
    all_day_entries: list[ScheduleEntryView] = []

    matched = select_class_plan(cfg, week_day, week_div)
    if matched is not None:
        _pid, plan = matched
        plan_name = str(plan.get("name") or "")
        tl = cfg["time_layouts"].get(plan["time_layout_id"])
        if tl:
            subjects = cfg["subjects"]
            classes = plan.get("classes") or []
            show_breaks = bool(cfg.get("show_breaks", False))
            class_idx = 0
            for item in tl.get("items") or []:
                t_type = int(item.get("time_type", 0))
                s_sec = parse_time_to_seconds(item.get("start"))
                e_sec = parse_time_to_seconds(item.get("end"))
                if s_sec is None or e_sec is None:
                    continue
                if t_type == 0:
                    cinfo = classes[class_idx] if class_idx < len(classes) else None
                    class_idx += 1
                    if cinfo is not None and not cinfo.get("is_enabled", True):
                        continue
                    sid = str((cinfo or {}).get("subject_id") or "").strip()
                    if not sid:
                        sid = str(item.get("default_class_id") or "").strip()
                    if not sid or sid not in subjects:
                        if item.get("is_hide_default", False):
                            continue
                        continue
                    subj = subjects[sid]
                    raw_rows.append(
                        (
                            s_sec,
                            e_sec,
                            subj["name"],
                            subj["initial"],
                            subj.get("teacher", ""),
                            False,
                            bool(subj.get("is_outdoor", False)),
                            False,
                        )
                    )
                elif t_type == 1 and show_breaks:
                    bname = str(item.get("break_name") or "").strip() or "课间休息"
                    raw_rows.append((s_sec, e_sec, bname, "休", "", True, False, False))

    # 合并命中的日历日程（.ics 导入与手动添加的指定日期/重复日程）
    if bool(cfg.get("show_calendar_events", True)):
        for ev in cfg.get("calendar_events") or []:
            if not calendar_event_matches_date(ev, today_date):
                continue
            title = str(ev.get("title") or "").strip()
            if not title:
                continue
            loc = str(ev.get("location") or "").strip()
            if ev.get("all_day"):
                all_day_entries.append(
                    ScheduleEntryView(
                        start="",
                        end="",
                        subject=title,
                        initial=title[0],
                        teacher=loc,
                        is_break=False,
                        is_outdoor=False,
                        status="allday",
                        progress=0.0,
                        remaining_min=0,
                        starts_in_min=0,
                        is_calendar=True,
                        is_all_day=True,
                    )
                )
            else:
                s_sec = parse_time_to_seconds(ev.get("start"))
                e_sec = parse_time_to_seconds(ev.get("end"))
                if s_sec is None:
                    continue
                if e_sec is None or e_sec <= s_sec:
                    e_sec = min(86399, s_sec + 3600)
                raw_rows.append((s_sec, e_sec, title, title[0], loc, False, False, True))

    if not raw_rows and not all_day_entries:
        return plan_name, week_num, []

    raw_rows.sort(key=lambda r: (r[0], r[1]))
    now_sec = now_dt.hour * 3600 + now_dt.minute * 60 + now_dt.second

    # 计算定时条目的状态（current / next / upcoming / done）
    entries: list[ScheduleEntryView] = list(all_day_entries)
    next_assigned = False
    for s_sec, e_sec, name, initial, teacher, is_break, is_outdoor, is_calendar in raw_rows:
        if s_sec <= now_sec < e_sec:
            status = "current"
            span = max(1, e_sec - s_sec)
            progress = max(0.0, min(1.0, (now_sec - s_sec) / float(span)))
            remaining_min = max(1, (e_sec - now_sec + 59) // 60)
            starts_in_min = 0
        elif now_sec < s_sec:
            if not next_assigned and not is_break:
                status = "next"
                next_assigned = True
            else:
                status = "upcoming"
            progress = 0.0
            remaining_min = 0
            starts_in_min = max(1, (s_sec - now_sec + 59) // 60)
        else:
            status = "done"
            progress = 1.0
            remaining_min = 0
            starts_in_min = 0

        entries.append(
            ScheduleEntryView(
                start=format_seconds_hhmm(s_sec),
                end=format_seconds_hhmm(e_sec),
                subject=name,
                initial=initial,
                teacher=teacher,
                is_break=is_break,
                is_outdoor=is_outdoor,
                status=status,
                progress=progress,
                remaining_min=remaining_min,
                starts_in_min=starts_in_min,
                is_calendar=is_calendar,
                is_all_day=False,
            )
        )

    return plan_name, week_num, entries


def get_day_plan_entries(
    config: dict[str, Any],
    week_day: int,
    week_div: int = 0,
) -> list[dict[str, Any]]:
    """提取指定（星期、周次）的可编辑课程列表，供总控设置页直接增删改。"""
    cfg = normalize_schedule_config(config)
    selected_group = cfg.get("selected_group_id") or _DEFAULT_GROUP_GUID
    chosen_plan: dict[str, Any] | None = None
    best_score = -1

    for plan in cfg["class_plans"].values():
        if int(plan.get("week_day", -1)) != int(week_day):
            continue
        if int(plan.get("week_count_div", 0)) != int(week_div):
            continue
        score = 2 if str(plan.get("associated_group") or "") == selected_group else 1
        if score > best_score:
            best_score = score
            chosen_plan = plan

    if chosen_plan is None:
        return []
    tl = cfg["time_layouts"].get(chosen_plan["time_layout_id"])
    if not tl:
        return []

    subjects = cfg["subjects"]
    classes = chosen_plan.get("classes") or []
    rows: list[dict[str, Any]] = []
    class_idx = 0
    for item in tl.get("items") or []:
        if int(item.get("time_type", 0)) != 0:
            continue
        cinfo = classes[class_idx] if class_idx < len(classes) else None
        class_idx += 1
        sid = str((cinfo or {}).get("subject_id") or "").strip() or str(item.get("default_class_id") or "").strip()
        subj = subjects.get(sid, {})
        rows.append(
            {
                "start": item["start"],
                "end": item["end"],
                "subject": str(subj.get("name") or ""),
                "teacher": str(subj.get("teacher") or ""),
            }
        )
    return rows


def update_day_plan_entries(
    config: dict[str, Any],
    week_day: int,
    week_div: int,
    entries: list[dict[str, Any]],
    *,
    day_label: str = "",
) -> dict[str, Any]:
    """将总控设置页编辑后的某天课程写回 ClassIsland 兼容结构（支持新建独立作息或更新已有课表）。"""
    cfg = normalize_schedule_config(config)
    subjects = {k: dict(v) for k, v in cfg["subjects"].items()}
    time_layouts = {
        k: {"name": v["name"], "items": [dict(it) for it in v["items"]]}
        for k, v in cfg["time_layouts"].items()
    }
    class_plans = {
        k: {**v, "classes": [dict(c) for c in v["classes"]]}
        for k, v in cfg["class_plans"].items()
    }

    selected_group = cfg.get("selected_group_id") or _DEFAULT_GROUP_GUID
    name_to_sid = {v["name"]: k for k, v in subjects.items()}

    # 查找或新建对应的 ClassPlan
    target_pid = ""
    for pid, plan in class_plans.items():
        if int(plan["week_day"]) == int(week_day) and int(plan["week_count_div"]) == int(week_div):
            target_pid = pid
            if str(plan.get("associated_group") or "") == selected_group:
                break

    if not entries:
        if target_pid:
            class_plans.pop(target_pid, None)
        return normalize_schedule_config(
            {**cfg, "subjects": subjects, "time_layouts": time_layouts, "class_plans": class_plans}
        )

    # 准备时间点与课程列表
    new_items: list[dict[str, Any]] = []
    new_classes: list[dict[str, Any]] = []
    for row in entries:
        start = normalize_hhmm(str(row.get("start") or "08:00"), "08:00")
        end = normalize_hhmm(str(row.get("end") or "08:45"), "08:45")
        subj_name = str(row.get("subject") or "").strip() or "课程"
        teacher = str(row.get("teacher") or "").strip()
        if subj_name in name_to_sid:
            sid = name_to_sid[subj_name]
            if teacher:
                subjects[sid]["teacher"] = teacher
        else:
            sid = _new_guid()
            name_to_sid[subj_name] = sid
            subjects[sid] = {
                "name": subj_name,
                "initial": subj_name[0],
                "teacher": teacher,
                "is_outdoor": False,
            }
        new_items.append(
            {
                "start": start,
                "end": end,
                "time_type": 0,
                "break_name": "",
                "default_class_id": "",
                "is_hide_default": False,
            }
        )
        new_classes.append({"subject_id": sid, "is_enabled": True, "is_changed": False})

    # 若原时间表仅被当前课表独占，则原地更新（保留原课间条目若时间点一致？简单清晰：独立复制一份避免影响其他天）
    if target_pid:
        old_lid = class_plans[target_pid]["time_layout_id"]
        shared_count = sum(1 for p in class_plans.values() if p["time_layout_id"] == old_lid)
        if shared_count <= 1 and old_lid in time_layouts:
            lid = old_lid
            time_layouts[lid]["items"] = new_items
        else:
            lid = _new_guid()
            time_layouts[lid] = {"name": f"{day_label or '自定义'}作息", "items": new_items}
            class_plans[target_pid]["time_layout_id"] = lid
        class_plans[target_pid]["classes"] = new_classes
    else:
        lid = _new_guid()
        time_layouts[lid] = {"name": f"{day_label or '自定义'}作息", "items": new_items}
        pid = _new_guid()
        class_plans[pid] = {
            "name": day_label or f"周{week_day}课表",
            "time_layout_id": lid,
            "week_day": int(week_day) % 7,
            "week_count_div": int(week_div),
            "week_count_div_total": int(cfg["week_cycle_total"]),
            "is_enabled": True,
            "associated_group": selected_group,
            "classes": new_classes,
        }

    return normalize_schedule_config(
        {**cfg, "subjects": subjects, "time_layouts": time_layouts, "class_plans": class_plans}
    )
