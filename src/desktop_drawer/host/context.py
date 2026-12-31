"""DeskDrawer 宿主事件总线与受控 HostContext 实现。

约定要点：
- 每个模块/插件获得各自独立的 HostContextImpl 实例，配置与缓存路径按 source/id 物理隔离。
- 事件总线仅用于只读通知级广播（language_changed / theme_changed / config_saved 等）。
- 配置读写统一走 AtomicJsonStore，确保写入原子性与坏文件隔离。
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
import logging
from pathlib import Path
from typing import Any

from desktop_drawer.contracts.plugin import PluginSource
from desktop_drawer.contracts.storage import SaveSource, StorageRoots
from desktop_drawer.persistence.atomic_store import AtomicJsonStore
from desktop_drawer.utils.i18n import LocaleManager

logger = logging.getLogger(__name__)


class EventBus:
    """进程内轻量只读广播总线。"""

    def __init__(self) -> None:
        self._subscribers: dict[str, list[Callable[[dict[str, Any]], None]]] = {}

    def subscribe(
        self,
        event_name: str,
        handler: Callable[[dict[str, Any]], None],
    ) -> Callable[[], None]:
        handlers = self._subscribers.setdefault(event_name, [])
        if handler not in handlers:
            handlers.append(handler)

        def unsubscribe() -> None:
            bucket = self._subscribers.get(event_name)
            if bucket and handler in bucket:
                bucket.remove(handler)

        return unsubscribe

    def emit(self, event_name: str, payload: dict[str, Any] | None = None) -> None:
        data = dict(payload) if payload is not None else {}
        for handler in list(self._subscribers.get(event_name, ())):
            try:
                handler(data)
            except Exception as exc:
                logger.warning("事件 %s 监听器执行异常: %s", event_name, exc)


class HostContextImpl:
    """满足 HostContext 契约的受控宿主上下文实现。"""

    def __init__(
        self,
        *,
        plugin_id: str,
        source: PluginSource,
        roots: StorageRoots,
        locale_manager: LocaleManager,
        event_bus: EventBus,
        now_provider: Callable[[], datetime] | None = None,
    ) -> None:
        self._plugin_id = roots.validate_component_id(plugin_id)
        self._source = source
        self._roots = roots
        self._locale_manager = locale_manager
        self._event_bus = event_bus
        self._now_provider = now_provider or (lambda: datetime.now().astimezone())
        self._namespace = f"{source.value}:{self._plugin_id}"
        self._config_path = roots.config_path_for(source, self._plugin_id)
        self._cache_dir = roots.cache_dir_for(source, self._plugin_id)
        self._store = AtomicJsonStore(self._config_path, default_factory=dict, debounce_ms=0)
        self._logger = logging.getLogger(f"desktop_drawer.component.{source.value}.{self._plugin_id}")

    @property
    def plugin_id(self) -> str:
        return self._plugin_id

    @property
    def source(self) -> PluginSource:
        return self._source

    @property
    def config_path(self) -> Path:
        return self._config_path

    @property
    def cache_dir(self) -> Path:
        self._cache_dir.mkdir(parents=True, exist_ok=True)
        return self._cache_dir

    @property
    def locale(self) -> str:
        return self._locale_manager.locale

    def tr(self, key: str, **kwargs: Any) -> str:
        localized = self._locale_manager.tr(key, namespace=self._namespace, **kwargs)
        if localized != key:
            return localized
        return self._locale_manager.tr(key, **kwargs)

    def export_strings(self) -> dict[str, str]:
        """导出核心词条与当前组件命名空间合并后的字典（供组件 QML 使用）。"""
        merged = self._locale_manager.export()
        merged.update(self._locale_manager.export(namespace=self._namespace))
        return merged

    def get_config(self) -> dict[str, Any]:
        snapshot = self._store.load()
        return dict(snapshot.data) if isinstance(snapshot.data, dict) else {}

    def save_config(self, data: dict[str, Any], *, immediate: bool = False) -> None:
        if not isinstance(data, dict):
            raise TypeError("模块配置必须为 dict")
        result = self._store.save(
            dict(data),
            source=SaveSource.SETTINGS_HUB if immediate else SaveSource.DRAWER_QUICK,
            immediate=immediate,
        )
        if not result.ok:
            raise OSError(f"保存组件配置失败 ({self._config_path}): {result.message}")

    def now_iso(self) -> str:
        return self._now_provider().isoformat()

    def log(self, level: str, message: str, **fields: Any) -> None:
        numeric = getattr(logging, str(level).upper(), logging.INFO)
        if fields:
            extra_text = " ".join(f"{k}={v!r}" for k, v in fields.items())
            self._logger.log(numeric, "%s | %s", message, extra_text)
        else:
            self._logger.log(numeric, "%s", message)

    def emit_event(self, event_name: str, payload: dict[str, Any] | None = None) -> None:
        self._event_bus.emit(event_name, payload)

    def subscribe_event(
        self,
        event_name: str,
        handler: Callable[[dict[str, Any]], None],
    ) -> Callable[[], None]:
        return self._event_bus.subscribe(event_name, handler)
