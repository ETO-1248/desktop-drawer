"""DeskDrawer 系统托盘图标与菜单。

Windows 11 优先采用原生 Win32 ``Shell_NotifyIcon``（严格遵循官方 pywin32 taskbar 模式）：
- 使用 ``message_map`` 字典绑定 ``WNDCLASS.lpfnWndProc``；
- 使用标准 32 位 BMP/DIB 多尺寸 ``dr_icon.ico``；
- 监听 ``TaskbarCreated``，资源管理器重启后自动恢复托盘图标；
- 左键单击/双击唤起总控设置，右键弹出原生菜单（打开设置 / 退出程序）；
- 若非 Windows 或初始化失败，自动回退 Qt ``QSystemTrayIcon`` 并输出诊断信息。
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

_WIN32_TRAY_MSG = 0x0400 + 20  # win32con.WM_USER + 20
_CMD_OPEN_SETTINGS = 1023
_CMD_QUIT = 1025


def _diag(msg: str) -> None:
    logger.info(msg)
    try:
        print(f"[DeskDrawer Tray] {msg}", file=sys.stderr, flush=True)
    except Exception:
        pass


class _Win32TrayBackend(QObject):
    """基于官方 pywin32 Shell_NotifyIcon 模式的原生 Windows 托盘实现。"""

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
        import winerror  # type: ignore[import-not-found]

        self._win32api = win32api
        self._win32con = win32con
        self._win32gui = win32gui
        self._winerror = winerror
        self._controller = controller
        self._app = app
        self._hwnd: int = 0
        self._hicon: int = 0
        self._owns_hicon: bool = False
        self._added: bool = False
        self._class_name: str = f"DeskDrawerTrayClass_{id(self)}"
        self._retry_left: int = 5

        self._create_window()
        self._hicon, self._owns_hicon = self._load_hicon()
        self._add_icon()
        # 事件循环启动后再补检一次，确保若启动初期失败可立即重试
        QTimer.singleShot(250, self._add_icon)

    def _create_window(self) -> None:
        win32api = self._win32api
        win32con = self._win32con
        win32gui = self._win32gui
        winerror = self._winerror

        msg_taskbar_restart = win32gui.RegisterWindowMessage("TaskbarCreated")
        self._message_map = {
            msg_taskbar_restart: self._on_restart,
            win32con.WM_DESTROY: self._on_destroy,
            win32con.WM_COMMAND: self._on_command,
            _WIN32_TRAY_MSG: self._on_taskbar_notify,
        }

        wc = win32gui.WNDCLASS()
        hinst = wc.hInstance = win32api.GetModuleHandle(None)
        wc.lpszClassName = self._class_name
        wc.style = win32con.CS_VREDRAW | win32con.CS_HREDRAW
        wc.hCursor = win32api.LoadCursor(0, win32con.IDC_ARROW)
        wc.hbrBackground = win32con.COLOR_WINDOW
        wc.lpfnWndProc = self._message_map

        try:
            win32gui.RegisterClass(wc)
        except win32gui.error as err:
            if err.winerror != winerror.ERROR_CLASS_ALREADY_EXISTS:
                raise

        style = win32con.WS_OVERLAPPED | win32con.WS_SYSMENU
        self._hwnd = win32gui.CreateWindow(
            wc.lpszClassName,
            "DeskDrawerTray",
            style,
            0,
            0,
            win32con.CW_USEDEFAULT,
            win32con.CW_USEDEFAULT,
            0,
            0,
            hinst,
            None,
        )
        win32gui.UpdateWindow(self._hwnd)

    def _load_hicon(self) -> tuple[int, bool]:
        win32api = self._win32api
        win32con = self._win32con
        win32gui = self._win32gui
        hinst = win32api.GetModuleHandle(None)

        ico = icon_path("ico")
        if ico.is_file():
            try:
                cx = win32api.GetSystemMetrics(win32con.SM_CXSMICON) or 16
                cy = win32api.GetSystemMetrics(win32con.SM_CYSMICON) or 16
                hicon = win32gui.LoadImage(
                    hinst,
                    str(ico.resolve()),
                    win32con.IMAGE_ICON,
                    cx,
                    cy,
                    win32con.LR_LOADFROMFILE,
                )
                if hicon:
                    return int(hicon), True
            except Exception as exc:
                _diag(f"LoadImage(smicon {ico}) failed: {exc}")
            try:
                hicon = win32gui.LoadImage(
                    hinst,
                    str(ico.resolve()),
                    win32con.IMAGE_ICON,
                    0,
                    0,
                    win32con.LR_LOADFROMFILE | win32con.LR_DEFAULTSIZE,
                )
                if hicon:
                    return int(hicon), True
            except Exception as exc:
                _diag(f"LoadImage(default {ico}) failed: {exc}")

        fallback = win32gui.LoadIcon(0, win32con.IDI_APPLICATION)
        return int(fallback), False

    def _process_integrity_label(self) -> str:
        """读取当前进程完整性级别（Low=4096 / Medium=8192 / High=12288），用于定位 UIPI 拒绝访问。"""
        try:
            import win32security  # type: ignore[import-not-found]

            token = win32security.OpenProcessToken(
                self._win32api.GetCurrentProcess(),
                win32security.TOKEN_QUERY,
            )
            try:
                sid, _attrs = win32security.GetTokenInformation(
                    token, win32security.TokenIntegrityLevel
                )
                rid = int(sid.GetSubAuthority(sid.GetSubAuthorityCount() - 1))
            finally:
                self._win32api.CloseHandle(token)
            if rid < 0x1000:
                return f"Untrusted ({rid})"
            if rid < 0x2000:
                return f"Low ({rid})"
            if rid < 0x3000:
                return f"Medium ({rid})"
            if rid < 0x4000:
                return f"High ({rid})"
            return f"System ({rid})"
        except Exception:
            return "Unknown"

    def _add_icon(self) -> None:
        if not self._hwnd or self._added:
            return
        win32gui = self._win32gui
        flags = win32gui.NIF_ICON | win32gui.NIF_MESSAGE | win32gui.NIF_TIP
        nid = (self._hwnd, 0, flags, _WIN32_TRAY_MSG, self._hicon, "DeskDrawer")
        try:
            win32gui.Shell_NotifyIcon(win32gui.NIM_ADD, nid)
            self._added = True
            _diag(f"Win32 Shell_NotifyIcon(NIM_ADD) OK (hwnd={self._hwnd}, hicon={self._hicon})")
        except Exception as exc:
            winerr = getattr(exc, "winerror", None)
            if winerr == 5:
                level = self._process_integrity_label()
                self._retry_left = 0
                _diag(
                    f"Win32 Shell_NotifyIcon(NIM_ADD) 被 Windows UIPI 拒绝访问 (ERROR_ACCESS_DENIED=5)，"
                    f"当前进程完整性级别: {level}。"
                    f"通常是因为工作目录或 .venv 被沙箱打上了 Low Integrity 标签（或 explorer.exe 以更高权限运行），"
                    f"请用 icacls 重置目录完整性为 Medium 或在普通目录重建 .venv。"
                )
                return
            _diag(f"Win32 Shell_NotifyIcon(NIM_ADD) failed (retries={self._retry_left}): {exc}")
            if self._retry_left > 0:
                self._retry_left -= 1
                QTimer.singleShot(1000, self._add_icon)

    def _on_restart(self, _hwnd: int, _msg: int, _wparam: int, _lparam: int) -> int:
        self._added = False
        QTimer.singleShot(200, self._add_icon)
        return 0

    def _on_destroy(self, _hwnd: int, _msg: int, _wparam: int, _lparam: int) -> int:
        if self._hwnd and self._added:
            try:
                self._win32gui.Shell_NotifyIcon(self._win32gui.NIM_DELETE, (self._hwnd, 0))
            except Exception:
                pass
            self._added = False
        return 0

    def _on_command(self, _hwnd: int, _msg: int, wparam: int, _lparam: int) -> int:
        cmd_id = self._win32api.LOWORD(wparam)
        if cmd_id == _CMD_OPEN_SETTINGS:
            QTimer.singleShot(0, self._open_settings)
        elif cmd_id == _CMD_QUIT:
            QTimer.singleShot(0, self._app.quit)
        return 0

    def _on_taskbar_notify(self, _hwnd: int, _msg: int, _wparam: int, lparam: int) -> int:
        event = lparam & 0xFFFF
        if event in (
            self._win32con.WM_LBUTTONUP,
            self._win32con.WM_LBUTTONDBLCLK,
        ):
            QTimer.singleShot(0, self._open_settings)
        elif event in (
            self._win32con.WM_RBUTTONUP,
            self._win32con.WM_CONTEXTMENU,
        ):
            QTimer.singleShot(0, self._show_context_menu)
        return 1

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
            win32gui.TrackPopupMenu(
                menu,
                win32con.TPM_LEFTALIGN | win32con.TPM_RIGHTBUTTON,
                pos[0],
                pos[1],
                0,
                self._hwnd,
                None,
            )
            win32gui.PostMessage(self._hwnd, win32con.WM_NULL, 0, 0)
        finally:
            win32gui.DestroyMenu(menu)

    def hide(self) -> None:
        win32gui = self._win32gui
        if self._hwnd and self._added:
            try:
                win32gui.Shell_NotifyIcon(win32gui.NIM_DELETE, (self._hwnd, 0))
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
        _diag(
            f"Qt QSystemTrayIcon shown (available={QSystemTrayIcon.isSystemTrayAvailable()}, "
            f"visible={self._tray.isVisible()}, iconNull={self._icon.isNull()})"
        )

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
                _diag(f"Win32 backend init failed, falling back to Qt: {exc!r}")
        self._backend = _QtTrayBackend(controller, app, parent=self)
        self.backend_name = "qt"
        self.available = QSystemTrayIcon.isSystemTrayAvailable()

    def hide(self) -> None:
        self._backend.hide()
