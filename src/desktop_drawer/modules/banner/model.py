"""文字/标语模块的配置规范化、安全链接校验与默认值（纯 Python）。

每条标语支持独立配置：
- ``overflow_mode``: ``wrap``（自动换行）或 ``scroll``（横向滚动）
- ``font_size``: ``14..32``（px）
- ``color_preset``: ``theme`` / ``accent`` / ``amber`` / ``green`` / ``rose``
"""

from __future__ import annotations

from typing import Any
from urllib.parse import urlparse
import uuid

VALID_OVERFLOW_MODES: tuple[str, ...] = ("wrap", "scroll")
VALID_COLOR_PRESETS: tuple[str, ...] = ("theme", "accent", "amber", "green", "rose")

MIN_FONT_SIZE = 14
MAX_FONT_SIZE = 32
DEFAULT_FONT_SIZE = 15
DEFAULT_ROTATE_SEC = 7


def is_safe_banner_url(url: str) -> bool:
    """仅放行 http/https 外链，阻止 file:// / javascript: 等危险协议。"""
    if not isinstance(url, str):
        return False
    parsed = urlparse(url.strip())
    return parsed.scheme.lower() in {"http", "https"} and bool(parsed.netloc)


def _clamp_font_size(value: Any, fallback: int = DEFAULT_FONT_SIZE) -> int:
    try:
        return max(MIN_FONT_SIZE, min(MAX_FONT_SIZE, int(value)))
    except (TypeError, ValueError):
        return fallback


def _clean_overflow(value: Any, fallback: str = "wrap") -> str:
    text = str(value or "").strip()
    return text if text in VALID_OVERFLOW_MODES else fallback


def _clean_color(value: Any, fallback: str = "theme") -> str:
    text = str(value or "").strip()
    return text if text in VALID_COLOR_PRESETS else fallback


def default_banner_config(default_slides: list[str] | None = None) -> dict[str, Any]:
    texts = default_slides or [
        "专注当下，保持 **清晰简洁** 的桌面节奏，让重要信息一目了然。",
        "支持 **Markdown** 排版：*斜体强调* 与 `独立子包` 都能清晰呈现。",
        "每条标语可独立设置 **换行/滚动**、**字号** 与 **文字颜色**。",
    ]
    slides = [
        {
            "id": f"slide-{idx + 1}",
            "text": text,
            "overflow_mode": "wrap",
            "font_size": DEFAULT_FONT_SIZE,
            "color_preset": "theme",
        }
        for idx, text in enumerate(texts)
    ]
    return {
        "schema_version": 2,
        "overflow_mode": "wrap",
        "font_size": DEFAULT_FONT_SIZE,
        "rotate_interval_sec": DEFAULT_ROTATE_SEC,
        "color_preset": "theme",
        "font_family": "",
        "slides": slides,
    }


def normalize_banner_config(
    raw: dict[str, Any] | None,
    *,
    default_slides: list[str] | None = None,
) -> dict[str, Any]:
    defaults = default_banner_config(default_slides=default_slides)
    source = raw if isinstance(raw, dict) else {}

    base_overflow = _clean_overflow(source.get("overflow_mode"), "wrap")
    base_font_size = _clamp_font_size(source.get("font_size"), DEFAULT_FONT_SIZE)
    base_color = _clean_color(source.get("color_preset"), "theme")

    try:
        rotate_sec = int(source.get("rotate_interval_sec", DEFAULT_ROTATE_SEC))
        if rotate_sec != 0:
            rotate_sec = max(3, min(86400, rotate_sec))
    except (TypeError, ValueError):
        rotate_sec = DEFAULT_ROTATE_SEC

    font_family = str(source.get("font_family") or "").strip()

    raw_slides = source.get("slides")
    slides: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    if isinstance(raw_slides, list):
        for entry in raw_slides:
            if isinstance(entry, str):
                text = entry
                sid = uuid.uuid4().hex[:8]
                s_overflow = base_overflow
                s_font = base_font_size
                s_color = base_color
            elif isinstance(entry, dict):
                text = str(entry.get("text") or "")
                sid = str(entry.get("id") or "").strip() or uuid.uuid4().hex[:8]
                s_overflow = _clean_overflow(entry.get("overflow_mode"), base_overflow)
                s_font = _clamp_font_size(entry.get("font_size"), base_font_size)
                s_color = _clean_color(entry.get("color_preset"), base_color)
            else:
                continue
            while sid in seen_ids:
                sid = uuid.uuid4().hex[:8]
            seen_ids.add(sid)
            slides.append(
                {
                    "id": sid,
                    "text": text,
                    "overflow_mode": s_overflow,
                    "font_size": s_font,
                    "color_preset": s_color,
                }
            )

    if not slides:
        slides = [dict(s) for s in defaults["slides"]]

    return {
        "schema_version": 2,
        "overflow_mode": base_overflow,
        "font_size": base_font_size,
        "rotate_interval_sec": rotate_sec,
        "color_preset": base_color,
        "font_family": font_family,
        "slides": slides,
    }
