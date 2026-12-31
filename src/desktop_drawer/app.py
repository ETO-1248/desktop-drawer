"""DeskDrawer 应用入口：右侧抽屉主窗口 + 总控设置窗口 + 系统托盘。"""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from desktop_drawer.contracts.storage import StorageRoots
from desktop_drawer.host.manager import HostManager
from desktop_drawer.window.drawer_window import DrawerUiController, DrawerWindow
from desktop_drawer.window.settings_dialog import SettingsDialog
from desktop_drawer.window.tray import TrayIcon


def main(argv: list[str] | None = None) -> int:
    app = QApplication(sys.argv if argv is None else argv)
    app.setApplicationName("DeskDrawer")
    app.setApplicationDisplayName("DeskDrawer")
    app.setOrganizationName("DeskDrawer")
    app.setQuitOnLastWindowClosed(False)

    repo_root = Path(__file__).resolve().parents[2]
    roots = StorageRoots(
        data_root=repo_root / "data",
        cache_root=repo_root / ".cache",
        logs_root=repo_root / "logs",
    )
    host = HostManager(roots)
    controller = DrawerUiController(host)
    window = DrawerWindow(controller)
    settings = SettingsDialog(controller)
    tray = TrayIcon(controller, app)
    controller.settingsRequested.connect(settings.show_for)
    app.aboutToQuit.connect(window.release)
    app.aboutToQuit.connect(settings.release)
    app.aboutToQuit.connect(controller.dispose)
    app.aboutToQuit.connect(tray.hide)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
