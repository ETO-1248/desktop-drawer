"""DeskDrawer 单插件错误边界与生命周期容器（QML-first）。

设计要点：
- 包裹官方模块与 Plugin/ 第三方插件的挂载、内容描述、卸载与销毁，单组件异常不拖垮整条抽屉。
- 不再创建或测量 QWidget：``mount_content`` 返回 ``DrawerView`` 描述符，由运行时 QML 卡片壳加载。
- 卡片高度范围仍由 ``effective_height_range`` 统一钳制，供宿主/卡片壳使用。
- 探测可选总控设置钩子（ConfigurablePlugin）；设置页同样返回 QML 视图描述符，
  未实现或构建异常时返回 None，由总控降级展示。
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from enum import Enum
import traceback
from typing import Any

from desktop_drawer.contracts.plugin import (
    ConfigurablePlugin,
    DrawerPlugin,
    DrawerView,
    HostContext,
    PluginManifest,
    SizeHint,
)


class ContainerState(str, Enum):
    """容器当前运行状态。"""

    IDLE = "idle"
    MOUNTED = "mounted"
    UNMOUNTED = "unmounted"
    FAULTED = "faulted"
    DISPOSED = "disposed"


@dataclass
class FaultRecord:
    """单插件异常记录（供总控诊断页与日志脱敏输出）。"""

    stage: str
    error_type: str
    message: str
    traceback_excerpt: str = ""


@dataclass
class PluginContainer:
    """单个模块/插件的隔离容器。"""

    plugin: DrawerPlugin
    context: HostContext
    state: ContainerState = ContainerState.IDLE
    content: DrawerView | None = None
    last_fault: FaultRecord | None = None
    _unsubscribers: list[Any] = field(default_factory=list)

    @property
    def manifest(self) -> PluginManifest:
        return self.plugin.manifest

    @property
    def plugin_id(self) -> str:
        return self.manifest.id

    def supports_settings_panel(self) -> bool:
        """检查该模块/插件是否实现了可选总控设置钩子。"""
        return isinstance(self.plugin, ConfigurablePlugin)

    def effective_height_range(self, height_override: int | None = None) -> tuple[int, int, int]:
        """计算 (min_height, target_height, max_height)，统一由宿主钳制。"""
        hint: SizeHint = self.manifest.size_hint
        min_h = max(32, int(hint.min_height))
        max_h = max(min_h, int(hint.max_height))
        preferred = hint.preferred_height if height_override is None else height_override
        if not hint.resizable:
            preferred = hint.preferred_height
        target = min(max(int(preferred), min_h), max_h)
        return min_h, target, max_h

    def mount_content(
        self,
        *,
        fallback_builder: Callable[[dict[str, Any]], Any] | None = None,
    ) -> DrawerView | Any:
        """挂载插件并取得 QML 内容描述符；异常时返回兜底描述并标记 FAULTED。

        返回值：
        - 成功：``DrawerView``（宿主 QML 卡片壳加载 ``qml_path`` 并注入 ``bridge``）。
        - 失败：兜底 dict（或 ``fallback_builder`` 的返回值），不抛异常。
        """
        if self.state is ContainerState.DISPOSED:
            return self._build_fallback("mount", "容器已销毁", fallback_builder)
        if self.state is ContainerState.MOUNTED and self.content is not None:
            return self.content

        mounted = False
        try:
            self.plugin.on_mount(self.context)
            mounted = True
            view = self.plugin.create_view(self.context)
            if not isinstance(view, DrawerView):
                raise TypeError("DrawerPlugin.create_view() 必须返回 DrawerView")
            if not view.qml_path.is_file():
                raise FileNotFoundError(f"内容 QML 不存在: {view.qml_path}")
            self.content = view
            self.state = ContainerState.MOUNTED
            self.last_fault = None
            return view
        except Exception as exc:
            self._record_fault("mount_content", exc)
            self.state = ContainerState.FAULTED
            self.content = None
            self.context.log(
                "error",
                "插件挂载或内容视图构建失败，已切换兜底视图",
                stage="mount_content",
                error=str(exc),
            )
            if mounted:
                try:
                    self.plugin.on_unmount()
                except Exception as cleanup_exc:
                    self.context.log(
                        "warning",
                        "挂载失败后的清理阶段出现异常",
                        stage="mount_content.cleanup",
                        error=str(cleanup_exc),
                    )
            return self._build_fallback("mount_content", str(exc), fallback_builder)

    def create_settings_content(self) -> DrawerView | None:
        """构建总控设置页 QML 描述符；未实现钩子或报错时返回 None 由总控降级。"""
        if not self.supports_settings_panel():
            return None
        try:
            view = self.plugin.create_settings_view(self.context)  # type: ignore[attr-defined]
            if view is None:
                return None
            if not isinstance(view, DrawerView):
                raise TypeError("ConfigurablePlugin.create_settings_view() 必须返回 DrawerView 或 None")
            if not view.qml_path.is_file():
                raise FileNotFoundError(f"设置页 QML 不存在: {view.qml_path}")
            return view
        except Exception as exc:
            self._record_fault("create_settings_content", exc)
            self.context.log(
                "warning",
                "插件设置页构建失败，总控将降级展示",
                stage="create_settings_content",
                error=str(exc),
            )
            return None

    def collect_settings_draft(self) -> dict[str, Any] | None:
        """收集总控草稿；未实现钩子时返回 None。"""
        if not self.supports_settings_panel():
            return None
        try:
            draft = self.plugin.collect_settings_draft()  # type: ignore[attr-defined]
            return draft if isinstance(draft, dict) else None
        except Exception as exc:
            self._record_fault("collect_settings_draft", exc)
            self.context.log("warning", "收集插件设置草稿失败", error=str(exc))
            return None

    def apply_settings(self, data: dict[str, Any]) -> bool:
        """应用总控保存的配置；未实现钩子时返回 False。"""
        if not self.supports_settings_panel():
            return False
        try:
            self.plugin.apply_settings(data)  # type: ignore[attr-defined]
            return True
        except Exception as exc:
            self._record_fault("apply_settings", exc)
            self.context.log("error", "应用插件设置失败", error=str(exc))
            return False

    def unmount(self) -> None:
        """卸载内容视图与事件监听；异常不阻断后续清理。"""
        for unsub in reversed(self._unsubscribers):
            try:
                if callable(unsub):
                    unsub()
            except Exception:
                pass
        self._unsubscribers.clear()

        if self.state is ContainerState.DISPOSED:
            return

        try:
            self.plugin.on_unmount()
        except Exception as exc:
            self._record_fault("on_unmount", exc)
            self.context.log("warning", "插件卸载阶段出现异常", error=str(exc))
        finally:
            self.content = None
            if self.state in (ContainerState.MOUNTED, ContainerState.FAULTED):
                self.state = ContainerState.UNMOUNTED

    def dispose(self) -> None:
        """彻底销毁插件资源，防止残留定时器、线程与句柄。"""
        self.unmount()
        try:
            self.plugin.dispose()
        except Exception as exc:
            self._record_fault("dispose", exc)
            self.context.log("warning", "插件销毁阶段出现异常", error=str(exc))
        finally:
            self.state = ContainerState.DISPOSED

    def register_unsubscriber(self, unsub: Any) -> None:
        """登记挂载期间产生的清理回调（如事件总线退订）。"""
        self._unsubscribers.append(unsub)

    def _build_fallback(
        self,
        stage: str,
        reason: str,
        fallback_builder: Callable[[dict[str, Any]], Any] | None,
    ) -> Any:
        """生成轻量兜底描述，确保宿主总能渲染。"""
        payload = {
            "plugin_id": self.plugin_id,
            "source": self.manifest.source.value,
            "stage": stage,
            "reason": reason,
        }
        if callable(fallback_builder):
            try:
                return fallback_builder(payload)
            except Exception:
                pass
        return payload

    def _record_fault(self, stage: str, exc: BaseException) -> None:
        tb_lines = traceback.format_exc().splitlines()
        excerpt = "\n".join(tb_lines[-6:]) if tb_lines else ""
        self.last_fault = FaultRecord(
            stage=stage,
            error_type=type(exc).__name__,
            message=str(exc),
            traceback_excerpt=excerpt,
        )
