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

# 各整数 UTC 偏移对应的标志性地区/城市（按界面语言本地化）
TIMEZONE_REGIONS: dict[str, dict[int, str]] = {
    "zh_CN": {
        -12: "贝克岛",
        -11: "美属萨摩亚",
        -10: "檀香山 / 夏威夷",
        -9: "安克雷奇",
        -8: "洛杉矶 / 温哥华",
        -7: "丹佛 / 凤凰城",
        -6: "芝加哥 / 墨西哥城",
        -5: "纽约 / 多伦多",
        -4: "圣地亚哥 / 哈利法克斯",
        -3: "圣保罗 / 布宜诺斯艾利斯",
        -2: "南乔治亚",
        -1: "亚速尔群岛",
        0: "伦敦 / 格林威治",
        1: "巴黎 / 柏林",
        2: "开罗 / 雅典",
        3: "莫斯科 / 利雅得",
        4: "迪拜 / 巴库",
        5: "卡拉奇 / 塔什干",
        6: "达卡 / 阿拉木图",
        7: "曼谷 / 雅加达",
        8: "北京 / 上海 / 台北 / 新加坡",
        9: "东京 / 首尔",
        10: "悉尼 / 墨尔本",
        11: "努美阿 / 所罗门群岛",
        12: "奥克兰 / 斐济",
        13: "汤加 / 萨摩亚",
        14: "圣诞岛 / 基里巴斯",
    },
    "zh_TW": {
        -12: "貝克島",
        -11: "美屬薩摩亞",
        -10: "檀香山 / 夏威夷",
        -9: "安克拉治",
        -8: "洛杉磯 / 溫哥華",
        -7: "丹佛 / 鳳凰城",
        -6: "芝加哥 / 墨西哥城",
        -5: "紐約 / 多倫多",
        -4: "聖地牙哥 / 哈利法克斯",
        -3: "聖保羅 / 布宜諾斯艾利斯",
        -2: "南喬治亞",
        -1: "亞速爾群島",
        0: "倫敦 / 格林威治",
        1: "巴黎 / 柏林",
        2: "開羅 / 雅典",
        3: "莫斯科 / 利雅德",
        4: "杜拜 / 巴庫",
        5: "喀拉蚩 / 塔什干",
        6: "達卡 / 阿拉木圖",
        7: "曼谷 / 雅加達",
        8: "台北 / 香港 / 北京 / 新加坡",
        9: "東京 / 首爾",
        10: "雪梨 / 墨爾本",
        11: "努美阿 / 索羅門群島",
        12: "奧克蘭 / 斐濟",
        13: "東加 / 薩摩亞",
        14: "聖誕島 / 吉里巴斯",
    },
    "ja_JP": {
        -12: "ベーカー島",
        -11: "アメリカ領サモア",
        -10: "ホノルル / ハワイ",
        -9: "アンカレッジ",
        -8: "ロサンゼルス / バンクーバー",
        -7: "デンバー / フェニックス",
        -6: "シカゴ / メキシコシティ",
        -5: "ニューヨーク / トロント",
        -4: "サンティアゴ / ハリファックス",
        -3: "サンパウロ / ブエノスアイレス",
        -2: "サウスジョージア",
        -1: "アゾレス諸島",
        0: "ロンドン / グリニッジ",
        1: "パリ / ベルリン",
        2: "カイロ / アテネ",
        3: "モスクワ / リヤド",
        4: "ドバイ / バクー",
        5: "カラチ / タシュケント",
        6: "ダッカ / アルマトイ",
        7: "バンコク / ジャカルタ",
        8: "北京 / 台北 / シンガポール",
        9: "東京 / ソウル",
        10: "シドニー / メルボルン",
        11: "ヌメア / ソロモン諸島",
        12: "オークランド / フィジー",
        13: "トンガ / サモア",
        14: "キリスィマスィ / キリバス",
    },
    "en_US": {
        -12: "Baker Island",
        -11: "American Samoa",
        -10: "Honolulu / Hawaii",
        -9: "Anchorage",
        -8: "Los Angeles / Vancouver",
        -7: "Denver / Phoenix",
        -6: "Chicago / Mexico City",
        -5: "New York / Toronto",
        -4: "Santiago / Halifax",
        -3: "São Paulo / Buenos Aires",
        -2: "South Georgia",
        -1: "Azores",
        0: "London / Greenwich",
        1: "Paris / Berlin",
        2: "Cairo / Athens",
        3: "Moscow / Riyadh",
        4: "Dubai / Baku",
        5: "Karachi / Tashkent",
        6: "Dhaka / Almaty",
        7: "Bangkok / Jakarta",
        8: "Beijing / Taipei / Singapore",
        9: "Tokyo / Seoul",
        10: "Sydney / Melbourne",
        11: "Nouméa / Solomon Is.",
        12: "Auckland / Fiji",
        13: "Tonga / Samoa",
        14: "Kiritimati / Kiribati",
    },
}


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


def format_tz_option(offset_hours: int, locale: str = "zh_CN") -> str:
    """将时区偏移格式化为带标志性地区名的下拉选项标签。"""
    clamped = max(-12, min(14, int(offset_hours)))
    base = format_tz_label(clamped)
    table = TIMEZONE_REGIONS.get(locale) or TIMEZONE_REGIONS["en_US"]
    region = table.get(clamped, "")
    return f"{base}  {region}" if region else base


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
