"""DeskDrawer 开机自启动管理。

- Windows：注册表 Run 键。
- Linux：XDG autostart（``$XDG_CONFIG_HOME/autostart/deskdrawer.desktop``，默认 ``~/.config/autostart``）。
- 其他平台：安全回退为不支持。
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
import re
import sys

logger = logging.getLogger(__name__)

_RUN_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
_DEFAULT_APP_NAME = "DeskDrawer"
_LINUX_DESKTOP_FILE = "deskdrawer.desktop"


def is_linux() -> bool:
    return sys.platform.startswith("linux")


def _xdg_config_home() -> Path:
    raw = os.environ.get("XDG_CONFIG_HOME", "").strip()
    if raw:
        candidate = Path(raw).expanduser()
        if candidate.is_absolute():
            return candidate
    return Path.home() / ".config"


def linux_autostart_path() -> Path:
    """返回 Linux 用户级 autostart 桌面文件路径。"""
    return _xdg_config_home() / "autostart" / _LINUX_DESKTOP_FILE


def _desktop_exec_quote(value: str) -> str:
    """按 Desktop Entry 规范为 Exec 参数做转义（需要时加双引号）。"""
    text = str(value)
    if re.search(r'[\s"\'\\><~|&;$*?#()`]', text):
        escaped = re.sub(r'(["`$\\])', r"\\\1", text)
        return f'"{escaped}"'
    return text


def build_launch_command() -> str:
    """构造静默启动命令行：Windows 用 pythonw，Linux 用 Desktop Entry Exec 语法。"""
    exe = Path(sys.executable)
    if is_linux():
        if getattr(sys, "frozen", False):
            return _desktop_exec_quote(str(exe.resolve()))
        return f"{_desktop_exec_quote(str(exe))} -m desktop_drawer"
    if getattr(sys, "frozen", False):
        return f'"{exe}"'
    pythonw = exe.with_name("pythonw.exe")
    launcher = pythonw if pythonw.is_file() else exe
    return f'"{launcher}" -m desktop_drawer'


def is_autostart_supported() -> bool:
    return sys.platform == "win32" or is_linux()


def _linux_autostart_enabled(path: Path) -> bool:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    hidden = False
    enabled = True
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if line.startswith("Hidden="):
            hidden = line.split("=", 1)[1].strip().lower() in {"true", "1", "yes"}
        elif line.startswith("X-GNOME-Autostart-enabled="):
            enabled = line.split("=", 1)[1].strip().lower() not in {"false", "0", "no"}
    return not hidden and enabled


def is_autostart_enabled(app_name: str = _DEFAULT_APP_NAME) -> bool:
    """查询当前是否已启用开机自启。"""
    if is_linux():
        return _linux_autostart_enabled(linux_autostart_path())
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


def _set_linux_autostart(enabled: bool) -> tuple[bool, str]:
    path = linux_autostart_path()
    try:
        if enabled:
            path.parent.mkdir(parents=True, exist_ok=True)
            content = "\n".join(
                [
                    "[Desktop Entry]",
                    "Type=Application",
                    "Version=1.0",
                    "Name=DeskDrawer",
                    "Comment=DeskDrawer",
                    f"Exec={build_launch_command()}",
                    "Terminal=false",
                    "StartupNotify=false",
                    "X-GNOME-Autostart-enabled=true",
                    "",
                ]
            )
            path.write_text(content, encoding="utf-8")
        else:
            try:
                path.unlink()
            except FileNotFoundError:
                pass
        return True, ""
    except OSError as exc:
        logger.warning("设置开机自启(%s)失败: %s", enabled, exc)
        return False, str(exc)


def set_autostart_enabled(enabled: bool, app_name: str = _DEFAULT_APP_NAME) -> tuple[bool, str]:
    """写入或移除开机自启项。"""
    if is_linux():
        return _set_linux_autostart(enabled)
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
