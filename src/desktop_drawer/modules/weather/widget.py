"""天气模块 QML 桥接对象（WeatherBridge）：后台异步拉取 Open-Meteo 实时天气、磁盘缓存与城市搜索。"""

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
    REFRESH_PRESETS_MIN,
    fetch_open_meteo_weather,
    format_temp,
    normalize_weather_config,
    search_cities_open_meteo,
    wmo_weather_info,
)


class WeatherBridge(QObject):
    """暴露给 weather widget.qml 与 settings.qml 的实时天气与城市搜索桥。"""

    weatherChanged = Signal()
    configChanged = Signal()
    searchChanged = Signal()
    stringsChanged = Signal()
    draftChanged = Signal()
    refreshFinished = Signal(bool, str)

    _weatherFetched = Signal(int, object, bool)
    _citySearchDone = Signal(int, object)

    def __init__(self, ctx: HostContext, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._ctx = ctx
        self._config: dict[str, Any] = normalize_weather_config(ctx.get_config())
        self._strings: dict[str, str] = self._collect_strings()

        self._snapshot: dict[str, Any] | None = None
        self._loading: bool = False
        self._error_text: str = ""
        self._searching: bool = False
        self._search_results: list[dict[str, Any]] = []
        self._fetch_gen: int = 0
        self._search_gen: int = 0

        self._weatherFetched.connect(self._on_weather_fetched)
        self._citySearchDone.connect(self._on_city_search_done)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._on_timer_refresh)

        self._load_cache()
        self._restart_timer()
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
            lat = float(raw.get("latitude", 999))
            lon = float(raw.get("longitude", 999))
            if abs(lat - self._config["latitude"]) < 0.02 and abs(lon - self._config["longitude"]) < 0.02:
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
        lat = float(self._config["latitude"])
        lon = float(self._config["longitude"])
        self._loading = True
        self._error_text = ""
        self.weatherChanged.emit()

        def _worker() -> None:
            try:
                snap = fetch_open_meteo_weather(lat, lon, timeout=8.0)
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
        if isinstance(payload, list):
            self._search_results = payload
        else:
            self._search_results = []
        self.searchChanged.emit()

    def refresh_locale(self) -> None:
        self._strings = self._collect_strings()
        self.stringsChanged.emit()
        self.weatherChanged.emit()

    def collect_draft(self) -> dict[str, Any]:
        return normalize_weather_config(self._config)

    def apply_config(self, data: dict[str, Any] | None) -> None:
        prev_lat = self._config.get("latitude")
        prev_lon = self._config.get("longitude")
        self._config = normalize_weather_config(data)
        self._restart_timer()
        self.configChanged.emit()
        if prev_lat != self._config["latitude"] or prev_lon != self._config["longitude"]:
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

    # ---------- 供 QML 读取的实时天气属性 ----------
    @Property("QVariantMap", notify=stringsChanged)
    def strings(self) -> dict[str, str]:
        return dict(self._strings)

    @Property(str, notify=configChanged)
    def cityName(self) -> str:
        return str(self._config["city_name"])

    @Property(str, notify=configChanged)
    def cityDisplay(self) -> str:
        city = str(self._config["city_name"])
        reg = str(self._config.get("region") or "")
        return f"{city} · {reg}" if reg else city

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
        # 展示未来 3 天（跳过 index 0 的今天）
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

    @Property("QVariantList", notify=searchChanged)
    def searchResults(self) -> list[dict[str, Any]]:
        return list(self._search_results)

    # ---------- 交互与设置槽 ----------
    @Slot()
    def refreshNow(self) -> None:
        self._start_fetch(manual=True)

    @Slot(str)
    def searchCity(self, query: str) -> None:
        q = str(query or "").strip()
        if not q:
            self._search_results = []
            self._searching = False
            self.searchChanged.emit()
            return
        self._search_gen += 1
        gen = self._search_gen
        self._searching = True
        self.searchChanged.emit()
        lang = getattr(self._ctx, "locale", "zh_CN")

        def _worker() -> None:
            try:
                rows = search_cities_open_meteo(q, language=str(lang), count=8, timeout=6.0)
            except Exception:
                rows = []
            self._citySearchDone.emit(gen, rows)

        threading.Thread(target=_worker, name="deskdrawer-weather-geo", daemon=True).start()

    @Slot(str, str, float, float)
    def selectCity(self, name: str, region: str, latitude: float, longitude: float) -> None:
        clean_name = str(name or "").strip()
        if not clean_name:
            return
        self._config["city_name"] = clean_name
        self._config["region"] = str(region or "").strip()
        self._config["latitude"] = round(float(latitude), 4)
        self._config["longitude"] = round(float(longitude), 4)
        self._config = normalize_weather_config(self._config)
        self._snapshot = None
        self._search_results = []
        self.configChanged.emit()
        self.searchChanged.emit()
        self.weatherChanged.emit()
        self.draftChanged.emit()
        self._start_fetch(manual=False)

    @Slot(int)
    def selectPresetCity(self, index: int) -> None:
        if 0 <= index < len(PRESET_CITIES):
            c = PRESET_CITIES[index]
            self.selectCity(c["name"], c["region"], c["latitude"], c["longitude"])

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
