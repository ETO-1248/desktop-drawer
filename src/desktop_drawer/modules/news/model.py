"""资讯/公告模块的配置规范化与默认值（纯 Python）。"""

from __future__ import annotations

from typing import Any
import uuid

VALID_LEVELS: tuple[str, ...] = ("info", "success", "warning", "urgent")


def default_news_config(default_items: list[dict[str, str]] | None = None) -> dict[str, Any]:
    seed = default_items or [
        {"id": "news-1", "tag": "公告", "text": "本周五 16:00 全校大屏系统例行检查", "level": "info"},
        {"id": "news-2", "tag": "提示", "text": "资讯/公告模块已独立为标准子包，可在总控增删编辑", "level": "success"},
    ]
    return {
        "schema_version": 1,
        "max_visible": 3,
        "auto_rotate": False,
        "rotate_interval_sec": 30,
        "items": [dict(item) for item in seed],
    }


def normalize_news_config(
    raw: dict[str, Any] | None,
    *,
    default_items: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    defaults = default_news_config(default_items=default_items)
    source = raw if isinstance(raw, dict) else {}

    try:
        max_visible = max(1, min(6, int(source.get("max_visible", 3))))
    except (TypeError, ValueError):
        max_visible = 3

    try:
        rotate_interval_sec = max(5, min(86400, int(source.get("rotate_interval_sec", 30))))
    except (TypeError, ValueError):
        rotate_interval_sec = 30

    raw_items = source.get("items")
    items: list[dict[str, str]] = []
    seen_ids: set[str] = set()
    if isinstance(raw_items, list):
        for entry in raw_items:
            if not isinstance(entry, dict):
                continue
            item_id = str(entry.get("id") or "").strip() or uuid.uuid4().hex[:8]
            while item_id in seen_ids:
                item_id = uuid.uuid4().hex[:8]
            seen_ids.add(item_id)
            level = str(entry.get("level") or "info")
            if level not in VALID_LEVELS:
                level = "info"
            items.append(
                {
                    "id": item_id,
                    "tag": str(entry.get("tag") or "").strip() or "公告",
                    "text": str(entry.get("text") or "").strip(),
                    "level": level,
                }
            )

    if not items and raw_items is None:
        items = list(defaults["items"])

    return {
        "schema_version": 1,
        "max_visible": max_visible,
        "auto_rotate": bool(source.get("auto_rotate", False)),
        "rotate_interval_sec": rotate_interval_sec,
        "items": items,
    }
