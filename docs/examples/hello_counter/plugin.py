"""DeskDrawer 第三方插件示例：最小计数器与便签（演示 DrawerPlugin + ConfigurablePlugin）。"""

from __future__ import annotations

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

from .widget import HelloCounterBridge

_DIR = Path(__file__).resolve().parent


class HelloCounterPlugin:
    """最小第三方插件示例：实现 DrawerPlugin 与可选 ConfigurablePlugin。"""

    def __init__(self) -> None:
        self._manifest = PluginManifest(
            id="hello_counter",
            name="示例计数器",
            version="0.1.0",
            api_version=1,
            source=PluginSource.THIRD_PARTY,
            capabilities=(PluginCapability.STORAGE,),
            size_hint=SizeHint(min_height=84, preferred_height=112, max_height=200),
            description="最小第三方插件示例：演示隔离配置、QML 内容视图与总控设置页。",
        )
        self._bridge: HelloCounterBridge | None = None

    @property
    def manifest(self) -> PluginManifest:
        return self._manifest

    def on_mount(self, ctx: HostContext) -> None:
        self._bridge = HelloCounterBridge(ctx)

    def create_view(self, ctx: HostContext) -> DrawerView:
        if self._bridge is None:
            self._bridge = HelloCounterBridge(ctx)
        return DrawerView(qml_path=_DIR / "widget.qml", bridge=self._bridge)

    def create_settings_view(self, ctx: HostContext) -> DrawerView | None:
        if self._bridge is None:
            self._bridge = HelloCounterBridge(ctx)
        return DrawerView(qml_path=_DIR / "settings.qml", bridge=self._bridge)

    def collect_settings_draft(self) -> dict[str, Any]:
        if self._bridge is None:
            return {}
        return self._bridge.export_config()

    def apply_settings(self, data: dict[str, Any]) -> None:
        if self._bridge is not None:
            self._bridge.apply_config(data)

    def on_unmount(self) -> None:
        if self._bridge is not None:
            self._bridge.cleanup()

    def dispose(self) -> None:
        self.on_unmount()
        self._bridge = None


def create_plugin() -> HelloCounterPlugin:
    return HelloCounterPlugin()
