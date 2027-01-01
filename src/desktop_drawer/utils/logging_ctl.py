"""DeskDrawer 日志启停与清理控制。"""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

_HANDLER_ATTR = "_deskdrawer_file_handler"
_LOG_FILENAME = "deskdrawer.log"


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
    """配置或禁用 DeskDrawer 文件日志。

    当 ``disabled=True`` 时移除文件句柄并禁止生成新的日志文件。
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
        log_path = logs_root / _LOG_FILENAME
        handler = RotatingFileHandler(
            log_path,
            maxBytes=2 * 1024 * 1024,
            backupCount=3,
            encoding="utf-8",
        )
        setattr(handler, _HANDLER_ATTR, True)
        handler.setFormatter(
            logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
        )
        pkg_logger.addHandler(handler)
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
