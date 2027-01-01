"""DeskDrawer 内置图标与字体资源管理（HarmonyOS Sans + DR 应用图标）。"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

ASSETS_DIR = Path(__file__).resolve().parents[1] / "assets"
ICONS_DIR = ASSETS_DIR / "icons"
FONTS_DIR = ASSETS_DIR / "fonts"

_FONT_FILES: tuple[str, ...] = (
    "HarmonyOS_SansSC_Regular.ttf",
    "HarmonyOS_SansTC_Regular.ttf",
    "HarmonyOS_Sans_Regular.ttf",
)


def icon_path(ext: str = "png") -> Path:
    """返回内置应用图标路径（支持 png / ico / svg）。"""
    clean = ext.lstrip(".").lower() or "png"
    candidate = ICONS_DIR / f"dr_icon.{clean}"
    if candidate.is_file():
        return candidate
    for fallback in ("png", "ico", "svg"):
        path = ICONS_DIR / f"dr_icon.{fallback}"
        if path.is_file():
            return path
    return candidate


def app_icon_url() -> str:
    """返回可供 QML 使用的 file:// 图标 URL。"""
    path = icon_path("png")
    if not path.is_file():
        return ""
    return path.resolve().as_uri()


def github_icon_url() -> str:
    """返回内置 GitHub 图标的 file:// URL。"""
    path = ICONS_DIR / "github_icon.svg"
    if not path.is_file():
        return ""
    return path.resolve().as_uri()


def bundled_font_files() -> list[Path]:
    """返回所有存在的内置 HarmonyOS Sans 字体文件。"""
    return [FONTS_DIR / name for name in _FONT_FILES if (FONTS_DIR / name).is_file()]


def preferred_harmony_family(locale: str, loaded_families: list[str] | tuple[str, ...]) -> str:
    """按当前界面语言挑选最匹配的内置 HarmonyOS Sans 字体族名称。"""
    available = [f for f in loaded_families if isinstance(f, str) and f.strip()]
    if not available:
        return ""
    lower_map = {f.lower(): f for f in available}
    loc = (locale or "").replace("-", "_")
    if loc.startswith("zh_TW") or loc.startswith("zh_HK") or loc.startswith("zh_MO"):
        order = ("harmonyos sans tc", "harmonyos sans sc", "harmonyos sans")
    elif loc.startswith("ja"):
        # 日文汉字与假名优先使用 SC/TC 完整 CJK 字形回退
        order = ("harmonyos sans sc", "harmonyos sans tc", "harmonyos sans")
    else:
        order = ("harmonyos sans sc", "harmonyos sans", "harmonyos sans tc")
    for target in order:
        if target in lower_map:
            return lower_map[target]
    for family in available:
        if "harmonyos" in family.lower():
            return family
    return available[0]


def load_app_icon() -> Any:
    """加载多分辨率 QIcon（直接解码 PNG 为多档平滑 QPixmap，避免外部 ICO 插件缺失导致空图标）。"""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QIcon, QPixmap

    icon = QIcon()
    png = ICONS_DIR / "dr_icon.png"
    if png.is_file():
        base = QPixmap(str(png))
        if not base.isNull():
            for size in (16, 20, 24, 32, 48, 64, 128, 256):
                scaled = base.scaled(
                    size,
                    size,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
                icon.addPixmap(scaled)
            return icon
    ico = ICONS_DIR / "dr_icon.ico"
    if ico.is_file():
        icon.addFile(str(ico))
    return icon


def register_bundled_fonts() -> list[str]:
    """向 Qt 字体数据库注册内置 HarmonyOS Sans 字体，返回已注册的字体族列表。"""
    try:
        from PySide6.QtGui import QFontDatabase
    except ImportError:
        return []
    families: list[str] = []
    for font_file in bundled_font_files():
        font_id = QFontDatabase.addApplicationFont(str(font_file))
        if font_id < 0:
            logger.warning("加载内置字体失败: %s", font_file)
            continue
        for fam in QFontDatabase.applicationFontFamilies(font_id):
            if fam not in families:
                families.append(fam)
    return families


def apply_app_font(
    app: Any,
    *,
    locale: str = "zh_CN",
    user_font: str = "",
    loaded_families: list[str] | tuple[str, ...] = (),
) -> str:
    """将用户所选字体或内置 HarmonyOS Sans 设为全局默认字体，返回生效的字体族名。"""
    chosen = (user_font or "").strip() or preferred_harmony_family(locale, loaded_families)
    if not chosen or app is None:
        return chosen
    try:
        from PySide6.QtGui import QFont

        font = QFont(app.font())
        font.setFamily(chosen)
        app.setFont(font)
    except Exception as exc:
        logger.warning("应用全局字体 %s 失败: %s", chosen, exc)
    return chosen


_SYSTEM_FONTS_CACHE: list[str] | None = None


def list_system_fonts() -> list[str]:
    """列出当前系统可用字体族列表（首次查询后缓存，无 Qt 环境下返回空列表）。"""
    global _SYSTEM_FONTS_CACHE
    if _SYSTEM_FONTS_CACHE is not None:
        return list(_SYSTEM_FONTS_CACHE)
    try:
        from PySide6.QtGui import QFontDatabase

        fonts = sorted({str(fam) for fam in QFontDatabase.families() if str(fam).strip()})
        if fonts:
            _SYSTEM_FONTS_CACHE = fonts
        return list(fonts)
    except Exception:
        return []
