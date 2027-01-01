"""DeskDrawer 宿主内核（最小实现）：子包扫描、Manifest 校验与配置持久化。

本阶段提供：
- 官方 ``modules/<id>/`` 与第三方 ``Plugin/<id>/`` 独立子包扫描；
- ``plugin.py`` 必须导出 ``create_plugin()`` 工厂，并由插件提供 ``manifest``；
- 目录形态、ID 合法性、来源一致性、API 版本与重名冲突的拒载与墓碑记录；
- ``layout.json`` / ``settings.json`` 经过 ``AtomicJsonStore`` + ``SchemaMigrator`` 读写。
"""

from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import importlib.util
import logging
from pathlib import Path
import sys
import types
from typing import Any

from desktop_drawer.contracts.plugin import (
    DrawerPlugin,
    PluginManifest,
    PluginSource,
)
from desktop_drawer.contracts.storage import (
    DrawerBehaviorConfig,
    LayoutState,
    SaveResult,
    SaveSource,
    StorageRoots,
    TombstoneEntry,
    TombstoneReason,
)
from desktop_drawer.persistence.atomic_store import AtomicJsonStore
from desktop_drawer.persistence.migrations import SchemaMigrator, build_default_migrator
from desktop_drawer.utils.i18n import LocaleManager

logger = logging.getLogger(__name__)

SUPPORTED_API_VERSION = 1


def default_layout_dict() -> dict[str, Any]:
    """layout.json 的 v1 默认结构。"""
    return {
        "schema_version": 1,
        "slot_order": [],
        "hidden_slots": [],
        "drawer_anchor": "bottom",
        "size_overrides": {},
        "tombstones": {},
        "drawer_behaviors": {},
    }


def default_settings_dict() -> dict[str, Any]:
    """settings.json 的 v1 默认结构。"""
    return {
        "schema_version": 1,
        "theme": "auto",
        "language": "auto",
        "z_order_mode": "background",
        "time_sync": {
            "enabled": False,
            "source": "local",
            "mode": "app_offset",
            "server": "ntp.aliyun.com",
            "fallback_servers": ["cn.pool.ntp.org", "time.windows.com"],
            "sync_interval_min": 60,
        },
    }


def _int_or(value: Any, default: int) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return default
    return int(value)


def _layout_from_dict(data: dict[str, Any]) -> LayoutState:
    slot_order = [item for item in data.get("slot_order", []) if isinstance(item, str)]
    hidden_slots = [item for item in data.get("hidden_slots", []) if isinstance(item, str)]
    anchor = data.get("drawer_anchor", "bottom")
    if anchor not in ("bottom", "top"):
        anchor = "bottom"

    size_overrides = {
        str(key): _int_or(value, 0)
        for key, value in (data.get("size_overrides") or {}).items()
        if isinstance(key, str) and _int_or(value, 0) > 0
    }

    behaviors: dict[str, DrawerBehaviorConfig] = {}
    for drawer_id, raw in (data.get("drawer_behaviors") or {}).items():
        if not isinstance(drawer_id, str) or not isinstance(raw, dict):
            continue
        behaviors[drawer_id] = DrawerBehaviorConfig(
            auto_collapse=bool(raw.get("auto_collapse", False)),
            collapse_delay_ms=_int_or(raw.get("collapse_delay_ms"), 800),
            allow_swipe=bool(raw.get("allow_swipe", True)),
            swipe_threshold_px=_int_or(raw.get("swipe_threshold_px"), 48),
            touch_deadzone_px=_int_or(raw.get("touch_deadzone_px"), 12),
        )

    tombstones: dict[str, TombstoneEntry] = {}
    for key, raw in (data.get("tombstones") or {}).items():
        if not isinstance(key, str) or not isinstance(raw, dict):
            continue
        try:
            source = PluginSource(raw.get("source", "official"))
            reason = TombstoneReason(raw.get("reason", "missing"))
        except ValueError:
            continue
        tombstones[key] = TombstoneEntry(
            plugin_id=str(raw.get("plugin_id", key)),
            source=source,
            reason=reason,
            detail=str(raw.get("detail", "")),
        )

    return LayoutState(
        schema_version=_int_or(data.get("schema_version"), 1),
        slot_order=slot_order,
        hidden_slots=hidden_slots,
        drawer_anchor=anchor,
        size_overrides=size_overrides,
        tombstones=tombstones,
        drawer_behaviors=behaviors,
    )


def _layout_to_dict(layout: LayoutState) -> dict[str, Any]:
    return {
        "schema_version": layout.schema_version,
        "slot_order": list(layout.slot_order),
        "hidden_slots": list(layout.hidden_slots),
        "drawer_anchor": layout.drawer_anchor,
        "size_overrides": dict(layout.size_overrides),
        "tombstones": {
            key: {
                "plugin_id": entry.plugin_id,
                "source": entry.source.value,
                "reason": entry.reason.value,
                "detail": entry.detail,
            }
            for key, entry in layout.tombstones.items()
        },
        "drawer_behaviors": {
            drawer_id: {
                "auto_collapse": behavior.auto_collapse,
                "collapse_delay_ms": behavior.collapse_delay_ms,
                "allow_swipe": behavior.allow_swipe,
                "swipe_threshold_px": behavior.swipe_threshold_px,
                "touch_deadzone_px": behavior.touch_deadzone_px,
            }
            for drawer_id, behavior in layout.drawer_behaviors.items()
        },
    }


def _normalize_settings(data: dict[str, Any]) -> dict[str, Any]:
    defaults = default_settings_dict()
    merged = {**defaults, **data}
    time_sync = merged.get("time_sync")
    if isinstance(time_sync, dict):
        merged["time_sync"] = {**defaults["time_sync"], **time_sync}
    else:
        merged["time_sync"] = dict(defaults["time_sync"])
    for key in ("theme", "language", "z_order_mode"):
        if not isinstance(merged.get(key), str) or not merged[key]:
            merged[key] = defaults[key]
    return merged


@dataclass(frozen=True)
class DiscoveredPlugin:
    """一次成功扫描到的组件子包。"""

    manifest: PluginManifest
    directory: Path
    plugin: DrawerPlugin

    @property
    def locales_dir(self) -> Path | None:
        candidate = self.directory / "locales"
        return candidate if candidate.is_dir() else None


@dataclass
class ScanResult:
    """扫描结果：成功插件 + 墓碑 + 告警。"""

    plugins: list[DiscoveredPlugin] = field(default_factory=list)
    tombstones: dict[str, TombstoneEntry] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


class HostManager:
    """宿主内核：子包扫描、Manifest 校验与 layout/settings 原子存盘。"""

    def __init__(
        self,
        roots: StorageRoots,
        *,
        official_modules_dir: Path | None = None,
        third_party_plugin_dir: Path | None = None,
        migrator: SchemaMigrator | None = None,
    ) -> None:
        self.roots = roots
        self.official_modules_dir = (
            Path(official_modules_dir)
            if official_modules_dir is not None
            else Path(__file__).resolve().parents[1] / "modules"
        )
        self.third_party_plugin_dir = (
            Path(third_party_plugin_dir)
            if third_party_plugin_dir is not None
            else (
                Path(sys.executable).resolve().parent / "Plugin"
                if getattr(sys, "frozen", False)
                else Path(__file__).resolve().parents[3] / "Plugin"
            )
        )
        self._migrator = migrator or build_default_migrator()
        self._load_counter = 0

    # ---------- 配置路径 ----------
    @property
    def layout_path(self) -> Path:
        return self.roots.data_root / "layout.json"

    @property
    def settings_path(self) -> Path:
        return self.roots.data_root / "settings.json"

    # ---------- 子包扫描 ----------
    def scan(self) -> ScanResult:
        """扫描官方与第三方独立子包；问题项拒载并记入墓碑，不抛异常。"""
        result = ScanResult()
        seen: dict[str, PluginSource] = {}
        self._scan_directory(self.official_modules_dir, PluginSource.OFFICIAL, result, seen)
        self._scan_directory(self.third_party_plugin_dir, PluginSource.THIRD_PARTY, result, seen)
        return result

    def _scan_directory(
        self,
        directory: Path,
        source: PluginSource,
        result: ScanResult,
        seen: dict[str, PluginSource],
    ) -> None:
        if not directory.is_dir():
            return
        for entry in sorted(directory.iterdir(), key=lambda item: item.name):
            if entry.name.startswith(".") or entry.name in {"__pycache__", "__init__.py"}:
                continue
            if entry.is_file():
                if entry.suffix == ".py":
                    self._tombstone(
                        result,
                        entry.stem,
                        source,
                        TombstoneReason.MISSING,
                        f"插件必须为独立子包（发现散落文件 {entry.name}，缺少 plugin.py 入口）",
                    )
                continue
            if not entry.is_dir():
                continue

            plugin_id = entry.name
            try:
                self.roots.validate_component_id(plugin_id)
            except ValueError as exc:
                self._tombstone(result, plugin_id, source, TombstoneReason.LOAD_ERROR, str(exc))
                continue

            plugin_py = entry / "plugin.py"
            if not plugin_py.is_file():
                self._tombstone(
                    result, plugin_id, source, TombstoneReason.MISSING, "缺少 plugin.py 入口"
                )
                continue

            try:
                plugin = self._load_plugin(entry, source)
            except Exception as exc:  # 第三方插件导入期异常必须被隔离
                self._tombstone(
                    result, plugin_id, source, TombstoneReason.LOAD_ERROR, f"加载失败: {exc}"
                )
                continue

            manifest = getattr(plugin, "manifest", None)
            if not isinstance(manifest, PluginManifest):
                self._tombstone(
                    result,
                    plugin_id,
                    source,
                    TombstoneReason.LOAD_ERROR,
                    "create_plugin() 未返回带 PluginManifest 的插件",
                )
                continue
            if manifest.id != plugin_id:
                self._tombstone(
                    result,
                    plugin_id,
                    source,
                    TombstoneReason.CONFLICT_NAME,
                    f"manifest.id ({manifest.id}) 与目录名不一致",
                )
                continue
            if manifest.source != source:
                self._tombstone(
                    result,
                    plugin_id,
                    source,
                    TombstoneReason.LOAD_ERROR,
                    f"manifest.source ({manifest.source.value}) 与扫描来源 ({source.value}) 不一致",
                )
                continue
            if manifest.api_version != SUPPORTED_API_VERSION:
                self._tombstone(
                    result,
                    plugin_id,
                    source,
                    TombstoneReason.INCOMPATIBLE_API,
                    f"api_version={manifest.api_version}，当前支持 {SUPPORTED_API_VERSION}",
                )
                continue
            if manifest.id in seen:
                self._tombstone(
                    result,
                    plugin_id,
                    source,
                    TombstoneReason.CONFLICT_NAME,
                    f"组件 ID 与 {seen[manifest.id].value} 来源重复",
                )
                continue
            if not isinstance(plugin, DrawerPlugin):
                self._tombstone(
                    result,
                    plugin_id,
                    source,
                    TombstoneReason.LOAD_ERROR,
                    "create_plugin() 返回对象未实现 DrawerPlugin 契约",
                )
                continue

            seen[manifest.id] = source
            result.plugins.append(
                DiscoveredPlugin(manifest=manifest, directory=entry, plugin=plugin)
            )

    def _load_plugin(self, directory: Path, source: PluginSource) -> DrawerPlugin:
        self._load_counter += 1
        digest = hashlib.sha1(
            f"{directory.resolve()}|{self._load_counter}".encode("utf-8")
        ).hexdigest()[:10]
        package_name = f"_deskdrawer_ext_{source.value}_{digest}"
        package = types.ModuleType(package_name)
        package.__path__ = [str(directory)]
        package.__package__ = package_name
        sys.modules[package_name] = package

        module_name = f"{package_name}.plugin"
        spec = importlib.util.spec_from_file_location(module_name, directory / "plugin.py")
        if spec is None or spec.loader is None:
            raise ImportError(f"无法加载入口: {directory / 'plugin.py'}")
        module = importlib.util.module_from_spec(spec)
        module.__package__ = package_name
        sys.modules[module_name] = module
        try:
            spec.loader.exec_module(module)
            factory = getattr(module, "create_plugin", None)
            if not callable(factory):
                raise AttributeError("plugin.py 缺少 create_plugin() 工厂函数")
            return factory()
        except Exception:
            for name in [key for key in sys.modules if key.startswith(package_name)]:
                sys.modules.pop(name, None)
            raise

    def _tombstone(
        self,
        result: ScanResult,
        plugin_id: str,
        source: PluginSource,
        reason: TombstoneReason,
        detail: str,
    ) -> None:
        result.tombstones[plugin_id] = TombstoneEntry(
            plugin_id=plugin_id,
            source=source,
            reason=reason,
            detail=detail,
        )
        message = f"插件拒载 [{source.value}:{plugin_id}] {reason.value}: {detail}"
        result.warnings.append(message)
        logger.warning(message)

    def register_locales(self, locale_manager: LocaleManager, scan: ScanResult | None = None) -> int:
        """把已扫描组件的可选 locales/ 注册为 ``<source>:<id>`` 命名空间。"""
        result = scan if scan is not None else self.scan()
        registered = 0
        for discovered in result.plugins:
            locales_dir = discovered.locales_dir
            if locales_dir is None:
                continue
            namespace = f"{discovered.manifest.source.value}:{discovered.manifest.id}"
            locale_manager.register_namespace(namespace, locales_dir)
            registered += 1
        return registered

    # ---------- layout.json ----------
    def load_layout(self) -> LayoutState:
        store = AtomicJsonStore(
            self.layout_path, default_factory=default_layout_dict, debounce_ms=0
        )
        snapshot = store.load()
        data = snapshot.data if isinstance(snapshot.data, dict) else default_layout_dict()
        if snapshot.corrupted:
            logger.warning("layout.json 损坏，已回退默认结构: %s", snapshot.error)
        else:
            migrated, report = self._migrator.migrate_dict(
                "layout", data, target_version=1, default_factory=default_layout_dict
            )
            if report.ok:
                data = migrated
            else:
                logger.warning("layout.json 迁移失败，已回退默认结构: %s", report.error)
                data = default_layout_dict()
        return _layout_from_dict(data)

    def save_layout(
        self,
        layout: LayoutState,
        *,
        source: SaveSource = SaveSource.SETTINGS_HUB,
        immediate: bool = True,
    ) -> SaveResult:
        store = AtomicJsonStore(
            self.layout_path, default_factory=default_layout_dict, debounce_ms=0
        )
        return store.save(_layout_to_dict(layout), source=source, immediate=immediate)

    # ---------- settings.json ----------
    def load_settings(self) -> dict[str, Any]:
        store = AtomicJsonStore(
            self.settings_path, default_factory=default_settings_dict, debounce_ms=0
        )
        snapshot = store.load()
        data = snapshot.data if isinstance(snapshot.data, dict) else default_settings_dict()
        if snapshot.corrupted:
            logger.warning("settings.json 损坏，已回退默认结构: %s", snapshot.error)
        else:
            migrated, report = self._migrator.migrate_dict(
                "settings", data, target_version=1, default_factory=default_settings_dict
            )
            if report.ok:
                data = migrated
            else:
                logger.warning("settings.json 迁移失败，已回退默认结构: %s", report.error)
                data = default_settings_dict()
        return _normalize_settings(data)

    def save_settings(
        self,
        settings: dict[str, Any],
        *,
        source: SaveSource = SaveSource.SETTINGS_HUB,
        immediate: bool = True,
    ) -> SaveResult:
        store = AtomicJsonStore(
            self.settings_path, default_factory=default_settings_dict, debounce_ms=0
        )
        return store.save(dict(settings), source=source, immediate=immediate)
