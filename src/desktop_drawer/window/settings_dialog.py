"""DeskDrawer 独立总控设置窗口（RinUI 控件版）。"""

from __future__ import annotations

import gc
from pathlib import Path

from PySide6.QtCore import QObject, Slot
from PySide6.QtGui import QGuiApplication
from RinUI import RinUIWindow, Theme

from desktop_drawer.utils.assets import load_app_icon
from desktop_drawer.window.drawer_window import DrawerUiController

_QML_DIR = Path(__file__).resolve().parent / "qml"


class SettingsDialog(QObject):
    """承载 SettingsWindow.qml 的独立窗口，可最小化/关闭回托盘。"""

    def __init__(self, controller: DrawerUiController, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._controller = controller
        self._rinui = RinUIWindow(None)
        self._rinui.engine.addImportPath(str(_QML_DIR))
        self._rinui.engine.rootContext().setContextProperty("ctrl", controller)
        self._rinui.engine.rootContext().setContextProperty("settingsHost", self)
        self._rinui.load(str(_QML_DIR / "SettingsWindow.qml"))
        self._root = self._rinui.root_window
        icon = load_app_icon()
        if not icon.isNull() and self._root is not None:
            self._root.setIcon(icon)
        self._place_on_screen()
        self._apply_theme()
        controller.themeChanged.connect(self._apply_theme)

    @Slot(bool)
    def reclaimMemory(self, full: bool = False) -> None:
        """回收总控切页/关闭后残留的 QML JS 对象、未用组件缓存与隐藏窗口 GPU 资源。"""
        engine = getattr(self._rinui, "engine", None)
        if engine is not None:
            try:
                engine.collectGarbage()
            except Exception:
                pass
            if full:
                try:
                    engine.trimComponentCache()
                except Exception:
                    pass
        if full and self._root is not None:
            try:
                if not self._root.isVisible():
                    self._root.releaseResources()
            except Exception:
                pass
        try:
            gc.collect()
        except Exception:
            pass

    @property
    def qml_engine(self):
        return self._rinui.engine

    def _apply_theme(self) -> None:
        try:
            self._rinui.setTheme(Theme.Dark if self._controller.darkTheme else Theme.Light)
        except Exception:
            pass

    def _place_on_screen(self) -> None:
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return
        area = screen.availableGeometry()
        width = min(900, max(600, area.width() - 24))
        height = min(920, max(500, area.height() - 24))
        self._root.setWidth(width)
        self._root.setHeight(height)
        self._root.setX(area.x() + 12)
        self._root.setY(area.y() + 12)

    def show_for(self, card_id: str = "") -> None:
        self._root.setProperty("initialCardId", card_id or "")
        self._root.setVisible(True)
        try:
            self._root.showNormal()
            self._root.raise_()
        except Exception:
            pass
        self._root.requestActivate()

    def hide(self) -> None:
        self._root.setVisible(False)

    def release(self) -> None:
        self._rinui.release()
