"""DeskDrawer 多语言运行时。

约定：
- 核心/宿主词条位于 ``locales/<lang>.json``，组件词条位于各自 ``locales/<lang>.json``。
- 命名空间彼此隔离（核心为 ``core``，组件为 ``<source>:<id>``），避免相互覆盖。
- 查找链：当前语言 → 同语言默认变体（如 zh_TW → zh_CN）→ en_US → 原始 key；
  缺失词条只记录调试告警，绝不抛异常中断渲染。
- ``auto`` 依据系统 locale（QLocale.system().name()）解析为具体语言码。
"""

from __future__ import annotations

import json
import locale as _stdlib_locale
import logging
from pathlib import Path
from typing import Any

try:
    from PySide6.QtCore import QLocale
except ImportError:  # 无 Qt 依赖的纯 Python 单测环境回退标准库 locale
    QLocale = None  # type: ignore[assignment]

logger = logging.getLogger(__name__)

FALLBACK_LANGUAGE = "en_US"


def _language_chain(language: str) -> list[str]:
    """生成安全的回退链（当前语言 → 同语言默认变体 → en_US）。"""
    chain: list[str] = []
    if language:
        chain.append(language)
    lower = language.lower()
    if lower.startswith(("zh_hk", "zh_mo", "zh_hant")) and "zh_TW" not in chain:
        chain.append("zh_TW")
    if lower.startswith("zh") and "zh_CN" not in chain:
        chain.append("zh_CN")
    elif lower.startswith("ja") and "ja_JP" not in chain:
        chain.append("ja_JP")
    elif lower.startswith("en") and "en_US" not in chain:
        chain.append("en_US")
    if FALLBACK_LANGUAGE not in chain:
        chain.append(FALLBACK_LANGUAGE)
    return chain


class LocaleManager:
    """核心与组件命名空间隔离的词条加载/翻译器。"""

    def __init__(
        self,
        core_dir: Path,
        *,
        language: str = "auto",
        system_locale: str | None = None,
    ) -> None:
        self._namespace_dirs: dict[str, Path] = {"core": Path(core_dir)}
        self._catalog_cache: dict[tuple[str, str], dict[str, str]] = {}
        self._system_locale = system_locale
        self._requested = "auto"
        self._resolved = FALLBACK_LANGUAGE
        self.set_language(language)

    # ---------- 命名空间 ----------
    def register_namespace(self, namespace: str, directory: Path) -> None:
        """注册组件词条目录（命名空间为空或 core 时拒绝，防止覆盖核心词条）。"""
        if not namespace or namespace == "core":
            raise ValueError(f"非法词条命名空间: {namespace!r}")
        self._namespace_dirs[namespace] = Path(directory)
        for key in [item for item in self._catalog_cache if item[0] == namespace]:
            del self._catalog_cache[key]

    def available_languages(self, namespace: str = "core") -> list[str]:
        directory = self._namespace_dirs.get(namespace)
        if directory is None or not directory.is_dir():
            return []
        return sorted(path.stem for path in directory.glob("*.json") if path.is_file())

    # ---------- 语言切换 ----------
    @property
    def requested(self) -> str:
        """配置中选择的语言（可能是 auto）。"""
        return self._requested

    @property
    def locale(self) -> str:
        """当前生效的具体语言码。"""
        return self._resolved

    def set_language(self, language: str) -> bool:
        """设置语言并解析 auto；返回是否发生变化。"""
        requested = language or "auto"
        resolved = self._resolve_language(requested)
        changed = requested != self._requested or resolved != self._resolved
        self._requested = requested
        self._resolved = resolved
        return changed

    def _resolve_language(self, requested: str) -> str:
        if requested == "auto":
            detected = ""
            if QLocale is not None:
                detected = QLocale.system().name()
            else:
                detected = _stdlib_locale.getlocale()[0] or ""
            raw = self._system_locale or detected or FALLBACK_LANGUAGE
        else:
            raw = requested
        raw = raw.replace("-", "_")
        core_dir = self._namespace_dirs["core"]
        for candidate in _language_chain(raw):
            if (core_dir / f"{candidate}.json").is_file():
                return candidate
        return FALLBACK_LANGUAGE

    # ---------- 词条读取 ----------
    def _catalog(self, namespace: str, language: str) -> dict[str, str]:
        cache_key = (namespace, language)
        cached = self._catalog_cache.get(cache_key)
        if cached is not None:
            return cached
        directory = self._namespace_dirs.get(namespace)
        catalog: dict[str, str] = {}
        if directory is not None:
            path = directory / f"{language}.json"
            if path.is_file():
                try:
                    raw = json.loads(path.read_text(encoding="utf-8"))
                    if isinstance(raw, dict):
                        catalog = {
                            key: value
                            for key, value in raw.items()
                            if isinstance(key, str) and isinstance(value, str)
                        }
                    else:
                        logger.warning("词条文件根节点必须为 JSON 对象: %s", path)
                except (OSError, ValueError) as exc:
                    logger.warning("读取词条文件失败 %s: %s", path, exc)
        self._catalog_cache[cache_key] = catalog
        return catalog

    def tr(self, key: str, *, namespace: str = "core", **kwargs: Any) -> str:
        """按回退链翻译单个 key，并安全做 ``{name}`` 插值。"""
        for language in _language_chain(self._resolved):
            value = self._catalog(namespace, language).get(key)
            if value is None:
                continue
            if kwargs:
                try:
                    return value.format(**kwargs)
                except (KeyError, IndexError, ValueError):
                    return value
            return value
        logger.debug("缺少词条: namespace=%s key=%s locale=%s", namespace, key, self._resolved)
        return key

    def export(self, namespace: str = "core") -> dict[str, str]:
        """导出当前语言（含回退）的完整词条映射，供 QML 绑定使用。"""
        merged: dict[str, str] = {}
        for language in reversed(_language_chain(self._resolved)):
            merged.update(self._catalog(namespace, language))
        return merged
