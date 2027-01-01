"""DeskDrawer 官方「天气」独立子包入口（modules/weather/plugin.py）。"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from desktop_drawer.contracts.plugin import (
    DrawerView,
    HostContext,
    PluginCapability,
    PluginManifest,
    PluginSource,
    SizeHint,
)

from .model import normalize_weather_config

_MODULE_DIR = Path(__file__).resolve().parent


class WeatherPlugin:
    """天气官方模块（支持小米天气 / Open-Meteo / MET Norway / wttr.in，城市搜索、坐标编辑与网络自动定位）。"""

    def __init__(self) -> None:
        self._manifest = PluginManifest(
            id="weather",
            name="天气",
            version="0.2.0",
            api_version=1,
            source=PluginSource.OFFICIAL,
            capabilities=(PluginCapability.STORAGE, PluginCapability.NETWORK),
            size_hint=SizeHint(
                min_height=76,
                preferred_height=104,
                max_height=240,
                resizable=True,
            ),
            description="支持小米天气、Open-Meteo、MET Norway 与 wttr.in 多数据源，支持城市搜索、经纬度配置、网络定位与未来三日预报。",
        )
        self._ctx: HostContext | None = None
        self._bridge: Any = None
        self._draft_fallback: dict[str, Any] = normalize_weather_config(None)
        self._unsubscribers: list[Callable[[], None]] = []

    @property
    def manifest(self) -> PluginManifest:
        return self._manifest

    def on_mount(self, ctx: HostContext) -> None:
        self._ctx = ctx
        self._draft_fallback = normalize_weather_config(ctx.get_config())
        self._unsubscribers.append(
            ctx.subscribe_event("language_changed", self._on_language_changed)
        )

    def create_view(self, ctx: HostContext) -> DrawerView:
        bridge = self._ensure_bridge(ctx)
        return DrawerView(qml_path=_MODULE_DIR / "widget.qml", bridge=bridge)

    def create_settings_view(self, ctx: HostContext) -> DrawerView | None:
        bridge = self._ensure_bridge(ctx)
        return DrawerView(qml_path=_MODULE_DIR / "settings.qml", bridge=bridge)

    def collect_settings_draft(self) -> dict[str, Any]:
        if self._bridge is not None:
            return self._bridge.collect_draft()
        return dict(self._draft_fallback)

    def apply_settings(self, data: dict[str, Any]) -> None:
        normalized = normalize_weather_config(data)
        self._draft_fallback = normalized
        if self._bridge is not None:
            self._bridge.apply_config(normalized)

    def on_unmount(self) -> None:
        for unsub in reversed(self._unsubscribers):
            try:
                unsub()
            except Exception:
                pass
        self._unsubscribers.clear()
        if self._bridge is not None:
            self._bridge.stop()

    def dispose(self) -> None:
        self.on_unmount()
        if self._bridge is not None:
            try:
                self._bridge.deleteLater()
            except Exception:
                pass
            self._bridge = None
        self._ctx = None

    def _ensure_bridge(self, ctx: HostContext) -> Any:
        if self._bridge is None:
            from .widget import WeatherBridge

            self._bridge = WeatherBridge(ctx)
            self._bridge.apply_config(self._draft_fallback)
        return self._bridge

    def _on_language_changed(self, _payload: dict[str, Any]) -> None:
        if self._bridge is not None:
            self._bridge.refresh_locale()


def create_plugin() -> WeatherPlugin:
    return WeatherPlugin()
