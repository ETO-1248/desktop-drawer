"""教学安全模式（Safe Mode）：屏蔽影响电脑正常使用的弹窗与报错，异常时静默重启，重启失败或循环崩溃时直接静默结束进程。"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
from typing import Any, Callable

logger = logging.getLogger(__name__)

_RESTART_ENV_KEY = "DESKDRAWER_SAFE_RESTARTS"
_DEFAULT_MAX_RESTARTS = 2
_DEFAULT_WINDOW_SEC = 45.0

_lock = threading.RLock()
_active: bool = False
_state_file: Path | None = None
_recovering: bool = False

_orig_sys_excepthook: Any = None
_orig_thread_excepthook: Any = None
_orig_unraisablehook: Any = None
_qt_handler_installed: bool = False


def is_safe_mode_active() -> bool:
    return _active


def _suppress_windows_error_dialogs() -> None:
    """屏蔽 Windows 系统级崩溃/严重错误弹窗（WER / GPFault / 缺文件提示框）。"""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        # SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX | SEM_NOOPENFILEERRORBOX
        mask = 0x0001 | 0x0002 | 0x8000
        ctypes.windll.kernel32.SetErrorMode(mask)
    except Exception:
        pass


def _preferred_silent_executable(executable: str | None = None) -> str:
    """Windows 下优先使用同目录 pythonw.exe 静默拉起，避免闪出黑框终端。"""
    exe = executable or sys.executable
    if sys.platform == "win32" and not getattr(sys, "frozen", False):
        p = Path(exe)
        if p.name.lower() == "python.exe":
            pythonw = p.with_name("pythonw.exe")
            if pythonw.is_file():
                return str(pythonw)
    return exe


def build_silent_restart_argv(
    *,
    executable: str | None = None,
    argv: list[str] | None = None,
    frozen: bool | None = None,
) -> list[str]:
    """构造静默重启 DeskDrawer 的命令行参数。"""
    is_frozen = getattr(sys, "frozen", False) if frozen is None else frozen
    exe = _preferred_silent_executable(executable)
    args = list(sys.argv[1:] if argv is None else argv)
    if is_frozen:
        return [exe, *args]
    return [exe, "-m", "desktop_drawer.app", *args]


def _load_recent_restarts(
    state_file: Path | None,
    *,
    now: float,
    window_sec: float,
) -> list[float]:
    if state_file is None or not state_file.is_file():
        return []
    try:
        data = json.loads(state_file.read_text(encoding="utf-8"))
        stamps = data.get("restarts") if isinstance(data, dict) else []
        if not isinstance(stamps, list):
            return []
        cutoff = now - max(1.0, float(window_sec))
        return [float(ts) for ts in stamps if isinstance(ts, (int, float)) and float(ts) >= cutoff]
    except Exception:
        return []


def _save_recent_restarts(state_file: Path | None, stamps: list[float]) -> None:
    if state_file is None:
        return
    try:
        state_file.parent.mkdir(parents=True, exist_ok=True)
        state_file.write_text(json.dumps({"restarts": stamps}), encoding="utf-8")
    except Exception:
        pass


def reset_safe_restart_history(state_file: Path | None = None) -> None:
    """应用平稳运行后清空短时重启计数。"""
    target = state_file or _state_file
    if target is not None and target.is_file():
        try:
            target.unlink()
        except Exception:
            pass
    os.environ.pop(_RESTART_ENV_KEY, None)


def attempt_silent_restart(
    *,
    state_file: Path | None = None,
    max_restarts: int = _DEFAULT_MAX_RESTARTS,
    window_sec: float = _DEFAULT_WINDOW_SEC,
    now: float | None = None,
    spawner: Callable[..., Any] | None = None,
) -> bool:
    """尝试静默重启应用；若超过短时重启上限或拉起失败，返回 False 表示应直接结束进程。"""
    ts = time.time() if now is None else float(now)
    target_state = state_file if state_file is not None else _state_file

    try:
        env_count = int(os.environ.get(_RESTART_ENV_KEY, "0"))
    except ValueError:
        env_count = 0

    recent = _load_recent_restarts(target_state, now=ts, window_sec=window_sec)
    if max(env_count, len(recent)) >= max(0, int(max_restarts)):
        return False

    next_stamps = [*recent, ts]
    _save_recent_restarts(target_state, next_stamps)

    env = dict(os.environ)
    env[_RESTART_ENV_KEY] = str(max(env_count, len(recent)) + 1)

    from desktop_drawer.utils.single_instance import RESTARTING_FLAG, release_active_guard

    release_active_guard()
    cmd = build_silent_restart_argv()
    if RESTARTING_FLAG not in cmd:
        cmd.append(RESTARTING_FLAG)
    kwargs: dict[str, Any] = {
        "close_fds": True,
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
        "env": env,
    }
    if sys.platform == "win32":
        flags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) | getattr(
            subprocess, "CREATE_NO_WINDOW", 0
        )
        kwargs["creationflags"] = flags

    popen_fn = spawner or subprocess.Popen
    try:
        proc = popen_fn(cmd, **kwargs)
        # 若子进程立刻崩溃退出，也视为重启失败
        if hasattr(proc, "poll") and callable(proc.poll):
            if proc.poll() not in (None, 0):
                return False
        return True
    except Exception:
        return False


def handle_fatal_error(
    exc: BaseException | str = "",
    *,
    state_file: Path | None = None,
    exit_fn: Callable[[int], None] | None = None,
    spawner: Callable[..., Any] | None = None,
) -> None:
    """安全模式下处理致命错误：不弹窗，尝试静默重启；重启失败则直接静默结束进程。"""
    global _recovering
    with _lock:
        if _recovering:
            return
        _recovering = True

    try:
        logger.error("安全模式拦截致命异常，准备静默重启: %s", exc)
    except Exception:
        pass

    restarted = attempt_silent_restart(state_file=state_file, spawner=spawner)
    if not restarted:
        try:
            logger.error("安全模式静默重启失败或触发防循环保护，直接结束进程")
        except Exception:
            pass

    ender = exit_fn or os._exit
    ender(0)


def _safe_sys_excepthook(exc_type: type[BaseException], exc_value: BaseException, exc_tb: Any) -> None:
    if issubclass(exc_type, (KeyboardInterrupt, SystemExit)):
        if _orig_sys_excepthook is not None:
            _orig_sys_excepthook(exc_type, exc_value, exc_tb)
        return
    if _active:
        handle_fatal_error(exc_value)
    elif _orig_sys_excepthook is not None:
        _orig_sys_excepthook(exc_type, exc_value, exc_tb)


def _safe_thread_excepthook(args: Any) -> None:
    # 后台线程异常在安全模式下静默吸收，绝不中断教学与前台界面
    if _active:
        try:
            logger.warning("安全模式已静默屏蔽后台线程异常: %s", getattr(args, "exc_value", args))
        except Exception:
            pass
        return
    if _orig_thread_excepthook is not None:
        _orig_thread_excepthook(args)


def _safe_unraisablehook(unraisable: Any) -> None:
    if _active:
        return
    if _orig_unraisablehook is not None:
        _orig_unraisablehook(unraisable)


def _install_qt_message_filter(enable: bool) -> None:
    """开启安全模式时接管 Qt/QML 全部消息，避免警告刷屏与致命弹窗。"""
    global _qt_handler_installed
    try:
        from PySide6.QtCore import QtMsgType, qInstallMessageHandler
    except Exception:
        return

    if enable:
        def _handler(mode: Any, _ctx: Any, message: str) -> None:
            if not _active:
                return
            if mode == QtMsgType.QtFatalMsg:
                handle_fatal_error(message)
            # 其余 QtDebug / Info / Warning / Critical 全部静默屏蔽，不向桌面或终端报错

        qInstallMessageHandler(_handler)
        _qt_handler_installed = True
    elif _qt_handler_installed:
        qInstallMessageHandler(None)
        _qt_handler_installed = False


def apply_safe_mode(
    enabled: bool,
    *,
    cache_root: Path | None = None,
) -> None:
    """动态启用或关闭教学安全模式。"""
    global _active, _state_file, _recovering
    global _orig_sys_excepthook, _orig_thread_excepthook, _orig_unraisablehook

    with _lock:
        if cache_root is not None:
            _state_file = Path(cache_root) / "safe_mode_state.json"

        want = bool(enabled)
        if want == _active:
            if want:
                _suppress_windows_error_dialogs()
            return

        _active = want
        _recovering = False

        if want:
            _suppress_windows_error_dialogs()
            if _orig_sys_excepthook is None:
                _orig_sys_excepthook = sys.excepthook
            sys.excepthook = _safe_sys_excepthook

            if _orig_thread_excepthook is None and hasattr(threading, "excepthook"):
                _orig_thread_excepthook = threading.excepthook
            if hasattr(threading, "excepthook"):
                threading.excepthook = _safe_thread_excepthook

            if _orig_unraisablehook is None and hasattr(sys, "unraisablehook"):
                _orig_unraisablehook = sys.unraisablehook
            if hasattr(sys, "unraisablehook"):
                sys.unraisablehook = _safe_unraisablehook

            _install_qt_message_filter(True)
        else:
            if _orig_sys_excepthook is not None:
                sys.excepthook = _orig_sys_excepthook
            if _orig_thread_excepthook is not None and hasattr(threading, "excepthook"):
                threading.excepthook = _orig_thread_excepthook
            if _orig_unraisablehook is not None and hasattr(sys, "unraisablehook"):
                sys.unraisablehook = _orig_unraisablehook
            _install_qt_message_filter(False)


def read_safe_mode_setting(data_root: Path) -> bool:
    """在 Qt 启动前快速读取 data/settings.json 中的 safe_mode 开关。"""
    path = Path(data_root) / "settings.json"
    if not path.is_file():
        return False
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return bool(raw.get("safe_mode", False)) if isinstance(raw, dict) else False
    except Exception:
        return False
