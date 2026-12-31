"""时间日期模块独立农历换算适配器（2020–2040 查表，零外部依赖）。

超出查表范围时优雅返回空字符串，不抛异常中断渲染。
"""

from __future__ import annotations

from datetime import date, datetime

# 位掩码定义：
# - bits 0..3 : 闰月月份（0 表示无闰月）
# - bits 4..15: 农历 12..1 月大小月（1=30天，0=29天）
# - bit 16    : 闰月大小月（1=30天，0=29天）
# 基准日：2020-01-25 对应农历 2020 年正月初一
_LUNAR_BASE_DATE = date(2020, 1, 25)
_LUNAR_MIN_YEAR = 2020
_LUNAR_MAX_YEAR = 2040

_LUNAR_INFO: tuple[int, ...] = (
    0x07954,  # 2020 (闰四月)
    0x06AA0,  # 2021
    0x0AD50,  # 2022
    0x05B52,  # 2023 (闰二月)
    0x04B60,  # 2024
    0x0A6E6,  # 2025 (闰六月)
    0x0A4E0,  # 2026
    0x0D260,  # 2027
    0x0EA65,  # 2028 (闰五月)
    0x0D530,  # 2029
    0x05AA0,  # 2030
    0x076A3,  # 2031 (闰三月)
    0x096D0,  # 2032
    0x04AFB,  # 2033 (闰十一月)
    0x04AD0,  # 2034
    0x0A4D0,  # 2035
    0x1D0B6,  # 2036 (闰六月)
    0x0D250,  # 2037
    0x0D520,  # 2038
    0x0DD45,  # 2039 (闰五月)
    0x0B5A0,  # 2040
)

_MONTH_NAMES_SC: tuple[str, ...] = (
    "正",
    "二",
    "三",
    "四",
    "五",
    "六",
    "七",
    "八",
    "九",
    "十",
    "冬",
    "腊",
)
_MONTH_NAMES_TC: tuple[str, ...] = (
    "正",
    "二",
    "三",
    "四",
    "五",
    "六",
    "七",
    "八",
    "九",
    "十",
    "冬",
    "臘",
)
_DAY_TENS: tuple[str, ...] = ("初", "十", "廿", "三")
_DAY_ONES: tuple[str, ...] = ("日", "一", "二", "三", "四", "五", "六", "七", "八", "九", "十")


def _leap_month(year: int) -> int:
    return _LUNAR_INFO[year - _LUNAR_MIN_YEAR] & 0xF


def _leap_days(year: int) -> int:
    if not _leap_month(year):
        return 0
    return 30 if (_LUNAR_INFO[year - _LUNAR_MIN_YEAR] & 0x10000) else 29


def _month_days(year: int, month: int) -> int:
    return 30 if (_LUNAR_INFO[year - _LUNAR_MIN_YEAR] & (0x10000 >> month)) else 29


def _year_days(year: int) -> int:
    total = 348
    info = _LUNAR_INFO[year - _LUNAR_MIN_YEAR]
    mask = 0x8000
    while mask > 0x8:
        if info & mask:
            total += 1
        mask >>= 1
    return total + _leap_days(year)


def _format_lunar_day(day: int) -> str:
    if day == 10:
        return "初十"
    if day == 20:
        return "二十"
    if day == 30:
        return "三十"
    return _DAY_TENS[day // 10] + _DAY_ONES[day % 10]


def format_lunar_date(
    target: date | datetime,
    *,
    prefix: str = "农历",
    traditional: bool = False,
) -> str:
    """将公历日期格式化为农历月日（如 ``农历 冬月廿四`` / ``農曆 臘月廿八``）；超范围时返回空串。"""
    day_val = target.date() if isinstance(target, datetime) else target
    if day_val.year < _LUNAR_MIN_YEAR or day_val.year > _LUNAR_MAX_YEAR:
        return ""
    offset = (day_val - _LUNAR_BASE_DATE).days
    if offset < 0:
        return ""

    lunar_year = _LUNAR_MIN_YEAR
    while lunar_year <= _LUNAR_MAX_YEAR:
        days_in_year = _year_days(lunar_year)
        if offset < days_in_year:
            break
        offset -= days_in_year
        lunar_year += 1

    if lunar_year > _LUNAR_MAX_YEAR:
        return ""

    leap_m = _leap_month(lunar_year)
    is_leap = False
    lunar_month = 1
    while lunar_month <= 12:
        if leap_m > 0 and lunar_month == leap_m + 1 and not is_leap:
            lunar_month -= 1
            is_leap = True
            days_in_month = _leap_days(lunar_year)
        else:
            days_in_month = _month_days(lunar_year, lunar_month)
        if offset < days_in_month:
            break
        offset -= days_in_month
        if is_leap and lunar_month == leap_m:
            is_leap = False
        lunar_month += 1

    lunar_day = offset + 1
    if not (1 <= lunar_month <= 12 and 1 <= lunar_day <= 30):
        return ""

    month_names = _MONTH_NAMES_TC if traditional else _MONTH_NAMES_SC
    leap_char = "閏" if traditional else "闰"
    body = f"{leap_char if is_leap else ''}{month_names[lunar_month - 1]}月{_format_lunar_day(lunar_day)}"
    clean_prefix = prefix.strip()
    return f"{clean_prefix} {body}" if clean_prefix else body
