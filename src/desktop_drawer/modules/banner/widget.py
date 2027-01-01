"""文字/标语模块 QML 桥接对象（BannerBridge）。

- 每条 Markdown 标语支持独立的换行/滚动模式、正文字号与文字颜色配置。
- 外链点击经 is_safe_banner_url 校验，仅允许 http/https。
"""

from __future__ import annotations

from typing import Any
import uuid

from PySide6.QtCore import Property, QObject, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices, QFontDatabase

from desktop_drawer.contracts.plugin import HostContext

from .model import (
    DEFAULT_FONT_SIZE,
    MAX_FONT_SIZE,
    MIN_FONT_SIZE,
    VALID_COLOR_PRESETS,
    VALID_OVERFLOW_MODES,
    is_safe_banner_url,
    normalize_banner_config,
)


class BannerBridge(QObject):
    """暴露给 banner widget.qml 与 settings.qml 的双向状态桥。"""

    configChanged = Signal()
    slidesListChanged = Signal()
    slideChanged = Signal()
    stringsChanged = Signal()
    draftChanged = Signal()

    def __init__(self, ctx: HostContext, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._ctx = ctx
        self._config: dict[str, Any] = normalize_banner_config(
            ctx.get_config(), default_slides=self._localized_default_slides()
        )
        self._current_index = 0
        self._strings: dict[str, str] = self._collect_strings()
        self._font_families: list[str] = self._discover_fonts()

    def _localized_default_slides(self) -> list[str]:
        return [
            self._ctx.tr("banner.default.1"),
            self._ctx.tr("banner.default.2"),
            self._ctx.tr("banner.default.3"),
        ]

    def _collect_strings(self) -> dict[str, str]:
        exporter = getattr(self._ctx, "export_strings", None)
        if callable(exporter):
            exported = exporter()
            if isinstance(exported, dict):
                return dict(exported)
        return {}

    @staticmethod
    def _discover_fonts() -> list[str]:
        try:
            # 不做 150 个上限截断：families() 按字母序排列，截断会只剩西文字体，
            # 导致中文等非拉丁字体族永远不出现在“展示字体”列表里。
            families = sorted(
                {str(family).strip() for family in QFontDatabase.families() if str(family).strip()}
            )
            return [""] + families
        except Exception:
            return [""]

    def _clamp_index(self) -> None:
        total = len(self._config["slides"])
        if total <= 0:
            self._current_index = 0
        else:
            self._current_index = max(0, min(self._current_index, total - 1))

    def _active_slide(self) -> dict[str, Any]:
        slides = self._config["slides"]
        if not slides:
            return {
                "id": "",
                "text": "",
                "overflow_mode": "wrap",
                "font_size": DEFAULT_FONT_SIZE,
                "color_preset": "theme",
            }
        self._clamp_index()
        return slides[self._current_index]

    def refresh_locale(self) -> None:
        self._strings = self._collect_strings()
        self.stringsChanged.emit()

    def collect_draft(self) -> dict[str, Any]:
        return {
            **self._config,
            "slides": [dict(slide) for slide in self._config["slides"]],
        }

    def apply_config(self, data: dict[str, Any] | None) -> None:
        self._config = normalize_banner_config(
            data, default_slides=self._localized_default_slides()
        )
        self._clamp_index()
        self.configChanged.emit()
        self.slidesListChanged.emit()
        self.slideChanged.emit()

    def stop(self) -> None:
        return

    # ---------- 属性 ----------
    @Property("QVariantMap", notify=stringsChanged)
    def strings(self) -> dict[str, str]:
        return dict(self._strings)

    @Property(str, notify=slideChanged)
    def activeOverflowMode(self) -> str:
        return str(self._active_slide().get("overflow_mode", "wrap"))

    @Property(int, notify=slideChanged)
    def activeFontSize(self) -> int:
        return int(self._active_slide().get("font_size", DEFAULT_FONT_SIZE))

    @Property(str, notify=slideChanged)
    def activeColorPreset(self) -> str:
        return str(self._active_slide().get("color_preset", "theme"))

    @Property(str, notify=slideChanged)
    def overflowMode(self) -> str:
        return self.activeOverflowMode

    @Property(int, notify=slideChanged)
    def fontSize(self) -> int:
        return self.activeFontSize

    @Property(str, notify=slideChanged)
    def colorPreset(self) -> str:
        return self.activeColorPreset

    @Property(int, notify=configChanged)
    def rotateIntervalSec(self) -> int:
        return int(self._config["rotate_interval_sec"])

    @Property(str, notify=configChanged)
    def fontFamily(self) -> str:
        return str(self._config["font_family"])

    @Property("QVariantList", notify=stringsChanged)
    def availableFonts(self) -> list[str]:
        return list(self._font_families)

    @Property("QVariantList", notify=slidesListChanged)
    def slides(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for idx, slide in enumerate(self._config["slides"]):
            out.append(
                {
                    "id": slide["id"],
                    "text": slide["text"],
                    "overflowMode": slide.get("overflow_mode", "wrap"),
                    "fontSize": int(slide.get("font_size", DEFAULT_FONT_SIZE)),
                    "colorPreset": slide.get("color_preset", "theme"),
                    "index": idx,
                }
            )
        return out

    @Property(int, notify=slidesListChanged)
    def slideCount(self) -> int:
        return len(self._config["slides"])

    @Property(int, notify=slideChanged)
    def currentIndex(self) -> int:
        return self._current_index

    @Property(str, notify=slideChanged)
    def activeMarkdown(self) -> str:
        return str(self._active_slide().get("text", ""))

    @Property(str, notify=slideChanged)
    def activeSingleLine(self) -> str:
        text = self.activeMarkdown
        return "   ".join(part.strip() for part in text.splitlines() if part.strip())

    # ---------- 交互与总控草稿槽 ----------
    @Slot()
    def nextSlide(self) -> None:
        total = len(self._config["slides"])
        if total <= 1:
            return
        self._current_index = (self._current_index + 1) % total
        self.slideChanged.emit()

    @Slot()
    def prevSlide(self) -> None:
        total = len(self._config["slides"])
        if total <= 1:
            return
        self._current_index = (self._current_index - 1) % total
        self.slideChanged.emit()

    @Slot(int)
    def selectSlide(self, index: int) -> None:
        total = len(self._config["slides"])
        if total <= 0:
            return
        clamped = max(0, min(int(index), total - 1))
        if clamped != self._current_index:
            self._current_index = clamped
            self.slideChanged.emit()

    @Slot(int)
    def setRotateIntervalSec(self, sec: int) -> None:
        val = int(sec)
        if val != 0:
            val = max(3, min(86400, val))
        if self._config["rotate_interval_sec"] == val:
            return
        self._config["rotate_interval_sec"] = val
        self.configChanged.emit()
        self.draftChanged.emit()

    @Slot(str)
    def setFontFamily(self, family: str) -> None:
        clean = str(family or "").strip()
        if self._config["font_family"] == clean:
            return
        self._config["font_family"] = clean
        self.configChanged.emit()
        self.draftChanged.emit()

    @Slot(int, str)
    def updateSlideText(self, index: int, text: str) -> None:
        slides = self._config["slides"]
        if not (0 <= index < len(slides)):
            return
        val = str(text)
        if slides[index]["text"] == val:
            return
        slides[index]["text"] = val
        if index == self._current_index:
            self.slideChanged.emit()
        self.draftChanged.emit()

    @Slot(int, str)
    def updateSlideOverflowMode(self, index: int, mode: str) -> None:
        slides = self._config["slides"]
        if not (0 <= index < len(slides)):
            return
        val = mode if mode in VALID_OVERFLOW_MODES else "wrap"
        if slides[index].get("overflow_mode") == val:
            return
        slides[index]["overflow_mode"] = val
        if index == self._current_index:
            self.slideChanged.emit()
        self.draftChanged.emit()

    @Slot(int, int)
    def updateSlideFontSize(self, index: int, size: int) -> None:
        slides = self._config["slides"]
        if not (0 <= index < len(slides)):
            return
        clamped = max(MIN_FONT_SIZE, min(MAX_FONT_SIZE, int(size)))
        if slides[index].get("font_size") == clamped:
            return
        slides[index]["font_size"] = clamped
        if index == self._current_index:
            self.slideChanged.emit()
        self.draftChanged.emit()

    @Slot(int, str)
    def updateSlideColorPreset(self, index: int, preset: str) -> None:
        slides = self._config["slides"]
        if not (0 <= index < len(slides)) or preset not in VALID_COLOR_PRESETS:
            return
        if slides[index].get("color_preset") == preset:
            return
        slides[index]["color_preset"] = preset
        if index == self._current_index:
            self.slideChanged.emit()
        self.draftChanged.emit()

    @Slot(str)
    def addSlide(self, text: str = "") -> None:
        slides = self._config["slides"]
        slides.append(
            {
                "id": uuid.uuid4().hex[:8],
                "text": str(text) if text else self._ctx.tr("banner.default.1"),
                "overflow_mode": "wrap",
                "font_size": DEFAULT_FONT_SIZE,
                "color_preset": "theme",
            }
        )
        self._current_index = len(slides) - 1
        self.slidesListChanged.emit()
        self.slideChanged.emit()
        self.draftChanged.emit()

    @Slot(int)
    def removeSlide(self, index: int) -> None:
        slides = self._config["slides"]
        if len(slides) <= 1 or not (0 <= index < len(slides)):
            return
        slides.pop(index)
        self._clamp_index()
        self.slidesListChanged.emit()
        self.slideChanged.emit()
        self.draftChanged.emit()

    @Slot(int, int)
    def moveSlide(self, index: int, delta: int) -> None:
        slides = self._config["slides"]
        target = index + int(delta)
        if not (0 <= index < len(slides) and 0 <= target < len(slides)):
            return
        slides[index], slides[target] = slides[target], slides[index]
        if self._current_index == index:
            self._current_index = target
        elif self._current_index == target:
            self._current_index = index
        self.slidesListChanged.emit()
        self.slideChanged.emit()
        self.draftChanged.emit()

    @Slot(str)
    def openLink(self, url: str) -> None:
        if not is_safe_banner_url(url):
            self._ctx.log("warning", "已拦截非 http/https 标语链接", url=url)
            return
        QDesktopServices.openUrl(QUrl(url.strip()))
