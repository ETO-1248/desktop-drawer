"""启动器模块 QML 桥接对象（LauncherBridge）。"""

from __future__ import annotations

from typing import Any
import uuid

from PySide6.QtCore import Property, QObject, Signal, Slot

from desktop_drawer.contracts.plugin import HostContext

from .model import launch_target, normalize_launcher_config, validate_target


class LauncherBridge(QObject):
    """暴露给 launcher widget.qml 与 settings.qml 的状态桥。"""

    tilesChanged = Signal()
    itemsListChanged = Signal()
    configChanged = Signal()
    stringsChanged = Signal()
    draftChanged = Signal()

    def __init__(self, ctx: HostContext, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._ctx = ctx
        self._config: dict[str, Any] = normalize_launcher_config(
            ctx.get_config(), default_items=self._localized_defaults()
        )
        self._strings: dict[str, str] = self._collect_strings()

    def _localized_defaults(self) -> list[dict[str, str]]:
        return [
            {"id": "tile-1", "label": self._ctx.tr("launcher.default.1"), "target": "explorer.exe", "icon_override": ""},
            {"id": "tile-2", "label": self._ctx.tr("launcher.default.2"), "target": "ms-settings:", "icon_override": ""},
            {"id": "tile-3", "label": self._ctx.tr("launcher.default.3"), "target": "taskmgr.exe", "icon_override": ""},
            {"id": "tile-4", "label": self._ctx.tr("launcher.default.4"), "target": "calc.exe", "icon_override": ""},
            {"id": "tile-5", "label": self._ctx.tr("launcher.default.5"), "target": "notepad.exe", "icon_override": ""},
            {"id": "tile-6", "label": self._ctx.tr("launcher.default.6"), "target": "mspaint.exe", "icon_override": ""},
            {"id": "tile-7", "label": self._ctx.tr("launcher.default.7"), "target": "~", "icon_override": ""},
            {"id": "tile-8", "label": self._ctx.tr("launcher.default.8"), "target": "https://github.com/ETO-1248/desktop-drawer", "icon_override": ""},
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
        self._config = normalize_launcher_config(data, default_items=self._localized_defaults())
        self.configChanged.emit()
        self.itemsListChanged.emit()
        self.tilesChanged.emit()

    def stop(self) -> None:
        return

    def _build_tile_payloads(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for idx, item in enumerate(self._config["items"]):
            valid, kind = validate_target(item["target"])
            out.append(
                {
                    "id": item["id"],
                    "label": item["label"],
                    "target": item["target"],
                    "iconOverride": item["icon_override"],
                    "valid": valid,
                    "kind": kind,
                    "index": idx,
                }
            )
        return out

    # ---------- 属性 ----------
    @Property("QVariantMap", notify=stringsChanged)
    def strings(self) -> dict[str, str]:
        return dict(self._strings)

    @Property(int, notify=configChanged)
    def columns(self) -> int:
        return int(self._config["columns"])

    @Property("QVariantList", notify=tilesChanged)
    def tiles(self) -> list[dict[str, Any]]:
        return self._build_tile_payloads()

    @Property("QVariantList", notify=itemsListChanged)
    def editorItems(self) -> list[dict[str, Any]]:
        return self._build_tile_payloads()

    @Property(int, notify=itemsListChanged)
    def itemCount(self) -> int:
        return len(self._config["items"])

    # ---------- 启动与编辑槽 ----------
    @Slot(str, result=bool)
    def launch(self, item_id: str) -> bool:
        for item in self._config["items"]:
            if item["id"] == item_id:
                ok, detail = launch_target(item["target"])
                if not ok:
                    self._ctx.log("warning", "启动器目标执行失败", id=item_id, detail=detail)
                return ok
        return False

    @Slot(int)
    def setColumns(self, cols: int) -> None:
        clamped = max(2, min(5, int(cols)))
        if self._config["columns"] == clamped:
            return
        self._config["columns"] = clamped
        self.configChanged.emit()
        self.tilesChanged.emit()
        self.draftChanged.emit()

    @Slot(int, str)
    def updateLabel(self, index: int, label: str) -> None:
        items = self._config["items"]
        if not (0 <= index < len(items)):
            return
        clean = str(label).strip() or self._ctx.tr("launcher.settings.newLabel")
        if items[index]["label"] == clean:
            return
        items[index]["label"] = clean
        self.tilesChanged.emit()
        self.draftChanged.emit()

    @Slot(int, str)
    def updateTarget(self, index: int, target: str) -> None:
        items = self._config["items"]
        if not (0 <= index < len(items)):
            return
        clean = str(target).strip()
        if items[index]["target"] == clean:
            return
        items[index]["target"] = clean
        self.tilesChanged.emit()
        self.draftChanged.emit()

    @Slot(int, result=bool)
    def isItemValid(self, index: int) -> bool:
        items = self._config["items"]
        if not (0 <= index < len(items)):
            return False
        valid, _kind = validate_target(items[index]["target"])
        return valid

    @Slot()
    def addItem(self) -> None:
        self._config["items"].append(
            {
                "id": uuid.uuid4().hex[:8],
                "label": self._ctx.tr("launcher.settings.newLabel"),
                "target": "",
                "icon_override": "",
            }
        )
        self.itemsListChanged.emit()
        self.tilesChanged.emit()
        self.draftChanged.emit()

    @Slot(int)
    def removeItem(self, index: int) -> None:
        items = self._config["items"]
        if not (0 <= index < len(items)):
            return
        items.pop(index)
        self.itemsListChanged.emit()
        self.tilesChanged.emit()
        self.draftChanged.emit()

    @Slot(int, int)
    def moveItem(self, index: int, delta: int) -> None:
        items = self._config["items"]
        target = index + int(delta)
        if not (0 <= index < len(items) and 0 <= target < len(items)):
            return
        items[index], items[target] = items[target], items[index]
        self.itemsListChanged.emit()
        self.tilesChanged.emit()
        self.draftChanged.emit()
