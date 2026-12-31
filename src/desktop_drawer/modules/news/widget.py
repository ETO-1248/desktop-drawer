"""资讯/公告模块 QML 桥接对象（NewsBridge，支持分页与可配置自动轮换）。"""

from __future__ import annotations

import math
from typing import Any
import uuid

from PySide6.QtCore import Property, QCoreApplication, QObject, QTimer, Signal, Slot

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
        self._page_index = 0

        self._rotate_timer = QTimer(self)
        self._rotate_timer.timeout.connect(self.nextPage)
        self._sync_rotate_timer()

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

    def _calc_page_count(self) -> int:
        total = len(self._config["items"])
        limit = max(1, int(self._config["max_visible"]))
        return max(1, math.ceil(total / limit))

    def _clamp_page(self) -> None:
        pages = self._calc_page_count()
        self._page_index = max(0, min(self._page_index, pages - 1))

    def _sync_rotate_timer(self) -> None:
        if QCoreApplication.instance() is None:
            return
        if self._config["auto_rotate"] and self._calc_page_count() > 1:
            interval_ms = max(
                5000,
                min(86_400_000, int(self._config["rotate_interval_sec"]) * 1000),
            )
            self._rotate_timer.start(interval_ms)
        else:
            self._rotate_timer.stop()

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
        self._clamp_page()
        self._sync_rotate_timer()
        self.configChanged.emit()
        self.itemsListChanged.emit()
        self.displayChanged.emit()

    def stop(self) -> None:
        self._rotate_timer.stop()

    # ---------- 属性 ----------
    @Property("QVariantMap", notify=stringsChanged)
    def strings(self) -> dict[str, str]:
        return dict(self._strings)

    @Property(int, notify=configChanged)
    def maxVisible(self) -> int:
        return int(self._config["max_visible"])

    @Property(bool, notify=configChanged)
    def autoRotate(self) -> bool:
        return bool(self._config["auto_rotate"])

    @Property(int, notify=configChanged)
    def rotateIntervalSec(self) -> int:
        return int(self._config["rotate_interval_sec"])

    @Property(int, notify=displayChanged)
    def pageIndex(self) -> int:
        return self._page_index

    @Property(int, notify=displayChanged)
    def pageCount(self) -> int:
        return self._calc_page_count()

    @Property("QVariantList", notify=displayChanged)
    def visibleItems(self) -> list[dict[str, Any]]:
        limit = max(1, int(self._config["max_visible"]))
        self._clamp_page()
        start = self._page_index * limit
        return [dict(item) for item in self._config["items"][start : start + limit]]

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

    # ---------- 交互与草稿槽 ----------
    @Slot()
    def nextPage(self) -> None:
        pages = self._calc_page_count()
        if pages <= 1:
            return
        self._page_index = (self._page_index + 1) % pages
        self.displayChanged.emit()

    @Slot()
    def prevPage(self) -> None:
        pages = self._calc_page_count()
        if pages <= 1:
            return
        self._page_index = (self._page_index - 1) % pages
        self.displayChanged.emit()

    @Slot(int)
    def setMaxVisible(self, count: int) -> None:
        clamped = max(1, min(6, int(count)))
        if self._config["max_visible"] == clamped:
            return
        self._config["max_visible"] = clamped
        self._clamp_page()
        self._sync_rotate_timer()
        self.configChanged.emit()
        self.displayChanged.emit()
        self.draftChanged.emit()

    @Slot(bool)
    def setAutoRotate(self, enabled: bool) -> None:
        val = bool(enabled)
        if self._config["auto_rotate"] == val:
            return
        self._config["auto_rotate"] = val
        self._sync_rotate_timer()
        self.configChanged.emit()
        self.draftChanged.emit()

    @Slot(int)
    def setRotateIntervalSec(self, seconds: int) -> None:
        clamped = max(5, min(86400, int(seconds)))
        if self._config["rotate_interval_sec"] == clamped:
            return
        self._config["rotate_interval_sec"] = clamped
        self._sync_rotate_timer()
        self.configChanged.emit()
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
        self._clamp_page()
        self._sync_rotate_timer()
        self.itemsListChanged.emit()
        self.displayChanged.emit()
        self.draftChanged.emit()

    @Slot(int)
    def removeItem(self, index: int) -> None:
        items = self._config["items"]
        if not (0 <= index < len(items)):
            return
        items.pop(index)
        self._clamp_page()
        self._sync_rotate_timer()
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
