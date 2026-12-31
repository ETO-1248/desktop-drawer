"""DeskDrawer 系统托盘图标与菜单。"""

from __future__ import annotations

from PySide6.QtCore import QObject, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from desktop_drawer.utils.assets import load_app_icon
from desktop_drawer.window.drawer_window import DrawerUiController


class TrayIcon(QObject):
    """原生系统托盘：使用应用 DR 图标，左键打开总控，右键提供“打开设置”和“退出程序”。"""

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
        self.available = QSystemTrayIcon.isSystemTrayAvailable()
        self._ensure_visible()
        # Windows 启动初期托盘区可能尚未就绪，延迟补检两次确保图标稳定出现
        QTimer.singleShot(600, self._ensure_visible)
        QTimer.singleShot(2500, self._ensure_visible)

    def _load_icon(self) -> QIcon:
        icon = load_app_icon()
        if not icon.isNull():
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

    def _ensure_visible(self) -> None:
        self.available = QSystemTrayIcon.isSystemTrayAvailable()
        if not self._tray.isVisible():
            self._tray.setIcon(self._icon)
            self._tray.show()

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
