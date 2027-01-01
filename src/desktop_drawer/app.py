"""DeskDrawer 应用入口：右侧抽屉主窗口 + 总控设置窗口 + 系统托盘（支持教学安全模式）。"""

from __future__ import annotations

import ctypes
import os
import sys

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from desktop_drawer.contracts.storage import StorageRoots
from desktop_drawer.host.manager import HostManager
from desktop_drawer.utils.app_paths import bootstrap_user_data, resolve_app_paths
from desktop_drawer.utils.assets import (
    apply_app_font,
    load_app_icon,
    register_bundled_fonts,
)
from desktop_drawer.utils.logging_ctl import (
    close_logging,
    configure_logging,
    install_rinui_noise_filter,
)
from desktop_drawer.utils.safe_mode import (
    apply_safe_mode,
    handle_fatal_error,
    is_safe_mode_active,
    read_safe_mode_setting,
    reset_safe_restart_history,
)
from desktop_drawer.utils.single_instance import RESTARTING_FLAG, SingleInstanceGuard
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
    raw_argv = list(sys.argv if argv is None else argv)
    paths = resolve_app_paths()
    bootstrap_user_data(paths)
    # Linux：若当前是 Wayland 会话且存在 XWayland，则强制走 xcb，
    # 以保留无框贴边、窗口 mask 与依赖 X11 的窗口层级行为；纯 Wayland 仍走原生。
    if (
        sys.platform.startswith("linux")
        and not os.environ.get("QT_QPA_PLATFORM")
        and os.environ.get("XDG_SESSION_TYPE", "").strip().lower() == "wayland"
        and os.environ.get("DISPLAY")
    ):
        os.environ["QT_QPA_PLATFORM"] = "xcb"
    roots = StorageRoots(
        data_root=paths.data_root,
        cache_root=paths.cache_root,
        logs_root=paths.logs_root,
    )

    # 单实例防多开：已有实例运行时唤醒旧实例并立即退出；重启链路携带 --restarting 时短暂等待旧进程退出
    guard = SingleInstanceGuard(roots.cache_root)
    wait_ms = 2500 if RESTARTING_FLAG in raw_argv else 0
    if not guard.acquire(wait_ms=wait_ms):
        guard.notify_existing_instance()
        return 0

    # 在创建窗口前尽早启用安全模式，确保启动期异常也能静默重启或安全退出
    safe_mode_enabled = ("--safe-mode" in raw_argv) or read_safe_mode_setting(roots.data_root)
    if safe_mode_enabled:
        apply_safe_mode(True, cache_root=roots.cache_root)

    try:
        _set_windows_app_id()
        app = QApplication(raw_argv)
        app.setApplicationName("DeskDrawer")
        app.setApplicationDisplayName("DeskDrawer")
        app.setOrganizationName("DeskDrawer")
        app.setQuitOnLastWindowClosed(False)
        try:
            app.setDesktopFileName("deskdrawer")
        except Exception:
            pass

        app_icon = load_app_icon()
        if not app_icon.isNull():
            app.setWindowIcon(app_icon)

        loaded_fonts = register_bundled_fonts()

        host = HostManager(roots, third_party_plugin_dir=paths.plugin_root)
        try:
            host.third_party_plugin_dir.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
        saved_settings = host.load_settings()
        if bool(saved_settings.get("safe_mode", False)) or safe_mode_enabled:
            apply_safe_mode(True, cache_root=roots.cache_root)

        configure_logging(
            roots.logs_root,
            disabled=bool(saved_settings.get("disable_logs", False)),
        )
        if not is_safe_mode_active():
            install_rinui_noise_filter()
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
        guard.start_activation_listener(lambda: settings.show_for("drawers"))
        app.aboutToQuit.connect(window.release)
        app.aboutToQuit.connect(settings.release)
        app.aboutToQuit.connect(controller.dispose)
        app.aboutToQuit.connect(tray.hide)
        app.aboutToQuit.connect(close_logging)
        app.aboutToQuit.connect(guard.release)

        # 平稳运行 50 秒后重置短时崩溃重启计数
        QTimer.singleShot(50_000, reset_safe_restart_history)
        return app.exec()
    except (KeyboardInterrupt, SystemExit):
        raise
    except BaseException as exc:
        if is_safe_mode_active():
            guard.release()
            handle_fatal_error(exc, state_file=roots.cache_root / "safe_mode_state.json")
            return 0
        raise
    finally:
        guard.release()


if __name__ == "__main__":
    raise SystemExit(main())
