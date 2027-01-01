"""DeskDrawer 单实例防多开守卫（OS 文件锁 + Qt 本地管道唤醒，零防火墙弹窗）。

设计要点：
- 以 `cache_root / "deskdrawer.lock"` 上的操作系统排他锁（Windows `msvcrt.locking` / Unix `fcntl.flock`）
  作为真源：进程崩溃或被强制结束时内核立即自动释放，绝不残留死锁；不打开任何网络端口，不触发防火墙弹窗。
- 当 `PySide6.QtNetwork` 可用时，主实例同时监听 `QLocalServer`（Windows 命名管道 / Unix 域套接字）；
  二次启动被拦截时向主实例发送 ``ACTIVATE`` 信号，唤醒主实例（如打开总控设置窗口）后优雅退出。
- 兼容托盘「重新启动」与安全模式静默重启：通过 ``release_active_guard()`` 在拉起新进程前先释放锁，
  且新进程携带 ``--restarting`` 参数时自动短暂重试等待旧进程退出。
"""

from __future__ import annotations

import hashlib
import logging
import os
from pathlib import Path
import sys
import time
from typing import Any, Callable

logger = logging.getLogger(__name__)

RESTARTING_FLAG = "--restarting"
_ACTIVATE_PAYLOAD = b"ACTIVATE\n"
_active_guard: SingleInstanceGuard | None = None


def _server_name_for(lock_path: Path) -> str:
    digest = hashlib.sha256(str(lock_path.resolve()).encode("utf-8")).hexdigest()[:16]
    return f"DeskDrawer.SingleInstance.{digest}"


def _try_lock_file(fd: int) -> bool:
    """尝试对文件描述符加非阻塞排他锁；已占用返回 False。"""
    if sys.platform == "win32":
        import msvcrt

        try:
            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            return True
        except OSError:
            return False
    import fcntl

    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        return False


def _unlock_file(fd: int) -> None:
    try:
        if sys.platform == "win32":
            import msvcrt

            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            fcntl.flock(fd, fcntl.LOCK_UN)
    except OSError:
        pass


class SingleInstanceGuard:
    """保证同一安装目录仅运行一个 DeskDrawer 实例，并支持二次启动唤醒主实例。"""

    def __init__(self, cache_root: Path, *, lock_name: str = "deskdrawer.lock") -> None:
        self._cache_root = Path(cache_root)
        self._lock_path = self._cache_root / lock_name
        self._server_name = _server_name_for(self._lock_path)
        self._fd: int | None = None
        self._server: Any = None
        self._on_activate: Callable[[], None] | None = None

    @property
    def lock_path(self) -> Path:
        return self._lock_path

    @property
    def server_name(self) -> str:
        return self._server_name

    @property
    def is_primary(self) -> bool:
        return self._fd is not None

    def acquire(self, *, wait_ms: int = 0, poll_interval_ms: int = 50) -> bool:
        """尝试获取单实例锁。成功返回 True；已有实例运行则返回 False。"""
        if self._fd is not None:
            return True

        self._cache_root.mkdir(parents=True, exist_ok=True)
        deadline = time.monotonic() + max(0, int(wait_ms)) / 1000.0
        sleep_sec = max(0.01, poll_interval_ms / 1000.0)

        while True:
            fd: int | None = None
            try:
                fd = os.open(
                    str(self._lock_path),
                    os.O_CREAT | os.O_RDWR,
                    0o600,
                )
                # 确保文件至少有 1 字节供 Windows msvcrt.locking 锁定字节 0
                if os.fstat(fd).st_size == 0:
                    os.write(fd, b"0")
                if _try_lock_file(fd):
                    try:
                        os.lseek(fd, 0, os.SEEK_SET)
                        os.ftruncate(fd, 0)
                        os.write(fd, f"{os.getpid()}\n".encode("ascii"))
                    except OSError:
                        pass
                    self._fd = fd
                    _register_active_guard(self)
                    return True
            except OSError as exc:
                logger.warning("创建单实例锁文件失败，降级允许启动: %s", exc)
                if fd is not None:
                    try:
                        os.close(fd)
                    except OSError:
                        pass
                return True

            try:
                os.close(fd)
            except OSError:
                pass

            if time.monotonic() >= deadline:
                return False
            time.sleep(sleep_sec)

    def start_activation_listener(self, on_activate: Callable[[], None]) -> bool:
        """在 QApplication 创建后启动本地命名管道监听，接收二次启动的唤醒通知。"""
        self._on_activate = on_activate
        if not self.is_primary or self._server is not None:
            return False
        try:
            from PySide6.QtNetwork import QLocalServer
        except Exception:
            return False

        try:
            QLocalServer.removeServer(self._server_name)
            server = QLocalServer()
            if not server.listen(self._server_name):
                logger.debug("单实例唤醒管道监听失败: %s", server.errorString())
                return False
            server.newConnection.connect(self._handle_new_connection)
            self._server = server
            return True
        except Exception as exc:
            logger.debug("单实例唤醒管道初始化异常: %s", exc)
            return False

    def _handle_new_connection(self) -> None:
        server = self._server
        if server is None:
            return
        while server.hasPendingConnections():
            conn = server.nextPendingConnection()
            if conn is None:
                continue
            try:
                conn.waitForReadyRead(150)
                conn.readAll()
                conn.disconnectFromServer()
                conn.deleteLater()
            except Exception:
                pass
            if self._on_activate is not None:
                try:
                    self._on_activate()
                except Exception as exc:
                    logger.warning("处理单实例唤醒回调失败: %s", exc)

    def notify_existing_instance(self, *, timeout_ms: int = 300) -> bool:
        """通知已运行的主实例唤醒界面（仅在 acquire() 返回 False 时调用）。"""
        try:
            from PySide6.QtNetwork import QLocalSocket
        except Exception:
            return False

        try:
            sock = QLocalSocket()
            sock.connectToServer(self._server_name)
            if not sock.waitForConnected(timeout_ms):
                return False
            sock.write(_ACTIVATE_PAYLOAD)
            sock.waitForBytesWritten(timeout_ms)
            sock.disconnectFromServer()
            return True
        except Exception:
            return False

    def release(self) -> None:
        """释放唤醒监听与操作系统文件锁（幂等）。"""
        global _active_guard
        if self._server is not None:
            try:
                self._server.close()
            except Exception:
                pass
            self._server = None
        if self._fd is not None:
            fd = self._fd
            self._fd = None
            _unlock_file(fd)
            try:
                os.close(fd)
            except OSError:
                pass
        if _active_guard is self:
            _active_guard = None


def _register_active_guard(guard: SingleInstanceGuard) -> None:
    global _active_guard
    _active_guard = guard


def release_active_guard() -> None:
    """释放当前进程持有的全局单实例守卫（供托盘重启 / 安全模式重启在拉起新进程前调用）。"""
    if _active_guard is not None:
        _active_guard.release()
