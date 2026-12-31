"""DeskDrawer 官方「资讯/公告」独立子包入口（modules/news/plugin.py）。"""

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

from .model import normalize_news_config

_MODULE_DIR = Path(__file__).resolve().parent


class NewsPlugin:
    """资讯/公告官方模块（实现 DrawerPlugin + ConfigurablePlugin 契约）。"""

    def __init__(self) -> None:
        self._manifest = PluginManifest(
            id="news",
            name="资讯/公告",
            version="0.1.0",
            api_version=1,
            source=PluginSource.OFFICIAL,
            capabilities=(PluginCapability.STORAGE,),
            size_hint=SizeHint(
                min_height=82,
                preferred_height=108,
                max_height=240,
                resizable=True,
            ),
            description="独立公告与资讯栏，支持分级标签、增删改排序与总控保存。",
        )
        self._ctx: HostContext | None = None
        self._bridge: Any = None
        self._draft_fallback: dict[str, Any] = normalize_news_config(None)
        self._unsubscribers: list[Callable[[], None]] = []

    @property
    def manifest(self) -> PluginManifest:
        return self._manifest

    def on_mount(self, ctx: HostContext) -> None:
        self._ctx = ctx
        defaults = [
            {
                "id": "news-1",
                "tag": ctx.tr("news.default.1.tag"),
                "text": ctx.tr("news.default.1.text"),
                "level": "info",
            },
            {
                "id": "news-2",
                "tag": ctx.tr("news.default.2.tag"),
                "text": ctx.tr("news.default.2.text"),
                "level": "success",
            },
        ]
        self._draft_fallback = normalize_news_config(ctx.get_config(), default_items=defaults)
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
        normalized = normalize_news_config(data)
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
            from .widget import NewsBridge

            self._bridge = NewsBridge(ctx)
            self._bridge.apply_config(self._draft_fallback)
        return self._bridge

    def _on_language_changed(self, _payload: dict[str, Any]) -> None:
        if self._bridge is not None:
            self._bridge.refresh_locale()


def create_plugin() -> NewsPlugin:
    return NewsPlugin()
