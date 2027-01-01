"""天气模块核心模型：多源天气获取（小米天气 / Open-Meteo / MET Norway / wttr.in）、城市搜索、IP 定位与天气码统一映射（纯 Python）。"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import json
import math
import time
from typing import Any
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

VALID_UNITS: tuple[str, ...] = ("c", "f")
REFRESH_PRESETS_MIN: tuple[int, ...] = (15, 30, 60, 120)

# 支持的免 API Key 天气源
WEATHER_PROVIDERS: tuple[dict[str, Any], ...] = (
    {"id": "xiaomi", "mode": "city", "label_key": "weather.provider.xiaomi", "fallback": "小米天气"},
    {"id": "open_meteo", "mode": "coords", "label_key": "weather.provider.openMeteo", "fallback": "Open-Meteo"},
    {"id": "met_norway", "mode": "coords", "label_key": "weather.provider.metNorway", "fallback": "MET Norway (Yr.no)"},
    {"id": "wttr", "mode": "city", "label_key": "weather.provider.wttr", "fallback": "wttr.in"},
)
VALID_PROVIDERS: tuple[str, ...] = tuple(item["id"] for item in WEATHER_PROVIDERS)
COORDS_PROVIDERS: frozenset[str] = frozenset(item["id"] for item in WEATHER_PROVIDERS if item["mode"] == "coords")

# 常用城市快速预设（自带经纬度与小米 weathercn 城市码，切换源无需重新搜索）
PRESET_CITIES: tuple[dict[str, Any], ...] = (
    {"name": "北京", "region": "中国", "latitude": 39.9042, "longitude": 116.4074, "location_key": "weathercn:101010100"},
    {"name": "上海", "region": "中国", "latitude": 31.2304, "longitude": 121.4737, "location_key": "weathercn:101020100"},
    {"name": "广州", "region": "中国", "latitude": 23.1291, "longitude": 113.2644, "location_key": "weathercn:101280101"},
    {"name": "深圳", "region": "中国", "latitude": 22.5431, "longitude": 114.0579, "location_key": "weathercn:101280601"},
    {"name": "杭州", "region": "中国", "latitude": 30.2741, "longitude": 120.1551, "location_key": "weathercn:101210101"},
    {"name": "成都", "region": "中国", "latitude": 30.5728, "longitude": 104.0668, "location_key": "weathercn:101270101"},
    {"name": "南京", "region": "中国", "latitude": 32.0603, "longitude": 118.7969, "location_key": "weathercn:101190101"},
    {"name": "武汉", "region": "中国", "latitude": 30.5928, "longitude": 114.3055, "location_key": "weathercn:101200101"},
    {"name": "西安", "region": "中国", "latitude": 34.3416, "longitude": 108.9398, "location_key": "weathercn:101110101"},
    {"name": "重庆", "region": "中国", "latitude": 29.5630, "longitude": 106.5516, "location_key": "weathercn:101040100"},
    {"name": "台北", "region": "中国台湾", "latitude": 25.0330, "longitude": 121.5654, "location_key": "weathercn:101340101"},
    {"name": "香港", "region": "中国香港", "latitude": 22.3193, "longitude": 114.1694, "location_key": "weathercn:101320101"},
    {"name": "东京", "region": "日本", "latitude": 35.6762, "longitude": 139.6503, "location_key": ""},
    {"name": "纽约", "region": "美国", "latitude": 40.7128, "longitude": -74.0060, "location_key": ""},
)

_USER_AGENT = "DeskDrawer/0.1 (https://github.com/ETO-1248/desktop-drawer)"
_XIAOMI_APP_KEY = "weather20151024"
_XIAOMI_SIGN = "zUFJoAR2ZVrDy1vF3D07"


def provider_uses_coords(provider: str) -> bool:
    return str(provider or "").strip().lower() in COORDS_PROVIDERS


def find_preset_location_key(city_name: str) -> str:
    clean = str(city_name or "").strip().rstrip("市区县")
    if not clean:
        return ""
    for item in PRESET_CITIES:
        if item["name"] == clean or item["name"] == str(city_name or "").strip():
            return str(item.get("location_key") or "")
    return ""


def default_weather_config() -> dict[str, Any]:
    first = PRESET_CITIES[0]
    return {
        "schema_version": 2,
        "provider": "xiaomi",
        "city_name": first["name"],
        "region": first["region"],
        "location_key": first["location_key"],
        "latitude": first["latitude"],
        "longitude": first["longitude"],
        "auto_locate": False,
        "unit": "c",
        "refresh_minutes": 30,
        "show_details": True,
        "show_forecast": True,
    }


def normalize_weather_config(raw: dict[str, Any] | None) -> dict[str, Any]:
    defaults = default_weather_config()
    src = raw if isinstance(raw, dict) else {}

    # 兼容旧版配置（无 provider 字段时默认沿用 open_meteo；新建默认配置使用 xiaomi）
    raw_provider = str(src.get("provider") or "").strip().lower()
    if raw_provider in VALID_PROVIDERS:
        provider = raw_provider
    elif src and "provider" not in src:
        provider = "open_meteo"
    else:
        provider = defaults["provider"]

    city_name = str(src.get("city_name") or "").strip() or defaults["city_name"]
    region = str(src.get("region") or "").strip()
    location_key = str(src.get("location_key") or "").strip()
    if not location_key:
        location_key = find_preset_location_key(city_name)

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
        "schema_version": 2,
        "provider": provider,
        "city_name": city_name,
        "region": region,
        "location_key": location_key,
        "latitude": round(lat, 4),
        "longitude": round(lon, 4),
        "auto_locate": bool(src.get("auto_locate", False)),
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
    """将统一 WMO 天气代码映射为 (词条键, RinUI Fluent 图标名, 主题强调色)。"""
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


def xiaomi_code_to_wmo(code: int) -> int:
    """将小米天气（CMA 标准）天气码映射为统一 WMO 代码。"""
    c = int(code)
    if c == 0:
        return 0
    if c == 1:
        return 2
    if c == 2:
        return 3
    if c == 3:
        return 80
    if c in (4, 5, 32, 33):
        return 95
    if c in (6, 19):
        return 66
    if c in (7, 301):
        return 61
    if c in (8, 21):
        return 63
    if c in (9, 10, 11, 12, 22, 23, 24, 25):
        return 65
    if c == 13:
        return 85
    if c in (14, 15, 16, 17, 26, 27, 28, 34, 302):
        return 71
    if c in (18, 20, 29, 30, 31, 35, 53):
        return 45
    return 3


def met_symbol_to_wmo(symbol: str) -> tuple[int, bool]:
    """将 MET Norway (Yr.no) symbol_code 映射为 (WMO 天气码, is_day)。"""
    raw = str(symbol or "").strip().lower()
    is_day = not raw.endswith("_night")
    base = raw
    for suffix in ("_day", "_night", "_polartwilight"):
        if base.endswith(suffix):
            base = base[: -len(suffix)]
            break
    if base == "clearsky":
        return 0, is_day
    if base in ("fair", "partlycloudy"):
        return 2, is_day
    if base == "cloudy":
        return 3, is_day
    if base == "fog":
        return 45, is_day
    if "thunder" in base:
        return 95, is_day
    if "sleet" in base:
        return 66, is_day
    if "snowshowers" in base:
        return 85, is_day
    if "snow" in base:
        return 71, is_day
    if "rainshowers" in base:
        return 80, is_day
    if base == "lightrain":
        return 51, is_day
    if "rain" in base:
        return 61, is_day
    return 3, is_day


def wwo_code_to_wmo(code: int) -> int:
    """将 wttr.in (WWO) 天气码映射为统一 WMO 代码。"""
    c = int(code)
    if c == 113:
        return 0
    if c == 116:
        return 2
    if c in (119, 122):
        return 3
    if c in (143, 248, 260):
        return 45
    if c in (176, 263, 266, 293, 296):
        return 51
    if c in (182, 185, 281, 284, 311, 314, 317, 320, 362, 365, 374, 377):
        return 66
    if c in (299, 302, 305, 308):
        return 63
    if c in (353, 356, 359):
        return 80
    if c in (179, 227, 230, 323, 326, 329, 332, 335, 338, 350):
        return 71
    if c in (368, 371):
        return 85
    if c in (200, 386, 389, 392, 395):
        return 95
    return 3


# ==================== HTTP 工具 ====================


def _http_get_json_any(url: str, timeout: float = 8.0, *, encoding: str = "utf-8") -> Any:
    req = Request(url, headers={"User-Agent": _USER_AGENT, "Accept": "application/json"})
    with urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
    try:
        text = raw.decode(encoding)
    except UnicodeDecodeError:
        text = raw.decode("gb18030", errors="replace")
    return json.loads(text)


def _http_get_json(url: str, timeout: float = 8.0) -> dict[str, Any]:
    parsed = _http_get_json_any(url, timeout=timeout)
    if not isinstance(parsed, dict):
        raise ValueError("Unexpected JSON payload")
    return parsed


def _xiaomi_get_json(path_and_query: str, timeout: float = 8.0) -> Any:
    """请求小米天气接口，HTTPS 在受限网络下失败时自动回退 HTTP。"""
    https_url = f"https://weatherapi.market.xiaomi.com{path_and_query}"
    try:
        return _http_get_json_any(https_url, timeout=timeout)
    except Exception:
        http_url = f"http://weatherapi.market.xiaomi.com{path_and_query}"
        return _http_get_json_any(http_url, timeout=timeout)


def _parse_float(val: Any, default: float = 0.0) -> float:
    if isinstance(val, dict):
        val = val.get("value")
    try:
        return float(val)
    except (TypeError, ValueError):
        return default


def _parse_int(val: Any, default: int = 0) -> int:
    if isinstance(val, dict):
        val = val.get("value")
    try:
        return int(round(float(val)))
    except (TypeError, ValueError):
        return default


def _xiaomi_locale(language: str) -> str:
    low = str(language or "").strip().lower()
    if low.startswith("zh_tw") or low.startswith("zh-tw") or low.startswith("zh_hk"):
        return "zh_tw"
    if low.startswith("zh"):
        return "zh_cn"
    return "en_us"


# ==================== 城市搜索 ====================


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
                "location_key": find_preset_location_key(name),
                "label": f"{name} · {region}" if region else name,
            }
        )
    return out


def search_cities_xiaomi(
    query: str,
    *,
    language: str = "zh_CN",
    count: int = 15,
    timeout: float = 6.0,
) -> list[dict[str, Any]]:
    """通过小米天气 wtr-v3 城市检索接口搜索国内与全球城市。"""
    q = str(query or "").strip()
    if not q:
        return []
    params = urlencode({"name": q, "locale": _xiaomi_locale(language)})
    payload = _xiaomi_get_json(f"/wtr-v3/location/city/search?{params}", timeout=timeout)
    if not isinstance(payload, list):
        return []
    out: list[dict[str, Any]] = []
    seen_keys: set[str] = set()
    for row in payload:
        if not isinstance(row, dict):
            continue
        name = str(row.get("name") or "").strip()
        loc_key = str(row.get("locationKey") or "").strip()
        if not name or not loc_key:
            continue
        if not (loc_key.startswith("weathercn:") or loc_key.startswith("accu:")):
            continue
        if loc_key in seen_keys:
            continue
        seen_keys.add(loc_key)
        affiliation = str(row.get("affiliation") or "").strip().replace(",", " · ")
        affiliation = " · ".join(part.strip() for part in affiliation.split("·") if part.strip())
        lat = round(_parse_float(row.get("latitude"), 0.0), 4)
        lon = round(_parse_float(row.get("longitude"), 0.0), 4)
        out.append(
            {
                "name": name,
                "region": affiliation,
                "latitude": lat,
                "longitude": lon,
                "location_key": loc_key,
                "label": f"{name} · {affiliation}" if affiliation else name,
            }
        )
        if len(out) >= max(1, min(20, int(count))):
            break
    return out


def search_cities_for_provider(
    provider: str,
    query: str,
    *,
    language: str = "zh_CN",
    count: int = 12,
    timeout: float = 6.0,
) -> list[dict[str, Any]]:
    """按天气源调度城市搜索，并在网络受限时回退内置常用城市过滤。"""
    q = str(query or "").strip()
    if not q:
        return []
    p = str(provider or "xiaomi").strip().lower()
    rows: list[dict[str, Any]] = []
    try:
        if p == "xiaomi":
            rows = search_cities_xiaomi(q, language=language, count=count, timeout=timeout)
        else:
            rows = search_cities_open_meteo(q, language=language, count=count, timeout=timeout)
    except Exception:
        rows = []

    if rows:
        return rows

    # 本地常用城市关键词兜底
    low = q.lower()
    fallback: list[dict[str, Any]] = []
    for item in PRESET_CITIES:
        if low in item["name"].lower() or low in item["region"].lower():
            fallback.append(
                {
                    "name": item["name"],
                    "region": item["region"],
                    "latitude": item["latitude"],
                    "longitude": item["longitude"],
                    "location_key": item.get("location_key", ""),
                    "label": f"{item['name']} · {item['region']}",
                }
            )
    return fallback


# ==================== IP 网络自动定位 ====================


def _clean_cn_city(name: str) -> str:
    s = str(name or "").strip()
    if len(s) > 2 and s.endswith(("市", "区", "县")):
        return s[:-1]
    return s


def _distance_sq(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    return (lat1 - lat2) ** 2 + (lon1 - lon2) ** 2


def locate_by_ip(*, language: str = "zh_CN", timeout: float = 5.0) -> dict[str, Any]:
    """通过多路免 Key IP 地理服务自动获取当前网络经纬度与城市信息。"""
    lang_code = "zh-CN" if str(language).lower().startswith("zh") else (
        "ja" if str(language).lower().startswith("ja") else "en"
    )

    # 1. ip-api.com（支持中文城市名，国内/海外直连快且返回坐标）
    try:
        data = _http_get_json(
            f"http://ip-api.com/json/?lang={lang_code}&fields=status,country,regionName,city,lat,lon",
            timeout=timeout,
        )
        if data.get("status") == "success" and data.get("lat") is not None and data.get("lon") is not None:
            city = str(data.get("city") or "").strip() or str(data.get("regionName") or "").strip()
            region_parts = [p for p in (str(data.get("regionName") or "").strip(), str(data.get("country") or "").strip()) if p and p != city]
            return {
                "city_name": _clean_cn_city(city) or "Local",
                "region": " · ".join(region_parts),
                "latitude": round(float(data["lat"]), 4),
                "longitude": round(float(data["lon"]), 4),
            }
    except Exception:
        pass

    # 2. ipwho.is（HTTPS，全球免 Key）
    try:
        data = _http_get_json("https://ipwho.is/", timeout=timeout)
        if data.get("success") is True and data.get("latitude") is not None and data.get("longitude") is not None:
            city = str(data.get("city") or "").strip() or str(data.get("region") or "").strip()
            region_parts = [p for p in (str(data.get("region") or "").strip(), str(data.get("country") or "").strip()) if p and p != city]
            return {
                "city_name": _clean_cn_city(city) or "Local",
                "region": " · ".join(region_parts),
                "latitude": round(float(data["latitude"]), 4),
                "longitude": round(float(data["longitude"]), 4),
            }
    except Exception:
        pass

    # 3. freeipapi.com（HTTPS，亚洲/全球免 Key）
    try:
        data = _http_get_json("https://free.freeipapi.com/api/v1/json", timeout=timeout)
        if data.get("latitude") is not None and data.get("longitude") is not None:
            city = str(data.get("cityName") or "").strip() or str(data.get("regionName") or "").strip()
            region_parts = [p for p in (str(data.get("regionName") or "").strip(), str(data.get("countryName") or "").strip()) if p and p != city]
            return {
                "city_name": _clean_cn_city(city) or "Local",
                "region": " · ".join(region_parts),
                "latitude": round(float(data["latitude"]), 4),
                "longitude": round(float(data["longitude"]), 4),
            }
    except Exception:
        pass

    # 4. 太平洋网络国内 IP 定位兜底（返回中文省市，再补坐标）
    try:
        data = _http_get_json_any("https://whois.pconline.com.cn/ipJson.jsp?json=true", timeout=timeout, encoding="gb18030")
        if isinstance(data, dict):
            city = _clean_cn_city(str(data.get("city") or "").strip() or str(data.get("pro") or "").strip())
            pro = str(data.get("pro") or "").strip()
            if city:
                matches = search_cities_for_provider("xiaomi", city, language=language, count=3, timeout=timeout)
                if matches:
                    top = matches[0]
                    return {
                        "city_name": top["name"],
                        "region": top["region"] or pro,
                        "latitude": top["latitude"],
                        "longitude": top["longitude"],
                        "location_key": top.get("location_key", ""),
                    }
    except Exception:
        pass

    raise RuntimeError("Unable to detect location from network")


def resolve_located_city(provider: str, *, language: str = "zh_CN", timeout: float = 6.0) -> dict[str, Any]:
    """自动定位并解析适配指定天气源的城市/坐标与 location_key。"""
    loc = locate_by_ip(language=language, timeout=timeout)
    city = str(loc.get("city_name") or "").strip()
    region = str(loc.get("region") or "").strip()
    lat = round(float(loc["latitude"]), 4)
    lon = round(float(loc["longitude"]), 4)
    loc_key = str(loc.get("location_key") or "").strip()

    if str(provider).strip().lower() == "xiaomi" and not loc_key and city:
        try:
            candidates = search_cities_xiaomi(city, language=language, count=8, timeout=timeout)
            if not candidates and region:
                first_reg = _clean_cn_city(region.split("·")[0].strip())
                if first_reg:
                    candidates = search_cities_xiaomi(first_reg, language=language, count=8, timeout=timeout)
            if candidates:
                best = min(
                    candidates,
                    key=lambda c: _distance_sq(lat, lon, float(c.get("latitude", 0.0)), float(c.get("longitude", 0.0)))
                    if (c.get("latitude") or c.get("longitude"))
                    else 999999.0,
                )
                city = best["name"]
                region = best["region"] or region
                loc_key = best["location_key"]
                if best.get("latitude") or best.get("longitude"):
                    lat = best["latitude"]
                    lon = best["longitude"]
        except Exception:
            pass

    if not loc_key:
        loc_key = find_preset_location_key(city)

    return {
        "city_name": city or f"{lat:.2f}, {lon:.2f}",
        "region": region,
        "latitude": lat,
        "longitude": lon,
        "location_key": loc_key,
    }


# ==================== 1. 小米天气解析与请求 ====================


def _parse_iso_dt(value: str) -> datetime | None:
    s = str(value or "").strip()
    if not s:
        return None
    try:
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        return datetime.fromisoformat(s)
    except ValueError:
        return None


def parse_xiaomi_weather(payload: dict[str, Any], *, fetched_at: float | None = None) -> dict[str, Any]:
    """解析小米天气 wtr-v3/weather/all 响应为统一天气快照。"""
    current = payload.get("current")
    if not isinstance(current, dict):
        raise ValueError("Missing Xiaomi current weather object")

    temp_c = _parse_float(current.get("temperature"), math.nan)
    if math.isnan(temp_c):
        raise ValueError("Missing Xiaomi current temperature")
    feels_c = _parse_float(current.get("feelsLike"), temp_c)
    humidity = max(0, min(100, _parse_int(current.get("humidity"), 0)))
    wind_obj = current.get("wind") if isinstance(current.get("wind"), dict) else {}
    wind_kmh = max(0.0, round(_parse_float(wind_obj.get("speed"), 0.0), 1))
    weather_code = xiaomi_code_to_wmo(_parse_int(current.get("weather"), 2))

    daily_node = payload.get("forecastDaily") if isinstance(payload.get("forecastDaily"), dict) else {}
    sun_node = daily_node.get("sunRiseSet") if isinstance(daily_node.get("sunRiseSet"), dict) else {}
    sun_values = sun_node.get("value") if isinstance(sun_node.get("value"), list) else []

    # 根据当前发布时间与今日日出日落推导昼夜
    pub_dt = _parse_iso_dt(str(current.get("pubTime") or ""))
    is_day = True
    if pub_dt is not None:
        if sun_values and isinstance(sun_values[0], dict):
            sr = _parse_iso_dt(str(sun_values[0].get("from") or ""))
            ss = _parse_iso_dt(str(sun_values[0].get("to") or ""))
            if sr is not None and ss is not None:
                try:
                    is_day = sr <= pub_dt < ss
                except TypeError:
                    is_day = 6 <= pub_dt.hour < 18
            else:
                is_day = 6 <= pub_dt.hour < 18
        else:
            is_day = 6 <= pub_dt.hour < 18

    temp_node = daily_node.get("temperature") if isinstance(daily_node.get("temperature"), dict) else {}
    temp_values = temp_node.get("value") if isinstance(temp_node.get("value"), list) else []
    wea_node = daily_node.get("weather") if isinstance(daily_node.get("weather"), dict) else {}
    wea_values = wea_node.get("value") if isinstance(wea_node.get("value"), list) else []

    base_date: date | None = None
    if sun_values and isinstance(sun_values[0], dict):
        sr0 = _parse_iso_dt(str(sun_values[0].get("from") or ""))
        if sr0 is not None:
            base_date = sr0.date()
    if base_date is None and pub_dt is not None:
        base_date = pub_dt.date()
    if base_date is None:
        base_date = date.today()

    daily_out: list[dict[str, Any]] = []
    for idx in range(min(len(temp_values), len(wea_values), 5)):
        t_row = temp_values[idx]
        w_row = wea_values[idx]
        if not isinstance(t_row, dict) or not isinstance(w_row, dict):
            continue
        t_from = _parse_float(t_row.get("from"), math.nan)
        t_to = _parse_float(t_row.get("to"), math.nan)
        if math.isnan(t_from) or math.isnan(t_to):
            continue
        iso_date = (base_date + timedelta(days=idx)).isoformat()
        if idx < len(sun_values) and isinstance(sun_values[idx], dict):
            sr_i = _parse_iso_dt(str(sun_values[idx].get("from") or ""))
            if sr_i is not None:
                iso_date = sr_i.date().isoformat()
        daily_out.append(
            {
                "date": iso_date,
                "weather_code": xiaomi_code_to_wmo(_parse_int(w_row.get("from"), 2)),
                "max_c": max(t_from, t_to),
                "min_c": min(t_from, t_to),
            }
        )

    today_max_c = daily_out[0]["max_c"] if daily_out else temp_c
    today_min_c = daily_out[0]["min_c"] if daily_out else temp_c

    return {
        "ok": True,
        "provider": "xiaomi",
        "fetched_at": float(time.time() if fetched_at is None else fetched_at),
        "temp_c": temp_c,
        "feels_c": feels_c,
        "humidity": humidity,
        "wind_kmh": wind_kmh,
        "weather_code": weather_code,
        "is_day": is_day,
        "today_max_c": today_max_c,
        "today_min_c": today_min_c,
        "daily": daily_out,
    }


def fetch_xiaomi_weather(
    location_key: str,
    latitude: float = 0.0,
    longitude: float = 0.0,
    *,
    city_name: str = "",
    language: str = "zh_CN",
    timeout: float = 8.0,
) -> dict[str, Any]:
    """从小爱/小米天气 wtr-v3 接口获取实时天气与多日预报（免 API Key）。"""
    loc_key = str(location_key or "").strip()
    if not loc_key and city_name:
        loc_key = find_preset_location_key(city_name)
    if not loc_key and city_name:
        matches = search_cities_xiaomi(city_name, language=language, count=3, timeout=timeout)
        if matches:
            loc_key = matches[0]["location_key"]
    if not loc_key:
        raise ValueError("Missing Xiaomi city locationKey")

    is_global = "false" if loc_key.startswith("weathercn:") else "true"
    params = urlencode(
        {
            "latitude": f"{float(latitude):.4f}",
            "longitude": f"{float(longitude):.4f}",
            "locationKey": loc_key,
            "days": 5,
            "appKey": _XIAOMI_APP_KEY,
            "sign": _XIAOMI_SIGN,
            "isGlobal": is_global,
            "locale": _xiaomi_locale(language),
        }
    )
    payload = _xiaomi_get_json(f"/wtr-v3/weather/all?{params}", timeout=timeout)
    if not isinstance(payload, dict):
        raise ValueError("Unexpected Xiaomi weather response")
    return parse_xiaomi_weather(payload)


# ==================== 2. Open-Meteo 解析与请求 ====================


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
        "provider": "open_meteo",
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


# ==================== 3. MET Norway (Yr.no) 解析与请求 ====================


def _met_entry_symbol(data_obj: dict[str, Any]) -> str:
    for key in ("next_1_hours", "next_6_hours", "next_12_hours"):
        blk = data_obj.get(key)
        if isinstance(blk, dict):
            summary = blk.get("summary")
            if isinstance(summary, dict) and summary.get("symbol_code"):
                return str(summary["symbol_code"])
    return ""


def parse_met_norway_forecast(
    payload: dict[str, Any],
    *,
    tz_offset_hours: float | None = None,
    fetched_at: float | None = None,
) -> dict[str, Any]:
    """解析 MET Norway Locationforecast 2.0 compact GeoJSON 为统一天气快照。"""
    props = payload.get("properties")
    if not isinstance(props, dict):
        raise ValueError("Missing MET Norway properties")
    series = props.get("timeseries")
    if not isinstance(series, list) or not series:
        raise ValueError("Missing MET Norway timeseries")

    if tz_offset_hours is None:
        geom = payload.get("geometry") if isinstance(payload.get("geometry"), dict) else {}
        coords = geom.get("coordinates") if isinstance(geom.get("coordinates"), list) else []
        if coords:
            tz_offset_hours = round(float(coords[0]) / 15.0)
        else:
            tz_offset_hours = 0.0
    tz = timezone(timedelta(hours=float(tz_offset_hours)))

    first_data = series[0].get("data") if isinstance(series[0], dict) else {}
    instant = (first_data.get("instant") or {}).get("details") if isinstance(first_data, dict) else {}
    if not isinstance(instant, dict) or "air_temperature" not in instant:
        raise ValueError("Missing MET Norway air_temperature")

    temp_c = float(instant["air_temperature"])
    feels_c = float(instant.get("apparent_air_temperature", temp_c))
    humidity = max(0, min(100, int(round(float(instant.get("relative_humidity", 0))))))
    wind_ms = float(instant.get("wind_speed", 0.0))
    wind_kmh = max(0.0, round(wind_ms * 3.6, 1))
    weather_code, is_day = met_symbol_to_wmo(_met_entry_symbol(first_data))

    by_day: dict[str, dict[str, Any]] = {}
    for entry in series:
        if not isinstance(entry, dict):
            continue
        dt_utc = _parse_iso_dt(str(entry.get("time") or ""))
        if dt_utc is None:
            continue
        dt_local = dt_utc.astimezone(tz)
        day_key = dt_local.date().isoformat()
        data_obj = entry.get("data") if isinstance(entry.get("data"), dict) else {}
        det = (data_obj.get("instant") or {}).get("details") if isinstance(data_obj, dict) else {}
        if not isinstance(det, dict) or "air_temperature" not in det:
            continue
        t_val = float(det["air_temperature"])
        sym = _met_entry_symbol(data_obj)
        slot = by_day.setdefault(
            day_key,
            {"date": day_key, "min_c": t_val, "max_c": t_val, "code": weather_code, "best_dist": 99},
        )
        slot["min_c"] = min(slot["min_c"], t_val)
        slot["max_c"] = max(slot["max_c"], t_val)
        dist = abs(dt_local.hour - 12)
        if sym and dist < slot["best_dist"]:
            code_i, _ = met_symbol_to_wmo(sym)
            slot["code"] = code_i
            slot["best_dist"] = dist

    daily_out: list[dict[str, Any]] = []
    for day_key in sorted(by_day.keys())[:4]:
        slot = by_day[day_key]
        daily_out.append(
            {
                "date": slot["date"],
                "weather_code": int(slot["code"]),
                "max_c": float(slot["max_c"]),
                "min_c": float(slot["min_c"]),
            }
        )

    today_max_c = daily_out[0]["max_c"] if daily_out else temp_c
    today_min_c = daily_out[0]["min_c"] if daily_out else temp_c

    return {
        "ok": True,
        "provider": "met_norway",
        "fetched_at": float(time.time() if fetched_at is None else fetched_at),
        "temp_c": temp_c,
        "feels_c": feels_c,
        "humidity": humidity,
        "wind_kmh": wind_kmh,
        "weather_code": weather_code,
        "is_day": is_day,
        "today_max_c": today_max_c,
        "today_min_c": today_min_c,
        "daily": daily_out,
    }


def fetch_met_norway_weather(
    latitude: float,
    longitude: float,
    *,
    timeout: float = 8.0,
) -> dict[str, Any]:
    """从 MET Norway (Yr.no) 获取全球坐标实时与未来预报（免 API Key）。"""
    params = urlencode({"lat": f"{float(latitude):.4f}", "lon": f"{float(longitude):.4f}"})
    url = f"https://api.met.no/weatherapi/locationforecast/2.0/compact?{params}"
    payload = _http_get_json(url, timeout=timeout)
    return parse_met_norway_forecast(payload)


# ==================== 4. wttr.in 解析与请求 ====================


def parse_wttr_forecast(payload: dict[str, Any], *, fetched_at: float | None = None) -> dict[str, Any]:
    """解析 wttr.in ?format=j1 响应为统一天气快照。"""
    curr_list = payload.get("current_condition")
    if not isinstance(curr_list, list) or not curr_list or not isinstance(curr_list[0], dict):
        raise ValueError("Missing wttr.in current_condition")
    curr = curr_list[0]

    temp_c = _parse_float(curr.get("temp_C"), math.nan)
    if math.isnan(temp_c):
        raise ValueError("Missing wttr.in temp_C")
    feels_c = _parse_float(curr.get("FeelsLikeC"), temp_c)
    humidity = max(0, min(100, _parse_int(curr.get("humidity"), 0)))
    wind_kmh = max(0.0, round(_parse_float(curr.get("windspeedKmph"), 0.0), 1))
    weather_code = wwo_code_to_wmo(_parse_int(curr.get("weatherCode"), 119))

    # 简单昼夜推导
    local_obs = str(curr.get("localObsDateTime") or "")
    is_day = True
    if local_obs:
        for fmt in ("%Y-%m-%d %I:%M %p", "%Y-%m-%d %H:%M"):
            try:
                dt = datetime.strptime(local_obs, fmt)
                is_day = 6 <= dt.hour < 18
                break
            except ValueError:
                continue

    daily_out: list[dict[str, Any]] = []
    for row in (payload.get("weather") or [])[:4]:
        if not isinstance(row, dict):
            continue
        iso_date = str(row.get("date") or "").strip()
        if not iso_date:
            continue
        max_c = _parse_float(row.get("maxtempC"), temp_c)
        min_c = _parse_float(row.get("mintempC"), temp_c)
        day_code = weather_code
        hourly = row.get("hourly") if isinstance(row.get("hourly"), list) else []
        if hourly:
            chosen = next((h for h in hourly if isinstance(h, dict) and str(h.get("time")) == "1200"), None)
            if chosen is None:
                chosen = hourly[len(hourly) // 2] if isinstance(hourly[len(hourly) // 2], dict) else None
            if chosen is not None:
                day_code = wwo_code_to_wmo(_parse_int(chosen.get("weatherCode"), 119))
        daily_out.append(
            {
                "date": iso_date,
                "weather_code": day_code,
                "max_c": max_c,
                "min_c": min_c,
            }
        )

    today_max_c = daily_out[0]["max_c"] if daily_out else temp_c
    today_min_c = daily_out[0]["min_c"] if daily_out else temp_c

    return {
        "ok": True,
        "provider": "wttr",
        "fetched_at": float(time.time() if fetched_at is None else fetched_at),
        "temp_c": temp_c,
        "feels_c": feels_c,
        "humidity": humidity,
        "wind_kmh": wind_kmh,
        "weather_code": weather_code,
        "is_day": is_day,
        "today_max_c": today_max_c,
        "today_min_c": today_min_c,
        "daily": daily_out,
    }


def fetch_wttr_weather(
    latitude: float,
    longitude: float,
    *,
    city_name: str = "",
    timeout: float = 8.0,
) -> dict[str, Any]:
    """从 wttr.in 获取全球实时与 3 日预报（免 API Key）。"""
    target = f"{float(latitude):.4f},{float(longitude):.4f}" if (latitude or longitude) else str(city_name or "Beijing")
    url = f"https://wttr.in/{quote(target, safe=',')}?format=j1"
    payload = _http_get_json(url, timeout=timeout)
    return parse_wttr_forecast(payload)


# ==================== 统一多源调度入口 ====================


def fetch_weather_for_config(
    config: dict[str, Any],
    *,
    language: str = "zh_CN",
    timeout: float = 8.0,
) -> dict[str, Any]:
    """根据天气配置中的 provider 调度对应的天气数据源。"""
    cfg = normalize_weather_config(config)
    provider = cfg["provider"]
    lat = float(cfg["latitude"])
    lon = float(cfg["longitude"])
    city = str(cfg["city_name"])
    loc_key = str(cfg.get("location_key") or "")

    if provider == "xiaomi":
        return fetch_xiaomi_weather(
            loc_key,
            lat,
            lon,
            city_name=city,
            language=language,
            timeout=timeout,
        )
    if provider == "met_norway":
        return fetch_met_norway_weather(lat, lon, timeout=timeout)
    if provider == "wttr":
        return fetch_wttr_weather(lat, lon, city_name=city, timeout=timeout)
    return fetch_open_meteo_weather(lat, lon, timeout=timeout)
