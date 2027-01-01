"""纯 Python RFC 5545 iCalendar (.ics) 解析器、RRULE 重复规则匹配与网络日历订阅拉取。

兼容 Apple 日历、Google 日历、Outlook / Windows 日历、飞书、钉钉、WakeUp 等导出的标准 .ics 文件。
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone, tzinfo
import re
from typing import Any
from urllib.request import Request, urlopen
import uuid

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover
    ZoneInfo = None  # type: ignore[assignment]

_USER_AGENT = "DeskDrawer/0.2 (Schedule Calendar ICS)"

_WEEKDAY_MAP: dict[str, int] = {
    "MO": 0,
    "TU": 1,
    "WE": 2,
    "TH": 3,
    "FR": 4,
    "SA": 5,
    "SU": 6,
}

# 常见 Windows / Outlook TZID 名称到 IANA 时区映射
_WINDOWS_TZ_ALIASES: dict[str, str] = {
    "china standard time": "Asia/Shanghai",
    "taipei standard time": "Asia/Taipei",
    "tokyo standard time": "Asia/Tokyo",
    "korea standard time": "Asia/Seoul",
    "singapore standard time": "Asia/Singapore",
    "utc": "UTC",
    "gmt standard time": "Europe/London",
    "eastern standard time": "America/New_York",
    "pacific standard time": "America/Los_Angeles",
    "central standard time": "America/Chicago",
}

_DURATION_RE = re.compile(
    r"^(?P<sign>[+-])?P(?:(?P<weeks>\d+)W)?(?:(?P<days>\d+)D)?"
    r"(?:T(?:(?P<hours>\d+)H)?(?:(?P<minutes>\d+)M)?(?:(?P<seconds>\d+)S)?)?$",
    re.IGNORECASE,
)


def _unescape_ics_text(raw: str) -> str:
    text = str(raw or "")
    text = text.replace("\\n", " ").replace("\\N", " ")
    text = text.replace("\\,", ",").replace("\\;", ";").replace("\\\\", "\\")
    return " ".join(text.split()).strip()


def _unfold_ics_lines(raw_text: str) -> list[str]:
    """按 RFC 5545 §3.1 展开以空格或制表符开头的续行。"""
    cleaned = raw_text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    out: list[str] = []
    for line in cleaned.split("\n"):
        if not line:
            continue
        if line[0] in (" ", "\t") and out:
            out[-1] += line[1:]
        else:
            out.append(line)
    return out


def _split_prop_line(line: str) -> tuple[str, dict[str, str], str] | None:
    """拆分 NAME;PARAM=VAL:VALUE 行（尊重参数中的双引号）。"""
    in_quotes = False
    colon_idx = -1
    for i, ch in enumerate(line):
        if ch == '"':
            in_quotes = not in_quotes
        elif ch == ":" and not in_quotes:
            colon_idx = i
            break
    if colon_idx <= 0:
        return None
    head = line[:colon_idx]
    value = line[colon_idx + 1 :]
    parts = head.split(";")
    name = parts[0].strip().upper()
    params: dict[str, str] = {}
    for part in parts[1:]:
        if "=" in part:
            pk, pv = part.split("=", 1)
            params[pk.strip().upper()] = pv.strip().strip('"')
    return name, params, value.strip()


def _resolve_tz(tzid: str) -> tzinfo | None:
    clean = str(tzid or "").strip().strip('"')
    if not clean:
        return None
    if clean.upper() in ("UTC", "GMT", "Z"):
        return timezone.utc
    mapped = _WINDOWS_TZ_ALIASES.get(clean.lower(), clean)
    if ZoneInfo is not None:
        try:
            return ZoneInfo(mapped)
        except Exception:
            pass
    # 常见东八区/东九区兜底（Windows 未安装 tzdata 时仍能正确换算）
    low = mapped.lower()
    if any(k in low for k in ("shanghai", "beijing", "chongqing", "hong_kong", "taipei", "singapore", "china")):
        return timezone(timedelta(hours=8))
    if any(k in low for k in ("tokyo", "seoul", "japan", "korea")):
        return timezone(timedelta(hours=9))
    return None


def _parse_ics_datetime(
    value: str,
    params: dict[str, str],
    local_tz: tzinfo,
) -> tuple[datetime | None, bool]:
    """解析 DTSTART/DTEND 为 (本地 datetime, 是否全天)。"""
    raw = str(value or "").strip()
    if not raw:
        return None, False

    val_type = str(params.get("VALUE") or "").upper()
    digits = re.sub(r"[^0-9TZ]", "", raw.upper())

    # 纯日期（全天事件）：YYYYMMDD
    if val_type == "DATE" or (len(digits) == 8 and "T" not in digits):
        try:
            d = date(int(digits[0:4]), int(digits[4:6]), int(digits[6:8]))
            return datetime(d.year, d.month, d.day, 0, 0, 0, tzinfo=local_tz), True
        except ValueError:
            return None, False

    # 日期时间：YYYYMMDDTHHMMSS[Z]
    is_utc = digits.endswith("Z")
    core = digits[:-1] if is_utc else digits
    if "T" not in core:
        return None, False
    d_part, t_part = core.split("T", 1)
    if len(d_part) != 8 or len(t_part) < 4:
        return None, False
    try:
        y, mo, da = int(d_part[0:4]), int(d_part[4:6]), int(d_part[6:8])
        hh, mm = int(t_part[0:2]), int(t_part[2:4])
        ss = int(t_part[4:6]) if len(t_part) >= 6 else 0
    except ValueError:
        return None, False

    try:
        if is_utc:
            dt = datetime(y, mo, da, hh, mm, ss, tzinfo=timezone.utc).astimezone(local_tz)
        else:
            src_tz = _resolve_tz(params.get("TZID", ""))
            if src_tz is not None:
                dt = datetime(y, mo, da, hh, mm, ss, tzinfo=src_tz).astimezone(local_tz)
            else:
                dt = datetime(y, mo, da, hh, mm, ss, tzinfo=local_tz)
        return dt, False
    except ValueError:
        return None, False


def _parse_ics_duration(raw: str) -> timedelta | None:
    m = _DURATION_RE.match(str(raw or "").strip())
    if not m:
        return None
    sign = -1 if m.group("sign") == "-" else 1
    weeks = int(m.group("weeks") or 0)
    days = int(m.group("days") or 0)
    hours = int(m.group("hours") or 0)
    minutes = int(m.group("minutes") or 0)
    seconds = int(m.group("seconds") or 0)
    delta = timedelta(weeks=weeks, days=days, hours=hours, minutes=minutes, seconds=seconds)
    return delta * sign


def normalize_calendar_event(raw: dict[str, Any] | None) -> dict[str, Any] | None:
    """规范化单条日历日程条目，字段非法时返回 None。"""
    if not isinstance(raw, dict):
        return None
    title = str(raw.get("title") or "").strip()
    if not title:
        return None
    start_iso = str(raw.get("date") or "").strip()
    try:
        start_d = date.fromisoformat(start_iso)
    except ValueError:
        return None
    end_iso = str(raw.get("end_date") or start_iso).strip()
    try:
        end_d = date.fromisoformat(end_iso)
        if end_d < start_d:
            end_d = start_d
    except ValueError:
        end_d = start_d

    all_day = bool(raw.get("all_day", False))
    start_hm = ""
    end_hm = ""
    if not all_day:
        start_hm = _normalize_hm(str(raw.get("start") or "09:00"), "09:00")
        end_hm = _normalize_hm(str(raw.get("end") or ""), "")
        if not end_hm:
            hh, mm = map(int, start_hm.split(":"))
            end_min = min(23 * 60 + 59, hh * 60 + mm + 60)
            end_hm = f"{end_min // 60:02d}:{end_min % 60:02d}"

    exdates_raw = raw.get("exdates")
    exdates: list[str] = []
    if isinstance(exdates_raw, list):
        for item in exdates_raw:
            s = str(item or "").strip()
            try:
                date.fromisoformat(s)
                if s not in exdates:
                    exdates.append(s)
            except ValueError:
                continue

    ev_id = str(raw.get("id") or "").strip() or str(uuid.uuid4())
    return {
        "id": ev_id,
        "title": title,
        "date": start_d.isoformat(),
        "end_date": end_d.isoformat(),
        "all_day": all_day,
        "start": start_hm,
        "end": end_hm,
        "location": str(raw.get("location") or "").strip(),
        "rrule": str(raw.get("rrule") or "").strip().upper(),
        "exdates": exdates,
        "source": str(raw.get("source") or "").strip(),
    }


def _normalize_hm(raw: str, fallback: str) -> str:
    m = re.search(r"(\d{1,2}):(\d{2})", str(raw or ""))
    if not m:
        return fallback
    hh = max(0, min(23, int(m.group(1))))
    mm = max(0, min(59, int(m.group(2))))
    return f"{hh:02d}:{mm:02d}"


def parse_ics_text(
    raw_text: str,
    *,
    source: str = "",
    local_tz: tzinfo | None = None,
) -> list[dict[str, Any]]:
    """解析 iCalendar (.ics) 文本为标准化日历日程列表。"""
    tz = local_tz or datetime.now().astimezone().tzinfo or timezone.utc
    lines = _unfold_ics_lines(raw_text)
    events: list[dict[str, Any]] = []

    in_event = False
    alarm_depth = 0
    cur: dict[str, Any] = {}

    for line in lines:
        upper = line.strip().upper()
        if upper == "BEGIN:VEVENT":
            in_event = True
            alarm_depth = 0
            cur = {"exdates": []}
            continue
        if upper == "END:VEVENT":
            if in_event:
                ev = _finalize_vevent(cur, source=source, local_tz=tz)
                if ev is not None:
                    events.append(ev)
            in_event = False
            alarm_depth = 0
            cur = {}
            continue
        if not in_event:
            continue
        if upper.startswith("BEGIN:"):
            alarm_depth += 1
            continue
        if upper.startswith("END:"):
            alarm_depth = max(0, alarm_depth - 1)
            continue
        if alarm_depth > 0:
            continue

        parsed = _split_prop_line(line)
        if parsed is None:
            continue
        name, params, val = parsed
        if name == "SUMMARY":
            cur["summary"] = _unescape_ics_text(val)
        elif name == "LOCATION":
            cur["location"] = _unescape_ics_text(val)
        elif name == "UID":
            cur["uid"] = val
        elif name == "STATUS":
            cur["status"] = val.upper()
        elif name == "RRULE":
            cur["rrule"] = val.upper()
        elif name == "DTSTART":
            cur["dtstart"] = (val, params)
        elif name == "DTEND":
            cur["dtend"] = (val, params)
        elif name == "DURATION":
            cur["duration"] = val
        elif name == "EXDATE":
            for token in val.split(","):
                dt_ex, _ = _parse_ics_datetime(token.strip(), params, tz)
                if dt_ex is not None:
                    cur["exdates"].append(dt_ex.date().isoformat())

    return events


def _finalize_vevent(cur: dict[str, Any], *, source: str, local_tz: tzinfo) -> dict[str, Any] | None:
    if cur.get("status") == "CANCELLED":
        return None
    title = str(cur.get("summary") or "").strip()
    if not title or "dtstart" not in cur:
        return None

    start_val, start_params = cur["dtstart"]
    start_dt, all_day = _parse_ics_datetime(start_val, start_params, local_tz)
    if start_dt is None:
        return None

    end_dt: datetime | None = None
    if "dtend" in cur:
        end_val, end_params = cur["dtend"]
        end_dt, _ = _parse_ics_datetime(end_val, end_params, local_tz)
    elif "duration" in cur:
        dur = _parse_ics_duration(cur["duration"])
        if dur is not None:
            end_dt = start_dt + dur

    if all_day:
        start_d = start_dt.date()
        if end_dt is not None:
            # RFC 5545 全天事件的 DTEND 为开区间（例如 1 天事件结束在次日 00:00）
            inclusive_end = end_dt.date() - timedelta(days=1)
            end_d = max(start_d, inclusive_end)
        else:
            end_d = start_d
        raw_ev = {
            "id": str(cur.get("uid") or "").strip() or f"{start_d.isoformat()}:{title}",
            "title": title,
            "date": start_d.isoformat(),
            "end_date": end_d.isoformat(),
            "all_day": True,
            "start": "",
            "end": "",
            "location": str(cur.get("location") or "").strip(),
            "rrule": str(cur.get("rrule") or "").strip(),
            "exdates": cur.get("exdates") or [],
            "source": source,
        }
        return normalize_calendar_event(raw_ev)

    if end_dt is None or end_dt <= start_dt:
        end_dt = start_dt + timedelta(hours=1)

    start_d = start_dt.date()
    end_d = end_dt.date()
    # 跨午夜截断至 23:59，保持单日视图清晰
    if end_d > start_d and end_dt.hour == 0 and end_dt.minute == 0:
        end_d = max(start_d, end_d - timedelta(days=1))
        end_hm = "23:59"
    else:
        end_hm = end_dt.strftime("%H:%M")

    raw_ev = {
        "id": str(cur.get("uid") or "").strip() or f"{start_d.isoformat()}:{start_dt.strftime('%H%M')}:{title}",
        "title": title,
        "date": start_d.isoformat(),
        "end_date": end_d.isoformat(),
        "all_day": False,
        "start": start_dt.strftime("%H:%M"),
        "end": end_hm,
        "location": str(cur.get("location") or "").strip(),
        "rrule": str(cur.get("rrule") or "").strip(),
        "exdates": cur.get("exdates") or [],
        "source": source,
    }
    return normalize_calendar_event(raw_ev)


def _parse_rrule_until(raw: str) -> date | None:
    digits = re.sub(r"[^0-9]", "", str(raw or ""))
    if len(digits) < 8:
        return None
    try:
        return date(int(digits[0:4]), int(digits[4:6]), int(digits[6:8]))
    except ValueError:
        return None


def calendar_event_matches_date(event: dict[str, Any], target_date: date) -> bool:
    """判断单条标准化日历日程（含常见 RRULE 重复规则）是否命中指定日期。"""
    try:
        start_d = date.fromisoformat(str(event.get("date") or ""))
    except ValueError:
        return False
    try:
        end_d = date.fromisoformat(str(event.get("end_date") or event.get("date") or ""))
    except ValueError:
        end_d = start_d

    target_iso = target_date.isoformat()
    if target_iso in (event.get("exdates") or []):
        return False

    rrule_str = str(event.get("rrule") or "").strip().upper()
    if not rrule_str:
        return start_d <= target_date <= end_d

    if target_date < start_d:
        return False

    parts: dict[str, str] = {}
    for seg in rrule_str.split(";"):
        if "=" in seg:
            k, v = seg.split("=", 1)
            parts[k.strip()] = v.strip()

    freq = parts.get("FREQ", "")
    try:
        interval = max(1, int(parts.get("INTERVAL", "1")))
    except ValueError:
        interval = 1

    count: int | None = None
    if "COUNT" in parts:
        try:
            count = max(1, int(parts["COUNT"]))
        except ValueError:
            count = None

    if "UNTIL" in parts:
        until_d = _parse_rrule_until(parts["UNTIL"])
        if until_d is not None and target_date > until_d:
            return False

    span_days = max(0, (end_d - start_d).days)

    if freq == "DAILY":
        delta = (target_date - start_d).days
        occ_idx = delta // interval
        if delta % interval > span_days:
            return False
        if count is not None and occ_idx >= count:
            return False
        return True

    if freq == "WEEKLY":
        byday_raw = parts.get("BYDAY", "")
        if byday_raw:
            bydays = sorted(
                {
                    _WEEKDAY_MAP[tok[-2:]]
                    for tok in byday_raw.split(",")
                    if len(tok) >= 2 and tok[-2:] in _WEEKDAY_MAP
                }
            )
        else:
            bydays = [start_d.weekday()]
        if not bydays or target_date.weekday() not in bydays:
            return False
        start_mon = start_d - timedelta(days=start_d.weekday())
        target_mon = target_date - timedelta(days=target_date.weekday())
        week_diff = (target_mon - start_mon).days // 7
        if week_diff < 0 or week_diff % interval != 0:
            return False
        if count is not None:
            # 精确统计截至 target_date（含）已发生的次数
            step_weeks = week_diff // interval
            first_week_hits = sum(1 for wd in bydays if wd >= start_d.weekday())
            if step_weeks == 0:
                occ_num = sum(1 for wd in bydays if start_d.weekday() <= wd <= target_date.weekday())
            else:
                full_mid_hits = max(0, step_weeks - 1) * len(bydays)
                cur_week_hits = sum(1 for wd in bydays if wd <= target_date.weekday())
                occ_num = first_week_hits + full_mid_hits + cur_week_hits
            if occ_num > count:
                return False
        return True

    if freq == "MONTHLY":
        months_diff = (target_date.year - start_d.year) * 12 + (target_date.month - start_d.month)
        if months_diff < 0 or months_diff % interval != 0:
            return False
        if target_date.day != start_d.day:
            return False
        if count is not None and (months_diff // interval) >= count:
            return False
        return True

    if freq == "YEARLY":
        years_diff = target_date.year - start_d.year
        if years_diff < 0 or years_diff % interval != 0:
            return False
        if (target_date.month, target_date.day) != (start_d.month, start_d.day):
            return False
        if count is not None and (years_diff // interval) >= count:
            return False
        return True

    return start_d <= target_date <= end_d


def fetch_ics_url(url: str, *, timeout: float = 10.0) -> str:
    """下载网络 iCalendar (.ics / webcal://) 订阅内容。"""
    clean = str(url or "").strip()
    if clean.lower().startswith("webcal://"):
        clean = "https://" + clean[len("webcal://") :]
    if not clean.lower().startswith(("http://", "https://")):
        raise ValueError("Calendar URL must start with http://, https://, or webcal://")
    req = Request(clean, headers={"User-Agent": _USER_AGENT, "Accept": "text/calendar, text/plain, */*"})
    with urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("gb18030", errors="replace")
