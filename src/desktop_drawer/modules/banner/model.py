"""文字/标语模块的配置规范化、安全链接校验与默认值（纯 Python）。"""

from __future__ import annotations

from typing import Any
from urllib.parse import urlparse
import uuid

VALID_OVERFLOW_MODES: tuple[str, ...] = ("wrap", "scroll")
VALID_COLOR_PRESETS: tuple[str, ...] = ("theme", "accent", "amber", "green", "rose")

MIN_FONT_SIZE = 14
MAX_FONT_SIZE = 32
DEFAULT_FONT_SIZE = 20
DEFAULT_ROTATE_SEC = 7


def is_safe_banner_url(url: str) -> bool:
    """仅放行 http/https 外链，阻止 file:// / javascript: 等危险协议。"""
    if not isinstance(url, str):
        return False
    parsed = urlparse(url.strip())
    return parsed.scheme.lower() in {"http", "https"} and bool(parsed.netloc)


def default_banner_config(default_slides: list[str] | None = None) -> dict[str, Any]:
    texts = default_slides or [
        "专注当下，保持 **清晰简洁** 的桌面节奏，让重要信息一目了然。",
        "支持 **Markdown** 排版：*斜体强调* 与 `独立子包` 都能清晰呈现。",
        "空间不足时可切换 **自动换行** 或 **横向滚动**，悬停即可暂停阅读。",
    ]
    slides = [{"id": f"slide-{idx + 1}", "text": text} for idx, text in enumerate(texts)]
    return {
        "schema_version": 1,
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

    overflow = str(source.get("overflow_mode") or "wrap")
    if overflow not in VALID_OVERFLOW_MODES:
        overflow = "wrap"

    try:
        font_size = max(MIN_FONT_SIZE, min(MAX_FONT_SIZE, int(source.get("font_size", DEFAULT_FONT_SIZE))))
    except (TypeError, ValueError):
        font_size = DEFAULT_FONT_SIZE

    try:
        rotate_sec = int(source.get("rotate_interval_sec", DEFAULT_ROTATE_SEC))
        if rotate_sec != 0:
            rotate_sec = max(3, min(30, rotate_sec))
    except (TypeError, ValueError):
        rotate_sec = DEFAULT_ROTATE_SEC

    color_preset = str(source.get("color_preset") or "theme")
    if color_preset not in VALID_COLOR_PRESETS:
        color_preset = "theme"

    font_family = str(source.get("font_family") or "").strip()

    raw_slides = source.get("slides")
    slides: list[dict[str, str]] = []
    seen_ids: set[str] = set()
    if isinstance(raw_slides, list):
        for entry in raw_slides:
            if isinstance(entry, str):
                text = entry
                sid = uuid.uuid4().hex[:8]
            elif isinstance(entry, dict):
                text = str(entry.get("text") or "")
                sid = str(entry.get("id") or "").strip() or uuid.uuid4().hex[:8]
            else:
                continue
            while sid in seen_ids:
                sid = uuid.uuid4().hex[:8]
            seen_ids.add(sid)
            slides.append({"id": sid, "text": text})

    if not slides:
        slides = list(defaults["slides"])

    return {
        "schema_version": 1,
        "overflow_mode": overflow,
        "font_size": font_size,
        "rotate_interval_sec": rotate_sec,
        "color_preset": color_preset,
        "font_family": font_family,
        "slides": slides,
    }
