"""DeskDrawer 存储契约与路径隔离辅助。

说明：
- 详细 JSON Schema 由外部工具维护，本文件只保留核心数据结构与隔离路径规则。
- 所有用户配置统一落入 data/；外部文本编辑器修改权重最低，不得静默覆盖未保存草稿。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
import re
from typing import Any

from .plugin import PluginSource

# 允许的组件 ID 字符集：防止路径穿越（..）、绝对路径与非法文件名注入
_SAFE_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]+$")


class TombstoneReason(str, Enum):
    """槽位墓碑原因（保留 slot_order 原位，便于恢复或显式清理）。"""

    DISABLED = "disabled"
    MISSING = "missing"
    INCOMPATIBLE_API = "incompatible_api"
    CONFLICT_NAME = "conflict_name"
    LOAD_ERROR = "load_error"


class SaveSource(str, Enum):
    """配置写入来源优先级标记（用于冲突保护与审计）。"""

    SETTINGS_HUB = "settings_hub"      # 总控显式保存（按钮 / Ctrl+S），常规最高优先级
    DRAWER_QUICK = "drawer_quick"      # 抽屉高频快调（折叠/换序/调高）
    MIGRATION = "migration"            # 启动期结构迁移
    EXTERNAL_EDITOR = "external_editor"  # 外部文本编辑器兜底，权重最低


@dataclass(frozen=True)
class DrawerBehaviorConfig:
    """单个抽屉的交互行为配置。

    - auto_collapse 默认关闭，且按单个抽屉独立生效。
    - 滑动展开/收起手势与显式按键由抽屉壳层同时保留。
    """

    auto_collapse: bool = False
    collapse_delay_ms: int = 800
    allow_swipe: bool = True
    swipe_threshold_px: int = 48
    touch_deadzone_px: int = 12


@dataclass
class TombstoneEntry:
    """槽位墓碑记录。"""

    plugin_id: str
    source: PluginSource
    reason: TombstoneReason
    detail: str = ""


@dataclass
class LayoutState:
    """layout.json 的核心内存表示（slot_order 为唯一真源）。"""

    schema_version: int = 1
    slot_order: list[str] = field(default_factory=list)
    hidden_slots: list[str] = field(default_factory=list)
    # 整列抽屉的统一停靠方向：'bottom'（默认靠底）或 'top'（靠顶）。
    drawer_anchor: str = "bottom"
    size_overrides: dict[str, int] = field(default_factory=dict)
    tombstones: dict[str, TombstoneEntry] = field(default_factory=dict)
    # 按抽屉/组件 ID 独立键存（如 clock、weather、third_party_id），不再使用全局 main_drawer。
    drawer_behaviors: dict[str, DrawerBehaviorConfig] = field(default_factory=dict)


@dataclass
class StorageRoots:
    """统一存储根目录集合（配置与缓存/日志物理分离）。"""

    data_root: Path
    cache_root: Path
    logs_root: Path

    def validate_component_id(self, component_id: str) -> str:
        """校验组件 ID，拒绝 '..'、路径分隔符与空值。"""
        if not component_id or component_id in {".", ".."}:
            raise ValueError(f"非法组件 ID: {component_id!r}")
        if not _SAFE_ID_PATTERN.match(component_id):
            raise ValueError(f"组件 ID 包含非法字符: {component_id!r}")
        return component_id

    def module_config_path(self, module_id: str) -> Path:
        """官方模块配置路径：data/modules/<id>/config.json。"""
        safe_id = self.validate_component_id(module_id)
        return self.data_root / "modules" / safe_id / "config.json"

    def plugin_config_path(self, plugin_id: str) -> Path:
        """第三方插件配置路径：data/plugins/<id>/config.json（与官方隔离）。"""
        safe_id = self.validate_component_id(plugin_id)
        return self.data_root / "plugins" / safe_id / "config.json"

    def config_path_for(self, source: PluginSource, component_id: str) -> Path:
        """按来源路由到隔离的 config.json 路径。"""
        if source is PluginSource.OFFICIAL:
            return self.module_config_path(component_id)
        return self.plugin_config_path(component_id)

    def weather_sources_path(self) -> Path:
        """天气源定义库路径：data/modules/weather/sources.json。"""
        return self.data_root / "modules" / "weather" / "sources.json"

    def cache_dir_for(self, source: PluginSource, component_id: str) -> Path:
        """运行时缓存目录：.cache/<source>/<id>/（不入 data/）。"""
        safe_id = self.validate_component_id(component_id)
        return self.cache_root / source.value / safe_id


@dataclass
class SaveResult:
    """原子存盘结果（供总控提示与冲突处理）。"""

    ok: bool
    path: Path
    source: SaveSource
    backup_path: Path | None = None
    conflict: bool = False
    message: str = ""
    extra: dict[str, Any] = field(default_factory=dict)
