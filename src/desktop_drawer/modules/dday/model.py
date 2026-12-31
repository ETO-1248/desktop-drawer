"""倒计日模块的配置规范化、日期差计算与多语言展示逻辑（纯 Python）。"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any
import uuid

VALID_MODES: tuple[str, ...] = ("auto", "countdown", "countup")


def parse_iso_date(raw: Any) -> date | None:
    """解析 YYYY-MM-DD 格式日期，非法输入返回 None。"""
    if not isinstance(raw, str):
        return None
    text = raw.strip()
    if len(text) != 10:
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def default_dday_config(today: date | None = None) -> dict[str, Any]:
    ref = today or date.today()
    target = (ref + timedelta(days=18)).isoformat()
    return {
        "schema_version": 1,
        "active_id": "default",
        "show_target_date": False,
        "auto_rotate": False,
        "rotate_interval_sec": 30,
        "items": [
            {
                "id": "default",
                "title": "",
                "target_date": target,
                "mode": "auto",
            }
        ],
    }


def normalize_dday_config(
    raw: dict[str, Any] | None,
    *,
    today: date | None = None,
) -> dict[str, Any]:
    defaults = default_dday_config(today=today)
    source = raw if isinstance(raw, dict) else {}

    raw_items = source.get("items")
    items: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    if isinstance(raw_items, list):
        for entry in raw_items:
            if not isinstance(entry, dict):
                continue
            item_id = str(entry.get("id") or "").strip() or uuid.uuid4().hex[:8]
            while item_id in seen_ids:
                item_id = uuid.uuid4().hex[:8]
            seen_ids.add(item_id)

            parsed = parse_iso_date(entry.get("target_date"))
            target_str = (
                parsed.isoformat()
                if parsed is not None
                else defaults["items"][0]["target_date"]
            )
            mode = str(entry.get("mode") or "auto")
            if mode not in VALID_MODES:
                mode = "auto"
            items.append(
                {
                    "id": item_id,
                    "title": str(entry.get("title") or "").strip(),
                    "target_date": target_str,
                    "mode": mode,
                }
            )

    if not items:
        items = list(defaults["items"])

    active_id = str(source.get("active_id") or "")
    if not any(item["id"] == active_id for item in items):
        active_id = items[0]["id"]

    try:
        interval_sec = max(5, min(86400, int(source.get("rotate_interval_sec", 30))))
    except (TypeError, ValueError):
        interval_sec = 30

    return {
        "schema_version": 1,
        "active_id": active_id,
        "show_target_date": bool(source.get("show_target_date", False)),
        "auto_rotate": bool(source.get("auto_rotate", False)),
        "rotate_interval_sec": interval_sec,
        "items": items,
    }


@dataclass(frozen=True)
class DdayDisplayState:
    """倒计日卡片当前展示的格式化数据。"""

    item_id: str
    title: str
    value_text: str
    subtitle: str
    target_date: str
    delta_days: int
    is_today: bool
    is_past: bool


def format_dday_item(
    item: dict[str, Any],
    today: date | datetime,
    tr: Callable[..., str],
    *,
    show_target_date: bool = False,
) -> DdayDisplayState:
    """计算单条事件的倒数/正数天数并格式化多语言文案。"""
    ref_day = today.date() if isinstance(today, datetime) else today
    target = parse_iso_date(item.get("target_date")) or ref_day
    delta = (target - ref_day).days
    mode = item.get("mode", "auto")

    raw_title = str(item.get("title") or "").strip()
    base_title = raw_title if raw_title else tr("dday.defaultTitle")

    if mode == "countdown":
        days_left = max(0, delta)
        if days_left == 0:
            title = tr("dday.title.today", name=base_title)
            value_text = tr("dday.value.today")
        else:
            title = tr("dday.title.until", name=base_title)
            value_text = tr("dday.value.days", days=days_left)
        is_today = delta == 0
        is_past = delta < 0
    elif mode == "countup":
        elapsed = max(0, -delta)
        title = tr("dday.title.since", name=base_title)
        value_text = tr("dday.value.days", days=elapsed)
        is_today = delta == 0
        is_past = delta <= 0
    else:  # auto
        if delta > 0:
            title = tr("dday.title.until", name=base_title)
            value_text = tr("dday.value.days", days=delta)
            is_today = False
            is_past = False
        elif delta == 0:
            title = tr("dday.title.today", name=base_title)
            value_text = tr("dday.value.today")
            is_today = True
            is_past = False
        else:
            title = tr("dday.title.since", name=base_title)
            value_text = tr("dday.value.days", days=-delta)
            is_today = False
            is_past = True

    subtitle = target.isoformat() if show_target_date else ""
    return DdayDisplayState(
        item_id=str(item.get("id") or ""),
        title=title,
        value_text=value_text,
        subtitle=subtitle,
        target_date=target.isoformat(),
        delta_days=delta,
        is_today=is_today,
        is_past=is_past,
    )
