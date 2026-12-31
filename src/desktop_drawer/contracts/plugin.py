"""DeskDrawer 插件与内置模块契约定义。

约定要点：
- 官方内置模块位于 src/desktop_drawer/modules/，source 为 "official"。
- 第三方插件位于 Plugin/，source 为 "third_party"，与内置模块物理隔离。
- 总控设置钩子为可选能力：未实现时宿主降级为启停/槽位/墓碑状态与配置校验视图。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Protocol, runtime_checkable


class PluginSource(str, Enum):
    """插件来源标识。"""

    OFFICIAL = "official"
    THIRD_PARTY = "third_party"


class PluginCapability(str, Enum):
    """插件声明的能力标签（供宿主审计与提示）。"""

    NETWORK = "network"
    SHELL_LAUNCH = "shell_launch"
    STORAGE = "storage"
    SCHEDULE_IMPORT = "schedule_import"


@dataclass(frozen=True)
class SizeHint:
    """卡片高度约束（单位：逻辑像素，由宿主统一钳制）。"""

    min_height: int = 72
    preferred_height: int = 140
    max_height: int = 480
    resizable: bool = True


@dataclass(frozen=True)
class PluginManifest:
    """模块/插件清单契约。"""

    id: str
    name: str
    version: str
    api_version: int = 1
    source: PluginSource = PluginSource.OFFICIAL
    capabilities: tuple[PluginCapability, ...] = (PluginCapability.STORAGE,)
    size_hint: SizeHint = field(default_factory=SizeHint)
    description: str = ""


@dataclass(frozen=True)
class DrawerView:
    """QML 视图描述符（宿主统一 CardShell 外框，模块只提供内容）。

    - qml_path：模块内容 QML 的绝对路径；由宿主加载并填充到标准卡片壳内。
    - bridge：宿主以初始属性名 ``bridge`` 注入内容 QML 的 Python 桥接对象（通常是 QObject）。
    """

    qml_path: Path
    bridge: Any = None


@runtime_checkable
class HostContext(Protocol):
    """宿主注入给模块/插件的受控上下文。

    模块不得绕过宿主直接修改全局配置、Z-order 或 QApplication 全局样式。
    """

    @property
    def plugin_id(self) -> str: ...

    @property
    def source(self) -> PluginSource: ...

    @property
    def config_path(self) -> Path:
        """已隔离的 config.json 路径（官方在 data/modules/<id>/，第三方在 data/plugins/<id>/）。"""
        ...

    @property
    def cache_dir(self) -> Path:
        """运行时缓存目录（如 .cache/<source>/<id>/），与 data/ 分离。"""
        ...

    @property
    def locale(self) -> str:
        """当前生效的语言码（如 zh_CN / en_US；auto 已解析为具体语言）。"""
        ...

    def tr(self, key: str, **kwargs: Any) -> str:
        """按当前组件命名空间与安全回退链翻译词条；缺失时回退原始 key，不抛异常。"""
        ...

    def get_config(self) -> dict[str, Any]: ...

    def save_config(self, data: dict[str, Any], *, immediate: bool = False) -> None: ...

    def now_iso(self) -> str:
        """获取当前时间（自动应用可选 NTP 偏移或回退本地时间）。"""
        ...

    def log(self, level: str, message: str, **fields: Any) -> None:
        """带模块前缀与敏感字段脱敏的日志入口。"""
        ...

    def emit_event(self, event_name: str, payload: dict[str, Any] | None = None) -> None: ...

    def subscribe_event(
        self,
        event_name: str,
        handler: Callable[[dict[str, Any]], None],
    ) -> Callable[[], None]: ...


@runtime_checkable
class DrawerPlugin(Protocol):
    """抽屉模块/插件核心生命周期契约（QML-first 视图）。

    宿主负责卡片外框与全部抽屉行为；模块只提供内容 QML 与 Python 桥接对象，
    不再接收 QWidget parent，也不得自行创建/控制原生窗口。
    """

    @property
    def manifest(self) -> PluginManifest: ...

    def create_view(self, ctx: HostContext) -> DrawerView:
        """创建模块内容 QML 与桥接对象；在 ``on_mount`` 成功之后调用。"""
        ...

    def on_mount(self, ctx: HostContext) -> None:
        """挂载到宿主并绑定上下文。"""
        ...

    def on_unmount(self) -> None:
        """卸载视图；必须清理定时器、事件订阅与临时监听。"""
        ...

    def dispose(self) -> None:
        """彻底销毁资源（后台线程、句柄、缓存引用）；禁止残留僵尸对象。"""
        ...


@runtime_checkable
class ConfigurablePlugin(Protocol):
    """可选：总控设置面板钩子契约。

    - 官方模块应实现此协议，确保所有设置均可在总控内调整。
    - 第三方插件可选实现；未实现时总控自动降级，不阻断宿主。
    """

    def create_settings_view(self, ctx: HostContext) -> DrawerView | None:
        """创建总控设置页的 QML 内容与桥接对象；返回 None 表示由总控降级展示。"""
        ...

    def collect_settings_draft(self) -> dict[str, Any]:
        """收集面板当前草稿（供总控统一校验、标记未保存状态与保存）。"""
        ...

    def apply_settings(self, data: dict[str, Any]) -> None:
        """应用已保存的配置并刷新视图。"""
        ...
