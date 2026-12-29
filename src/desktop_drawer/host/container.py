"""DeskDrawer 单插件错误边界与生命周期容器。

设计要点：
- 包裹官方模块与 Plugin/ 第三方插件的挂载、建卡、卸载与销毁，单组件异常不拖垮整条抽屉。
- 统一钳制卡片高度（size_hint + size_overrides），防止插件越界改整条抽屉尺寸。
- 探测可选总控设置钩子（ConfigurablePlugin），缺席时交由总控降级处理。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import traceback
from typing import Any

from desktop_drawer.contracts.plugin import (
    ConfigurablePlugin,
    DrawerPlugin,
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
    widget: Any = None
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

    def mount_and_build(
        self,
        parent: Any,
        *,
        height_override: int | None = None,
        fallback_builder: Any | None = None,
    ) -> Any:
        """挂载插件并构建卡片视图；异常时返回兜底视图并标记 FAULTED。"""
        if self.state is ContainerState.DISPOSED:
            return self._build_fallback(parent, "mount", "容器已销毁", fallback_builder)

        try:
            self.plugin.on_mount(self.context)
            raw_widget = self.plugin.create_widget(parent)
            self.widget = raw_widget
            self.state = ContainerState.MOUNTED
            self.last_fault = None
            self._apply_height_hint(raw_widget, height_override=height_override)
            return raw_widget
        except Exception as exc:
            self._record_fault("mount_and_build", exc)
            self.state = ContainerState.FAULTED
            self.context.log(
                "error",
                "插件挂载或建卡失败，已切换兜底视图",
                stage="mount_and_build",
                error=str(exc),
            )
            fallback = self._build_fallback(parent, "mount_and_build", str(exc), fallback_builder)
            self.widget = fallback
            return fallback

    def create_settings_widget(self, parent: Any) -> Any | None:
        """构建总控设置面板；未实现钩子或报错时返回 None 由总控降级。"""
        if not self.supports_settings_panel():
            return None
        try:
            return self.plugin.create_settings_widget(parent)  # type: ignore[attr-defined]
        except Exception as exc:
            self._record_fault("create_settings_widget", exc)
            self.context.log(
                "warning",
                "插件设置面板构建失败，总控将降级展示",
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
        """卸载视图与事件监听；异常不阻断后续清理。"""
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
            self.widget = None
            if self.state is ContainerState.MOUNTED:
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

    def _apply_height_hint(self, widget: Any, *, height_override: int | None) -> None:
        """若组件暴露 Qt 高度约束接口，则按宿主钳制结果设置。"""
        min_h, target_h, max_h = self.effective_height_range(height_override)
        for method_name, value in (
            ("setMinimumHeight", min_h),
            ("setMaximumHeight", max_h),
            ("setFixedHeight", None if self.manifest.size_hint.resizable else target_h),
        ):
            if value is None:
                continue
            fn = getattr(widget, method_name, None)
            if callable(fn):
                try:
                    fn(value)
                except Exception:
                    pass

    def _build_fallback(
        self,
        parent: Any,
        stage: str,
        reason: str,
        fallback_builder: Any | None,
    ) -> Any:
        """生成轻量兜底描述/组件，确保宿主总能渲染。"""
        payload = {
            "plugin_id": self.plugin_id,
            "source": self.manifest.source.value,
            "stage": stage,
            "reason": reason,
        }
        if callable(fallback_builder):
            try:
                return fallback_builder(parent, payload)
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
