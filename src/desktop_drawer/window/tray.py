"""DeskDrawer 系统托盘图标与纯无边框 RinUI Fluent 右键菜单。

- 托盘图标采用 Qt ``QSystemTrayIcon`` + 内置 DR 图标；
- 左键单击 / 双击托盘图标打开总控设置窗口；
- 右键通过 ``QQmlComponent`` 直接实例化 ``TrayMenuWindow.qml``（不经过 ``RinUIWindow``，
  从而避免 WinEventManager 注入 Windows 窗口标题栏与最小化/最大化按钮），呈现纯正的 RinUI Fluent 悬浮右键菜单；
- Windows 下若检测到当前进程处于 Low Integrity 沙箱级别，自动在终端输出 UIPI 提示。
"""

from __future__ import annotations

import logging
from pathlib import Path
import subprocess
import sys
from typing import Any

from PySide6.QtCore import QObject, QPoint, QRectF, Qt, QUrl, Slot
from PySide6.QtGui import QColor, QCursor, QGuiApplication, QIcon, QPainter, QPixmap
from PySide6.QtQml import QQmlComponent, QQmlContext
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from desktop_drawer.utils.assets import load_app_icon
from desktop_drawer.utils.single_instance import RESTARTING_FLAG, release_active_guard
from desktop_drawer.window.drawer_window import DrawerUiController

logger = logging.getLogger(__name__)
_QML_DIR = Path(__file__).resolve().parent / "qml"


def _diag(msg: str) -> None:
    logger.info(msg)
    try:
        print(f"[DeskDrawer Tray] {msg}", file=sys.stderr, flush=True)
    except Exception:
        pass


def build_restart_argv() -> list[str]:
    """构造用于重启当前 DeskDrawer 进程的命令行参数（附带 --restarting 以兼容防多开锁）。"""
    extra = [arg for arg in sys.argv[1:] if arg != RESTARTING_FLAG]
    extra.append(RESTARTING_FLAG)
    if getattr(sys, "frozen", False):
        return [sys.executable, *extra]
    return [sys.executable, "-m", "desktop_drawer.app", *extra]


def _restart_current_app(app: QApplication) -> None:
    """先释放单实例锁，再拉起新实例并优雅退出当前进程。"""
    argv = build_restart_argv()
    release_active_guard()
    kwargs: dict[str, Any] = {"close_fds": True}
    if sys.platform == "win32":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    try:
        subprocess.Popen(argv, **kwargs)
    except Exception as exc:
        _diag(f"重启进程失败 ({argv}): {exc!r}")
        return
    app.quit()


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
    """通过共享 RinUI QML 引擎直接创建纯无边框 Qt.Popup 菜单（绝不走 RinUIWindow 窗口框架）。"""

    def __init__(
        self,
        controller: DrawerUiController,
        app: QApplication,
        qml_engine: Any,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._controller = controller
        self._app = app
        self._context = QQmlContext(qml_engine.rootContext(), self)
        self._context.setContextProperty("trayHost", self)
        self._component = QQmlComponent(
            qml_engine,
            QUrl.fromLocalFile(str((_QML_DIR / "TrayMenuWindow.qml").resolve())),
            self,
        )
        if self._component.status() != QQmlComponent.Status.Ready:
            raise RuntimeError(self._component.errorString())
        obj = self._component.create(self._context)
        if obj is None:
            raise RuntimeError("Failed to create TrayMenuWindow.qml instance")
        self._root = obj

    @Slot()
    def openSettings(self) -> None:
        self._controller.openSettings("")

    @Slot()
    def expandAll(self) -> None:
        self._controller.expandAll()

    @Slot()
    def foldAll(self) -> None:
        self._controller.foldAll()

    @Slot()
    def restartApp(self) -> None:
        _restart_current_app(self._app)

    @Slot()
    def quitApp(self) -> None:
        self._app.quit()

    def show_at(self, global_pos: QPoint) -> None:
        if self._root is None:
            return
        shadow_pad = int(self._root.property("shadowPad") or 12)
        width = max(int(self._root.width()), 192)
        height = max(int(self._root.height()), 214)
        screen = QGuiApplication.screenAt(global_pos) or QGuiApplication.primaryScreen()
        if screen is not None:
            geom = screen.geometry()
            avail = screen.availableGeometry()
            # 菜单主体（扣除阴影外边距）贴近鼠标上方弹出，自动避免越出屏幕边界
            x = global_pos.x() - shadow_pad - 6
            if x + width - shadow_pad > geom.right() - 4:
                x = global_pos.x() - width + shadow_pad + 6
            x = max(geom.left() - shadow_pad + 4, min(x, geom.right() - width + shadow_pad - 4))

            y = global_pos.y() - height + shadow_pad - 4
            if y + shadow_pad < avail.top() + 4:
                y = global_pos.y() - shadow_pad + 4
            y = max(geom.top() - shadow_pad + 4, min(y, geom.bottom() - height + shadow_pad - 4))
        else:
            x = global_pos.x() - shadow_pad
            y = global_pos.y() - height + shadow_pad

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
        if self._root is not None:
            try:
                self._root.deleteLater()
            except Exception:
                pass
            self._root = None


class TrayIcon(QObject):
    """DeskDrawer 系统托盘入口（Qt QSystemTrayIcon + 纯无边框 RinUI Fluent 右键菜单）。"""

    def __init__(
        self,
        controller: DrawerUiController,
        app: QApplication,
        *,
        qml_engine: Any = None,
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

        if qml_engine is not None:
            try:
                self._rin_menu = _RinTrayMenu(controller, app, qml_engine, parent=self)
            except Exception as exc:
                _diag(f"RinUI tray menu init failed, falling back to QMenu: {exc!r}")

        if self._rin_menu is None:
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
        expand_act = menu.addAction(strings.get("tray.expandAll", "一键展开"))
        expand_act.triggered.connect(lambda _checked=False: self._controller.expandAll())
        fold_act = menu.addAction(strings.get("tray.foldAll", "一键收起"))
        fold_act.triggered.connect(lambda _checked=False: self._controller.foldAll())
        menu.addSeparator()
        restart_act = menu.addAction(strings.get("tray.restart", "重新启动"))
        restart_act.triggered.connect(lambda _checked=False: _restart_current_app(self._app))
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
