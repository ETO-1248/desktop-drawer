"""DeskDrawer 抽屉外观预设（透明度、配色方案、自定义 RGB 颜色）与背景图片裁剪工具。

支持主流静态图片格式（PNG / JPG / JPEG / WEBP / BMP）：
- 优先使用 PySide6 ``QImage`` 裁剪并缩放落盘，零额外运行期依赖；
- 无 Qt 环境（如纯 Python 单测）自动回退 ``PIL.Image``（若已安装）。
"""

from __future__ import annotations

import os
from pathlib import Path
import re
from typing import Any

DEFAULT_DRAWER_OPACITY = 0.92
MIN_DRAWER_OPACITY = 0.25
MAX_DRAWER_OPACITY = 1.0
DEFAULT_CUSTOM_COLOR = "#1E1E2E"

SUPPORTED_IMAGE_EXTENSIONS: tuple[str, ...] = (".png", ".jpg", ".jpeg", ".webp", ".bmp")

# 预设配色方案（default 跟随主题；其余分为浅色护眼、深色暗黑、莫兰迪 3 组共 12 色）
DRAWER_COLOR_PRESETS: tuple[dict[str, str], ...] = (
    {"id": "default", "color": "", "group": "default"},
    # 1. 浅色 / 护眼简约风
    {"id": "cloud_white", "color": "#F8F9FA", "group": "light"},
    {"id": "warm_paper", "color": "#F5F3EF", "group": "light"},
    {"id": "mist_gray", "color": "#EEF2F6", "group": "light"},
    {"id": "sage_green", "color": "#EBF1EE", "group": "light"},
    # 2. 深色 / 护眼暗黑风
    {"id": "obsidian_gray", "color": "#121316", "group": "dark"},
    {"id": "midnight_purple", "color": "#1E1E2E", "group": "dark"},
    {"id": "slate_blue", "color": "#1B222C", "group": "dark"},
    {"id": "soft_charcoal", "color": "#242424", "group": "dark"},
    # 3. 低饱和 / 氛围感莫兰迪
    {"id": "ash_mint", "color": "#D8E2DC", "group": "morandi"},
    {"id": "oat_milk", "color": "#ECE4DB", "group": "morandi"},
    {"id": "warm_taupe", "color": "#D6CCC2", "group": "morandi"},
    {"id": "calm_slate", "color": "#CBD5E1", "group": "morandi"},
)

_PRESET_MAP: dict[str, str] = {item["id"]: item["color"] for item in DRAWER_COLOR_PRESETS}
_HEX_RE = re.compile(r"^#?(?:([0-9a-fA-F]{6})|([0-9a-fA-F]{3}))$")


def clamp_drawer_opacity(raw: Any) -> float:
    try:
        val = float(raw)
    except (TypeError, ValueError):
        return DEFAULT_DRAWER_OPACITY
    return round(max(MIN_DRAWER_OPACITY, min(MAX_DRAWER_OPACITY, val)), 2)


def normalize_hex_color(raw: Any, fallback: str = DEFAULT_CUSTOM_COLOR) -> str:
    text = str(raw or "").strip()
    m = _HEX_RE.match(text)
    if not m:
        return fallback
    if m.group(1):
        return f"#{m.group(1).upper()}"
    short = m.group(2)
    assert short is not None
    expanded = "".join(ch * 2 for ch in short).upper()
    return f"#{expanded}"


def is_dark_hex_color(hex_color: str) -> bool:
    """根据感知亮度判断十六进制底色属于深色还是浅色（< 0.55 为深色，需配浅色文字）。"""
    clean = normalize_hex_color(hex_color, fallback="#FFFFFF").lstrip("#")
    r = int(clean[0:2], 16) / 255.0
    g = int(clean[2:4], 16) / 255.0
    b = int(clean[4:6], 16) / 255.0
    luminance = 0.299 * r + 0.587 * g + 0.114 * b
    return luminance < 0.55


def normalize_color_preset(raw: Any) -> str:
    key = str(raw or "").strip().lower()
    if key == "custom" or key in _PRESET_MAP:
        return key
    return "default"


def resolve_drawer_base_color(preset: str, custom_color: str) -> str:
    """根据预设名与自定义色返回最终抽屉底色（空串表示跟随深浅主题默认底色）。"""
    clean_preset = normalize_color_preset(preset)
    if clean_preset == "custom":
        return normalize_hex_color(custom_color)
    return _PRESET_MAP.get(clean_preset, "")


def _clamp_crop_box(
    width: int,
    height: int,
    norm_x: float,
    norm_y: float,
    norm_w: float,
    norm_h: float,
) -> tuple[int, int, int, int]:
    nx = max(0.0, min(0.98, float(norm_x)))
    ny = max(0.0, min(0.98, float(norm_y)))
    nw = max(0.02, min(1.0 - nx, float(norm_w)))
    nh = max(0.02, min(1.0 - ny, float(norm_h)))

    x0 = max(0, min(width - 1, int(round(nx * width))))
    y0 = max(0, min(height - 1, int(round(ny * height))))
    cw = max(1, min(width - x0, int(round(nw * width))))
    ch = max(1, min(height - y0, int(round(nh * height))))
    return x0, y0, cw, ch


def crop_and_save_background(
    source_path: Path | str,
    dest_path: Path | str,
    *,
    norm_x: float = 0.0,
    norm_y: float = 0.0,
    norm_w: float = 1.0,
    norm_h: float = 1.0,
    max_width: int = 960,
) -> tuple[bool, str]:
    """按归一化裁剪框裁切背景图片，缩放至合理尺寸并原子保存为 PNG。"""
    src = Path(source_path)
    dst = Path(dest_path)
    if not src.is_file():
        return False, f"图片文件不存在: {src}"
    if src.suffix.lower() not in SUPPORTED_IMAGE_EXTENSIONS:
        return False, f"不支持的图片格式: {src.suffix or '未知'}"

    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = dst.with_suffix(".tmp.png")

    # 优先使用 PySide6 QImage（Windows 打包环境零额外依赖，原生支持 PNG/JPG/WEBP/BMP/GIF）
    try:
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QImage

        img = QImage(str(src))
        if img.isNull() or img.width() <= 0 or img.height() <= 0:
            return False, "无法解码所选图片，请确认文件未损坏"
        x0, y0, cw, ch = _clamp_crop_box(img.width(), img.height(), norm_x, norm_y, norm_w, norm_h)
        cropped = img.copy(x0, y0, cw, ch)
        if max_width > 0 and cropped.width() > max_width:
            cropped = cropped.scaledToWidth(max_width, Qt.TransformationMode.SmoothTransformation)
        if not cropped.save(str(tmp_path), "PNG"):
            return False, "保存裁剪后的背景图片失败"
        os.replace(tmp_path, dst)
        return True, str(dst)
    except ImportError:
        pass
    except Exception as exc:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
        return False, f"裁剪背景图片失败: {exc}"

    # 无 PySide6 环境兜底（如 Linux 无 Qt 单测环境使用 Pillow）
    try:
        from PIL import Image

        with Image.open(src) as pil_img:
            rgb = pil_img.convert("RGBA")
            x0, y0, cw, ch = _clamp_crop_box(rgb.width, rgb.height, norm_x, norm_y, norm_w, norm_h)
            cropped = rgb.crop((x0, y0, x0 + cw, y0 + ch))
            if max_width > 0 and cropped.width > max_width:
                new_h = max(1, int(round(cropped.height * (max_width / cropped.width))))
                cropped = cropped.resize((max_width, new_h), Image.Resampling.LANCZOS)
            cropped.save(tmp_path, format="PNG")
        os.replace(tmp_path, dst)
        return True, str(dst)
    except Exception as exc:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
        return False, f"裁剪背景图片失败: {exc}"
