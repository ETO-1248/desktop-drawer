"""天气模块 QML 桥接对象（WeatherBridge）：多源异步天气拉取、小米/全球城市搜索、坐标编辑、IP 自动定位与磁盘缓存。"""

from __future__ import annotations

from datetime import date, datetime
import json
from pathlib import Path
import threading
from typing import Any

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot

from desktop_drawer.contracts.plugin import HostContext

from .model import (
    PRESET_CITIES,
    WEATHER_PROVIDERS,
    fetch_weather_for_config,
    find_preset_location_key,
    format_temp,
    normalize_weather_config,
    provider_uses_coords,
    resolve_located_city,
    search_cities_for_provider,
    wmo_weather_info,
)


class WeatherBridge(QObject):
    """暴露给 weather widget.qml 与 settings.qml 的多源天气、城市搜索与定位桥。"""

    weatherChanged = Signal()
    configChanged = Signal()
    searchChanged = Signal()
    locateChanged = Signal()
    stringsChanged = Signal()
    draftChanged = Signal()
    refreshFinished = Signal(bool, str)
    locateFinished = Signal(bool, str)

    _weatherFetched = Signal(int, object, bool)
    _citySearchDone = Signal(int, object)
    _locateDone = Signal(int, object, bool)

    def __init__(self, ctx: HostContext, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._ctx = ctx
        self._config: dict[str, Any] = normalize_weather_config(ctx.get_config())
        self._strings: dict[str, str] = self._collect_strings()

        self._snapshot: dict[str, Any] | None = None
        self._loading: bool = False
        self._error_text: str = ""
        self._searching: bool = False
        self._has_searched: bool = False
        self._search_results: list[dict[str, Any]] = []
        self._locating: bool = False
        self._fetch_gen: int = 0
        self._search_gen: int = 0
        self._locate_gen: int = 0

        self._weatherFetched.connect(self._on_weather_fetched)
        self._citySearchDone.connect(self._on_city_search_done)
        self._locateDone.connect(self._on_locate_done)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._on_timer_refresh)

        self._load_cache()
        self._restart_timer()
        if self._config.get("auto_locate"):
            QTimer.singleShot(300, lambda: self._start_locate(manual=False))
        else:
            QTimer.singleShot(300, lambda: self._start_fetch(manual=False))

    def _cache_file(self) -> Path:
        return self._ctx.cache_dir / "weather_cache.json"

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

    def _load_cache(self) -> None:
        path = self._cache_file()
        if not path.is_file():
            return
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                return
            cached_provider = str(raw.get("provider") or "open_meteo")
            if cached_provider != self._config["provider"]:
                return
            if self._config["provider"] == "xiaomi":
                cached_key = str(raw.get("location_key") or "")
                cur_key = str(self._config.get("location_key") or "")
                if cur_key and cached_key and cached_key != cur_key:
                    return
                if not cur_key and raw.get("city_name") != self._config["city_name"]:
                    return
            else:
                lat = float(raw.get("latitude", 999))
                lon = float(raw.get("longitude", 999))
                if abs(lat - self._config["latitude"]) >= 0.02 or abs(lon - self._config["longitude"]) >= 0.02:
                    return
            snap = raw.get("snapshot")
            if isinstance(snap, dict) and snap.get("ok"):
                self._snapshot = snap
                self.weatherChanged.emit()
        except Exception:
            pass

    def _save_cache(self, snap: dict[str, Any]) -> None:
        try:
            path = self._cache_file()
            path.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "provider": self._config["provider"],
                "location_key": self._config.get("location_key", ""),
                "latitude": self._config["latitude"],
                "longitude": self._config["longitude"],
                "city_name": self._config["city_name"],
                "snapshot": snap,
            }
            path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    def _restart_timer(self) -> None:
        mins = max(10, int(self._config.get("refresh_minutes", 30)))
        self._timer.setInterval(mins * 60 * 1000)
        self._timer.start()

    def _on_timer_refresh(self) -> None:
        self._start_fetch(manual=False)

    def _start_fetch(self, *, manual: bool) -> None:
        self._fetch_gen += 1
        gen = self._fetch_gen
        cfg_copy = dict(self._config)
        lang = str(getattr(self._ctx, "locale", "zh_CN"))
        self._loading = True
        self._error_text = ""
        self.weatherChanged.emit()

        def _worker() -> None:
            try:
                snap = fetch_weather_for_config(cfg_copy, language=lang, timeout=8.0)
                self._weatherFetched.emit(gen, snap, manual)
            except Exception as exc:
                self._weatherFetched.emit(gen, {"ok": False, "error": str(exc)}, manual)

        threading.Thread(target=_worker, name="deskdrawer-weather", daemon=True).start()

    def _on_weather_fetched(self, gen: int, payload: object, manual: bool) -> None:
        if gen != self._fetch_gen:
            return
        self._loading = False
        if isinstance(payload, dict) and payload.get("ok"):
            self._snapshot = payload
            self._error_text = ""
            self._save_cache(payload)
            self.weatherChanged.emit()
            if manual:
                self.refreshFinished.emit(True, self._tr("weather.settings.refreshOk", "Weather updated"))
        else:
            err = payload.get("error", "") if isinstance(payload, dict) else str(payload)
            self._error_text = err
            self.weatherChanged.emit()
            if manual:
                self.refreshFinished.emit(False, self._tr("weather.settings.refreshFailed", "Refresh failed"))

    def _on_city_search_done(self, gen: int, payload: object) -> None:
        if gen != self._search_gen:
            return
        self._searching = False
        self._has_searched = True
        if isinstance(payload, list):
            self._search_results = payload
        else:
            self._search_results = []
        self.searchChanged.emit()

    def _start_locate(self, *, manual: bool) -> None:
        self._locate_gen += 1
        gen = self._locate_gen
        provider = str(self._config["provider"])
        lang = str(getattr(self._ctx, "locale", "zh_CN"))
        self._locating = True
        self.locateChanged.emit()

        def _worker() -> None:
            try:
                info = resolve_located_city(provider, language=lang, timeout=6.0)
                self._locateDone.emit(gen, {"ok": True, **info}, manual)
            except Exception as exc:
                self._locateDone.emit(gen, {"ok": False, "error": str(exc)}, manual)

        threading.Thread(target=_worker, name="deskdrawer-weather-locate", daemon=True).start()

    def _on_locate_done(self, gen: int, payload: object, manual: bool) -> None:
        if gen != self._locate_gen:
            return
        self._locating = False
        self.locateChanged.emit()

        if isinstance(payload, dict) and payload.get("ok"):
            self._config["city_name"] = str(payload.get("city_name") or self._config["city_name"])
            self._config["region"] = str(payload.get("region") or "")
            self._config["latitude"] = round(float(payload.get("latitude", self._config["latitude"])), 4)
            self._config["longitude"] = round(float(payload.get("longitude", self._config["longitude"])), 4)
            self._config["location_key"] = str(payload.get("location_key") or "")
            self._config = normalize_weather_config(self._config)
            self._snapshot = None
            self.configChanged.emit()
            self.weatherChanged.emit()
            if manual:
                self.draftChanged.emit()
                msg = self._tr(
                    "weather.settings.locateOk",
                    "Located: {city}",
                    city=f"{self._config['city_name']} ({self._config['latitude']:.4f}, {self._config['longitude']:.4f})",
                )
                self.locateFinished.emit(True, msg)
            self._start_fetch(manual=False)
        else:
            if manual:
                self.locateFinished.emit(False, self._tr("weather.settings.locateFailed", "Location failed"))
            else:
                self._start_fetch(manual=False)

    def refresh_locale(self) -> None:
        self._strings = self._collect_strings()
        self.stringsChanged.emit()
        self.configChanged.emit()
        self.weatherChanged.emit()

    def collect_draft(self) -> dict[str, Any]:
        return normalize_weather_config(self._config)

    def apply_config(self, data: dict[str, Any] | None) -> None:
        prev_key = (
            self._config.get("provider"),
            self._config.get("location_key"),
            self._config.get("latitude"),
            self._config.get("longitude"),
            self._config.get("city_name"),
        )
        self._config = normalize_weather_config(data)
        self._restart_timer()
        self.configChanged.emit()
        new_key = (
            self._config.get("provider"),
            self._config.get("location_key"),
            self._config.get("latitude"),
            self._config.get("longitude"),
            self._config.get("city_name"),
        )
        if prev_key != new_key:
            self._snapshot = None
            self._load_cache()
            self.weatherChanged.emit()
            self._start_fetch(manual=False)
        else:
            self.weatherChanged.emit()

    def stop(self) -> None:
        self._timer.stop()

    def _format_forecast_day_label(self, iso_str: str, offset: int) -> str:
        if offset == 1:
            return self._tr("weather.day.tomorrow", "Tomorrow")
        if offset == 2:
            return self._tr("weather.day.dayAfter", "In 2 days")
        try:
            d = date.fromisoformat(iso_str)
            day_keys = [
                "weather.wd.mon",
                "weather.wd.tue",
                "weather.wd.wed",
                "weather.wd.thu",
                "weather.wd.fri",
                "weather.wd.sat",
                "weather.wd.sun",
            ]
            return self._tr(day_keys[d.weekday()], iso_str[5:])
        except ValueError:
            return iso_str[5:]

    # ---------- 供 QML 读取的配置与多源属性 ----------
    @Property("QVariantMap", notify=stringsChanged)
    def strings(self) -> dict[str, str]:
        return dict(self._strings)

    @Property(str, notify=configChanged)
    def provider(self) -> str:
        return str(self._config["provider"])

    @Property(bool, notify=configChanged)
    def providerUsesCoords(self) -> bool:
        return provider_uses_coords(self._config["provider"])

    @Property(str, notify=configChanged)
    def providerDisplayName(self) -> str:
        cur = self._config["provider"]
        for item in WEATHER_PROVIDERS:
            if item["id"] == cur:
                return self._tr(item["label_key"], item["fallback"])
        return cur

    @Property("QVariantList", notify=stringsChanged)
    def providerOptions(self) -> list[dict[str, Any]]:
        return [
            {
                "id": item["id"],
                "label": self._tr(item["label_key"], item["fallback"]),
                "usesCoords": item["mode"] == "coords",
            }
            for item in WEATHER_PROVIDERS
        ]

    @Property(str, notify=configChanged)
    def cityName(self) -> str:
        return str(self._config["city_name"])

    @Property(str, notify=configChanged)
    def cityDisplay(self) -> str:
        city = str(self._config["city_name"])
        reg = str(self._config.get("region") or "")
        return f"{city} · {reg}" if reg else city

    @Property(str, notify=configChanged)
    def locationKey(self) -> str:
        return str(self._config.get("location_key") or "")

    @Property(float, notify=configChanged)
    def latitude(self) -> float:
        return float(self._config["latitude"])

    @Property(float, notify=configChanged)
    def longitude(self) -> float:
        return float(self._config["longitude"])

    @Property(str, notify=configChanged)
    def latitudeText(self) -> str:
        return f"{float(self._config['latitude']):.4f}"

    @Property(str, notify=configChanged)
    def longitudeText(self) -> str:
        return f"{float(self._config['longitude']):.4f}"

    @Property(str, notify=configChanged)
    def coordinatesDisplay(self) -> str:
        return f"{float(self._config['latitude']):.4f}, {float(self._config['longitude']):.4f}"

    @Property(bool, notify=configChanged)
    def autoLocate(self) -> bool:
        return bool(self._config.get("auto_locate", False))

    @Property(bool, notify=locateChanged)
    def locating(self) -> bool:
        return self._locating

    @Property(str, notify=configChanged)
    def unit(self) -> str:
        return str(self._config["unit"])

    @Property(int, notify=configChanged)
    def refreshMinutes(self) -> int:
        return int(self._config["refresh_minutes"])

    @Property(bool, notify=configChanged)
    def showDetails(self) -> bool:
        return bool(self._config["show_details"])

    @Property(bool, notify=configChanged)
    def showForecast(self) -> bool:
        return bool(self._config["show_forecast"])

    @Property("QVariantList", constant=True)
    def presetCities(self) -> list[dict[str, Any]]:
        return [
            {**item, "label": f"{item['name']} · {item['region']}"}
            for item in PRESET_CITIES
        ]

    # ---------- 实时天气展示属性 ----------
    @Property(bool, notify=weatherChanged)
    def hasData(self) -> bool:
        return bool(self._snapshot and self._snapshot.get("ok"))

    @Property(bool, notify=weatherChanged)
    def loading(self) -> bool:
        return self._loading

    @Property(str, notify=weatherChanged)
    def temperatureText(self) -> str:
        if not self._snapshot:
            return "--°"
        return format_temp(self._snapshot.get("temp_c"), self.unit, with_unit=False)

    @Property(str, notify=weatherChanged)
    def conditionText(self) -> str:
        if not self._snapshot:
            if self._loading:
                return self._tr("weather.loading", "Updating…")
            if self._error_text:
                return self._tr("weather.offline", "Offline")
            return "--"
        key, _icon, _color = wmo_weather_info(
            int(self._snapshot.get("weather_code", 0)),
            is_day=bool(self._snapshot.get("is_day", True)),
        )
        return self._tr(key, "Cloudy")

    @Property(str, notify=weatherChanged)
    def weatherIcon(self) -> str:
        if not self._snapshot:
            return "ic_fluent_weather_cloudy_20_regular"
        _key, icon_name, _color = wmo_weather_info(
            int(self._snapshot.get("weather_code", 0)),
            is_day=bool(self._snapshot.get("is_day", True)),
        )
        return icon_name

    @Property(str, notify=weatherChanged)
    def weatherAccent(self) -> str:
        if not self._snapshot:
            return "#F59E0B"
        _key, _icon_name, color = wmo_weather_info(
            int(self._snapshot.get("weather_code", 0)),
            is_day=bool(self._snapshot.get("is_day", True)),
        )
        return color

    @Property(str, notify=weatherChanged)
    def detailLine(self) -> str:
        if not self._snapshot:
            return ""
        u = self.unit
        hi = format_temp(self._snapshot.get("today_max_c"), u, with_unit=False)
        lo = format_temp(self._snapshot.get("today_min_c"), u, with_unit=False)
        feels = format_temp(self._snapshot.get("feels_c"), u, with_unit=False)
        hum = int(self._snapshot.get("humidity", 0))
        feels_label = self._tr("weather.feelsLike", "Feels")
        return f"{lo} / {hi} · {feels_label} {feels} · {hum}%"

    @Property(str, notify=weatherChanged)
    def compactRangeLine(self) -> str:
        if not self._snapshot:
            return ""
        u = self.unit
        hi = format_temp(self._snapshot.get("today_max_c"), u, with_unit=False)
        lo = format_temp(self._snapshot.get("today_min_c"), u, with_unit=False)
        hum = int(self._snapshot.get("humidity", 0))
        return f"{lo} / {hi} · {hum}%"

    @Property("QVariantList", notify=weatherChanged)
    def forecastDays(self) -> list[dict[str, Any]]:
        if not self._snapshot:
            return []
        daily = self._snapshot.get("daily") or []
        u = self.unit
        out: list[dict[str, Any]] = []
        for offset, row in enumerate(daily[1:4], start=1):
            key, icon_name, accent = wmo_weather_info(int(row.get("weather_code", 0)), is_day=True)
            out.append(
                {
                    "label": self._format_forecast_day_label(str(row.get("date") or ""), offset),
                    "icon": icon_name,
                    "accent": accent,
                    "cond": self._tr(key, ""),
                    "range": f"{format_temp(row.get('min_c'), u, with_unit=False)} / {format_temp(row.get('max_c'), u, with_unit=False)}",
                }
            )
        return out

    @Property(str, notify=weatherChanged)
    def lastUpdatedText(self) -> str:
        if not self._snapshot or not self._snapshot.get("fetched_at"):
            if self._error_text:
                return self._tr("weather.offline", "Offline")
            return self._tr("weather.neverUpdated", "Not updated yet")
        try:
            dt = datetime.fromtimestamp(float(self._snapshot["fetched_at"]))
            return dt.strftime("%H:%M")
        except Exception:
            return ""

    @Property(bool, notify=searchChanged)
    def searching(self) -> bool:
        return self._searching

    @Property(bool, notify=searchChanged)
    def hasSearched(self) -> bool:
        return self._has_searched

    @Property("QVariantList", notify=searchChanged)
    def searchResults(self) -> list[dict[str, Any]]:
        return list(self._search_results)

    # ---------- 交互与设置槽 ----------
    @Slot()
    def refreshNow(self) -> None:
        self._start_fetch(manual=True)

    @Slot()
    def locateNow(self) -> None:
        self._start_locate(manual=True)

    @Slot(str)
    def setProvider(self, provider_id: str) -> None:
        pid = str(provider_id or "").strip().lower()
        if pid == self._config["provider"]:
            return
        self._config["provider"] = pid
        if pid == "xiaomi" and not self._config.get("location_key"):
            self._config["location_key"] = find_preset_location_key(self._config["city_name"])
        self._config = normalize_weather_config(self._config)
        self._snapshot = None
        self._search_results = []
        self._has_searched = False
        self._load_cache()
        self.configChanged.emit()
        self.searchChanged.emit()
        self.weatherChanged.emit()
        self.draftChanged.emit()
        self._start_fetch(manual=False)

    @Slot(bool)
    def setAutoLocate(self, enabled: bool) -> None:
        val = bool(enabled)
        if val == self._config["auto_locate"]:
            return
        self._config["auto_locate"] = val
        self.configChanged.emit()
        self.draftChanged.emit()
        if val:
            self._start_locate(manual=True)

    @Slot()
    def clearSearch(self) -> None:
        self._search_gen += 1
        self._searching = False
        self._has_searched = False
        self._search_results = []
        self.searchChanged.emit()

    @Slot(str)
    def searchCity(self, query: str) -> None:
        q = str(query or "").strip()
        if not q:
            self.clearSearch()
            return
        self._search_gen += 1
        gen = self._search_gen
        self._searching = True
        self._has_searched = False
        self.searchChanged.emit()
        provider = str(self._config["provider"])
        lang = str(getattr(self._ctx, "locale", "zh_CN"))

        def _worker() -> None:
            try:
                rows = search_cities_for_provider(provider, q, language=lang, count=12, timeout=6.0)
            except Exception:
                rows = []
            self._citySearchDone.emit(gen, rows)

        threading.Thread(target=_worker, name="deskdrawer-weather-geo", daemon=True).start()

    @Slot(str, str, float, float, str)
    def selectCityWithKey(
        self,
        name: str,
        region: str,
        latitude: float,
        longitude: float,
        location_key: str,
    ) -> None:
        clean_name = str(name or "").strip()
        if not clean_name:
            return
        self._config["city_name"] = clean_name
        self._config["region"] = str(region or "").strip()
        self._config["latitude"] = round(float(latitude), 4)
        self._config["longitude"] = round(float(longitude), 4)
        self._config["location_key"] = str(location_key or "").strip()
        self._config = normalize_weather_config(self._config)
        self._snapshot = None
        self._search_results = []
        self._has_searched = False
        self.configChanged.emit()
        self.searchChanged.emit()
        self.weatherChanged.emit()
        self.draftChanged.emit()
        self._start_fetch(manual=False)

    @Slot(str, str, float, float)
    def selectCity(self, name: str, region: str, latitude: float, longitude: float) -> None:
        self.selectCityWithKey(name, region, latitude, longitude, find_preset_location_key(name))

    @Slot(int)
    def selectPresetCity(self, index: int) -> None:
        if 0 <= index < len(PRESET_CITIES):
            c = PRESET_CITIES[index]
            self.selectCityWithKey(
                c["name"],
                c["region"],
                c["latitude"],
                c["longitude"],
                str(c.get("location_key") or ""),
            )

    @Slot(str, str, str)
    def applyCoordinates(self, lat_text: str, lon_text: str, display_name: str) -> None:
        try:
            lat = float(str(lat_text or "").strip())
            lon = float(str(lon_text or "").strip())
        except ValueError:
            self.locateFinished.emit(False, self._tr("weather.settings.invalidCoords", "Invalid latitude or longitude"))
            return
        if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
            self.locateFinished.emit(False, self._tr("weather.settings.invalidCoords", "Invalid latitude or longitude"))
            return

        label = str(display_name or "").strip() or f"{lat:.2f}, {lon:.2f}"
        self._config["city_name"] = label
        self._config["region"] = ""
        self._config["latitude"] = round(lat, 4)
        self._config["longitude"] = round(lon, 4)
        self._config["location_key"] = ""
        self._config = normalize_weather_config(self._config)
        self._snapshot = None
        self.configChanged.emit()
        self.weatherChanged.emit()
        self.draftChanged.emit()
        self.locateFinished.emit(
            True,
            self._tr(
                "weather.settings.coordsApplied",
                "Coordinates applied: {coords}",
                coords=f"{self._config['latitude']:.4f}, {self._config['longitude']:.4f}",
            ),
        )
        self._start_fetch(manual=False)

    @Slot(str)
    def setUnit(self, unit: str) -> None:
        u = "f" if str(unit).lower() == "f" else "c"
        if u == self._config["unit"]:
            return
        self._config["unit"] = u
        self.configChanged.emit()
        self.weatherChanged.emit()
        self.draftChanged.emit()

    @Slot(int)
    def setRefreshMinutes(self, minutes: int) -> None:
        clamped = max(10, min(180, int(minutes)))
        if clamped == self._config["refresh_minutes"]:
            return
        self._config["refresh_minutes"] = clamped
        self._restart_timer()
        self.configChanged.emit()
        self.draftChanged.emit()

    @Slot(bool)
    def setShowDetails(self, enabled: bool) -> None:
        val = bool(enabled)
        if val == self._config["show_details"]:
            return
        self._config["show_details"] = val
        self.configChanged.emit()
        self.weatherChanged.emit()
        self.draftChanged.emit()

    @Slot(bool)
    def setShowForecast(self, enabled: bool) -> None:
        val = bool(enabled)
        if val == self._config["show_forecast"]:
            return
        self._config["show_forecast"] = val
        self.configChanged.emit()
        self.weatherChanged.emit()
        self.draftChanged.emit()
