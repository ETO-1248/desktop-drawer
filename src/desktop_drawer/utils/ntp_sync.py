"""纯 Python SNTP/NTP 校时工具（仅内部偏移计算，绝不修改操作系统时间）。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import socket
import struct
import time

DEFAULT_NTP_SERVER = "ntp.aliyun.com"
DEFAULT_TZ_OFFSET = 8  # UTC+8 北京时间
_NTP_EPOCH_DELTA = 2208988800  # 1900-01-01 到 1970-01-01 的秒数
TIMEZONE_OFFSETS: tuple[int, ...] = tuple(range(-12, 15))


@dataclass(frozen=True, slots=True)
class NtpSyncResult:
    """单次 NTP 同步结果。"""

    ok: bool
    server: str
    offset_sec: float = 0.0
    synced_at_utc: float = 0.0
    error: str = ""


def format_tz_label(offset_hours: int) -> str:
    """将整数时区偏移格式化为 UTC+8 / UTC+0 / UTC-5。"""
    clamped = max(-12, min(14, int(offset_hours)))
    sign = "+" if clamped >= 0 else ""
    return f"UTC{sign}{clamped}"


def clamp_tz_offset(value: object, default: int = DEFAULT_TZ_OFFSET) -> int:
    try:
        return max(-12, min(14, int(value)))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default


def _parse_ntp_timestamp(seconds: int, fraction: int) -> float:
    return (seconds - _NTP_EPOCH_DELTA) + (fraction / float(1 << 32))


def query_ntp_offset(
    server: str = DEFAULT_NTP_SERVER,
    *,
    port: int = 123,
    timeout: float = 3.0,
) -> NtpSyncResult:
    """发送标准 RFC 4330 SNTP UDP 请求并计算本地时钟偏移（秒）。

    返回值中的 ``offset_sec`` 满足：``准确 UTC 时间 ≈ time.time() + offset_sec``。
    绝不尝试修改操作系统时钟。
    """
    host = (server or "").strip() or DEFAULT_NTP_SERVER
    packet = b"\x1b" + (47 * b"\x00")
    sock: socket.socket | None = None
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_DGRAM)
        if not infos:
            return NtpSyncResult(ok=False, server=host, error="DNS resolution returned no addresses")
        family, socktype, proto, _canon, sockaddr = infos[0]
        sock = socket.socket(family, socktype, proto)
        sock.settimeout(max(0.5, float(timeout)))
        t1 = time.time()
        sock.sendto(packet, sockaddr)
        data, _addr = sock.recvfrom(1024)
        t4 = time.time()
        if len(data) < 48:
            return NtpSyncResult(ok=False, server=host, error="Invalid NTP response length")
        unpacked = struct.unpack("!12I", data[:48])
        recv_sec, recv_frac = unpacked[8], unpacked[9]
        tx_sec, tx_frac = unpacked[10], unpacked[11]
        if tx_sec == 0:
            return NtpSyncResult(ok=False, server=host, error="Empty NTP transmit timestamp")
        t3 = _parse_ntp_timestamp(tx_sec, tx_frac)
        if recv_sec > 0:
            t2 = _parse_ntp_timestamp(recv_sec, recv_frac)
            offset = ((t2 - t1) + (t3 - t4)) / 2.0
        else:
            offset = t3 - t4
        return NtpSyncResult(
            ok=True,
            server=host,
            offset_sec=offset,
            synced_at_utc=t4 + offset,
        )
    except Exception as exc:
        return NtpSyncResult(ok=False, server=host, error=str(exc))
    finally:
        if sock is not None:
            try:
                sock.close()
            except Exception:
                pass


def current_datetime(
    mode: str = "local",
    *,
    offset_sec: float = 0.0,
    tz_offset_hours: int = DEFAULT_TZ_OFFSET,
    now_epoch: float | None = None,
) -> datetime:
    """按时间来源（local / ntp）计算当前带时区信息的 datetime。"""
    if mode == "ntp":
        base = time.time() if now_epoch is None else float(now_epoch)
        tz = timezone(timedelta(hours=clamp_tz_offset(tz_offset_hours)))
        return datetime.fromtimestamp(base + float(offset_sec), tz=tz)
    if now_epoch is not None:
        return datetime.fromtimestamp(float(now_epoch)).astimezone()
    return datetime.now().astimezone()


def format_sync_timestamp(
    epoch_sec: float,
    *,
    tz_offset_hours: int = DEFAULT_TZ_OFFSET,
) -> str:
    """将同步时刻按所选时区格式化为可读日期时间字符串。"""
    if epoch_sec <= 0:
        return ""
    tz = timezone(timedelta(hours=clamp_tz_offset(tz_offset_hours)))
    dt = datetime.fromtimestamp(float(epoch_sec), tz=tz)
    return dt.strftime("%Y-%m-%d %H:%M:%S")
