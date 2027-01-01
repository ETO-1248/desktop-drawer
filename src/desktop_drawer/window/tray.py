"""DeskDrawer 系统托盘图标与菜单。

Windows 11 优先采用原生 Win32 ``Shell_NotifyIcon``（通过 RinUI 依赖的 ``pywin32``）：
- 使用原生 BMP/DIB 多尺寸 ``dr_icon.ico`` + 独立隐藏窗口接收托盘回调；
- 监听 ``TaskbarCreated``，资源管理器重启后自动恢复托盘图标；
- 左键点击直接唤起总控设置，右键弹出原生菜单（打开设置 / 退出程序）；
- 若非 Windows 或未安装 ``pywin32``，自动回退到 Qt ``QSystemTrayIcon``。
"""

from __future__ import annotations

import logging
import sys
from typing import Any

from PySide6.QtCore import QObject, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from desktop_drawer.utils.assets import icon_path, load_app_icon
from desktop_drawer.window.drawer_window import DrawerUiController

logger = logging.getLogger(__name__)

_WIN32_TRAY_MSG = 0x0400 + 20  # WM_USER + 20
_CMD_OPEN_SETTINGS = 1001
_CMD_QUIT = 1002
_TRAY_UID = 1


class _Win32TrayBackend(QObject):
    """基于 Win32 Shell_NotifyIcon 的原生 Windows 托盘实现（运行于 Qt 主线程消息循环）。"""

    def __init__(
        self,
        controller: DrawerUiController,
        app: QApplication,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        import win32api  # type: ignore[import-not-found]
        import win32con  # type: ignore[import-not-found]
        import win32gui  # type: ignore[import-not-found]

        self._win32api = win32api
        self._win32con = win32con
        self._win32gui = win32gui
        self._controller = controller
        self._app = app
        self._hwnd: int = 0
        self._hicon: int = 0
        self._owns_hicon: bool = False
        self._added: bool = False
        self._class_atom: Any = None
        self._retry_left: int = 5
        self._taskbar_created_msg: int = win32gui.RegisterWindowMessage("TaskbarCreated")

        self._create_window()
        self._hicon, self._owns_hicon = self._load_hicon()
        self._add_icon()

    def _create_window(self) -> None:
        win32api = self._win32api
        win32gui = self._win32gui
        hinst = win32api.GetModuleHandle(None)
        class_name = f"DeskDrawerTrayWnd_{id(self)}"

        def _wnd_proc(hwnd: int, msg: int, wparam: int, lparam: int) -> int:
            if msg == self._taskbar_created_msg and self._taskbar_created_msg != 0:
                self._added = False
                QTimer.singleShot(200, self._add_icon)
                return 0
            if msg == _WIN32_TRAY_MSG:
                event = lparam & 0xFFFF
                if event in (
                    self._win32con.WM_LBUTTONUP,
                    self._win32con.WM_LBUTTONDBLCLK,
                ):
                    QTimer.singleShot(0, self._open_settings)
                    return 0
                if event in (
                    self._win32con.WM_RBUTTONUP,
                    self._win32con.WM_CONTEXTMENU,
                ):
                    QTimer.singleShot(0, self._show_context_menu)
                    return 0
                return 0
            if msg == self._win32con.WM_DESTROY:
                return 0
            return win32gui.DefWindowProc(hwnd, msg, wparam, lparam)

        # 保留对回调函数的强引用，防止 GC 回收
        self._wnd_proc_ref = _wnd_proc
        wc = win32gui.WNDCLASS()
        wc.hInstance = hinst
        wc.lpszClassName = class_name
        wc.lpfnWndProc = _wnd_proc
        self._class_atom = win32gui.RegisterClass(wc)
        # 顶层隐藏窗口（非 HWND_MESSAGE）才能收到系统广播的 TaskbarCreated
        self._hwnd = win32gui.CreateWindow(
            self._class_atom,
            "DeskDrawerTray",
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            hinst,
            None,
        )

    def _load_hicon(self) -> tuple[int, bool]:
        win32api = self._win32api
        win32con = self._win32con
        win32gui = self._win32gui

        ico = icon_path("ico")
        if ico.is_file():
            try:
                cx = win32api.GetSystemMetrics(win32con.SM_CXSMICON) or 16
                cy = win32api.GetSystemMetrics(win32con.SM_CYSMICON) or 16
                hicon = win32gui.LoadImage(
                    0,
                    str(ico.resolve()),
                    win32con.IMAGE_ICON,
                    cx,
                    cy,
                    win32con.LR_LOADFROMFILE,
                )
                if hicon:
                    return int(hicon), True
            except Exception as exc:
                logger.warning("Win32 LoadImage(%s) 失败: %s", ico, exc)
            try:
                hicon = win32gui.LoadImage(
                    0,
                    str(ico.resolve()),
                    win32con.IMAGE_ICON,
                    0,
                    0,
                    win32con.LR_LOADFROMFILE | win32con.LR_DEFAULTSIZE,
                )
                if hicon:
                    return int(hicon), True
            except Exception as exc:
                logger.warning("Win32 LoadImage(default size) 失败: %s", exc)

        # 最后回退系统应用图标，绝不传 NULL hIcon
        fallback = win32gui.LoadIcon(0, win32con.IDI_APPLICATION)
        return int(fallback), False

    def _add_icon(self) -> None:
        if not self._hwnd or self._added:
            return
        win32gui = self._win32gui
        flags = win32gui.NIF_ICON | win32gui.NIF_MESSAGE | win32gui.NIF_TIP
        nid = (self._hwnd, _TRAY_UID, flags, _WIN32_TRAY_MSG, self._hicon, "DeskDrawer")
        try:
            win32gui.Shell_NotifyIcon(win32gui.NIM_ADD, nid)
            self._added = True
            logger.info("Win32 原生系统托盘已注册 (hwnd=%s, hicon=%s)", self._hwnd, self._hicon)
        except Exception as exc:
            logger.warning("Shell_NotifyIcon(NIM_ADD) 失败，剩余重试 %d 次: %s", self._retry_left, exc)
            if self._retry_left > 0:
                self._retry_left -= 1
                QTimer.singleShot(1000, self._add_icon)

    def _open_settings(self) -> None:
        self._controller.openSettings("")

    def _show_context_menu(self) -> None:
        if not self._hwnd:
            return
        win32con = self._win32con
        win32gui = self._win32gui
        strings = self._controller.strings
        open_label = strings.get("tray.openSettings", "打开设置")
        quit_label = strings.get("tray.quit", "退出程序")

        menu = win32gui.CreatePopupMenu()
        try:
            win32gui.AppendMenu(menu, win32con.MF_STRING, _CMD_OPEN_SETTINGS, open_label)
            win32gui.AppendMenu(menu, win32con.MF_SEPARATOR, 0, "")
            win32gui.AppendMenu(menu, win32con.MF_STRING, _CMD_QUIT, quit_label)
            pos = win32gui.GetCursorPos()
            try:
                win32gui.SetForegroundWindow(self._hwnd)
            except Exception:
                pass
            cmd = win32gui.TrackPopupMenu(
                menu,
                win32con.TPM_LEFTALIGN | win32con.TPM_RIGHTBUTTON | win32con.TPM_RETURNCMD,
                pos[0],
                pos[1],
                0,
                self._hwnd,
                None,
            )
            win32gui.PostMessage(self._hwnd, win32con.WM_NULL, 0, 0)
        finally:
            win32gui.DestroyMenu(menu)

        if cmd == _CMD_OPEN_SETTINGS:
            QTimer.singleShot(0, self._open_settings)
        elif cmd == _CMD_QUIT:
            QTimer.singleShot(0, self._app.quit)

    def hide(self) -> None:
        win32gui = self._win32gui
        if self._hwnd and self._added:
            try:
                win32gui.Shell_NotifyIcon(win32gui.NIM_DELETE, (self._hwnd, _TRAY_UID))
            except Exception:
                pass
            self._added = False
        if self._hicon and self._owns_hicon:
            try:
                win32gui.DestroyIcon(self._hicon)
            except Exception:
                pass
            self._hicon = 0
        if self._hwnd:
            try:
                win32gui.DestroyWindow(self._hwnd)
            except Exception:
                pass
            self._hwnd = 0


class _QtTrayBackend(QObject):
    """跨平台 Qt QSystemTrayIcon 回退实现。"""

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
        self._tray = QSystemTrayIcon(self._icon, self)
        self._tray.setIcon(self._icon)
        self._tray.setToolTip("DeskDrawer")
        self._menu = self._build_menu()
        self._tray.setContextMenu(self._menu)
        self._tray.activated.connect(self._on_activated)
        controller.stringsChanged.connect(self._refresh_menu)
        self._tray.show()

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

    def _build_menu(self) -> QMenu:
        menu = QMenu()
        strings = self._controller.strings
        open_act = menu.addAction(strings.get("tray.openSettings", "打开设置"))
        open_act.triggered.connect(lambda _checked=False: self._controller.openSettings(""))
        menu.addSeparator()
        quit_act = menu.addAction(strings.get("tray.quit", "退出程序"))
        quit_act.triggered.connect(lambda _checked=False: self._app.quit())
        return menu

    def _refresh_menu(self) -> None:
        old_menu = self._menu
        self._menu = self._build_menu()
        self._tray.setContextMenu(self._menu)
        old_menu.deleteLater()

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self._controller.openSettings("")

    def hide(self) -> None:
        self._tray.hide()


class TrayIcon(QObject):
    """DeskDrawer 系统托盘入口：Windows 优先走原生 Win32 Shell_NotifyIcon，其他平台回退 Qt。"""

    def __init__(
        self,
        controller: DrawerUiController,
        app: QApplication,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._backend: QObject
        self.backend_name: str = "qt"
        if sys.platform == "win32":
            try:
                self._backend = _Win32TrayBackend(controller, app, parent=self)
                self.backend_name = "win32"
                self.available = True
                return
            except Exception as exc:
                logger.warning("Win32 原生托盘初始化失败，回退 Qt QSystemTrayIcon: %s", exc)
        self._backend = _QtTrayBackend(controller, app, parent=self)
        self.backend_name = "qt"
        self.available = QSystemTrayIcon.isSystemTrayAvailable()

    def hide(self) -> None:
        self._backend.hide()
