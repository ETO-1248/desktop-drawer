"""DeskDrawer 独立总控设置窗口（按需懒创建、关闭即彻底销毁释放内存与 GPU 资源）。"""

from __future__ import annotations

import gc
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Slot
from PySide6.QtGui import QGuiApplication
from RinUI import RinUIWindow, Theme

from desktop_drawer.utils.assets import load_app_icon
from desktop_drawer.window.drawer_window import DrawerUiController

_QML_DIR = Path(__file__).resolve().parent / "qml"


class SettingsDialog(QObject):
    """承载 SettingsWindow.qml 的独立窗口：打开时按需创建独立 QML 引擎，关闭后彻底销毁不驻留后台。"""

    def __init__(self, controller: DrawerUiController, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._controller = controller
        self._rinui: RinUIWindow | None = None
        self._root = None
        self._destroy_timer = QTimer(self)
        self._destroy_timer.setSingleShot(True)
        self._destroy_timer.setInterval(150)
        self._destroy_timer.timeout.connect(self._destroy_window)
        controller.themeChanged.connect(self._apply_theme)

    def _ensure_window(self) -> None:
        if self._rinui is not None and self._root is not None:
            return
        # 使用独立私有 QML 引擎（shared_engine=False），关闭窗口调用 release() 时会连同组件缓存与引擎一并彻底回收
        self._rinui = RinUIWindow(None, shared_engine=False)
        self._rinui.engine.addImportPath(str(_QML_DIR))
        self._rinui.engine.rootContext().setContextProperty("ctrl", self._controller)
        self._rinui.engine.rootContext().setContextProperty("settingsHost", self)
        self._rinui.load(str(_QML_DIR / "SettingsWindow.qml"))
        self._root = self._rinui.root_window
        icon = load_app_icon()
        if not icon.isNull() and self._root is not None:
            self._root.setIcon(icon)
        self._place_on_screen()
        self._apply_theme()

    @Slot()
    def scheduleDestroy(self) -> None:
        """总控关闭后延迟 150ms 彻底销毁窗口与私有 QML 引擎（避开当前 QML JS 调用栈）。"""
        if self._rinui is not None:
            self._destroy_timer.start()

    def _destroy_window(self) -> None:
        if self._rinui is None:
            return
        if self._root is not None:
            try:
                if self._root.isVisible():
                    return
            except Exception:
                pass
        rinui = self._rinui
        self._rinui = None
        self._root = None
        try:
            rinui.release()
        except Exception:
            pass
        try:
            gc.collect()
        except Exception:
            pass

    @Slot(bool)
    def reclaimMemory(self, full: bool = False) -> None:
        """回收总控切页残留的 QML JS 对象；窗口关闭态直接触发彻底销毁。"""
        if self._rinui is None:
            return
        if full and self._root is not None:
            try:
                if not self._root.isVisible():
                    self._destroy_window()
                    return
            except Exception:
                pass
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
        return self._rinui.engine if self._rinui is not None else None

    @property
    def is_alive(self) -> bool:
        return self._rinui is not None and self._root is not None

    def _apply_theme(self) -> None:
        if self._rinui is None:
            return
        try:
            self._rinui.setTheme(Theme.Dark if self._controller.darkTheme else Theme.Light)
        except Exception:
            pass

    def _place_on_screen(self) -> None:
        if self._root is None:
            return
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
        self._destroy_timer.stop()
        self._ensure_window()
        if self._root is None:
            return
        self._root.setProperty("initialCardId", card_id or "")
        self._root.setVisible(True)
        try:
            self._root.showNormal()
            self._root.raise_()
        except Exception:
            pass
        self._root.requestActivate()

    def hide(self) -> None:
        if self._root is not None:
            try:
                self._root.setVisible(False)
            except Exception:
                pass
        self.scheduleDestroy()

    def release(self) -> None:
        self._destroy_timer.stop()
        if self._root is not None:
            try:
                self._root.setVisible(False)
            except Exception:
                pass
        self._destroy_window()
