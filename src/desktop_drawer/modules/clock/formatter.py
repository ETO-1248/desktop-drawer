"""时间日期模块的配置规范化与纯 Python 时间/日期/农历格式化器。"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from .lunar import format_lunar_date

VALID_ALIGNMENTS: tuple[str, ...] = ("right", "center", "left")

DEFAULT_CLOCK_CONFIG: dict[str, Any] = {
    "schema_version": 1,
    "show_seconds": False,
    "use_24_hour": True,
    "show_lunar": True,
    "show_year_month": True,
    "show_date_week": True,
    "alignment": "right",
}


def normalize_clock_config(raw: dict[str, Any] | None) -> dict[str, Any]:
    """把磁盘或草稿配置规范化为完整、安全的 clock config 字典。"""
    source = raw if isinstance(raw, dict) else {}
    alignment = source.get("alignment", DEFAULT_CLOCK_CONFIG["alignment"])
    if alignment not in VALID_ALIGNMENTS:
        alignment = DEFAULT_CLOCK_CONFIG["alignment"]
    return {
        "schema_version": 1,
        "show_seconds": bool(source.get("show_seconds", DEFAULT_CLOCK_CONFIG["show_seconds"])),
        "use_24_hour": bool(source.get("use_24_hour", DEFAULT_CLOCK_CONFIG["use_24_hour"])),
        "show_lunar": bool(source.get("show_lunar", DEFAULT_CLOCK_CONFIG["show_lunar"])),
        "show_year_month": bool(
            source.get("show_year_month", DEFAULT_CLOCK_CONFIG["show_year_month"])
        ),
        "show_date_week": bool(
            source.get("show_date_week", DEFAULT_CLOCK_CONFIG["show_date_week"])
        ),
        "alignment": alignment,
    }


@dataclass(frozen=True)
class ClockDisplayState:
    """时间日期卡片渲染所需的已格式化文本集合。"""

    year_month: str
    time_text: str
    ampm_text: str
    lunar_text: str
    date_week_text: str


def format_clock_state(
    dt: datetime,
    config: dict[str, Any],
    tr: Callable[..., str],
) -> ClockDisplayState:
    """按当前语言词条与配置格式化时间、年月、日期星期与农历。"""
    cfg = normalize_clock_config(config)
    # Python weekday(): Monday=0..Sunday=6；词条 week.0=周日..week.6=周六
    week_idx = (dt.weekday() + 1) % 7
    month_idx = dt.month - 1

    month_name = tr(f"clock.month.{month_idx}")
    week_name = tr(f"clock.week.{week_idx}")

    year_month = tr(
        "clock.format.ym",
        year=dt.year,
        monthNumber=dt.month,
        monthName=month_name,
    )
    day_text = tr("clock.format.day", day=dt.day)
    date_week_text = f"{day_text} {week_name}".strip()

    if cfg["use_24_hour"]:
        hour = dt.hour
        ampm_text = ""
    else:
        ampm_text = tr("clock.ampm.am") if dt.hour < 12 else tr("clock.ampm.pm")
        hour = dt.hour % 12
        if hour == 0:
            hour = 12

    if cfg["show_seconds"]:
        time_text = f"{hour:02d}:{dt.minute:02d}:{dt.second:02d}"
    else:
        time_text = f"{hour:02d}:{dt.minute:02d}"

    lunar_text = ""
    if cfg["show_lunar"]:
        prefix = tr("clock.lunar.prefix")
        if prefix == "clock.lunar.prefix":
            prefix = "农历"
        lunar_text = format_lunar_date(
            dt,
            prefix=prefix,
            traditional=(prefix == "農曆"),
        )

    return ClockDisplayState(
        year_month=year_month,
        time_text=time_text,
        ampm_text=ampm_text,
        lunar_text=lunar_text,
        date_week_text=date_week_text,
    )
