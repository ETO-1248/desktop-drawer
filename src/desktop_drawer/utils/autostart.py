"""DeskDrawer 开机自启动管理（Windows 注册表 Run 键，非 Windows 安全回退）。"""

from __future__ import annotations

import logging
from pathlib import Path
import sys

logger = logging.getLogger(__name__)

_RUN_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
_DEFAULT_APP_NAME = "DeskDrawer"


def build_launch_command() -> str:
    """构造无闪烁控制台的启动命令行。"""
    exe = Path(sys.executable)
    if getattr(sys, "frozen", False):
        return f'"{exe}"'
    pythonw = exe.with_name("pythonw.exe")
    launcher = pythonw if pythonw.is_file() else exe
    return f'"{launcher}" -m desktop_drawer'


def is_autostart_supported() -> bool:
    return sys.platform == "win32"


def is_autostart_enabled(app_name: str = _DEFAULT_APP_NAME) -> bool:
    """查询当前是否已在 Windows 注册表启用开机自启。"""
    if not is_autostart_supported():
        return False
    try:
        import winreg  # type: ignore[import-not-found]

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY_PATH, 0, winreg.KEY_READ) as key:
            value, _reg_type = winreg.QueryValueEx(key, app_name)
            return bool(str(value).strip())
    except FileNotFoundError:
        return False
    except Exception as exc:
        logger.debug("读取开机自启状态失败: %s", exc)
        return False


def set_autostart_enabled(enabled: bool, app_name: str = _DEFAULT_APP_NAME) -> tuple[bool, str]:
    """写入或移除 Windows 开机自启注册表项。"""
    if not is_autostart_supported():
        return True, "non-windows"
    try:
        import winreg  # type: ignore[import-not-found]

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            _RUN_KEY_PATH,
            0,
            winreg.KEY_SET_VALUE,
        ) as key:
            if enabled:
                winreg.SetValueEx(key, app_name, 0, winreg.REG_SZ, build_launch_command())
            else:
                try:
                    winreg.DeleteValue(key, app_name)
                except FileNotFoundError:
                    pass
        return True, ""
    except Exception as exc:
        logger.warning("设置开机自启(%s)失败: %s", enabled, exc)
        return False, str(exc)
