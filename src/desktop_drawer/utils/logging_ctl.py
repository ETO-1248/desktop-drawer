"""DeskDrawer 日志启停、按日分文件轮转与清理控制。"""

from __future__ import annotations

from datetime import datetime
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any

_HANDLER_ATTR = "_deskdrawer_file_handler"
_MAX_BYTES = 1 * 1024 * 1024
_BACKUP_COUNT = 5
_MAX_LOG_FILES = 30


def _dated_log_names(today: str | None = None) -> tuple[str, str]:
    stamp = today or datetime.now().strftime("%Y-%m-%d")
    return f"deskdrawer_{stamp}.log", f"errors_{stamp}.log"


def current_log_paths(logs_root: Path) -> tuple[Path, Path]:
    """返回当日主日志与告警/错误日志路径。"""
    main_name, err_name = _dated_log_names()
    return logs_root / main_name, logs_root / err_name


def _prune_old_logs(logs_root: Path, max_files: int = _MAX_LOG_FILES) -> None:
    if not logs_root.is_dir():
        return
    files = [
        p for p in logs_root.iterdir()
        if p.is_file() and (p.suffix == ".log" or ".log." in p.name)
    ]
    if len(files) <= max_files:
        return
    files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    for stale in files[max_files:]:
        try:
            stale.unlink()
        except OSError:
            pass


def _detach_file_handlers(root_logger: logging.Logger) -> None:
    for handler in list(root_logger.handlers):
        if getattr(handler, _HANDLER_ATTR, False):
            root_logger.removeHandler(handler)
            try:
                handler.flush()
                handler.close()
            except Exception:
                pass


def close_logging() -> None:
    """关闭并摘除 DeskDrawer 文件日志句柄（用于应用退出或测试清理，避免 Windows 文件锁）。"""
    pkg_logger = logging.getLogger("desktop_drawer")
    _detach_file_handlers(pkg_logger)


def configure_logging(logs_root: Path, *, disabled: bool = False) -> None:
    """配置或禁用 DeskDrawer 按日分文件日志。

    - 主日志：``deskdrawer_YYYY-MM-DD.log``（INFO 及以上，单文件上限 1MB 自动轮转）
    - 错误日志：``errors_YYYY-MM-DD.log``（WARNING 及以上，单文件上限 1MB 自动轮转）
    - 当 ``disabled=True`` 时移除文件句柄并禁止生成新的日志文件。
    """
    pkg_logger = logging.getLogger("desktop_drawer")
    _detach_file_handlers(pkg_logger)
    if disabled:
        pkg_logger.disabled = True
        return
    pkg_logger.disabled = False
    pkg_logger.setLevel(logging.INFO)
    try:
        logs_root.mkdir(parents=True, exist_ok=True)
        _prune_old_logs(logs_root)
        main_path, err_path = current_log_paths(logs_root)
        formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")

        main_handler = RotatingFileHandler(
            main_path,
            maxBytes=_MAX_BYTES,
            backupCount=_BACKUP_COUNT,
            encoding="utf-8",
        )
        main_handler.setLevel(logging.INFO)
        setattr(main_handler, _HANDLER_ATTR, True)
        main_handler.setFormatter(formatter)
        pkg_logger.addHandler(main_handler)

        err_handler = RotatingFileHandler(
            err_path,
            maxBytes=_MAX_BYTES,
            backupCount=_BACKUP_COUNT,
            encoding="utf-8",
        )
        err_handler.setLevel(logging.WARNING)
        setattr(err_handler, _HANDLER_ATTR, True)
        err_handler.setFormatter(formatter)
        pkg_logger.addHandler(err_handler)

        pkg_logger.info("DeskDrawer 日志已启用: %s", main_path)
        main_handler.flush()
    except OSError:
        pass


def delete_logs(logs_root: Path, *, keep_disabled: bool = False) -> int:
    """安全删除 logs 目录下所有日志文件（先释放文件句柄，避免 Windows 文件锁）。"""
    pkg_logger = logging.getLogger("desktop_drawer")
    was_disabled = pkg_logger.disabled or keep_disabled
    _detach_file_handlers(pkg_logger)

    removed = 0
    if logs_root.is_dir():
        for path in list(logs_root.iterdir()):
            if not path.is_file():
                continue
            if path.suffix == ".log" or ".log." in path.name:
                try:
                    path.unlink()
                    removed += 1
                except OSError:
                    pass

    if not was_disabled:
        configure_logging(logs_root, disabled=False)
    else:
        pkg_logger.disabled = True
    return removed


_RINUI_NOISE_PATTERNS: tuple[str, ...] = (
    "ScrollBar attached property must be attached to an object deriving from Flickable or ScrollView",
    "Calendar.qml:509: ReferenceError: date is not defined",
    "CalendarDatePicker.qml:72: TypeError: Cannot read property 'height' of null",
    "Member enabled of the object Base_QMLTYPE_",
)


def is_known_rinui_noise(message: str) -> bool:
    """识别 RinUI 0.5.0 在 Qt 6.12 下已知的无害内部告警，避免淹没真实日志。"""
    text = str(message or "")
    return any(pattern in text for pattern in _RINUI_NOISE_PATTERNS)


def install_rinui_noise_filter() -> bool:
    """安装轻量 Qt 消息过滤器：屏蔽已知 RinUI 0.5 噪音，并将真实 Qt/QML 告警写入日志文件。"""
    import os
    import sys

    if os.environ.get("DESKDRAWER_SHOW_RINUI_WARNINGS") == "1":
        return False
    try:
        from PySide6.QtCore import QtMsgType, qInstallMessageHandler

        qt_logger = logging.getLogger("desktop_drawer.qt")

        def _handler(msg_type: Any, _context: Any, message: str) -> None:
            if msg_type in (QtMsgType.QtDebugMsg, QtMsgType.QtInfoMsg, QtMsgType.QtWarningMsg):
                if is_known_rinui_noise(message):
                    return
            try:
                if msg_type in (QtMsgType.QtCriticalMsg, QtMsgType.QtFatalMsg):
                    qt_logger.error("%s", message)
                elif msg_type == QtMsgType.QtWarningMsg:
                    qt_logger.warning("%s", message)
            except Exception:
                pass
            try:
                if sys.stderr is not None:
                    sys.stderr.write(f"{message}\n")
            except Exception:
                pass

        qInstallMessageHandler(_handler)
        return True
    except Exception:
        return False
