"""资讯/公告模块 QML 桥接对象（NewsBridge）。"""

from __future__ import annotations

from typing import Any
import uuid

from PySide6.QtCore import Property, QObject, Signal, Slot

from desktop_drawer.contracts.plugin import HostContext

from .model import VALID_LEVELS, normalize_news_config


class NewsBridge(QObject):
    """暴露给 news widget.qml 与 settings.qml 的状态桥。"""

    displayChanged = Signal()
    itemsListChanged = Signal()
    configChanged = Signal()
    stringsChanged = Signal()
    draftChanged = Signal()

    def __init__(self, ctx: HostContext, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._ctx = ctx
        self._config: dict[str, Any] = normalize_news_config(
            ctx.get_config(), default_items=self._localized_defaults()
        )
        self._strings: dict[str, str] = self._collect_strings()

    def _localized_defaults(self) -> list[dict[str, str]]:
        return [
            {
                "id": "news-1",
                "tag": self._ctx.tr("news.default.1.tag"),
                "text": self._ctx.tr("news.default.1.text"),
                "level": "info",
            },
            {
                "id": "news-2",
                "tag": self._ctx.tr("news.default.2.tag"),
                "text": self._ctx.tr("news.default.2.text"),
                "level": "success",
            },
        ]

    def _collect_strings(self) -> dict[str, str]:
        exporter = getattr(self._ctx, "export_strings", None)
        if callable(exporter):
            exported = exporter()
            if isinstance(exported, dict):
                return dict(exported)
        return {}

    def refresh_locale(self) -> None:
        self._strings = self._collect_strings()
        self.stringsChanged.emit()

    def collect_draft(self) -> dict[str, Any]:
        return {
            **self._config,
            "items": [dict(item) for item in self._config["items"]],
        }

    def apply_config(self, data: dict[str, Any] | None) -> None:
        self._config = normalize_news_config(data, default_items=self._localized_defaults())
        self.configChanged.emit()
        self.itemsListChanged.emit()
        self.displayChanged.emit()

    def stop(self) -> None:
        return

    # ---------- 属性 ----------
    @Property("QVariantMap", notify=stringsChanged)
    def strings(self) -> dict[str, str]:
        return dict(self._strings)

    @Property(int, notify=configChanged)
    def maxVisible(self) -> int:
        return int(self._config["max_visible"])

    @Property("QVariantList", notify=displayChanged)
    def visibleItems(self) -> list[dict[str, Any]]:
        limit = int(self._config["max_visible"])
        return [dict(item) for item in self._config["items"][:limit]]

    @Property("QVariantList", notify=itemsListChanged)
    def editorItems(self) -> list[dict[str, Any]]:
        return [
            {
                "id": item["id"],
                "tag": item["tag"],
                "text": item["text"],
                "level": item["level"],
                "index": idx,
            }
            for idx, item in enumerate(self._config["items"])
        ]

    @Property(int, notify=itemsListChanged)
    def itemCount(self) -> int:
        return len(self._config["items"])

    # ---------- 草稿槽 ----------
    @Slot(int)
    def setMaxVisible(self, count: int) -> None:
        clamped = max(1, min(6, int(count)))
        if self._config["max_visible"] == clamped:
            return
        self._config["max_visible"] = clamped
        self.configChanged.emit()
        self.displayChanged.emit()
        self.draftChanged.emit()

    @Slot(int, str)
    def updateTag(self, index: int, tag: str) -> None:
        items = self._config["items"]
        if not (0 <= index < len(items)):
            return
        clean = str(tag).strip() or "公告"
        if items[index]["tag"] == clean:
            return
        items[index]["tag"] = clean
        self.displayChanged.emit()
        self.draftChanged.emit()

    @Slot(int, str)
    def updateText(self, index: int, text: str) -> None:
        items = self._config["items"]
        if not (0 <= index < len(items)):
            return
        val = str(text).strip()
        if items[index]["text"] == val:
            return
        items[index]["text"] = val
        self.displayChanged.emit()
        self.draftChanged.emit()

    @Slot(int, str)
    def updateLevel(self, index: int, level: str) -> None:
        items = self._config["items"]
        if not (0 <= index < len(items)) or level not in VALID_LEVELS:
            return
        if items[index]["level"] == level:
            return
        items[index]["level"] = level
        self.displayChanged.emit()
        self.draftChanged.emit()

    @Slot()
    def addItem(self) -> None:
        self._config["items"].append(
            {
                "id": uuid.uuid4().hex[:8],
                "tag": self._ctx.tr("news.default.1.tag"),
                "text": "",
                "level": "info",
            }
        )
        self.itemsListChanged.emit()
        self.displayChanged.emit()
        self.draftChanged.emit()

    @Slot(int)
    def removeItem(self, index: int) -> None:
        items = self._config["items"]
        if not (0 <= index < len(items)):
            return
        items.pop(index)
        self.itemsListChanged.emit()
        self.displayChanged.emit()
        self.draftChanged.emit()

    @Slot(int, int)
    def moveItem(self, index: int, delta: int) -> None:
        items = self._config["items"]
        target = index + int(delta)
        if not (0 <= index < len(items) and 0 <= target < len(items)):
            return
        items[index], items[target] = items[target], items[index]
        self.itemsListChanged.emit()
        self.displayChanged.emit()
        self.draftChanged.emit()
