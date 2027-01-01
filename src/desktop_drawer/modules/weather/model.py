"""天气模块核心模型：Open-Meteo 实时天气/未来预报获取、城市搜索、WMO 天气码映射与温标转换（纯 Python）。"""

from __future__ import annotations

import json
import time
from typing import Any
from urllib.parse import urlencode
from urllib.request import Request, urlopen

VALID_UNITS: tuple[str, ...] = ("c", "f")
REFRESH_PRESETS_MIN: tuple[int, ...] = (15, 30, 60, 120)

# 常用城市快速预设（离线与首次启动也可直接一键切换）
PRESET_CITIES: tuple[dict[str, Any], ...] = (
    {"name": "北京", "region": "中国", "latitude": 39.9042, "longitude": 116.4074},
    {"name": "上海", "region": "中国", "latitude": 31.2304, "longitude": 121.4737},
    {"name": "广州", "region": "中国", "latitude": 23.1291, "longitude": 113.2644},
    {"name": "深圳", "region": "中国", "latitude": 22.5431, "longitude": 114.0579},
    {"name": "杭州", "region": "中国", "latitude": 30.2741, "longitude": 120.1551},
    {"name": "成都", "region": "中国", "latitude": 30.5728, "longitude": 104.0668},
    {"name": "南京", "region": "中国", "latitude": 32.0603, "longitude": 118.7969},
    {"name": "武汉", "region": "中国", "latitude": 30.5928, "longitude": 114.3055},
    {"name": "西安", "region": "中国", "latitude": 34.3416, "longitude": 108.9398},
    {"name": "重庆", "region": "中国", "latitude": 29.5630, "longitude": 106.5516},
    {"name": "台北", "region": "中国台湾", "latitude": 25.0330, "longitude": 121.5654},
    {"name": "香港", "region": "中国香港", "latitude": 22.3193, "longitude": 114.1694},
    {"name": "东京", "region": "日本", "latitude": 35.6762, "longitude": 139.6503},
    {"name": "纽约", "region": "美国", "latitude": 40.7128, "longitude": -74.0060},
)

_USER_AGENT = "DeskDrawer/0.1 (Weather Module)"


def default_weather_config() -> dict[str, Any]:
    first = PRESET_CITIES[0]
    return {
        "schema_version": 1,
        "city_name": first["name"],
        "region": first["region"],
        "latitude": first["latitude"],
        "longitude": first["longitude"],
        "unit": "c",
        "refresh_minutes": 30,
        "show_details": True,
        "show_forecast": True,
    }


def normalize_weather_config(raw: dict[str, Any] | None) -> dict[str, Any]:
    defaults = default_weather_config()
    src = raw if isinstance(raw, dict) else {}

    city_name = str(src.get("city_name") or "").strip() or defaults["city_name"]
    region = str(src.get("region") or "").strip()
    try:
        lat = max(-90.0, min(90.0, float(src.get("latitude", defaults["latitude"]))))
    except (TypeError, ValueError):
        lat = defaults["latitude"]
    try:
        lon = max(-180.0, min(180.0, float(src.get("longitude", defaults["longitude"]))))
    except (TypeError, ValueError):
        lon = defaults["longitude"]

    unit = str(src.get("unit") or "c").strip().lower()
    if unit not in VALID_UNITS:
        unit = "c"

    try:
        refresh_minutes = max(10, min(180, int(src.get("refresh_minutes", 30))))
    except (TypeError, ValueError):
        refresh_minutes = 30

    return {
        "schema_version": 1,
        "city_name": city_name,
        "region": region,
        "latitude": round(lat, 4),
        "longitude": round(lon, 4),
        "unit": unit,
        "refresh_minutes": refresh_minutes,
        "show_details": bool(src.get("show_details", True)),
        "show_forecast": bool(src.get("show_forecast", True)),
    }


def convert_temp(celsius: float | None, unit: str = "c") -> float | None:
    if celsius is None:
        return None
    if unit == "f":
        return celsius * 9.0 / 5.0 + 32.0
    return celsius


def format_temp(celsius: float | None, unit: str = "c", *, with_unit: bool = True) -> str:
    val = convert_temp(celsius, unit)
    if val is None:
        return "--"
    rounded = int(round(val))
    if with_unit:
        return f"{rounded}°{'F' if unit == 'f' else 'C'}"
    return f"{rounded}°"


def wmo_weather_info(code: int, *, is_day: bool = True) -> tuple[str, str, str]:
    """将 WMO 天气代码映射为 (词条键, RinUI Fluent 图标名, 主题强调色)。"""
    c = int(code)
    if c == 0:
        return (
            "weather.cond.clear",
            "ic_fluent_weather_sunny_20_regular" if is_day else "ic_fluent_weather_moon_20_regular",
            "#F59E0B" if is_day else "#818CF8",
        )
    if c in (1, 2):
        return (
            "weather.cond.partlyCloudy",
            "ic_fluent_weather_partly_cloudy_day_20_regular"
            if is_day
            else "ic_fluent_weather_partly_cloudy_night_20_regular",
            "#F59E0B" if is_day else "#94A3B8",
        )
    if c == 3:
        return ("weather.cond.overcast", "ic_fluent_weather_cloudy_20_regular", "#64748B")
    if c in (45, 48):
        return ("weather.cond.fog", "ic_fluent_weather_fog_20_regular", "#94A3B8")
    if c in (51, 53, 55):
        return ("weather.cond.drizzle", "ic_fluent_weather_drizzle_20_regular", "#38BDF8")
    if c in (56, 57, 66, 67):
        return ("weather.cond.freezingRain", "ic_fluent_weather_rain_snow_20_regular", "#38BDF8")
    if c in (61, 63, 65):
        return ("weather.cond.rain", "ic_fluent_weather_rain_20_regular", "#3B82F6")
    if c in (71, 73, 75, 77):
        return ("weather.cond.snow", "ic_fluent_weather_snow_20_regular", "#38BDF8")
    if c in (80, 81, 82):
        return (
            "weather.cond.showers",
            "ic_fluent_weather_rain_showers_day_20_regular"
            if is_day
            else "ic_fluent_weather_rain_showers_night_20_regular",
            "#3B82F6",
        )
    if c in (85, 86):
        return (
            "weather.cond.snowShowers",
            "ic_fluent_weather_snow_shower_day_20_regular"
            if is_day
            else "ic_fluent_weather_snow_shower_night_20_regular",
            "#38BDF8",
        )
    if c in (95, 96, 99):
        return ("weather.cond.thunderstorm", "ic_fluent_weather_thunderstorm_20_regular", "#8B5CF6")
    return ("weather.cond.unknown", "ic_fluent_weather_cloudy_20_regular", "#64748B")


def _http_get_json(url: str, timeout: float = 8.0) -> dict[str, Any]:
    req = Request(url, headers={"User-Agent": _USER_AGENT, "Accept": "application/json"})
    with urlopen(req, timeout=timeout) as resp:
        data = resp.read().decode("utf-8")
    parsed = json.loads(data)
    if not isinstance(parsed, dict):
        raise ValueError("Unexpected JSON payload")
    return parsed


def search_cities_open_meteo(
    query: str,
    *,
    language: str = "zh",
    count: int = 8,
    timeout: float = 6.0,
) -> list[dict[str, Any]]:
    """通过 Open-Meteo Geocoding API 搜索全球城市坐标（无需 API Key）。"""
    q = str(query or "").strip()
    if not q:
        return []
    lang = "zh" if language.startswith("zh") else ("ja" if language.startswith("ja") else "en")
    params = urlencode({"name": q, "count": max(1, min(15, int(count))), "language": lang, "format": "json"})
    url = f"https://geocoding-api.open-meteo.com/v1/search?{params}"
    payload = _http_get_json(url, timeout=timeout)
    out: list[dict[str, Any]] = []
    for row in payload.get("results") or []:
        if not isinstance(row, dict):
            continue
        name = str(row.get("name") or "").strip()
        if not name:
            continue
        admin1 = str(row.get("admin1") or "").strip()
        country = str(row.get("country") or "").strip()
        region_parts = [part for part in (admin1, country) if part and part != name]
        region = " · ".join(region_parts)
        try:
            lat = round(float(row["latitude"]), 4)
            lon = round(float(row["longitude"]), 4)
        except (KeyError, TypeError, ValueError):
            continue
        out.append(
            {
                "name": name,
                "region": region,
                "latitude": lat,
                "longitude": lon,
                "label": f"{name} · {region}" if region else name,
            }
        )
    return out


def parse_open_meteo_forecast(payload: dict[str, Any], *, fetched_at: float | None = None) -> dict[str, Any]:
    """解析 Open-Meteo /v1/forecast 响应为统一天气快照。"""
    current = payload.get("current")
    if not isinstance(current, dict):
        raise ValueError("Missing current weather object")

    temp_c = float(current["temperature_2m"])
    feels_c = float(current.get("apparent_temperature", temp_c))
    humidity = int(round(float(current.get("relative_humidity_2m", 0))))
    wind_kmh = round(float(current.get("wind_speed_10m", 0.0)), 1)
    weather_code = int(current.get("weather_code", 0))
    is_day = bool(int(current.get("is_day", 1)))

    daily_out: list[dict[str, Any]] = []
    daily = payload.get("daily")
    if isinstance(daily, dict):
        dates = daily.get("time") or []
        codes = daily.get("weather_code") or []
        maxs = daily.get("temperature_2m_max") or []
        mins = daily.get("temperature_2m_min") or []
        for idx in range(min(len(dates), len(codes), len(maxs), len(mins))):
            daily_out.append(
                {
                    "date": str(dates[idx]),
                    "weather_code": int(codes[idx]),
                    "max_c": float(maxs[idx]),
                    "min_c": float(mins[idx]),
                }
            )

    today_max_c = daily_out[0]["max_c"] if daily_out else temp_c
    today_min_c = daily_out[0]["min_c"] if daily_out else temp_c

    return {
        "ok": True,
        "fetched_at": float(time.time() if fetched_at is None else fetched_at),
        "temp_c": temp_c,
        "feels_c": feels_c,
        "humidity": max(0, min(100, humidity)),
        "wind_kmh": max(0.0, wind_kmh),
        "weather_code": weather_code,
        "is_day": is_day,
        "today_max_c": today_max_c,
        "today_min_c": today_min_c,
        "daily": daily_out,
    }


def fetch_open_meteo_weather(
    latitude: float,
    longitude: float,
    *,
    timeout: float = 8.0,
) -> dict[str, Any]:
    """从 Open-Meteo 获取实时天气与未来 4 天预报（免 API Key）。"""
    params = urlencode(
        {
            "latitude": f"{float(latitude):.4f}",
            "longitude": f"{float(longitude):.4f}",
            "current": "temperature_2m,relative_humidity_2m,apparent_temperature,is_day,weather_code,wind_speed_10m",
            "daily": "weather_code,temperature_2m_max,temperature_2m_min",
            "timezone": "auto",
            "forecast_days": 4,
        }
    )
    url = f"https://api.open-meteo.com/v1/forecast?{params}"
    payload = _http_get_json(url, timeout=timeout)
    return parse_open_meteo_forecast(payload)
