"""示例第三方插件的 Python 桥接对象（QObject）。"""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Property, QObject, Signal, Slot

from desktop_drawer.contracts.plugin import HostContext


class HelloCounterBridge(QObject):
    """供 widget.qml 与 settings.qml 共用的状态桥接。"""

    stateChanged = Signal()
    stringsChanged = Signal()
    draftChanged = Signal()

    def __init__(self, ctx: HostContext, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._ctx = ctx
        raw = ctx.get_config()
        self._note: str = str(raw.get("note") or ctx.tr("hello.defaultNote"))
        self._count: int = int(raw.get("count", 0)) if isinstance(raw.get("count", 0), int) else 0
        self._unsub = ctx.subscribe_event("language_changed", self._on_language_changed)

    def _on_language_changed(self, _payload: dict[str, Any]) -> None:
        self.stringsChanged.emit()

    @Property(str, notify=stateChanged)
    def note(self) -> str:
        return self._note

    @Property(int, notify=stateChanged)
    def count(self) -> int:
        return self._count

    @Property("QVariantMap", notify=stringsChanged)
    def strings(self) -> dict[str, str]:
        return {
            "add": self._ctx.tr("hello.add"),
            "reset": self._ctx.tr("hello.reset"),
            "noteTitle": self._ctx.tr("hello.settings.noteTitle"),
            "noteDesc": self._ctx.tr("hello.settings.noteDesc"),
            "notePlaceholder": self._ctx.tr("hello.settings.notePlaceholder"),
        }

    @Slot()
    def increment(self) -> None:
        self._count += 1
        self._ctx.save_config(self.export_config(), immediate=False)
        self.stateChanged.emit()

    @Slot()
    def reset(self) -> None:
        self._count = 0
        self._ctx.save_config(self.export_config(), immediate=False)
        self.stateChanged.emit()

    @Slot(str)
    def setNote(self, text: str) -> None:
        cleaned = str(text or "").strip()
        if cleaned == self._note:
            return
        self._note = cleaned
        self.stateChanged.emit()
        self.draftChanged.emit()

    def export_config(self) -> dict[str, Any]:
        return {"note": self._note, "count": self._count}

    def apply_config(self, data: dict[str, Any]) -> None:
        if not isinstance(data, dict):
            return
        if "note" in data:
            self._note = str(data.get("note") or "")
        if isinstance(data.get("count"), int) and not isinstance(data.get("count"), bool):
            self._count = int(data["count"])
        self.stateChanged.emit()

    def cleanup(self) -> None:
        if self._unsub is not None:
            self._unsub()
            self._unsub = None
