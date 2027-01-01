"""DeskDrawer 应用入口：右侧抽屉主窗口 + 总控设置窗口 + 系统托盘。"""

from __future__ import annotations

import ctypes
from pathlib import Path
import sys

from PySide6.QtWidgets import QApplication

from desktop_drawer.contracts.storage import StorageRoots
from desktop_drawer.host.manager import HostManager
from desktop_drawer.utils.assets import (
    apply_app_font,
    load_app_icon,
    register_bundled_fonts,
)
from desktop_drawer.utils.logging_ctl import configure_logging
from desktop_drawer.window.drawer_window import DrawerUiController, DrawerWindow
from desktop_drawer.window.settings_dialog import SettingsDialog
from desktop_drawer.window.tray import TrayIcon

_WINDOWS_APP_ID = "DeskDrawer.DesktopDrawer.App"


def _set_windows_app_id() -> None:
    """为 Windows 进程设置独立 AppUserModelID，避免任务栏与托盘被归并到 python.exe。"""
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(_WINDOWS_APP_ID)
    except Exception:
        pass


def main(argv: list[str] | None = None) -> int:
    _set_windows_app_id()
    app = QApplication(sys.argv if argv is None else argv)
    app.setApplicationName("DeskDrawer")
    app.setApplicationDisplayName("DeskDrawer")
    app.setOrganizationName("DeskDrawer")
    app.setQuitOnLastWindowClosed(False)

    app_icon = load_app_icon()
    if not app_icon.isNull():
        app.setWindowIcon(app_icon)

    loaded_fonts = register_bundled_fonts()

    repo_root = Path(__file__).resolve().parents[2]
    roots = StorageRoots(
        data_root=repo_root / "data",
        cache_root=repo_root / ".cache",
        logs_root=repo_root / "logs",
    )
    host = HostManager(roots)
    saved_settings = host.load_settings()
    configure_logging(
        roots.logs_root,
        disabled=bool(saved_settings.get("disable_logs", False)),
    )
    apply_app_font(
        app,
        locale=str(saved_settings.get("language", "zh_CN")),
        user_font=str(saved_settings.get("app_font", "")),
        loaded_families=loaded_fonts,
    )

    controller = DrawerUiController(host, app=app, loaded_fonts=loaded_fonts)
    window = DrawerWindow(controller)
    settings = SettingsDialog(controller)
    tray = TrayIcon(controller, app, qml_engine=settings.qml_engine, parent=app)
    controller.settingsRequested.connect(settings.show_for)
    app.aboutToQuit.connect(window.release)
    app.aboutToQuit.connect(settings.release)
    app.aboutToQuit.connect(controller.dispose)
    app.aboutToQuit.connect(tray.hide)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
