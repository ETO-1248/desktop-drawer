"""DeskDrawer 官方「启动器」独立子包入口（modules/launcher/plugin.py）。"""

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

from .model import normalize_launcher_config

_MODULE_DIR = Path(__file__).resolve().parent


class LauncherPlugin:
    """启动器官方模块（实现 DrawerPlugin + ConfigurablePlugin 契约）。"""

    def __init__(self) -> None:
        self._manifest = PluginManifest(
            id="launcher",
            name="启动器",
            version="0.1.0",
            api_version=1,
            source=PluginSource.OFFICIAL,
            capabilities=(PluginCapability.STORAGE, PluginCapability.SHELL_LAUNCH),
            size_hint=SizeHint(
                min_height=170,
                preferred_height=200,
                max_height=300,
                resizable=True,
            ),
            description="紧凑 4×2 磁贴启动器，支持文件、文件夹、.lnk/.url、网址与系统命令及失效检测。",
        )
        self._ctx: HostContext | None = None
        self._bridge: Any = None
        self._draft_fallback: dict[str, Any] = normalize_launcher_config(None)
        self._unsubscribers: list[Callable[[], None]] = []

    @property
    def manifest(self) -> PluginManifest:
        return self._manifest

    def on_mount(self, ctx: HostContext) -> None:
        self._ctx = ctx
        defaults = [
            {"id": "tile-1", "label": ctx.tr("launcher.default.1"), "target": "explorer.exe", "icon_override": ""},
            {"id": "tile-2", "label": ctx.tr("launcher.default.2"), "target": "ms-settings:", "icon_override": ""},
            {"id": "tile-3", "label": ctx.tr("launcher.default.3"), "target": "taskmgr.exe", "icon_override": ""},
            {"id": "tile-4", "label": ctx.tr("launcher.default.4"), "target": "calc.exe", "icon_override": ""},
            {"id": "tile-5", "label": ctx.tr("launcher.default.5"), "target": "notepad.exe", "icon_override": ""},
            {"id": "tile-6", "label": ctx.tr("launcher.default.6"), "target": "mspaint.exe", "icon_override": ""},
            {"id": "tile-7", "label": ctx.tr("launcher.default.7"), "target": "~", "icon_override": ""},
            {"id": "tile-8", "label": ctx.tr("launcher.default.8"), "target": "https://github.com/ETO-1248/desktop-drawer", "icon_override": ""},
        ]
        self._draft_fallback = normalize_launcher_config(ctx.get_config(), default_items=defaults)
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
        normalized = normalize_launcher_config(data)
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
            from .widget import LauncherBridge

            self._bridge = LauncherBridge(ctx)
            self._bridge.apply_config(self._draft_fallback)
        return self._bridge

    def _on_language_changed(self, _payload: dict[str, Any]) -> None:
        if self._bridge is not None:
            self._bridge.refresh_locale()


def create_plugin() -> LauncherPlugin:
    return LauncherPlugin()
