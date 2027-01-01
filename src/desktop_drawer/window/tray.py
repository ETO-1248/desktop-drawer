"""DeskDrawer 系统托盘图标与 RinUI Fluent 右键菜单。

- 托盘图标采用 Qt ``QSystemTrayIcon`` + 内置 DR 图标；
- 左键单击 / 双击托盘图标打开总控设置窗口；
- 右键弹出基于 RinUI 的 Fluent 圆角悬浮菜单（``TrayMenuWindow.qml``，自动跟随深浅主题与全局字体）；
- Windows 下若检测到当前进程处于 Low Integrity 沙箱级别，自动在终端输出 UIPI 提示，避免无声消失。
"""

from __future__ import annotations

import logging
from pathlib import Path
import sys

from PySide6.QtCore import QObject, QPoint, QRectF, Qt, Slot
from PySide6.QtGui import QColor, QCursor, QGuiApplication, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon
from RinUI import RinUIWindow, Theme

from desktop_drawer.utils.assets import load_app_icon
from desktop_drawer.window.drawer_window import DrawerUiController

logger = logging.getLogger(__name__)
_QML_DIR = Path(__file__).resolve().parent / "qml"


def _diag(msg: str) -> None:
    logger.info(msg)
    try:
        print(f"[DeskDrawer Tray] {msg}", file=sys.stderr, flush=True)
    except Exception:
        pass


def _warn_if_windows_low_integrity() -> None:
    """Windows 下仅做只读检测：若进程处于 Low Integrity，提醒用户 UIPI 会拦截托盘图标。"""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        from ctypes import wintypes

        advapi32 = ctypes.windll.advapi32
        kernel32 = ctypes.windll.kernel32
        token = wintypes.HANDLE()
        TOKEN_QUERY = 0x0008
        TokenIntegrityLevel = 25
        if not advapi32.OpenProcessToken(
            kernel32.GetCurrentProcess(), TOKEN_QUERY, ctypes.byref(token)
        ):
            return
        try:
            needed = wintypes.DWORD(0)
            advapi32.GetTokenInformation(token, TokenIntegrityLevel, None, 0, ctypes.byref(needed))
            if needed.value <= 0:
                return
            buf = (ctypes.c_ubyte * needed.value)()
            if not advapi32.GetTokenInformation(
                token, TokenIntegrityLevel, buf, needed.value, ctypes.byref(needed)
            ):
                return
            # TOKEN_MANDATORY_LABEL 的首字段为 PSID
            psid = ctypes.c_void_p.from_buffer(buf).value
            if not psid:
                return
            advapi32.GetSidSubAuthorityCount.argtypes = [ctypes.c_void_p]
            advapi32.GetSidSubAuthorityCount.restype = ctypes.POINTER(ctypes.c_ubyte)
            advapi32.GetSidSubAuthority.argtypes = [ctypes.c_void_p, wintypes.DWORD]
            advapi32.GetSidSubAuthority.restype = ctypes.POINTER(wintypes.DWORD)
            count_ptr = advapi32.GetSidSubAuthorityCount(psid)
            if not count_ptr or count_ptr[0] == 0:
                return
            rid_ptr = advapi32.GetSidSubAuthority(psid, count_ptr[0] - 1)
            rid = int(rid_ptr[0]) if rid_ptr else 0x2000
            if rid < 0x2000:
                _diag(
                    f"检测到当前进程完整性级别为 Low ({rid})，Windows UIPI 会拒绝向任务栏注册托盘图标。"
                    f"请在普通 PowerShell 中用 icacls 重置工作目录与 .venv 为 Medium 完整性级别后再启动。"
                )
        finally:
            kernel32.CloseHandle(token)
    except Exception:
        pass


class _RinTrayMenu(QObject):
    """托管 RinUI Fluent 托盘右键菜单窗口（TrayMenuWindow.qml）。"""

    def __init__(
        self,
        controller: DrawerUiController,
        app: QApplication,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._controller = controller
        self._app = app
        self._rinui = RinUIWindow(None)
        self._rinui.engine.addImportPath(str(_QML_DIR))
        ctx = self._rinui.engine.rootContext()
        ctx.setContextProperty("ctrl", controller)
        ctx.setContextProperty("trayHost", self)
        self._rinui.load(str(_QML_DIR / "TrayMenuWindow.qml"))
        self._root = self._rinui.root_window
        self._apply_theme()
        controller.themeChanged.connect(self._apply_theme)

    def _apply_theme(self) -> None:
        try:
            self._rinui.setTheme(Theme.Dark if self._controller.darkTheme else Theme.Light)
        except Exception:
            pass

    @Slot()
    def openSettings(self) -> None:
        self._controller.openSettings("")

    @Slot()
    def quitApp(self) -> None:
        self._app.quit()

    def show_at(self, global_pos: QPoint) -> None:
        if self._root is None:
            return
        self._apply_theme()
        width = max(int(self._root.width()), 204)
        height = max(int(self._root.height()), 108)
        screen = QGuiApplication.screenAt(global_pos) or QGuiApplication.primaryScreen()
        if screen is not None:
            geom = screen.geometry()
            avail = screen.availableGeometry()
            # 优先在鼠标左上方展开（适配底部任务栏），空间不足时自动翻转并夹紧到屏幕内
            x = global_pos.x() - 12
            if x + width > geom.right() - 4:
                x = global_pos.x() - width + 12
            x = max(geom.left() + 4, min(x, geom.right() - width - 4))

            y = global_pos.y() - height + 8
            if y < avail.top() + 4:
                y = global_pos.y() - 8
            y = max(geom.top() + 4, min(y, geom.bottom() - height - 4))
        else:
            x = global_pos.x()
            y = global_pos.y() - height

        self._root.setX(x)
        self._root.setY(y)
        self._root.setVisible(True)
        try:
            self._root.raise_()
        except Exception:
            pass
        self._root.requestActivate()

    def hide(self) -> None:
        if self._root is not None:
            self._root.setVisible(False)

    def release(self) -> None:
        self.hide()
        try:
            self._rinui.release()
        except Exception:
            pass


class TrayIcon(QObject):
    """DeskDrawer 系统托盘入口（Qt QSystemTrayIcon + RinUI Fluent 右键菜单）。"""

    def __init__(
        self,
        controller: DrawerUiController,
        app: QApplication,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._controller = controller
        self._app = app
        self._icon = self._load_icon()
        self._rin_menu: _RinTrayMenu | None = None
        self._fallback_menu: QMenu | None = None
        self.backend_name: str = "rinui"

        _warn_if_windows_low_integrity()

        self._tray = QSystemTrayIcon(self._icon, self)
        self._tray.setIcon(self._icon)
        self._tray.setToolTip("DeskDrawer")
        self._tray.activated.connect(self._on_activated)

        try:
            self._rin_menu = _RinTrayMenu(controller, app, parent=self)
        except Exception as exc:
            _diag(f"RinUI tray menu init failed, falling back to QMenu: {exc!r}")
            self._fallback_menu = self._build_fallback_menu()
            self._tray.setContextMenu(self._fallback_menu)
            controller.stringsChanged.connect(self._refresh_fallback_menu)

        self._tray.show()
        self.available = QSystemTrayIcon.isSystemTrayAvailable()

    def _load_icon(self) -> QIcon:
        icon = load_app_icon()
        if not icon.isNull() and not icon.pixmap(16, 16).isNull():
            return icon
        pixmap = QPixmap(64, 64)
        pixmap.fill(QColor(0, 0, 0, 0))
        try:
            painter = QPainter(pixmap)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(QColor(0, 0, 0, 0))
            painter.setBrush(QColor("#2563EB"))
            painter.drawRoundedRect(QRectF(4, 4, 56, 56), 14, 14)
            painter.setPen(QColor("#FFFFFF"))
            font = painter.font()
            font.setBold(True)
            font.setPixelSize(34)
            painter.setFont(font)
            painter.drawText(QRectF(0, 0, 64, 64), Qt.AlignmentFlag.AlignCenter, "D")
            painter.end()
        except Exception:
            pixmap.fill(QColor("#2563EB"))
        return QIcon(pixmap)

    def _build_fallback_menu(self) -> QMenu:
        menu = QMenu()
        strings = self._controller.strings
        open_act = menu.addAction(strings.get("tray.openSettings", "打开设置"))
        open_act.triggered.connect(lambda _checked=False: self._controller.openSettings(""))
        menu.addSeparator()
        quit_act = menu.addAction(strings.get("tray.quit", "退出程序"))
        quit_act.triggered.connect(lambda _checked=False: self._app.quit())
        return menu

    def _refresh_fallback_menu(self) -> None:
        if self._fallback_menu is None:
            return
        old_menu = self._fallback_menu
        self._fallback_menu = self._build_fallback_menu()
        self._tray.setContextMenu(self._fallback_menu)
        old_menu.deleteLater()

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            if self._rin_menu is not None:
                self._rin_menu.hide()
            self._controller.openSettings("")
        elif reason == QSystemTrayIcon.ActivationReason.Context:
            if self._rin_menu is not None:
                self._rin_menu.show_at(QCursor.pos())

    def hide(self) -> None:
        if self._rin_menu is not None:
            self._rin_menu.release()
            self._rin_menu = None
        self._tray.hide()
