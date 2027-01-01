"""DeskDrawer 官方「日程 / 课表」独立子包入口（modules/schedule/plugin.py）。"""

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

from .model import normalize_schedule_config

_MODULE_DIR = Path(__file__).resolve().parent


class SchedulePlugin:
    """日程 / 课表官方模块（支持 ClassIsland / CSES 课表导入导出与实时课程进度）。"""

    def __init__(self) -> None:
        self._manifest = PluginManifest(
            id="schedule",
            name="日程/课表",
            version="0.1.0",
            api_version=1,
            source=PluginSource.OFFICIAL,
            capabilities=(PluginCapability.STORAGE,),
            size_hint=SizeHint(
                min_height=92,
                preferred_height=148,
                max_height=340,
                resizable=True,
            ),
            description="支持 ClassIsland / CSES 课表导入导出、单双周轮换与实时上下课进度提醒。",
        )
        self._ctx: HostContext | None = None
        self._bridge: Any = None
        self._draft_fallback: dict[str, Any] = normalize_schedule_config(None)
        self._unsubscribers: list[Callable[[], None]] = []

    @property
    def manifest(self) -> PluginManifest:
        return self._manifest

    def on_mount(self, ctx: HostContext) -> None:
        self._ctx = ctx
        self._draft_fallback = normalize_schedule_config(ctx.get_config())
        self._unsubscribers.append(
            ctx.subscribe_event("language_changed", self._on_language_changed)
        )
        self._unsubscribers.append(
            ctx.subscribe_event("time_source_changed", self._on_time_source_changed)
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
        normalized = normalize_schedule_config(data)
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
            from .widget import ScheduleBridge

            self._bridge = ScheduleBridge(ctx)
            self._bridge.apply_config(self._draft_fallback)
        return self._bridge

    def _on_language_changed(self, _payload: dict[str, Any]) -> None:
        if self._bridge is not None:
            self._bridge.refresh_locale()

    def _on_time_source_changed(self, _payload: dict[str, Any]) -> None:
        if self._bridge is not None:
            self._bridge.refresh_now()


def create_plugin() -> SchedulePlugin:
    return SchedulePlugin()
