"""DeskDrawer 配置 Schema 版本迁移与旧版路径兼容。

设计要点：
- 迁移函数采用单步链式升级（如 v0 -> v1），避免跨版本直接覆写丢失字段。
- 旧散装 JSON 迁移前严格校验组件 ID，防止路径穿越（.. / 绝对路径）。
- 迁移异常时不静默破坏现有数据，返回结构化 MigrationReport 供日志与总控提示。
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
import json
from pathlib import Path
from typing import Any

from desktop_drawer.contracts.plugin import PluginSource
from desktop_drawer.contracts.storage import SaveSource, StorageRoots
from desktop_drawer.persistence.atomic_store import AtomicJsonStore

MigrationStep = Callable[[dict[str, Any]], dict[str, Any]]


@dataclass
class MigrationReport:
    """单次迁移执行结果。"""

    ok: bool
    from_version: int
    to_version: int
    migrated: bool = False
    warnings: list[str] = field(default_factory=list)
    error: str = ""


class SchemaMigrator:
    """按配置域注册单步迁移器的注册表。"""

    def __init__(self) -> None:
        # 结构: {domain: {from_version: step_fn}}
        self._steps: dict[str, dict[int, MigrationStep]] = {}

    def register(self, domain: str, from_version: int, step: MigrationStep) -> None:
        """注册某配置域的 from_version -> from_version + 1 迁移函数。"""
        domain_steps = self._steps.setdefault(domain, {})
        if from_version in domain_steps:
            raise ValueError(f"重复注册迁移步骤: domain={domain!r}, from_version={from_version}")
        domain_steps[from_version] = step

    def migrate_dict(
        self,
        domain: str,
        payload: dict[str, Any],
        *,
        target_version: int,
        default_factory: Callable[[], dict[str, Any]],
    ) -> tuple[dict[str, Any], MigrationReport]:
        """对内存字典执行链式迁移；若版本过高或缺步则安全回退/告警。"""
        raw_version = payload.get("schema_version", 0)
        if not isinstance(raw_version, int) or isinstance(raw_version, bool):
            raw_version = 0

        if raw_version == target_version:
            return payload, MigrationReport(
                ok=True,
                from_version=raw_version,
                to_version=target_version,
                migrated=False,
            )

        if raw_version > target_version:
            return payload, MigrationReport(
                ok=False,
                from_version=raw_version,
                to_version=target_version,
                migrated=False,
                error=f"配置版本 ({raw_version}) 高于当前应用支持版本 ({target_version})",
            )

        current = json.loads(json.dumps(payload, ensure_ascii=False))
        version = raw_version
        warnings: list[str] = []
        domain_steps = self._steps.get(domain, {})

        try:
            while version < target_version:
                step = domain_steps.get(version)
                if step is None:
                    raise RuntimeError(
                        f"缺少迁移步骤: domain={domain!r}, {version} -> {version + 1}"
                    )
                current = step(current)
                if not isinstance(current, dict):
                    raise TypeError("迁移函数必须返回 dict")
                version += 1
                current["schema_version"] = version

            return current, MigrationReport(
                ok=True,
                from_version=raw_version,
                to_version=target_version,
                migrated=True,
                warnings=warnings,
            )
        except Exception as exc:
            fallback = default_factory()
            fallback["schema_version"] = target_version
            return fallback, MigrationReport(
                ok=False,
                from_version=raw_version,
                to_version=target_version,
                migrated=False,
                warnings=warnings,
                error=f"迁移失败并已回退默认结构: {exc}",
            )


_DEFAULT_DRAWER_BEHAVIOR: dict[str, Any] = {
    "auto_collapse": False,
    "collapse_delay_ms": 800,
    "allow_swipe": True,
    "swipe_threshold_px": 48,
    "touch_deadzone_px": 12,
}


def _normalize_drawer_behavior(raw: Any) -> dict[str, Any]:
    """补齐单个抽屉的行为字段；类型不符时回退 v4 默认值。"""
    source = raw if isinstance(raw, dict) else {}
    normalized: dict[str, Any] = {}
    for key, default in _DEFAULT_DRAWER_BEHAVIOR.items():
        value = source.get(key, default)
        if isinstance(default, bool):
            normalized[key] = value if isinstance(value, bool) else default
        elif isinstance(value, (int, float)) and not isinstance(value, bool):
            normalized[key] = int(value)
        else:
            normalized[key] = default
    return normalized


def build_default_migrator() -> SchemaMigrator:
    """构建内置默认迁移器（v0 -> v1 基础补齐）。"""
    migrator = SchemaMigrator()

    def _layout_v0_to_v1(data: dict[str, Any]) -> dict[str, Any]:
        slot_order = data.get("slot_order")
        if not isinstance(slot_order, list):
            slot_order = []
        hidden_slots = list(data.get("hidden_slots") or [])
        raw_behaviors = data.get("drawer_behaviors")
        raw_behaviors = raw_behaviors if isinstance(raw_behaviors, dict) else {}
        legacy_main = raw_behaviors.get("main_drawer")

        # 先保留已有的逐抽屉配置；旧 main_drawer 作为缺省模板展开到各槽位 ID。
        behaviors: dict[str, dict[str, Any]] = {}
        for drawer_id, raw in raw_behaviors.items():
            if not isinstance(drawer_id, str) or not drawer_id or drawer_id == "main_drawer":
                continue
            behaviors[drawer_id] = _normalize_drawer_behavior(raw)
        if isinstance(legacy_main, dict):
            for drawer_id in [*slot_order, *hidden_slots]:
                if isinstance(drawer_id, str) and drawer_id and drawer_id not in behaviors:
                    behaviors[drawer_id] = _normalize_drawer_behavior(legacy_main)

        drawer_anchor = data.get("drawer_anchor", "bottom")
        if drawer_anchor not in ("bottom", "top"):
            drawer_anchor = "bottom"

        return {
            "schema_version": 1,
            "slot_order": slot_order,
            "hidden_slots": hidden_slots,
            "drawer_anchor": drawer_anchor,
            "tombstones": dict(data.get("tombstones") or {}),
            "size_overrides": dict(data.get("size_overrides") or {}),
            "drawer_behaviors": behaviors,
        }

    def _settings_v0_to_v1(data: dict[str, Any]) -> dict[str, Any]:
        time_sync = data.get("time_sync")
        if not isinstance(time_sync, dict):
            time_sync = {
                "enabled": False,
                "source": "local",
                "mode": "app_offset",
                "server": "ntp.aliyun.com",
                "fallback_servers": ["cn.pool.ntp.org", "time.windows.com"],
                "sync_interval_min": 60,
            }
        language = data.get("language", "auto")
        if not isinstance(language, str) or not language:
            language = "auto"
        return {
            "schema_version": 1,
            "theme": data.get("theme", "auto"),
            "language": language,
            "z_order_mode": data.get("z_order_mode", "background"),
            "time_sync": time_sync,
        }

    migrator.register("layout", 0, _layout_v0_to_v1)
    migrator.register("settings", 0, _settings_v0_to_v1)
    return migrator


def migrate_legacy_component_config(
    roots: StorageRoots,
    *,
    source: PluginSource,
    component_id: str,
    legacy_json_path: Path,
    migrator: SchemaMigrator,
    target_version: int = 1,
    default_factory: Callable[[], dict[str, Any]],
) -> MigrationReport:
    """将旧版散装 config JSON 迁移至隔离目录（不覆盖已存在的目标配置）。"""
    try:
        roots.validate_component_id(component_id)
    except ValueError as exc:
        return MigrationReport(
            ok=False,
            from_version=0,
            to_version=target_version,
            error=str(exc),
        )

    target_path = roots.config_path_for(source, component_id)
    if target_path.exists():
        return MigrationReport(
            ok=True,
            from_version=target_version,
            to_version=target_version,
            migrated=False,
            warnings=["目标隔离配置已存在，跳过旧版搬运"],
        )

    if not legacy_json_path.exists():
        return MigrationReport(
            ok=True,
            from_version=0,
            to_version=target_version,
            migrated=False,
            warnings=["未发现旧版配置文件"],
        )

    legacy_store = AtomicJsonStore(legacy_json_path, default_factory=default_factory)
    snapshot = legacy_store.load()
    if snapshot.corrupted:
        return MigrationReport(
            ok=False,
            from_version=0,
            to_version=target_version,
            error=f"旧版配置损坏已保留备份 ({snapshot.backup_path}): {snapshot.error}",
        )

    domain = f"{source.value}:{component_id}"
    migrated_data, report = migrator.migrate_dict(
        domain,
        snapshot.data,
        target_version=target_version,
        default_factory=default_factory,
    )
    if not report.ok:
        return report

    target_store = AtomicJsonStore(target_path, default_factory=default_factory)
    save_res = target_store.save(
        migrated_data,
        source=SaveSource.MIGRATION,
        immediate=True,
    )
    if not save_res.ok:
        return MigrationReport(
            ok=False,
            from_version=report.from_version,
            to_version=report.to_version,
            error=save_res.message,
        )

    report.migrated = True
    return report
