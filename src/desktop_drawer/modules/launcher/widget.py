"""启动器模块 QML 桥接对象（LauncherBridge）。

支持：
- 桌面/资源管理器拖拽固定（自动在用户数据目录下管理快捷方式）
- 原文件图标提取（QFileIconProvider）+ 自定义图片 / .ico 图标替换 + 重命名
- 单击打开 / 双击打开切换
- 手机文件夹式长按拖拽排序与移除（桌面卡片与总控模拟器共享）
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any
import uuid

from PySide6.QtCore import Property, QFileInfo, QObject, QUrl, Signal, Slot
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QFileDialog, QFileIconProvider

from desktop_drawer.contracts.plugin import HostContext

from .model import (
    VALID_OPEN_TRIGGERS,
    cleanup_managed_shortcut,
    launch_target,
    normalize_launcher_config,
    pin_dropped_path,
    resolve_icon_source_path,
    validate_target,
)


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
        self._icon_provider = QFileIconProvider()
        self._icon_url_cache: dict[str, str] = {}
        self._config: dict[str, Any] = normalize_launcher_config(
            ctx.get_config(), default_items=self._localized_defaults()
        )
        self._strings: dict[str, str] = self._collect_strings()

    def _shortcuts_dir(self) -> Path:
        return self._ctx.config_path.parent / "shortcuts"

    def _localized_defaults(self) -> list[dict[str, str]]:
        return [
            {"id": "tile-1", "label": self._ctx.tr("launcher.default.1"), "target": "explorer.exe", "shortcut_path": "", "icon_override": ""},
            {"id": "tile-2", "label": self._ctx.tr("launcher.default.2"), "target": "ms-settings:", "shortcut_path": "", "icon_override": ""},
            {"id": "tile-3", "label": self._ctx.tr("launcher.default.3"), "target": "taskmgr.exe", "shortcut_path": "", "icon_override": ""},
            {"id": "tile-4", "label": self._ctx.tr("launcher.default.4"), "target": "calc.exe", "shortcut_path": "", "icon_override": ""},
            {"id": "tile-5", "label": self._ctx.tr("launcher.default.5"), "target": "notepad.exe", "shortcut_path": "", "icon_override": ""},
            {"id": "tile-6", "label": self._ctx.tr("launcher.default.6"), "target": "mspaint.exe", "shortcut_path": "", "icon_override": ""},
            {"id": "tile-7", "label": self._ctx.tr("launcher.default.7"), "target": "~", "shortcut_path": "", "icon_override": ""},
            {"id": "tile-8", "label": self._ctx.tr("launcher.default.8"), "target": "https://github.com/ETO-1248/desktop-drawer", "shortcut_path": "", "icon_override": ""},
        ]

    def _collect_strings(self) -> dict[str, str]:
        exporter = getattr(self._ctx, "export_strings", None)
        if callable(exporter):
            exported = exporter()
            if isinstance(exported, dict):
                return dict(exported)
        return {}

    def _extract_icon_url(self, item: dict[str, Any]) -> str:
        """解析磁贴显示图标 URL：优先用户自定义图片/ICO，其次提取原文件/快捷方式图标。"""
        override = str(item.get("icon_override") or "").strip()
        if override:
            p = Path(override)
            if p.is_file():
                try:
                    mtime = int(p.stat().st_mtime)
                except OSError:
                    mtime = 0
                cache_key = f"custom:{p}:{mtime}"
                if cache_key in self._icon_url_cache:
                    return self._icon_url_cache[cache_key]
                # .ico 文件先经 QIcon 栅格化为 64x64 PNG 缓存，避免部分 Qt 图像插件解码异常
                if p.suffix.lower() == ".ico":
                    digest = hashlib.md5(cache_key.encode("utf-8")).hexdigest()[:12]
                    out_png = self._ctx.cache_dir / f"ico_{digest}.png"
                    if not out_png.is_file():
                        pix = QIcon(str(p)).pixmap(64, 64)
                        if not pix.isNull():
                            pix.save(str(out_png), "PNG")
                    if out_png.is_file():
                        url = QUrl.fromLocalFile(str(out_png)).toString()
                        self._icon_url_cache[cache_key] = url
                        return url
                url = QUrl.fromLocalFile(str(p)).toString()
                self._icon_url_cache[cache_key] = url
                return url

        src_path = resolve_icon_source_path(item)
        if not src_path:
            return ""
        try:
            mtime = int(Path(src_path).stat().st_mtime)
        except OSError:
            mtime = 0
        cache_key = f"native:{src_path}:{mtime}"
        if cache_key in self._icon_url_cache:
            return self._icon_url_cache[cache_key]
        try:
            digest = hashlib.md5(cache_key.encode("utf-8")).hexdigest()[:12]
            out_png = self._ctx.cache_dir / f"native_{digest}.png"
            if not out_png.is_file():
                icon = self._icon_provider.icon(QFileInfo(src_path))
                pix = icon.pixmap(64, 64)
                if not pix.isNull():
                    pix.save(str(out_png), "PNG")
            if out_png.is_file():
                url = QUrl.fromLocalFile(str(out_png)).toString()
                self._icon_url_cache[cache_key] = url
                return url
        except Exception:
            pass
        return ""

    def _fallback_fluent_icon(self, item: dict[str, Any], valid: bool, kind: str) -> str:
        if not valid:
            return "ic_fluent_warning_20_regular"
        target = str(item.get("target") or "").lower()
        if target.startswith("ms-settings:"):
            return "ic_fluent_settings_20_regular"
        if kind == "uri":
            return "ic_fluent_globe_20_regular"
        if kind == "path":
            return "ic_fluent_folder_20_regular"
        return "ic_fluent_apps_20_regular"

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
                    "shortcutPath": item.get("shortcut_path", ""),
                    "iconOverride": item.get("icon_override", ""),
                    "iconUrl": self._extract_icon_url(item),
                    "fallbackIcon": self._fallback_fluent_icon(item, valid, kind),
                    "valid": valid,
                    "kind": kind,
                    "index": idx,
                }
            )
        return out

    def _persist_if_requested(self, persist_now: bool) -> None:
        if persist_now:
            try:
                self._ctx.save_config(self.collect_draft(), immediate=False)
            except Exception as exc:
                self._ctx.log("warning", "桌面快捷方式即时保存失败", detail=str(exc))

    # ---------- 属性 ----------
    @Property("QVariantMap", notify=stringsChanged)
    def strings(self) -> dict[str, str]:
        return dict(self._strings)

    @Property(int, notify=configChanged)
    def columns(self) -> int:
        return int(self._config["columns"])

    @Property(str, notify=configChanged)
    def openTrigger(self) -> str:
        return str(self._config["open_trigger"])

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
                target = item.get("shortcut_path") or item["target"]
                ok, detail = launch_target(target)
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

    @Slot(str)
    def setOpenTrigger(self, trigger: str) -> None:
        value = trigger if trigger in VALID_OPEN_TRIGGERS else "single"
        if self._config["open_trigger"] == value:
            return
        self._config["open_trigger"] = value
        self.configChanged.emit()
        self.draftChanged.emit()

    @Slot("QVariantList", bool, result=int)
    def addDroppedUrls(self, urls: list[Any], persist_now: bool = False) -> int:
        """接收桌面或资源管理器拖入的一个或多个文件/快捷方式 URL。"""
        added = 0
        sc_dir = self._shortcuts_dir()
        for raw in urls or []:
            text = raw.toString() if hasattr(raw, "toString") else str(raw)
            entry = pin_dropped_path(text, sc_dir)
            if entry is not None:
                self._config["items"].append(entry)
                added += 1
        if added > 0:
            self.itemsListChanged.emit()
            self.tilesChanged.emit()
            self.draftChanged.emit()
            self._persist_if_requested(persist_now)
        return added

    @Slot(result=bool)
    def addFileFromDialog(self) -> bool:
        """弹出系统文件选择器添加应用、快捷方式或文件到启动器。"""
        path, _flt = QFileDialog.getOpenFileName(
            None,
            self._ctx.tr("launcher.settings.pickFileTitle"),
            "",
            "All Files (*.*);;Shortcuts (*.lnk *.url);;Applications (*.exe)",
        )
        if not path:
            return False
        return self.addDroppedUrls([path], False) > 0

    @Slot(int, result=bool)
    def pickCustomIcon(self, index: int) -> bool:
        """为指定磁贴选择自定义图片或 .ico 图标文件。"""
        items = self._config["items"]
        if not (0 <= index < len(items)):
            return False
        path, _flt = QFileDialog.getOpenFileName(
            None,
            self._ctx.tr("launcher.settings.pickIconTitle"),
            "",
            "Icons & Images (*.png *.jpg *.jpeg *.ico *.svg *.bmp);;All Files (*.*)",
        )
        if not path:
            return False
        items[index]["icon_override"] = str(path)
        self.itemsListChanged.emit()
        self.tilesChanged.emit()
        self.draftChanged.emit()
        return True

    @Slot(int)
    def resetCustomIcon(self, index: int) -> None:
        items = self._config["items"]
        if not (0 <= index < len(items)) or not items[index].get("icon_override"):
            return
        items[index]["icon_override"] = ""
        self.itemsListChanged.emit()
        self.tilesChanged.emit()
        self.draftChanged.emit()

    @Slot(int, str)
    def renameItem(self, index: int, label: str) -> None:
        items = self._config["items"]
        if not (0 <= index < len(items)):
            return
        clean = str(label).strip() or self._ctx.tr("launcher.settings.newLabel")
        if items[index]["label"] == clean:
            return
        items[index]["label"] = clean
        self.itemsListChanged.emit()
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
                "shortcut_path": "",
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
        removed = items.pop(index)
        cleanup_managed_shortcut(removed, self._shortcuts_dir())
        self.itemsListChanged.emit()
        self.tilesChanged.emit()
        self.draftChanged.emit()

    @Slot(str, bool)
    def removeById(self, item_id: str, persist_now: bool = False) -> None:
        items = self._config["items"]
        for idx, item in enumerate(items):
            if item["id"] == item_id:
                removed = items.pop(idx)
                cleanup_managed_shortcut(removed, self._shortcuts_dir())
                self.itemsListChanged.emit()
                self.tilesChanged.emit()
                self.draftChanged.emit()
                self._persist_if_requested(persist_now)
                return

    @Slot(int, int)
    def moveItem(self, index: int, delta: int) -> None:
        self.moveItemTo(index, index + int(delta), False)

    @Slot(int, int, bool)
    def moveItemTo(self, from_index: int, to_index: int, persist_now: bool = False) -> None:
        items = self._config["items"]
        if not (0 <= from_index < len(items) and 0 <= to_index < len(items)):
            return
        if from_index == to_index:
            return
        moved = items.pop(from_index)
        items.insert(to_index, moved)
        self.itemsListChanged.emit()
        self.tilesChanged.emit()
        self.draftChanged.emit()
        self._persist_if_requested(persist_now)
