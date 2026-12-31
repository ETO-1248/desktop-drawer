"""DeskDrawer 系统托盘图标与菜单。"""

from __future__ import annotations

from PySide6.QtCore import QObject, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QSystemTrayIcon

from desktop_drawer.window.drawer_window import DrawerUiController


class TrayIcon(QObject):
    """原生系统托盘：调起总控、全部收起/展开与退出。"""

    def __init__(
        self,
        controller: DrawerUiController,
        app: QApplication,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._controller = controller
        self._app = app
        self._tray = QSystemTrayIcon(self._make_icon(), self)
        self._tray.setToolTip("DeskDrawer")
        self._menu = self._build_menu()
        self._tray.setContextMenu(self._menu)
        self._tray.activated.connect(self._on_activated)
        controller.stringsChanged.connect(self._refresh_menu)
        self.available = QSystemTrayIcon.isSystemTrayAvailable()
        if self.available:
            self._tray.show()

    def _make_icon(self) -> QIcon:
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

    def _build_menu(self):
        from PySide6.QtWidgets import QMenu

        menu = QMenu()
        strings = self._controller.strings
        actions = [
            ("tray.openSettings", "Open Settings Hub", lambda: self._controller.openSettings("")),
            ("tray.foldAll", "Fold All Drawers", self._controller.foldAll),
            ("tray.expandAll", "Expand All Drawers", self._controller.expandAll),
            (None, None, None),
            ("tray.quit", "Quit", self._app.quit),
        ]
        for key, fallback, callback in actions:
            if key is None:
                menu.addSeparator()
                continue
            action = menu.addAction(strings.get(key, fallback or key))
            action.triggered.connect(lambda checked=False, cb=callback: cb())
        return menu

    def _refresh_menu(self) -> None:
        old_menu = self._menu
        self._menu = self._build_menu()
        self._tray.setContextMenu(self._menu)
        old_menu.deleteLater()

    def _on_activated(self, reason) -> None:
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self._controller.openSettings("")

    def hide(self) -> None:
        self._tray.hide()
