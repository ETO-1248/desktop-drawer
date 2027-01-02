"""DeskDrawer 右侧抽屉主窗口（UI 壳层）与界面状态控制器。

- 主窗口使用 QML 自绘抽屉列、卡片壳与模块内容。
- 控制器可接收 HostManager：若提供则读取/保存 layout.json 与 settings.json，
  未提供时保持纯内存演示模式，便于单测。
"""

from __future__ import annotations

from datetime import datetime
import logging
from pathlib import Path
import sys
import threading
from typing import Any

from PySide6.QtCore import Property, QObject, QRect, Qt, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices, QGuiApplication, QRegion
from RinUI import RinUIWindow

from desktop_drawer.contracts.plugin import DrawerView, PluginSource
from desktop_drawer.contracts.storage import (
    DrawerBehaviorConfig,
    LayoutState,
    SaveSource,
    TombstoneEntry,
    TombstoneReason,
)
from desktop_drawer.host.container import PluginContainer
from desktop_drawer.host.context import EventBus, HostContextImpl
from desktop_drawer.host.manager import (
    HostManager,
    default_layout_dict,
    default_settings_dict,
)
from desktop_drawer.host.plugin_installer import (
    uninstall_plugin,
    validate_and_install_plugin,
)
from desktop_drawer.host.z_order import apply_qt_window_z_order, normalize_z_order_mode
from desktop_drawer.window.dpi_utils import (
    compute_drawer_geometry,
    describe_qscreen,
    list_screens,
    resolve_qscreen,
)
from desktop_drawer.utils.about_info import (
    BILIBILI_URL,
    GITHUB_ISSUES_URL,
    GITHUB_REPO_URL,
    check_github_updates,
    read_app_version,
    read_git_commit,
    read_license_text,
    read_runtime_summary,
    third_party_projects,
)
from desktop_drawer.utils.appearance import (
    DEFAULT_CUSTOM_COLOR,
    DEFAULT_DRAWER_OPACITY,
    DRAWER_COLOR_PRESETS,
    clamp_drawer_opacity,
    crop_and_save_background,
    normalize_color_preset,
    normalize_hex_color,
    resolve_drawer_base_color,
)
from desktop_drawer.utils.assets import (
    app_icon_url,
    apply_app_font,
    github_icon_url,
    list_system_fonts,
    load_app_icon,
    preferred_harmony_family,
)
from desktop_drawer.utils.autostart import is_autostart_enabled, set_autostart_enabled
from desktop_drawer.utils.external_editor import (
    file_fingerprint,
    open_config_in_editor,
    resolve_config_target,
)
from desktop_drawer.utils.i18n import LocaleManager
from desktop_drawer.utils.logging_ctl import close_logging, configure_logging, delete_logs
from desktop_drawer.utils.safe_mode import apply_safe_mode
from desktop_drawer.utils.throttler import WakeGuard
from desktop_drawer.utils.ntp_sync import (
    DEFAULT_NTP_SERVER,
    DEFAULT_TZ_OFFSET,
    TIMEZONE_OFFSETS,
    NtpSyncResult,
    clamp_tz_offset,
    current_datetime,
    format_sync_timestamp,
    format_tz_option,
    query_ntp_offset,
)

logger = logging.getLogger(__name__)

_QML_DIR = Path(__file__).resolve().parent / "qml"
_LOCALES_DIR = Path(__file__).resolve().parents[1] / "locales"

# (id, 中文显示名兜底, 首选高度, 最小高度, 最大高度)
_DEFAULT_CARDS: tuple[tuple[str, str, int, int, int], ...] = (
    ("clock", "时间日期", 142, 112, 240),
    ("dday", "倒计日", 94, 76, 220),
    ("weather", "天气", 104, 76, 240),
    ("schedule", "日程/课表", 136, 92, 340),
    ("banner", "文字/标语", 108, 76, 260),
    ("news", "资讯/公告", 108, 82, 260),
    ("launcher", "启动器", 200, 170, 340),
)

_BEHAVIOR_LIMITS: dict[str, tuple[int, int]] = {
    "collapseDelay": (200, 3000),
    "swipeThreshold": (8, 200),
    "touchDeadzone": (0, 64),
}
_BEHAVIOR_KEYS = ("autoCollapse", "collapseDelay", "allowSwipe", "swipeThreshold", "touchDeadzone")
_THEMES = ("auto", "light", "dark")
_LANGUAGES = ("auto", "zh_CN", "zh_TW", "ja_JP", "en_US")
_BANNER_OVERFLOW_MODES = ("wrap", "scroll")
_TIME_SOURCES = ("local", "ntp")


def _default_behavior() -> dict[str, Any]:
    return {
        "autoCollapse": False,
        "collapseDelay": 800,
        "allowSwipe": True,
        "swipeThreshold": 48,
        "touchDeadzone": 12,
    }


def _clamp_behavior(key: str, value: Any) -> int:
    low, high = _BEHAVIOR_LIMITS[key]
    try:
        return max(low, min(high, int(value)))
    except (TypeError, ValueError):
        return _default_behavior()[key]


def _clamp_ntp_interval(value: Any) -> int:
    try:
        return max(1, min(1440, int(value)))
    except (TypeError, ValueError):
        return 60


class DrawerUiController(QObject):
    """抽屉主窗口与总控窗口共享的界面状态控制器。

    传入 HostManager 时以磁盘 data/layout.json、data/settings.json 为持久层；
    不传时保持内存演示模式（测试用）。
    """

    cardsChanged = Signal()
    foldChanged = Signal(str, bool)
    cardHeightChanged = Signal(str, int)
    cardBehaviorChanged = Signal(str, str, "QVariant")
    dockChanged = Signal()
    stringsChanged = Signal()
    themeChanged = Signal()
    fontChanged = Signal()
    bannerOverflowModeChanged = Signal()
    timeSettingsChanged = Signal()
    ntpSyncStateChanged = Signal()
    ntpSyncFinished = Signal(bool, str)
    systemSettingsChanged = Signal()
    zOrderChanged = Signal()
    screenSettingsChanged = Signal()
    updateStateChanged = Signal()
    updateCheckFinished = Signal(bool, str)
    dirtyChanged = Signal()
    settingsRequested = Signal(str)
    externalChangesDetected = Signal("QVariantList", bool)
    externalSaveConflict = Signal("QVariantList")
    configOpenFinished = Signal(bool, str)
    pluginsChanged = Signal()
    pluginOperationFinished = Signal(bool, str)
    appearanceChanged = Signal()
    backgroundsChanged = Signal()

    # 后台 NTP / 更新线程回到 Qt 主线程的内部信号
    _ntpResultReady = Signal(object)
    _updateResultReady = Signal(object, bool)

    def __init__(
        self,
        host_manager: HostManager | None = None,
        *,
        app: Any = None,
        loaded_fonts: list[str] | tuple[str, ...] = (),
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._host = host_manager
        self._app = app
        self._loaded_fonts = list(loaded_fonts)
        self._i18n = LocaleManager(_LOCALES_DIR, language="auto")
        self._event_bus = EventBus()
        self._containers: dict[str, PluginContainer] = {}
        self._content_views: dict[str, DrawerView] = {}
        self._settings_views: dict[str, DrawerView] = {}
        self._theme = "auto"
        self._dock_anchor = "bottom"
        self._z_order_mode = "background"
        self._target_screen = ""
        self._banner_overflow_mode = "wrap"
        self._app_font = ""
        self._effective_font = ""
        self._drawer_opacity: float = DEFAULT_DRAWER_OPACITY
        self._drawer_color_preset: str = "default"
        self._drawer_custom_color: str = DEFAULT_CUSTOM_COLOR
        self._drawer_backgrounds: dict[str, str] = {}
        self._bg_versions: dict[str, int] = {}

        # 时间来源与 NTP（只计算内部偏移，绝不修改操作系统时钟）
        self._time_source = "local"
        self._ntp_server = DEFAULT_NTP_SERVER
        self._ntp_auto_sync = False
        self._ntp_interval_min = 60
        self._ntp_tz_offset = DEFAULT_TZ_OFFSET
        self._ntp_offset_sec = 0.0
        self._ntp_last_sync_epoch = 0.0
        self._ntp_syncing = False

        # 系统与日志
        self._auto_start = is_autostart_enabled()
        self._disable_logs = False
        self._safe_mode = False
        self._safe_plugin_loading = True
        self._disabled_plugins: set[str] = set()
        self._third_party_catalog: dict[str, dict[str, Any]] = {}

        # 关于与更新检查（惰性读取运行环境与许可证全文，减少冷启动 I/O）
        self._app_version = read_app_version()
        self._build_commit = read_git_commit()
        self._runtime_summary: str | None = None
        self._license_text: str | None = None
        self._third_party_projects = third_party_projects()
        self._update_channel = "release"
        self._auto_check_updates = False
        self._checking_updates = False
        self._update_available = False
        self._latest_version_label = ""
        self._update_release_url = GITHUB_REPO_URL
        self._update_status_text = ""

        self._layout_tombstones: dict[str, TombstoneEntry] = {}
        self._loaded_size_overrides: dict[str, int] = {}
        self._host_settings: dict[str, Any] = {}
        self._saved_snapshot: dict[str, Any] = {}
        self._dirty = False
        self._cards: list[dict[str, Any]] = []
        for card_id, title, preferred, min_height, max_height in _DEFAULT_CARDS:
            self._cards.append(
                {
                    "id": card_id,
                    "title": title,
                    "source": PluginSource.OFFICIAL.value,
                    "height": preferred,
                    "minHeight": min_height,
                    "maxHeight": max_height,
                    "folded": False,
                    "hidden": False,
                    **_default_behavior(),
                }
            )

        self._ntpResultReady.connect(self._handle_ntp_result)
        self._updateResultReady.connect(self._handle_update_result)
        self._ntp_timer = QTimer(self)
        self._ntp_timer.setSingleShot(False)
        self._ntp_timer.timeout.connect(self._on_ntp_timer)

        if self._host is not None:
            loaded_layout = self._load_from_host()
            self._mount_discovered_plugins(loaded_layout)

        self._apply_effective_font()
        self._update_ntp_timer()
        if self._time_source == "ntp":
            QTimer.singleShot(800, self.syncNtpNow)
        if self._auto_check_updates:
            QTimer.singleShot(3000, lambda: self._start_update_check(manual=False))

        self._saved_snapshot = self._snapshot()
        self._disk_fingerprints: dict[str, str | None] = {}
        self._capture_disk_fingerprints()

    # ---------- 时间提供器（供各独立模块复用，不改系统时间） ----------
    def current_time(self) -> datetime:
        return current_datetime(
            self._time_source,
            offset_sec=self._ntp_offset_sec,
            tz_offset_hours=self._ntp_tz_offset,
        )

    # ---------- 基础与外观属性 ----------
    def _cards_payload(self) -> list[dict[str, Any]]:
        visible_ids = [card["id"] for card in self._cards if not card["hidden"]]
        payload: list[dict[str, Any]] = []
        for card in self._cards:
            item = dict(card)
            title_key = f"module.{card['id']}"
            localized_title = self._i18n.tr(title_key)
            item["title"] = card["title"] if localized_title == title_key else localized_title
            if card["id"] in visible_ids:
                index = visible_ids.index(card["id"])
                item["canMoveUp"] = index > 0
                item["canMoveDown"] = index < len(visible_ids) - 1
            else:
                item["canMoveUp"] = False
                item["canMoveDown"] = False
            payload.append(item)
        return payload

    def _get_cards(self) -> list[dict[str, Any]]:
        return self._cards_payload()

    cards = Property("QVariantList", _get_cards, notify=cardsChanged)

    def _get_strings(self) -> dict[str, str]:
        return self._i18n.export()

    strings = Property("QVariantMap", _get_strings, notify=stringsChanged)

    def _get_locale(self) -> str:
        return self._i18n.locale

    locale = Property(str, _get_locale, notify=stringsChanged)

    def _get_language(self) -> str:
        return self._i18n.requested

    language = Property(str, _get_language, notify=stringsChanged)

    def _get_dock_anchor(self) -> str:
        return self._dock_anchor

    dockAnchor = Property(str, _get_dock_anchor, notify=dockChanged)

    def _get_theme(self) -> str:
        return self._theme

    theme = Property(str, _get_theme, notify=themeChanged)

    def _get_dark_theme(self) -> bool:
        if self._theme == "dark":
            return True
        if self._theme == "light":
            return False
        try:
            return QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
        except Exception:
            return False

    darkTheme = Property(bool, _get_dark_theme, notify=themeChanged)

    def _get_app_icon_url(self) -> str:
        return app_icon_url()

    appIconUrl = Property(str, _get_app_icon_url, constant=True)

    def _get_app_font(self) -> str:
        return self._app_font

    appFont = Property(str, _get_app_font, notify=fontChanged)

    def _get_effective_app_font(self) -> str:
        return self._effective_font

    effectiveAppFont = Property(str, _get_effective_app_font, notify=fontChanged)

    def _get_available_fonts(self) -> list[str]:
        return list_system_fonts()

    availableFonts = Property("QVariantList", _get_available_fonts, constant=True)

    def _get_banner_overflow_mode(self) -> str:
        return self._banner_overflow_mode

    bannerOverflowMode = Property(str, _get_banner_overflow_mode, notify=bannerOverflowModeChanged)

    def _get_z_order_mode(self) -> str:
        return self._z_order_mode

    zOrderMode = Property(str, _get_z_order_mode, notify=zOrderChanged)

    def _get_target_screen(self) -> str:
        return self._target_screen

    targetScreen = Property(str, _get_target_screen, notify=screenSettingsChanged)

    def _get_available_screens(self) -> list[dict[str, Any]]:
        primary_label = self._i18n.tr("settings.general.screenPrimary")
        if primary_label == "settings.general.screenPrimary":
            primary_label = "Primary Display"
        options: list[dict[str, Any]] = [
            {"key": "", "name": "", "isPrimary": True, "label": primary_label}
        ]
        for scr in list_screens():
            options.append(scr.to_qml_dict(primary_tag=primary_label))
        return options

    availableScreens = Property("QVariantList", _get_available_screens, notify=screenSettingsChanged)

    # ---------- 时间来源与 NTP 属性 ----------
    def _get_time_source(self) -> str:
        return self._time_source

    timeSource = Property(str, _get_time_source, notify=timeSettingsChanged)

    def _get_ntp_server(self) -> str:
        return self._ntp_server

    ntpServer = Property(str, _get_ntp_server, notify=timeSettingsChanged)

    def _get_ntp_auto_sync(self) -> bool:
        return self._ntp_auto_sync

    ntpAutoSync = Property(bool, _get_ntp_auto_sync, notify=timeSettingsChanged)

    def _get_ntp_interval_min(self) -> int:
        return self._ntp_interval_min

    ntpIntervalMin = Property(int, _get_ntp_interval_min, notify=timeSettingsChanged)

    def _get_ntp_tz_offset(self) -> int:
        return self._ntp_tz_offset

    ntpTzOffset = Property(int, _get_ntp_tz_offset, notify=timeSettingsChanged)

    def _get_ntp_last_sync(self) -> str:
        return format_sync_timestamp(
            self._ntp_last_sync_epoch,
            tz_offset_hours=self._ntp_tz_offset,
        )

    ntpLastSync = Property(str, _get_ntp_last_sync, notify=ntpSyncStateChanged)

    def _get_ntp_syncing(self) -> bool:
        return self._ntp_syncing

    ntpSyncing = Property(bool, _get_ntp_syncing, notify=ntpSyncStateChanged)

    def _get_ntp_timezones(self) -> list[dict[str, Any]]:
        loc = self._i18n.locale
        return [
            {"offset": offset, "label": format_tz_option(offset, loc)}
            for offset in TIMEZONE_OFFSETS
        ]

    ntpTimezones = Property("QVariantList", _get_ntp_timezones, notify=stringsChanged)

    # ---------- 系统与日志属性 ----------
    def _get_auto_start(self) -> bool:
        return self._auto_start

    autoStart = Property(bool, _get_auto_start, notify=systemSettingsChanged)

    def _get_disable_logs(self) -> bool:
        return self._disable_logs

    disableLogs = Property(bool, _get_disable_logs, notify=systemSettingsChanged)

    def _get_safe_mode(self) -> bool:
        return self._safe_mode

    safeMode = Property(bool, _get_safe_mode, notify=systemSettingsChanged)

    def _get_safe_plugin_loading(self) -> bool:
        return self._safe_plugin_loading

    safePluginLoading = Property(bool, _get_safe_plugin_loading, notify=systemSettingsChanged)

    # ---------- 外观（抽屉透明度、配色与背景图） ----------
    def _get_drawer_opacity(self) -> float:
        return self._drawer_opacity

    drawerOpacity = Property(float, _get_drawer_opacity, notify=appearanceChanged)

    def _get_drawer_color_preset(self) -> str:
        return self._drawer_color_preset

    drawerColorPreset = Property(str, _get_drawer_color_preset, notify=appearanceChanged)

    def _get_drawer_custom_color(self) -> str:
        return self._drawer_custom_color

    drawerCustomColor = Property(str, _get_drawer_custom_color, notify=appearanceChanged)

    def _get_effective_drawer_base_color(self) -> str:
        return resolve_drawer_base_color(self._drawer_color_preset, self._drawer_custom_color)

    effectiveDrawerBaseColor = Property(str, _get_effective_drawer_base_color, notify=appearanceChanged)

    def _get_drawer_color_presets(self) -> list[dict[str, str]]:
        return [dict(item) for item in DRAWER_COLOR_PRESETS]

    drawerColorPresets = Property("QVariantList", _get_drawer_color_presets, constant=True)

    # ---------- 关于与更新属性 ----------
    githubIconUrl = Property(str, lambda self: github_icon_url(), constant=True)
    githubRepoUrl = Property(str, lambda self: GITHUB_REPO_URL, constant=True)
    githubIssuesUrl = Property(str, lambda self: GITHUB_ISSUES_URL, constant=True)
    bilibiliUrl = Property(str, lambda self: BILIBILI_URL, constant=True)
    appVersion = Property(str, lambda self: self._app_version, constant=True)
    buildCommit = Property(str, lambda self: self._build_commit, constant=True)
    def _get_runtime_summary(self) -> str:
        if self._runtime_summary is None:
            self._runtime_summary = read_runtime_summary()
        return self._runtime_summary

    def _get_license_text(self) -> str:
        if self._license_text is None:
            self._license_text = read_license_text()
        return self._license_text

    runtimeSummary = Property(str, _get_runtime_summary, constant=True)
    licenseText = Property(str, _get_license_text, constant=True)
    thirdPartyProjects = Property("QVariantList", lambda self: list(self._third_party_projects), constant=True)

    autoCheckUpdates = Property(bool, lambda self: self._auto_check_updates, notify=updateStateChanged)
    checkingUpdates = Property(bool, lambda self: self._checking_updates, notify=updateStateChanged)
    updateAvailable = Property(bool, lambda self: self._update_available, notify=updateStateChanged)
    latestVersionLabel = Property(str, lambda self: self._latest_version_label, notify=updateStateChanged)
    updateReleaseUrl = Property(str, lambda self: self._update_release_url, notify=updateStateChanged)
    updateStatusText = Property(str, lambda self: self._update_status_text, notify=updateStateChanged)

    def _get_dirty(self) -> bool:
        return self._dirty

    dirty = Property(bool, _get_dirty, notify=dirtyChanged)

    def _get_third_party_plugins(self) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        seen: set[str] = set()
        for card in self._cards:
            if card.get("source") != PluginSource.THIRD_PARTY.value:
                continue
            cid = card["id"]
            seen.add(cid)
            container = self._containers.get(cid)
            manifest = container.manifest if container is not None else None
            meta = self._third_party_catalog.get(cid, {})
            result.append(
                {
                    "id": cid,
                    "name": manifest.name if manifest is not None else meta.get("name", card.get("title", cid)),
                    "version": manifest.version if manifest is not None else meta.get("version", ""),
                    "description": manifest.description if manifest is not None else meta.get("description", ""),
                    "enabled": cid not in self._disabled_plugins,
                    "hasSettings": cid in self._settings_views,
                    "hidden": bool(card.get("hidden", False)),
                    "folded": bool(card.get("folded", False)),
                    "autoCollapse": bool(card.get("autoCollapse", False)),
                }
            )
        for cid in sorted(self._third_party_catalog.keys()):
            if cid in seen:
                continue
            meta = self._third_party_catalog[cid]
            result.append(
                {
                    "id": cid,
                    "name": meta.get("name") or cid,
                    "version": meta.get("version") or "",
                    "description": meta.get("description") or "",
                    "enabled": cid not in self._disabled_plugins,
                    "hasSettings": False,
                    "hidden": False,
                    "folded": False,
                    "autoCollapse": False,
                }
            )
        return result

    thirdPartyPlugins = Property("QVariantList", _get_third_party_plugins, notify=pluginsChanged)

    def _get_plugin_tombstones(self) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        for key, entry in sorted(self._layout_tombstones.items()):
            if entry.source is not PluginSource.THIRD_PARTY:
                continue
            items.append(
                {
                    "key": key,
                    "pluginId": entry.plugin_id,
                    "reason": entry.reason.value,
                    "detail": entry.detail,
                }
            )
        return items

    pluginTombstones = Property("QVariantList", _get_plugin_tombstones, notify=pluginsChanged)

    # ---------- 字体应用 ----------
    def _apply_effective_font(self) -> None:
        chosen = apply_app_font(
            self._app,
            locale=self._i18n.locale,
            user_font=self._app_font,
            loaded_families=self._loaded_fonts,
        )
        if not chosen:
            chosen = self._app_font or preferred_harmony_family(
                self._i18n.locale, self._loaded_fonts
            )
        if chosen != self._effective_font:
            self._effective_font = chosen
            self.fontChanged.emit()

    # ---------- NTP 校时调度 ----------
    def _update_ntp_timer(self) -> None:
        if self._time_source == "ntp" and self._ntp_auto_sync:
            interval_sec = self._ntp_interval_min * 60
            self._ntp_wake_guard = WakeGuard(expected_interval_sec=interval_sec)
            self._ntp_timer.start(interval_sec * 1000)
        else:
            self._ntp_timer.stop()

    def _on_ntp_timer(self) -> None:
        if self._time_source != "ntp" or self._ntp_syncing:
            return
        guard = getattr(self, "_ntp_wake_guard", None)
        stagger = guard.check_stagger_ms("ntp_sync") if guard is not None else 0
        if stagger > 0:
            QTimer.singleShot(stagger, lambda: self._start_ntp_sync(notify_toast=False))
        else:
            self._start_ntp_sync(notify_toast=False)

    def _start_ntp_sync(self, *, notify_toast: bool) -> None:
        if self._ntp_syncing:
            return
        self._ntp_syncing = True
        self.ntpSyncStateChanged.emit()
        server = self._ntp_server or DEFAULT_NTP_SERVER

        def _worker() -> None:
            result = query_ntp_offset(server, timeout=3.0)
            self._ntpResultReady.emit((result, notify_toast))

        thread = threading.Thread(target=_worker, name="deskdrawer-ntp", daemon=True)
        thread.start()

    def _handle_ntp_result(self, payload: object) -> None:
        result, notify_toast = payload  # type: ignore[misc]
        assert isinstance(result, NtpSyncResult)
        self._ntp_syncing = False
        if result.ok:
            self._ntp_offset_sec = result.offset_sec
            self._ntp_last_sync_epoch = result.synced_at_utc
            self._event_bus.emit("time_source_changed", {"source": self._time_source})
            if notify_toast:
                self.ntpSyncFinished.emit(True, self._i18n.tr("settings.time.syncSuccess"))
        else:
            logger.warning("NTP 校时失败 (%s): %s", result.server, result.error)
            if notify_toast:
                self.ntpSyncFinished.emit(False, self._i18n.tr("settings.time.syncFailed"))
        self.ntpSyncStateChanged.emit()

    # ---------- 独立子包扫描与挂载 ----------
    def _attach_bridge(self, bridge: Any) -> None:
        if isinstance(bridge, QObject) and bridge.parent() is None:
            bridge.setParent(self)
        draft_signal = getattr(bridge, "draftChanged", None)
        if draft_signal is not None and hasattr(draft_signal, "connect"):
            try:
                draft_signal.connect(self._refresh_dirty)
            except Exception:
                pass

    def _mount_discovered_plugins(self, loaded_layout: LayoutState | None = None) -> None:
        if self._host is None:
            return
        official_ids = {card_id for card_id, *_rest in _DEFAULT_CARDS}
        scan = self._host.scan()
        self._host.register_locales(self._i18n, scan)
        mounted_third_party_ids: set[str] = set()
        mount_tombstones: list[TombstoneEntry] = []

        auto_disabled_any = False
        for discovered in scan.plugins:
            cid = discovered.manifest.id
            source = discovered.manifest.source
            if source is PluginSource.THIRD_PARTY:
                self._third_party_catalog[cid] = {
                    "id": cid,
                    "name": discovered.manifest.name or cid,
                    "version": discovered.manifest.version or "",
                    "description": discovered.manifest.description or "",
                }
                if cid in self._disabled_plugins:
                    logger.info("第三方插件 %s 已禁用，跳过挂载", cid)
                    continue
            if cid in self._containers:
                continue
            ctx = HostContextImpl(
                plugin_id=cid,
                source=source,
                roots=self._host.roots,
                locale_manager=self._i18n,
                event_bus=self._event_bus,
                now_provider=self.current_time,
            )
            container = PluginContainer(plugin=discovered.plugin, context=ctx)
            content_view = container.mount_content()
            if not isinstance(content_view, DrawerView):
                if source is PluginSource.THIRD_PARTY:
                    fault_msg = (
                        container.last_fault.message
                        if container.last_fault is not None
                        else str(content_view)
                    )
                    logger.warning("第三方插件 %s 挂载失败，不生成卡片: %s", cid, fault_msg)
                    if self._safe_plugin_loading:
                        self._disabled_plugins.add(cid)
                        auto_disabled_any = True
                        logger.warning("安全加载插件已自动禁用出错插件: %s", cid)
                    mount_tombstones.append(
                        TombstoneEntry(
                            plugin_id=cid,
                            source=PluginSource.THIRD_PARTY,
                            reason=TombstoneReason.LOAD_ERROR,
                            detail=f"挂载失败: {fault_msg}",
                        )
                    )
                else:
                    logger.warning("模块 %s 挂载失败，保留占位展示: %s", cid, content_view)
                continue

            self._containers[cid] = container
            self._content_views[cid] = content_view
            self._attach_bridge(content_view.bridge)

            settings_view = container.create_settings_content()
            if isinstance(settings_view, DrawerView):
                self._settings_views[cid] = settings_view
                if settings_view.bridge is not content_view.bridge:
                    self._attach_bridge(settings_view.bridge)

            raw_override = self._loaded_size_overrides.get(cid)
            min_h, target_h, max_h = container.effective_height_range(raw_override)
            card = self._find(cid)
            if card is not None:
                card["minHeight"] = min_h
                card["maxHeight"] = max_h
                card["height"] = target_h
            elif source is PluginSource.THIRD_PARTY:
                self._cards.append(
                    {
                        "id": cid,
                        "title": discovered.manifest.name or cid,
                        "source": source.value,
                        "height": target_h,
                        "minHeight": min_h,
                        "maxHeight": max_h,
                        "folded": False,
                        "hidden": False,
                        **_default_behavior(),
                    }
                )
            if source is PluginSource.THIRD_PARTY:
                mounted_third_party_ids.add(cid)

        # 第三方卡片注册完毕后重新应用持久化布局，确保 slot_order / hidden_slots / size_overrides / drawer_behaviors 生效
        if loaded_layout is not None:
            self._apply_layout(loaded_layout)

        self._reconcile_tombstones(
            scan_tombstones=list(scan.tombstones.values()),
            mount_tombstones=mount_tombstones,
            mounted_third_party_ids=mounted_third_party_ids,
            official_ids=official_ids,
            loaded_layout=loaded_layout,
        )
        if auto_disabled_any:
            self._persist_disabled_plugins()

    def _persist_disabled_plugins(self) -> None:
        """将当前禁用插件列表即时写回 settings.json，避免重启后再次加载出错插件。"""
        if self._host is None:
            return
        try:
            persisted = dict(self._host.load_settings())
            persisted["disabled_plugins"] = sorted(self._disabled_plugins)
            self._host.save_settings(persisted, source=SaveSource.MIGRATION, immediate=True)
            self._host_settings["disabled_plugins"] = sorted(self._disabled_plugins)
            self._disk_fingerprints["settings.json"] = file_fingerprint(self._host.settings_path)
        except Exception:
            pass

    def _reconcile_tombstones(
        self,
        *,
        scan_tombstones: list[TombstoneEntry],
        mount_tombstones: list[TombstoneEntry],
        mounted_third_party_ids: set[str],
        official_ids: set[str],
        loaded_layout: LayoutState | None,
    ) -> None:
        """合并扫描/挂载期墓碑、清除已修复第三方插件的旧墓碑，并在有变更时安全落盘。"""
        before = dict(self._layout_tombstones)

        # 1. 已修复并成功挂载的第三方插件：清除它自己的旧墓碑（仅 third_party 来源）
        if mounted_third_party_ids:
            for key, entry in list(self._layout_tombstones.items()):
                if (
                    entry.source is PluginSource.THIRD_PARTY
                    and entry.plugin_id in mounted_third_party_ids
                ):
                    self._layout_tombstones.pop(key, None)

        # 2. 合并本次扫描与挂载产生的墓碑；第三方与官方 ID 冲突时使用独立命名空间键，绝不覆盖官方记录
        for entry in [*scan_tombstones, *mount_tombstones]:
            if entry.source is PluginSource.THIRD_PARTY:
                existing = self._layout_tombstones.get(entry.plugin_id)
                if entry.plugin_id in official_ids or (
                    existing is not None and existing.source is PluginSource.OFFICIAL
                ):
                    key = f"{PluginSource.THIRD_PARTY.value}:{entry.plugin_id}"
                else:
                    key = entry.plugin_id
                self._layout_tombstones[key] = entry
            elif entry.plugin_id not in self._containers:
                self._layout_tombstones[entry.plugin_id] = entry

        if self._layout_tombstones == before or self._host is None:
            return

        # 3. 将墓碑变更原子写回 layout.json（保留磁盘上原有布局字段，异常不阻断启动）
        try:
            base = loaded_layout if loaded_layout is not None else self._build_layout()
            persisted = LayoutState(
                schema_version=base.schema_version,
                slot_order=list(base.slot_order),
                hidden_slots=list(base.hidden_slots),
                drawer_anchor=base.drawer_anchor,
                size_overrides=dict(base.size_overrides),
                tombstones=dict(self._layout_tombstones),
                drawer_behaviors=dict(base.drawer_behaviors),
            )
            result = self._host.save_layout(
                persisted, source=SaveSource.MIGRATION, immediate=True
            )
            if not result.ok:
                logger.warning("墓碑写回 layout.json 失败: %s", result.message)
        except Exception as exc:
            logger.warning("墓碑写回 layout.json 异常: %s", exc)

    # ---------- 持久化快照 ----------
    def _module_drafts_snapshot(self) -> dict[str, dict[str, Any]]:
        drafts: dict[str, dict[str, Any]] = {}
        for cid, container in self._containers.items():
            draft = container.collect_settings_draft()
            if draft is not None:
                drafts[cid] = draft
        return drafts

    def _snapshot(self) -> dict[str, Any]:
        return {
            "settings": {
                "theme": self._theme,
                "language": self._i18n.requested,
                "app_font": self._app_font,
                "banner_overflow_mode": self._banner_overflow_mode,
                "time_source": self._time_source,
                "ntp_server": self._ntp_server,
                "ntp_auto_sync": self._ntp_auto_sync,
                "ntp_interval_min": self._ntp_interval_min,
                "ntp_tz_offset": self._ntp_tz_offset,
                "auto_start": self._auto_start,
                "disable_logs": self._disable_logs,
                "safe_mode": self._safe_mode,
                "safe_plugin_loading": self._safe_plugin_loading,
                "drawer_opacity": self._drawer_opacity,
                "drawer_color_preset": self._drawer_color_preset,
                "drawer_custom_color": self._drawer_custom_color,
                "drawer_backgrounds": dict(self._drawer_backgrounds),
                "z_order_mode": self._z_order_mode,
                "target_screen": self._target_screen,
                "update_channel": self._update_channel,
                "auto_check_updates": self._auto_check_updates,
            },
            "layout": {
                "slot_order": [card["id"] for card in self._cards],
                "hidden_slots": [card["id"] for card in self._cards if card["hidden"]],
                "drawer_anchor": self._dock_anchor,
                "size_overrides": {card["id"]: card["height"] for card in self._cards},
                "drawer_behaviors": {
                    card["id"]: {key: card[key] for key in _BEHAVIOR_KEYS} for card in self._cards
                },
            },
            "modules": self._module_drafts_snapshot(),
        }

    def _refresh_dirty(self) -> None:
        dirty = self._snapshot() != self._saved_snapshot
        if dirty != self._dirty:
            self._dirty = dirty
            self.dirtyChanged.emit()

    def _emit_cards(self) -> None:
        self.cardsChanged.emit()

    def _emit_all_changed(self) -> None:
        self.stringsChanged.emit()
        self._emit_cards()
        self.dockChanged.emit()
        self.themeChanged.emit()
        self.fontChanged.emit()
        self.bannerOverflowModeChanged.emit()
        self.timeSettingsChanged.emit()
        self.ntpSyncStateChanged.emit()
        self.systemSettingsChanged.emit()
        self.appearanceChanged.emit()
        self.zOrderChanged.emit()
        self.screenSettingsChanged.emit()
        self._event_bus.emit("language_changed", {"locale": self._i18n.locale})
        self._event_bus.emit("time_source_changed", {"source": self._time_source})
        self._refresh_dirty()

    # ---------- 从持久层/快照恢复 ----------
    def _apply_settings_dict(self, settings: dict[str, Any]) -> None:
        theme = settings.get("theme", "auto")
        self._theme = theme if theme in _THEMES else "auto"
        language = settings.get("language", "auto")
        self._i18n.set_language(language if isinstance(language, str) else "auto")
        app_font = settings.get("app_font", "")
        self._app_font = app_font.strip() if isinstance(app_font, str) else ""
        overflow = settings.get("banner_overflow_mode", "wrap")
        self._banner_overflow_mode = overflow if overflow in _BANNER_OVERFLOW_MODES else "wrap"

        time_source = settings.get("time_source", "local")
        self._time_source = time_source if time_source in _TIME_SOURCES else "local"
        ntp_server = settings.get("ntp_server", DEFAULT_NTP_SERVER)
        self._ntp_server = (
            ntp_server.strip() if isinstance(ntp_server, str) and ntp_server.strip() else DEFAULT_NTP_SERVER
        )
        self._ntp_auto_sync = bool(settings.get("ntp_auto_sync", False))
        self._ntp_interval_min = _clamp_ntp_interval(settings.get("ntp_interval_min", 60))
        self._ntp_tz_offset = clamp_tz_offset(settings.get("ntp_tz_offset", DEFAULT_TZ_OFFSET))

        if "auto_start" in settings:
            self._auto_start = bool(settings.get("auto_start"))
        else:
            self._auto_start = is_autostart_enabled()
        self._disable_logs = bool(settings.get("disable_logs", False))
        self._safe_mode = bool(settings.get("safe_mode", False))
        self._safe_plugin_loading = bool(settings.get("safe_plugin_loading", True))
        self._drawer_opacity = clamp_drawer_opacity(settings.get("drawer_opacity", DEFAULT_DRAWER_OPACITY))
        self._drawer_color_preset = normalize_color_preset(settings.get("drawer_color_preset", "default"))
        self._drawer_custom_color = normalize_hex_color(
            settings.get("drawer_custom_color", DEFAULT_CUSTOM_COLOR)
        )
        raw_bgs = settings.get("drawer_backgrounds", {})
        if isinstance(raw_bgs, dict):
            self._drawer_backgrounds = {
                str(k).strip(): str(v).strip()
                for k, v in raw_bgs.items()
                if isinstance(k, str) and k.strip() and isinstance(v, str) and v.strip()
            }
        else:
            self._drawer_backgrounds = {}
        raw_disabled = settings.get("disabled_plugins", [])
        if isinstance(raw_disabled, list):
            self._disabled_plugins = {
                str(item).strip() for item in raw_disabled if isinstance(item, str) and item.strip()
            }
        else:
            self._disabled_plugins = set()
        self._z_order_mode = "background"
        raw_screen = settings.get("target_screen", "")
        self._target_screen = raw_screen.strip() if isinstance(raw_screen, str) else ""
        ch = str(settings.get("update_channel", "release")).strip().lower()
        self._update_channel = "main" if ch == "main" else "release"
        self._auto_check_updates = bool(settings.get("auto_check_updates", False))
        apply_safe_mode(
            self._safe_mode,
            cache_root=self._host.roots.cache_root if self._host is not None else None,
        )
        self._apply_effective_font()
        self._update_ntp_timer()

    def _load_from_host(self) -> LayoutState | None:
        if self._host is None:
            return None
        settings = self._host.load_settings()
        self._host_settings = dict(settings)
        self._apply_settings_dict(settings)
        layout = self._host.load_layout()
        self._layout_tombstones = dict(layout.tombstones)
        self._loaded_size_overrides = {
            str(k): int(v) for k, v in layout.size_overrides.items()
        }
        self._apply_layout(layout)
        return layout

    def _apply_layout(self, layout: LayoutState) -> None:
        by_id = {card["id"]: card for card in self._cards}
        preferred = {card_id: pref for card_id, _title, pref, _min_h, _max_h in _DEFAULT_CARDS}
        ordered: list[dict[str, Any]] = []
        seen: set[str] = set()
        for card_id in layout.slot_order:
            if card_id in by_id and card_id not in seen:
                ordered.append(by_id[card_id])
                seen.add(card_id)
        for card in self._cards:
            if card["id"] not in seen:
                ordered.append(card)
                seen.add(card["id"])
        self._cards = ordered

        hidden = set(layout.hidden_slots)
        for card in self._cards:
            card_id = card["id"]
            card["hidden"] = card_id in hidden
            card["folded"] = False
            height_override = layout.size_overrides.get(card_id)
            container = self._containers.get(card_id)
            if container is not None:
                min_h, target_h, max_h = container.effective_height_range(
                    int(height_override) if height_override is not None else None
                )
                card["minHeight"] = min_h
                card["maxHeight"] = max_h
                card["height"] = target_h
            elif height_override is None:
                card["height"] = preferred.get(card_id, card["height"])
            else:
                card["height"] = max(
                    card["minHeight"], min(card["maxHeight"], int(height_override))
                )
            behavior = layout.drawer_behaviors.get(card_id)
            if behavior is None:
                card.update(_default_behavior())
            else:
                card["autoCollapse"] = bool(behavior.auto_collapse)
                card["collapseDelay"] = _clamp_behavior("collapseDelay", behavior.collapse_delay_ms)
                card["allowSwipe"] = bool(behavior.allow_swipe)
                card["swipeThreshold"] = _clamp_behavior(
                    "swipeThreshold", behavior.swipe_threshold_px
                )
                card["touchDeadzone"] = _clamp_behavior(
                    "touchDeadzone", behavior.touch_deadzone_px
                )
        self._dock_anchor = "top" if layout.drawer_anchor == "top" else "bottom"

    def _apply_snapshot(self, snapshot: dict[str, Any]) -> None:
        self._apply_settings_dict(snapshot.get("settings", {}))
        layout_data = snapshot.get("layout", {})
        behaviors: dict[str, DrawerBehaviorConfig] = {}
        for card_id, raw in (layout_data.get("drawer_behaviors") or {}).items():
            if not isinstance(raw, dict):
                continue
            behaviors[card_id] = DrawerBehaviorConfig(
                auto_collapse=bool(raw.get("autoCollapse", False)),
                collapse_delay_ms=_clamp_behavior("collapseDelay", raw.get("collapseDelay", 800)),
                allow_swipe=bool(raw.get("allowSwipe", True)),
                swipe_threshold_px=_clamp_behavior(
                    "swipeThreshold", raw.get("swipeThreshold", 48)
                ),
                touch_deadzone_px=_clamp_behavior("touchDeadzone", raw.get("touchDeadzone", 12)),
            )
        layout = LayoutState(
            schema_version=1,
            slot_order=list(layout_data.get("slot_order") or []),
            hidden_slots=list(layout_data.get("hidden_slots") or []),
            drawer_anchor="top" if layout_data.get("drawer_anchor") == "top" else "bottom",
            size_overrides={
                str(key): int(value)
                for key, value in (layout_data.get("size_overrides") or {}).items()
            },
            tombstones=dict(self._layout_tombstones),
            drawer_behaviors=behaviors,
        )
        self._apply_layout(layout)

    def _build_layout(self) -> LayoutState:
        return LayoutState(
            schema_version=1,
            slot_order=[card["id"] for card in self._cards],
            hidden_slots=[card["id"] for card in self._cards if card["hidden"]],
            drawer_anchor=self._dock_anchor,
            size_overrides={card["id"]: card["height"] for card in self._cards},
            tombstones=dict(self._layout_tombstones),
            drawer_behaviors={
                card["id"]: DrawerBehaviorConfig(
                    auto_collapse=bool(card["autoCollapse"]),
                    collapse_delay_ms=int(card["collapseDelay"]),
                    allow_swipe=bool(card["allowSwipe"]),
                    swipe_threshold_px=int(card["swipeThreshold"]),
                    touch_deadzone_px=int(card["touchDeadzone"]),
                )
                for card in self._cards
            },
        )

    # ---------- 内部辅助 ----------
    def _find(self, card_id: str) -> dict[str, Any] | None:
        for card in self._cards:
            if card["id"] == card_id:
                return card
        return None

    # ---------- 暴露给 QML 的槽 ----------
    @Slot(str, bool)
    def setFolded(self, card_id: str, folded: bool) -> None:
        card = self._find(card_id)
        if card is None or card["folded"] == bool(folded):
            return
        card["folded"] = bool(folded)
        self.foldChanged.emit(card_id, bool(folded))

    @Slot()
    def foldAll(self) -> None:
        visible = [card for card in self._cards if not card["hidden"]]
        if not any(not card["folded"] for card in visible):
            return
        changed: list[str] = []
        for card in visible:
            if not card["folded"]:
                card["folded"] = True
                changed.append(card["id"])
        for card_id in changed:
            self.foldChanged.emit(card_id, True)

    @Slot()
    def expandAll(self) -> None:
        if not any(card["folded"] for card in self._cards):
            return
        changed: list[str] = []
        for card in self._cards:
            if card["folded"]:
                card["folded"] = False
                changed.append(card["id"])
        for card_id in changed:
            self.foldChanged.emit(card_id, False)

    def _persist_size_override(self, card_id: str, height: int) -> None:
        """将单个抽屉的高度即时原子落盘，确保正常重启或意外退出后尺寸完全保持。"""
        self._loaded_size_overrides[card_id] = height
        if isinstance(self._saved_snapshot.get("layout"), dict):
            saved_sizes = self._saved_snapshot["layout"].get("size_overrides")
            if isinstance(saved_sizes, dict):
                saved_sizes[card_id] = height
        if self._host is None:
            return
        try:
            persisted = self._host.load_layout()
            if not persisted.slot_order:
                persisted.slot_order = [card["id"] for card in self._cards]
            persisted.size_overrides[card_id] = height
            result = self._host.save_layout(
                persisted, source=SaveSource.DRAWER_QUICK, immediate=True
            )
            if not result.ok:
                logger.warning("即时保存抽屉高度失败 (%s=%d): %s", card_id, height, result.message)
            else:
                self._disk_fingerprints["layout.json"] = file_fingerprint(self._host.layout_path)
        except Exception as exc:
            logger.warning("即时保存抽屉高度异常 (%s=%d): %s", card_id, height, exc)

    @Slot(str, int)
    def setCardHeight(self, card_id: str, height: int) -> None:
        card = self._find(card_id)
        if card is None:
            return
        clamped = max(card["minHeight"], min(card["maxHeight"], int(height)))
        changed = card["height"] != clamped
        card["height"] = clamped
        if changed or self._loaded_size_overrides.get(card_id) != clamped:
            self._persist_size_override(card_id, clamped)
        if changed:
            self.cardHeightChanged.emit(card_id, clamped)
            self._refresh_dirty()

    @Slot(str, int)
    def moveBy(self, card_id: str, delta: int) -> None:
        visible_ids = [card["id"] for card in self._cards if not card["hidden"]]
        if card_id not in visible_ids:
            return
        index = visible_ids.index(card_id)
        target_index = index + int(delta)
        if target_index < 0 or target_index >= len(visible_ids):
            return
        target_id = visible_ids[target_index]
        from_index = next(i for i, card in enumerate(self._cards) if card["id"] == card_id)
        target_pos = next(i for i, card in enumerate(self._cards) if card["id"] == target_id)
        card = self._cards.pop(from_index)
        self._cards.insert(target_pos, card)
        self._emit_cards()
        self._refresh_dirty()

    @Slot(str, str, "QVariant")
    def setBehavior(self, card_id: str, key: str, value: Any) -> None:
        card = self._find(card_id)
        if card is None:
            return
        if key in ("autoCollapse", "allowSwipe"):
            new_val: Any = bool(value)
        elif key in _BEHAVIOR_LIMITS:
            new_val = _clamp_behavior(key, value)
        else:
            return
        if card.get(key) == new_val:
            return
        card[key] = new_val
        self.cardBehaviorChanged.emit(card_id, key, new_val)
        self._refresh_dirty()

    @Slot(str, bool)
    def setHidden(self, card_id: str, hidden: bool) -> None:
        card = self._find(card_id)
        if card is None or card["hidden"] == bool(hidden):
            return
        card["hidden"] = bool(hidden)
        self._emit_cards()
        self._refresh_dirty()

    @Slot(str)
    def setDockAnchor(self, anchor: str) -> None:
        value = "bottom" if anchor == "bottom" else "top"
        if value == self._dock_anchor:
            return
        self._dock_anchor = value
        self.dockChanged.emit()
        self._refresh_dirty()

    @Slot(str)
    def setZOrderMode(self, mode: str) -> None:
        """切换窗口层级策略（background / normal / top），立即作用于当前会话。"""
        value = normalize_z_order_mode(mode).value
        if value == self._z_order_mode:
            return
        self._z_order_mode = value
        self.zOrderChanged.emit()
        self._refresh_dirty()

    @Slot(str)
    def setTargetScreen(self, screen_key: str) -> None:
        """切换抽屉所在显示器（空串表示主显示器），立即重算贴边。"""
        value = str(screen_key or "").strip()
        if value == self._target_screen:
            return
        self._target_screen = value
        self.screenSettingsChanged.emit()
        self._refresh_dirty()

    @Slot()
    def refreshAvailableScreens(self) -> None:
        """显示器热拔插或 DPI 变化时刷新总控屏幕选项列表。"""
        self.screenSettingsChanged.emit()

    @Slot(str)
    def setLanguage(self, language: str) -> None:
        """切换界面语言（auto / zh_CN / zh_TW / ja_JP / en_US）；词条与已挂载模块同步刷新。"""
        if language not in _LANGUAGES:
            return
        if self._i18n.set_language(language):
            self._apply_effective_font()
            self.stringsChanged.emit()
            self._emit_cards()
            self._event_bus.emit("language_changed", {"locale": self._i18n.locale})
            self._refresh_dirty()

    @Slot(str)
    def setTheme(self, theme: str) -> None:
        """切换主题（auto / light / dark），立即广播给窗口。"""
        if theme not in _THEMES or theme == self._theme:
            return
        self._theme = theme
        self.themeChanged.emit()
        self._event_bus.emit("theme_changed", {"theme": self._theme, "dark": self.darkTheme})
        self._refresh_dirty()

    @Slot(str)
    def setAppFont(self, family: str) -> None:
        """切换全局字体（空串表示使用内置 HarmonyOS Sans）。"""
        value = (family or "").strip()
        if value == self._app_font:
            return
        self._app_font = value
        self._apply_effective_font()
        self.fontChanged.emit()
        self._refresh_dirty()

    @Slot(str)
    def setBannerOverflowMode(self, mode: str) -> None:
        """保留旧版兼容接口（实际标语模块已支持单条独立配置）。"""
        value = "scroll" if mode == "scroll" else "wrap"
        if value == self._banner_overflow_mode:
            return
        self._banner_overflow_mode = value
        self.bannerOverflowModeChanged.emit()
        self._refresh_dirty()

    # ---------- 时间来源与 NTP 槽 ----------
    @Slot(str)
    def setTimeSource(self, source: str) -> None:
        value = "ntp" if source == "ntp" else "local"
        if value == self._time_source:
            return
        self._time_source = value
        self._update_ntp_timer()
        self.timeSettingsChanged.emit()
        self._event_bus.emit("time_source_changed", {"source": value})
        self._refresh_dirty()
        if value == "ntp" and self._ntp_last_sync_epoch <= 0:
            self.syncNtpNow()

    @Slot(str)
    def setNtpServer(self, server: str) -> None:
        value = (server or "").strip() or DEFAULT_NTP_SERVER
        if value == self._ntp_server:
            return
        self._ntp_server = value
        self.timeSettingsChanged.emit()
        self._refresh_dirty()

    @Slot(bool)
    def setNtpAutoSync(self, enabled: bool) -> None:
        value = bool(enabled)
        if value == self._ntp_auto_sync:
            return
        self._ntp_auto_sync = value
        self._update_ntp_timer()
        self.timeSettingsChanged.emit()
        self._refresh_dirty()

    @Slot(int)
    def setNtpIntervalMin(self, minutes: int) -> None:
        value = _clamp_ntp_interval(minutes)
        if value == self._ntp_interval_min:
            return
        self._ntp_interval_min = value
        self._update_ntp_timer()
        self.timeSettingsChanged.emit()
        self._refresh_dirty()

    @Slot(int)
    def setNtpTzOffset(self, offset_hours: int) -> None:
        value = clamp_tz_offset(offset_hours)
        if value == self._ntp_tz_offset:
            return
        self._ntp_tz_offset = value
        self.timeSettingsChanged.emit()
        self.ntpSyncStateChanged.emit()
        self._event_bus.emit("time_source_changed", {"source": self._time_source})
        self._refresh_dirty()

    @Slot()
    def syncNtpNow(self) -> None:
        """立即异步向当前 NTP 服务器同步偏移，并在完成后通过信号弹出 Toast。"""
        self._start_ntp_sync(notify_toast=True)

    # ---------- 系统与日志槽 ----------
    @Slot(bool)
    def setAutoStart(self, enabled: bool) -> None:
        value = bool(enabled)
        if value == self._auto_start:
            return
        self._auto_start = value
        self.systemSettingsChanged.emit()
        self._refresh_dirty()

    @Slot(bool)
    def setDisableLogs(self, disabled: bool) -> None:
        value = bool(disabled)
        if value == self._disable_logs:
            return
        self._disable_logs = value
        self.systemSettingsChanged.emit()
        self._refresh_dirty()

    @Slot(bool)
    def setSafeMode(self, enabled: bool) -> None:
        value = bool(enabled)
        if value == self._safe_mode:
            return
        self._safe_mode = value
        apply_safe_mode(
            self._safe_mode,
            cache_root=self._host.roots.cache_root if self._host is not None else None,
        )
        self.systemSettingsChanged.emit()
        self._refresh_dirty()

    @Slot(bool)
    def setSafePluginLoading(self, enabled: bool) -> None:
        value = bool(enabled)
        if value == self._safe_plugin_loading:
            return
        self._safe_plugin_loading = value
        self.systemSettingsChanged.emit()
        self._refresh_dirty()

    # ---------- 外观（透明度、颜色预设/自定义与抽屉背景图裁剪） ----------
    @Slot(float)
    def setDrawerOpacity(self, opacity: float) -> None:
        value = clamp_drawer_opacity(opacity)
        if abs(value - self._drawer_opacity) < 1e-6:
            return
        self._drawer_opacity = value
        self.appearanceChanged.emit()
        self._refresh_dirty()

    @Slot(str)
    def setDrawerColorPreset(self, preset: str) -> None:
        value = normalize_color_preset(preset)
        if value == self._drawer_color_preset:
            return
        self._drawer_color_preset = value
        self.appearanceChanged.emit()
        self._refresh_dirty()

    @Slot(str)
    def setDrawerCustomColor(self, hex_color: str) -> None:
        value = normalize_hex_color(hex_color, fallback=self._drawer_custom_color)
        changed = (value != self._drawer_custom_color) or (self._drawer_color_preset != "custom")
        if not changed:
            return
        self._drawer_custom_color = value
        self._drawer_color_preset = "custom"
        self.appearanceChanged.emit()
        self._refresh_dirty()

    def _backgrounds_dir(self) -> Path | None:
        if self._host is None:
            return None
        return self._host.roots.data_root / "backgrounds"

    @Slot(str, result=str)
    def cardBackgroundUrl(self, card_id: str) -> str:
        """返回指定抽屉已设置的背景图 file:// URL（带版本查询参数防 QML 缓存）；无图时返回空串。"""
        cid = str(card_id or "").strip()
        filename = self._drawer_backgrounds.get(cid, "")
        bg_dir = self._backgrounds_dir()
        if not filename or bg_dir is None:
            return ""
        target = (bg_dir / Path(filename).name).resolve()
        if not target.is_file():
            return ""
        ver = self._bg_versions.get(cid, 0)
        url = QUrl.fromLocalFile(str(target)).toString()
        return f"{url}?v={ver}" if ver else url

    @Slot(str, result=str)
    def localFileToUrl(self, path_str: str) -> str:
        clean = str(path_str or "").strip()
        if not clean:
            return ""
        return QUrl.fromLocalFile(str(Path(clean).resolve())).toString()

    @Slot(result=str)
    def pickBackgroundImageFile(self) -> str:
        """弹出文件选择对话框选取抽屉背景图（支持 PNG / JPG / JPEG / WEBP / BMP）。"""
        try:
            from PySide6.QtWidgets import QFileDialog

            chosen, _ = QFileDialog.getOpenFileName(
                None,
                self._i18n.tr("settings.appearance.pickBgTitle"),
                "",
                "Images (*.png *.jpg *.jpeg *.webp *.bmp);;All Files (*.*)",
            )
            return str(chosen or "")
        except Exception:
            return ""

    @Slot(str, str, float, float, float, float, result=bool)
    def applyDrawerBackgroundCrop(
        self,
        card_id: str,
        source_path: str,
        norm_x: float,
        norm_y: float,
        norm_w: float,
        norm_h: float,
    ) -> bool:
        """按裁剪区域保存指定抽屉的背景图片至 data/backgrounds/<card_id>.png 并即时生效。"""
        bg_dir = self._backgrounds_dir()
        if bg_dir is None or self._host is None:
            return False
        try:
            safe_id = self._host.roots.validate_component_id(card_id)
        except ValueError:
            return False
        filename = f"{safe_id}.png"
        dest_path = bg_dir / filename
        ok, msg = crop_and_save_background(
            source_path,
            dest_path,
            norm_x=norm_x,
            norm_y=norm_y,
            norm_w=norm_w,
            norm_h=norm_h,
        )
        if not ok:
            logger.warning("保存抽屉 %s 背景图失败: %s", safe_id, msg)
            return False
        self._drawer_backgrounds[safe_id] = filename
        self._bg_versions[safe_id] = self._bg_versions.get(safe_id, 0) + 1
        self.appearanceChanged.emit()
        self.backgroundsChanged.emit()
        self._emit_cards()
        self._refresh_dirty()
        return True

    @Slot(str, result=bool)
    def clearDrawerBackground(self, card_id: str) -> bool:
        """清除指定抽屉的背景图片（移除配置映射并清理磁盘缓存文件）。"""
        cid = str(card_id or "").strip()
        if not cid or cid not in self._drawer_backgrounds:
            return False
        filename = self._drawer_backgrounds.pop(cid, "")
        bg_dir = self._backgrounds_dir()
        if filename and bg_dir is not None:
            target = bg_dir / Path(filename).name
            if target.is_file():
                try:
                    target.unlink()
                except OSError:
                    pass
        self._bg_versions[cid] = self._bg_versions.get(cid, 0) + 1
        self.appearanceChanged.emit()
        self.backgroundsChanged.emit()
        self._emit_cards()
        self._refresh_dirty()
        return True

    @Slot(result=bool)
    def openLogsFolder(self) -> bool:
        """在系统文件管理器中打开日志文件夹（目录不存在时自动创建）。"""
        if self._host is None:
            return False
        try:
            logs_dir = self._host.roots.logs_root
            logs_dir.mkdir(parents=True, exist_ok=True)
            return bool(QDesktopServices.openUrl(QUrl.fromLocalFile(str(logs_dir.resolve()))))
        except Exception as exc:
            logger.warning("打开日志文件夹失败: %s", exc)
            return False

    @Slot(result=int)
    def deleteLogs(self) -> int:
        """立即清理 logs 目录下的所有日志文件。"""
        if self._host is None:
            return 0
        return delete_logs(self._host.roots.logs_root, keep_disabled=self._disable_logs)

    # ---------- 关于与更新槽 ----------
    @Slot(bool)
    def setAutoCheckUpdates(self, enabled: bool) -> None:
        val = bool(enabled)
        if val == self._auto_check_updates:
            return
        self._auto_check_updates = val
        self.updateStateChanged.emit()
        self._refresh_dirty()

    def _start_update_check(self, *, manual: bool) -> None:
        if self._checking_updates:
            return
        self._checking_updates = True
        self.updateStateChanged.emit()
        ch = self._update_channel
        cur_ver = self._app_version
        cur_commit = self._build_commit

        def _worker() -> None:
            try:
                res = check_github_updates(
                    channel=ch,
                    current_version=cur_ver,
                    current_commit=cur_commit,
                    timeout=6.0,
                )
                self._updateResultReady.emit(res, manual)
            except Exception as exc:
                self._updateResultReady.emit({"ok": False, "error": str(exc)}, manual)

        threading.Thread(target=_worker, name="deskdrawer-update-check", daemon=True).start()

    def _handle_update_result(self, payload: object, manual: bool) -> None:
        self._checking_updates = False
        if isinstance(payload, dict) and payload.get("ok"):
            self._update_available = bool(payload.get("has_update", False))
            self._latest_version_label = str(payload.get("latest_label") or "")
            self._update_release_url = str(payload.get("url") or GITHUB_REPO_URL)
            if self._update_available:
                self._update_status_text = f"{self._i18n.tr('settings.about.newVersion')}: {self._latest_version_label}"
                self.updateStateChanged.emit()
                self.updateCheckFinished.emit(True, self._update_status_text)
            else:
                self._update_status_text = self._i18n.tr("settings.about.upToDate")
                self.updateStateChanged.emit()
                if manual:
                    self.updateCheckFinished.emit(True, self._update_status_text)
        else:
            self._update_status_text = self._i18n.tr("settings.about.checkFailed")
            self.updateStateChanged.emit()
            if manual:
                self.updateCheckFinished.emit(False, self._update_status_text)

    @Slot()
    def checkUpdatesNow(self) -> None:
        self._start_update_check(manual=True)

    @Slot(str)
    def openExternalUrl(self, url: str) -> None:
        clean = str(url or "").strip()
        if clean.startswith(("https://", "http://")):
            QDesktopServices.openUrl(QUrl(clean))

    # ---------- 模块视图查询 ----------
    @Slot(str, result=str)
    def cardContentUrl(self, card_id: str) -> str:
        """返回已挂载模块的内容 QML URL；未迁移模块返回空串走占位演示。"""
        view = self._content_views.get(card_id)
        if view is None:
            return ""
        return QUrl.fromLocalFile(str(view.qml_path.resolve())).toString()

    @Slot(str, result=QObject)
    def cardContentBridge(self, card_id: str) -> QObject | None:
        """返回已挂载模块的内容桥接对象（供 CardShell Loader 注入）。"""
        view = self._content_views.get(card_id)
        if view is None or not isinstance(view.bridge, QObject):
            return None
        return view.bridge

    @Slot(str, result=str)
    def cardSettingsUrl(self, card_id: str) -> str:
        """返回已挂载模块的总控设置页片段 QML URL；无自提供面板时返回空串。"""
        view = self._settings_views.get(card_id)
        if view is None:
            return ""
        return QUrl.fromLocalFile(str(view.qml_path.resolve())).toString()

    @Slot(str, result=QObject)
    def cardSettingsBridge(self, card_id: str) -> QObject | None:
        """返回已挂载模块的总控设置页桥接对象。"""
        view = self._settings_views.get(card_id)
        if view is None or not isinstance(view.bridge, QObject):
            return None
        return view.bridge

    # ---------- 外部文本编辑器与外部修改检测 ----------
    def _watched_config_paths(self) -> dict[str, Path]:
        if self._host is None:
            return {}
        watched: dict[str, Path] = {
            "settings.json": self._host.settings_path,
            "layout.json": self._host.layout_path,
        }
        data_root = self._host.roots.data_root
        for cid, container in self._containers.items():
            cfg_path = container.context.config_path
            try:
                rel = cfg_path.relative_to(data_root).as_posix()
            except ValueError:
                rel = f"{container.manifest.source.value}/{cid}/config.json"
            watched[rel] = cfg_path
        return watched

    def _capture_disk_fingerprints(self) -> None:
        self._disk_fingerprints = {
            rel: file_fingerprint(path) for rel, path in self._watched_config_paths().items()
        }

    @Slot(result="QVariantList")
    def checkExternalChanges(self) -> list[str]:
        """检测 settings.json、layout.json 与已挂载模块/插件 config.json 是否被外部修改。"""
        if self._host is None:
            return []
        changed: list[str] = []
        for rel, path in self._watched_config_paths().items():
            current = file_fingerprint(path)
            baseline = self._disk_fingerprints.get(rel)
            if current != baseline:
                changed.append(rel)
        changed.sort()
        if changed:
            self.externalChangesDetected.emit(changed, self._dirty)
        return changed

    @Slot(result=bool)
    def reloadFromDisk(self) -> bool:
        """用户确认后从磁盘重新加载全局、布局与所有已挂载模块/插件配置并刷新视图。"""
        if self._host is None:
            return False
        self._load_from_host()
        for container in self._containers.values():
            container.apply_settings(container.context.get_config())
        self._capture_disk_fingerprints()
        self._saved_snapshot = self._snapshot()
        if self._dirty:
            self._dirty = False
        self.dirtyChanged.emit()
        self._emit_all_changed()
        self._event_bus.emit("config_reloaded", {})
        return True

    @Slot(str, result=bool)
    def openConfigFile(self, target: str) -> bool:
        """用系统默认文本编辑器打开 data/ 内的配置文件（settings / layout / 组件 ID）。"""
        ok, message = self.open_config_file(target)
        self.configOpenFinished.emit(ok, message)
        return ok

    def open_config_file(self, target: str, *, opener: Any = None) -> tuple[bool, str]:
        """内部可注入 opener 的打开配置入口，便于单元测试校验路径与缺失处理。"""
        if self._host is None:
            return False, "当前为纯内存演示模式，无本地配置文件"
        clean = str(target or "").strip()
        source = PluginSource.OFFICIAL
        default_factory = None
        if clean == "settings":
            default_factory = default_settings_dict
        elif clean == "layout":
            default_factory = default_layout_dict
        else:
            container = self._containers.get(clean)
            if container is not None:
                source = container.manifest.source
                default_factory = dict
            else:
                card = self._find(clean)
                if card is None:
                    return False, f"未知配置目标: {clean}"
                if card.get("source") == PluginSource.THIRD_PARTY.value:
                    source = PluginSource.THIRD_PARTY
                default_factory = dict

        try:
            path = resolve_config_target(self._host.roots, clean, source=source)
        except ValueError as exc:
            return False, str(exc)

        ok, detail = open_config_in_editor(
            path,
            data_root=self._host.roots.data_root,
            default_factory=default_factory,
            opener=opener,
        )
        if ok:
            # 若刚自动创建了默认文件，更新基线指纹以免误报外部修改
            for rel, watched in self._watched_config_paths().items():
                if watched == path and self._disk_fingerprints.get(rel) is None:
                    self._disk_fingerprints[rel] = file_fingerprint(path)
        return ok, detail

    # ---------- 第三方插件管理（安装 / 热挂载 / 卸载 / 清理墓碑） ----------
    def _mount_single_third_party_plugin(self, plugin_id: str) -> bool:
        """热挂载新安装或更新后的第三方插件并立即注册为抽屉卡片。"""
        if self._host is None:
            return False
        # 若已挂载旧版本，先卸载并清理旧容器
        old_container = self._containers.pop(plugin_id, None)
        if old_container is not None:
            old_container.dispose()
        self._content_views.pop(plugin_id, None)
        self._settings_views.pop(plugin_id, None)

        scan = self._host.scan()
        self._host.register_locales(self._i18n, scan)
        discovered = next(
            (
                item
                for item in scan.plugins
                if item.manifest.id == plugin_id
                and item.manifest.source is PluginSource.THIRD_PARTY
            ),
            None,
        )
        if discovered is None:
            return False

        ctx = HostContextImpl(
            plugin_id=plugin_id,
            source=PluginSource.THIRD_PARTY,
            roots=self._host.roots,
            locale_manager=self._i18n,
            event_bus=self._event_bus,
            now_provider=self.current_time,
        )
        container = PluginContainer(plugin=discovered.plugin, context=ctx)
        content_view = container.mount_content()
        if not isinstance(content_view, DrawerView):
            container.dispose()
            return False

        self._third_party_catalog[plugin_id] = {
            "id": plugin_id,
            "name": discovered.manifest.name or plugin_id,
            "version": discovered.manifest.version or "",
            "description": discovered.manifest.description or "",
        }
        self._disabled_plugins.discard(plugin_id)
        self._containers[plugin_id] = container
        self._content_views[plugin_id] = content_view
        self._attach_bridge(content_view.bridge)

        settings_view = container.create_settings_content()
        if isinstance(settings_view, DrawerView):
            self._settings_views[plugin_id] = settings_view
            if settings_view.bridge is not content_view.bridge:
                self._attach_bridge(settings_view.bridge)

        raw_override = self._loaded_size_overrides.get(plugin_id)
        min_h, target_h, max_h = container.effective_height_range(raw_override)
        existing_card = self._find(plugin_id)
        if existing_card is not None:
            existing_card["title"] = discovered.manifest.name or plugin_id
            existing_card["minHeight"] = min_h
            existing_card["maxHeight"] = max_h
            existing_card["height"] = target_h
        else:
            self._cards.append(
                {
                    "id": plugin_id,
                    "title": discovered.manifest.name or plugin_id,
                    "source": PluginSource.THIRD_PARTY.value,
                    "height": target_h,
                    "minHeight": min_h,
                    "maxHeight": max_h,
                    "folded": False,
                    "hidden": False,
                    **_default_behavior(),
                }
            )

        # 清除该插件对应的旧墓碑
        tomb_changed = False
        for key, entry in list(self._layout_tombstones.items()):
            if entry.source is PluginSource.THIRD_PARTY and entry.plugin_id == plugin_id:
                self._layout_tombstones.pop(key, None)
                tomb_changed = True
        if tomb_changed:
            try:
                persisted = self._host.load_layout()
                persisted.tombstones = dict(self._layout_tombstones)
                self._host.save_layout(persisted, source=SaveSource.MIGRATION, immediate=True)
            except Exception:
                pass

        self._persist_disabled_plugins()
        self._capture_disk_fingerprints()
        self._saved_snapshot = self._snapshot()
        self._emit_cards()
        self.pluginsChanged.emit()
        return True

    @Slot(str, result=bool)
    def installPluginFromPath(self, path_str: str) -> bool:
        """从本地文件夹或 .zip 压缩包校验、安装并热挂载第三方插件。"""
        if self._host is None:
            self.pluginOperationFinished.emit(False, "当前为纯内存演示模式，无法安装插件")
            return False
        clean = str(path_str or "").strip()
        if not clean:
            return False
        official_ids = {card_id for card_id, *_rest in _DEFAULT_CARDS}
        res = validate_and_install_plugin(
            Path(clean),
            plugin_dir=self._host.third_party_plugin_dir,
            roots=self._host.roots,
            official_ids=official_ids,
        )
        if not res.ok:
            self.pluginOperationFinished.emit(False, res.message)
            return False

        mounted = self._mount_single_third_party_plugin(res.plugin_id)
        if not mounted:
            msg = f"插件已复制但热挂载失败，请重启 DeskDrawer 检查日志 ({res.plugin_id})"
            self.pluginOperationFinished.emit(False, msg)
            return False

        self.pluginOperationFinished.emit(True, res.message)
        return True

    @Slot(result=bool)
    def installPluginFromFolder(self) -> bool:
        """弹出文件夹选择对话框安装第三方插件。"""
        try:
            from PySide6.QtWidgets import QFileDialog

            chosen = QFileDialog.getExistingDirectory(
                None,
                self._i18n.tr("settings.plugins.pickFolderTitle"),
                "",
            )
            if not chosen:
                return False
            return self.installPluginFromPath(chosen)
        except Exception as exc:
            self.pluginOperationFinished.emit(False, f"打开文件夹选择框失败: {exc}")
            return False

    @Slot(result=bool)
    def installPluginFromArchive(self) -> bool:
        """弹出文件选择对话框从 .zip 压缩包安装第三方插件。"""
        try:
            from PySide6.QtWidgets import QFileDialog

            chosen, _ = QFileDialog.getOpenFileName(
                None,
                self._i18n.tr("settings.plugins.pickArchiveTitle"),
                "",
                "Plugin Archive (*.zip);;All Files (*.*)",
            )
            if not chosen:
                return False
            return self.installPluginFromPath(chosen)
        except Exception as exc:
            self.pluginOperationFinished.emit(False, f"打开压缩包选择框失败: {exc}")
            return False

    @Slot(str, bool, result=bool)
    def setThirdPartyPluginEnabled(self, plugin_id: str, enabled: bool) -> bool:
        """启用或禁用指定第三方插件（禁用仅卸载运行时卡片，保留 Plugin/<id>/ 与 data/plugins/ 配置）。"""
        if self._host is None:
            return False
        cid = str(plugin_id or "").strip()
        official_ids = {card_id for card_id, *_rest in _DEFAULT_CARDS}
        if not cid or cid in official_ids:
            self.pluginOperationFinished.emit(False, "官方内置模块不可在此禁用")
            return False

        want_enable = bool(enabled)
        if not want_enable:
            self._disabled_plugins.add(cid)
            container = self._containers.pop(cid, None)
            if container is not None:
                manifest = container.manifest
                self._third_party_catalog[cid] = {
                    "id": cid,
                    "name": manifest.name or cid,
                    "version": manifest.version or "",
                    "description": manifest.description or "",
                }
                container.dispose()
            self._content_views.pop(cid, None)
            self._settings_views.pop(cid, None)
            self._cards = [card for card in self._cards if card["id"] != cid]
            self._persist_disabled_plugins()
            self._capture_disk_fingerprints()
            self._saved_snapshot = self._snapshot()
            self._emit_cards()
            self.pluginsChanged.emit()
            name = self._third_party_catalog.get(cid, {}).get("name") or cid
            self.pluginOperationFinished.emit(True, f"已禁用插件「{name}」")
            return True

        # 启用插件并立即尝试热挂载；若启用时报错且开启了安全加载，则自动回退禁用
        self._disabled_plugins.discard(cid)
        mounted = self._mount_single_third_party_plugin(cid)
        if not mounted:
            if self._safe_plugin_loading:
                self._disabled_plugins.add(cid)
                self._persist_disabled_plugins()
                self.pluginsChanged.emit()
                self.pluginOperationFinished.emit(
                    False,
                    f"插件「{cid}」加载出错，已通过安全加载自动禁用",
                )
            else:
                self.pluginsChanged.emit()
                self.pluginOperationFinished.emit(False, f"启用插件「{cid}」失败，请检查日志")
            return False

        name = self._third_party_catalog.get(cid, {}).get("name") or cid
        self.pluginOperationFinished.emit(True, f"已启用插件「{name}」")
        return True

    @Slot(str, result=bool)
    def reloadThirdPartyPlugin(self, plugin_id: str) -> bool:
        """热重载指定第三方插件（清理旧模块缓存、重建容器与视图，无需重启主程序）。"""
        if self._host is None:
            return False
        cid = str(plugin_id or "").strip()
        official_ids = {card_id for card_id, *_rest in _DEFAULT_CARDS}
        if not cid or cid in official_ids:
            self.pluginOperationFinished.emit(False, "官方内置模块不支持热重载")
            return False

        # 清理该插件目录下已缓存的 Python 模块，确保修改后的代码被重新导入
        plugin_root = (self._host.third_party_plugin_dir / cid).resolve()
        for mod_name, mod_obj in list(sys.modules.items()):
            mod_file = getattr(mod_obj, "__file__", None)
            if not mod_file:
                continue
            try:
                if Path(mod_file).resolve().is_relative_to(plugin_root):
                    sys.modules.pop(mod_name, None)
            except OSError:
                continue

        container = self._containers.pop(cid, None)
        if container is not None:
            container.dispose()
        self._content_views.pop(cid, None)
        self._settings_views.pop(cid, None)

        mounted = self._mount_single_third_party_plugin(cid)
        if not mounted:
            self._cards = [card for card in self._cards if card["id"] != cid]
            if self._safe_plugin_loading:
                self._disabled_plugins.add(cid)
                self._persist_disabled_plugins()
            self._emit_cards()
            self.pluginsChanged.emit()
            msg = (
                f"热重载插件「{cid}」失败，已通过安全加载自动禁用"
                if self._safe_plugin_loading
                else f"热重载插件「{cid}」失败，请检查日志"
            )
            self.pluginOperationFinished.emit(False, msg)
            return False

        name = self._third_party_catalog.get(cid, {}).get("name") or cid
        self.pluginOperationFinished.emit(True, f"已热重载插件「{name}」")
        return True

    @Slot(str, result=bool)
    def uninstallThirdPartyPlugin(self, plugin_id: str) -> bool:
        """卸载第三方插件（停止容器、移除抽屉卡片、删除 Plugin/<id>/，保留 data/plugins 配置）。"""
        if self._host is None:
            return False
        cid = str(plugin_id or "").strip()
        official_ids = {card_id for card_id, *_rest in _DEFAULT_CARDS}
        if not cid or cid in official_ids:
            self.pluginOperationFinished.emit(False, "官方内置模块不可卸载")
            return False

        container = self._containers.pop(cid, None)
        if container is not None:
            container.dispose()
        self._content_views.pop(cid, None)
        self._settings_views.pop(cid, None)
        self._cards = [card for card in self._cards if card["id"] != cid]
        self._disabled_plugins.discard(cid)
        self._third_party_catalog.pop(cid, None)

        ok, msg = uninstall_plugin(
            cid,
            plugin_dir=self._host.third_party_plugin_dir,
            roots=self._host.roots,
        )
        self._persist_disabled_plugins()
        self._capture_disk_fingerprints()
        self._saved_snapshot = self._snapshot()
        self._emit_cards()
        self.pluginsChanged.emit()
        self.pluginOperationFinished.emit(ok, msg)
        return ok

    @Slot(str, result=bool)
    def clearPluginTombstone(self, key: str) -> bool:
        """清理指定的第三方插件墓碑记录并同步写回 layout.json。"""
        entry = self._layout_tombstones.get(key)
        if entry is None or entry.source is not PluginSource.THIRD_PARTY:
            return False
        self._layout_tombstones.pop(key, None)
        if self._host is not None:
            try:
                persisted = self._host.load_layout()
                persisted.tombstones = dict(self._layout_tombstones)
                self._host.save_layout(persisted, source=SaveSource.SETTINGS_HUB, immediate=True)
                self._disk_fingerprints["layout.json"] = file_fingerprint(self._host.layout_path)
            except Exception as exc:
                self.pluginOperationFinished.emit(False, f"清理墓碑失败: {exc}")
                return False
        self.pluginsChanged.emit()
        self.pluginOperationFinished.emit(True, f"已清理墓碑记录: {entry.plugin_id}")
        return True

    @Slot(result=bool)
    def openPluginDirectory(self) -> bool:
        """在系统文件管理器中打开 Plugin/ 目录。"""
        if self._host is None:
            return False
        try:
            plugin_dir = self._host.third_party_plugin_dir
            plugin_dir.mkdir(parents=True, exist_ok=True)
            import os
            import sys

            if sys.platform == "win32" and hasattr(os, "startfile"):
                os.startfile(str(plugin_dir))  # type: ignore[attr-defined]
                return True
            return bool(QDesktopServices.openUrl(QUrl.fromLocalFile(str(plugin_dir))))
        except Exception as exc:
            self.pluginOperationFinished.emit(False, f"打开插件目录失败: {exc}")
            return False

    # ---------- 显式保存 / 放弃 ----------
    def _do_commit_save(self, *, force_overwrite: bool = False) -> bool:
        if self._host is not None:
            if not force_overwrite:
                changed = self.checkExternalChanges()
                if changed:
                    self.externalSaveConflict.emit(changed)
                    return False
            layout_result = self._host.save_layout(self._build_layout())
            if not layout_result.ok:
                logger.error("layout.json 保存失败: %s", layout_result.message)
                return False
            settings = dict(self._host_settings)
            settings["schema_version"] = 1
            settings["theme"] = self._theme
            settings["language"] = self._i18n.requested
            settings["app_font"] = self._app_font
            settings["banner_overflow_mode"] = self._banner_overflow_mode
            settings["time_source"] = self._time_source
            settings["ntp_server"] = self._ntp_server
            settings["ntp_auto_sync"] = self._ntp_auto_sync
            settings["ntp_interval_min"] = self._ntp_interval_min
            settings["ntp_tz_offset"] = self._ntp_tz_offset
            settings["auto_start"] = self._auto_start
            settings["disable_logs"] = self._disable_logs
            settings["safe_mode"] = self._safe_mode
            settings["safe_plugin_loading"] = self._safe_plugin_loading
            settings["disabled_plugins"] = sorted(self._disabled_plugins)
            settings["drawer_opacity"] = self._drawer_opacity
            settings["drawer_color_preset"] = self._drawer_color_preset
            settings["drawer_custom_color"] = self._drawer_custom_color
            settings["drawer_backgrounds"] = dict(self._drawer_backgrounds)
            settings["z_order_mode"] = self._z_order_mode
            settings["target_screen"] = self._target_screen
            settings["update_channel"] = self._update_channel
            settings["auto_check_updates"] = self._auto_check_updates
            settings_result = self._host.save_settings(settings)
            if not settings_result.ok:
                logger.error("settings.json 保存失败: %s", settings_result.message)
                return False
            self._host_settings = settings
            set_autostart_enabled(self._auto_start)
            configure_logging(self._host.roots.logs_root, disabled=self._disable_logs)
            apply_safe_mode(self._safe_mode, cache_root=self._host.roots.cache_root)
            for cid, container in self._containers.items():
                draft = container.collect_settings_draft()
                if draft is None:
                    continue
                try:
                    container.context.save_config(draft, immediate=True)
                    container.apply_settings(draft)
                except Exception as exc:
                    logger.error("模块 %s 配置保存失败: %s", cid, exc)
                    return False
            self._capture_disk_fingerprints()
        self._loaded_size_overrides = {card["id"]: card["height"] for card in self._cards}
        self._saved_snapshot = self._snapshot()
        if self._dirty:
            self._dirty = False
            self.dirtyChanged.emit()
        self._event_bus.emit("config_saved", {})
        return True

    @Slot(result=bool)
    def commitSave(self) -> bool:
        """保存当前草稿；若检测到外部修改则拒绝静默覆盖并触发冲突提示。"""
        return self._do_commit_save(force_overwrite=False)

    @Slot(result=bool)
    def forceCommitSave(self) -> bool:
        """经用户二次明确确认后，用当前内存草稿覆盖磁盘外部修改。"""
        return self._do_commit_save(force_overwrite=True)

    @Slot()
    def revertToSaved(self) -> None:
        """放弃未保存草稿，恢复到最后一次成功加载/保存的状态。"""
        if self._host is not None:
            self._load_from_host()
            for container in self._containers.values():
                container.apply_settings(container.context.get_config())
            self._capture_disk_fingerprints()
        else:
            self._apply_snapshot(self._saved_snapshot)
            saved_modules = self._saved_snapshot.get("modules", {})
            for cid, container in self._containers.items():
                if cid in saved_modules:
                    container.apply_settings(saved_modules[cid])
        self._saved_snapshot = self._snapshot()
        if self._dirty:
            self._dirty = False
        self.dirtyChanged.emit()
        self._emit_all_changed()

    @Slot(str)
    def openSettings(self, card_id: str = "") -> None:
        """请求打开独立总控设置窗口，并可选定位到指定抽屉。"""
        self.settingsRequested.emit(card_id or "")

    def dispose(self) -> None:
        """退出时有序卸载并销毁所有已挂载组件容器，并释放文件日志句柄，避免残留定时器或文件锁。"""
        self._ntp_timer.stop()
        for container in list(self._containers.values()):
            container.dispose()
        self._containers.clear()
        self._content_views.clear()
        self._settings_views.clear()
        close_logging()


class DrawerWindow(QObject):
    """创建并持有右侧抽屉主窗口（RinUI/QML），负责多屏/DPI 贴边重算与 Z-order 层级驻留。"""

    WINDOW_WIDTH = 350
    WINDOW_MARGIN = 12

    def __init__(
        self,
        controller: DrawerUiController,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._controller = controller
        self._root = None
        self._resizing = False
        self._pending_shape: tuple[int, list[Any]] | None = None
        self._last_shape: tuple[int, list[Any]] | None = None
        self._watched_screen = None
        self._last_z_order_report = None
        screen = resolve_qscreen(controller.targetScreen)
        self._screen_area = screen.availableGeometry() if screen is not None else QRect()

        self._relayout_timer = QTimer(self)
        self._relayout_timer.setSingleShot(True)
        self._relayout_timer.setInterval(80)
        self._relayout_timer.timeout.connect(self._on_screen_metrics_settled)

        self._rinui = RinUIWindow(None)
        self._rinui.engine.addImportPath(str(_QML_DIR))
        context = self._rinui.engine.rootContext()
        context.setContextProperty("ctrl", controller)
        context.setContextProperty("host", self)
        self._rinui.load(str(_QML_DIR / "DrawerWindow.qml"))
        self._root = self._rinui.root_window
        icon = load_app_icon()
        if not icon.isNull() and self._root is not None:
            self._root.setIcon(icon)
        controller.dockChanged.connect(self._reapply_shape)
        controller.zOrderChanged.connect(self._apply_z_order)
        controller.screenSettingsChanged.connect(self._on_target_screen_changed)
        controller.themeChanged.connect(self._apply_theme)
        self._apply_theme()

        self._connect_app_screen_signals()
        self._place_on_screen()
        if self._pending_shape is not None:
            content_height, rects = self._pending_shape
            self._pending_shape = None
            self.updateShape(content_height, rects)
        if self._root is not None and hasattr(self._root, "activeChanged"):
            try:
                self._root.activeChanged.connect(self._on_root_active_changed)
            except Exception:
                pass
        QTimer.singleShot(80, self._apply_z_order)

    def _on_root_active_changed(self) -> None:
        if self._root is None:
            return
        if self._controller.zOrderMode == "background":
            try:
                if self._root.isActive():
                    QTimer.singleShot(0, self._apply_z_order)
            except Exception:
                pass

    @property
    def root(self):
        return self._root

    def _connect_app_screen_signals(self) -> None:
        app = QGuiApplication.instance()
        if app is None:
            return
        for sig_name in ("screenAdded", "screenRemoved", "primaryScreenChanged"):
            sig = getattr(app, sig_name, None)
            if sig is not None and hasattr(sig, "connect"):
                try:
                    sig.connect(self._on_system_screens_changed)
                except Exception:
                    pass

    def _bind_watched_screen(self, screen: Any) -> None:
        if screen is self._watched_screen:
            return
        if self._watched_screen is not None:
            for sig_name in (
                "availableGeometryChanged",
                "geometryChanged",
                "logicalDotsPerInchChanged",
                "physicalDotsPerInchChanged",
            ):
                sig = getattr(self._watched_screen, sig_name, None)
                if sig is not None and hasattr(sig, "disconnect"):
                    try:
                        sig.disconnect(self._schedule_screen_relayout)
                    except Exception:
                        pass
        self._watched_screen = screen
        if screen is not None:
            for sig_name in (
                "availableGeometryChanged",
                "geometryChanged",
                "logicalDotsPerInchChanged",
                "physicalDotsPerInchChanged",
            ):
                sig = getattr(screen, sig_name, None)
                if sig is not None and hasattr(sig, "connect"):
                    try:
                        sig.connect(self._schedule_screen_relayout)
                    except Exception:
                        pass

    def _on_system_screens_changed(self, *_args: Any) -> None:
        self._controller.refreshAvailableScreens()
        self._schedule_screen_relayout()

    def _on_target_screen_changed(self) -> None:
        self._schedule_screen_relayout()

    def _schedule_screen_relayout(self, *_args: Any) -> None:
        self._relayout_timer.start()

    def _on_screen_metrics_settled(self) -> None:
        self._place_on_screen()
        self._reapply_shape()
        self._apply_z_order()

    def _apply_z_order(self) -> None:
        if self._root is None:
            return
        report = apply_qt_window_z_order(self._root, self._controller.zOrderMode)
        self._last_z_order_report = report
        if report.degraded and report.reason not in ("", "non_win32_platform"):
            logger.info(
                "窗口层级降级生效: desired=%s effective=%s reason=%s",
                report.desired.value,
                report.effective.value,
                report.reason,
            )

    def _current_screen_area(self) -> QRect:
        screen = resolve_qscreen(self._controller.targetScreen)
        if screen is None and self._root is not None:
            screen = self._root.screen()
        if screen is None:
            screen = QGuiApplication.primaryScreen()
        self._bind_watched_screen(screen)
        if screen is not None:
            area = screen.availableGeometry()
            if not area.isEmpty():
                self._screen_area = area
            if self._root is not None and hasattr(self._root, "setScreen"):
                try:
                    if self._root.screen() is not screen:
                        self._root.setScreen(screen)
                except Exception:
                    pass
        return self._screen_area

    def _place_on_screen(self) -> QRect:
        area = self._current_screen_area()
        if area.isEmpty() or self._root is None:
            return area
        desc = describe_qscreen(self._watched_screen)
        if desc is not None:
            x, y, width, height = compute_drawer_geometry(desc, window_width=self.WINDOW_WIDTH)
        else:
            width = min(self.WINDOW_WIDTH, max(1, area.width()))
            height = area.height()
            x = area.x() + area.width() - width
            y = area.y()
        if self._root.width() != width:
            self._root.setWidth(width)
        if self._root.height() != height:
            self._root.setHeight(height)
        if self._root.x() != x:
            self._root.setX(x)
        if self._root.y() != y:
            self._root.setY(y)
        return area

    def _reapply_shape(self) -> None:
        if self._last_shape is not None:
            self.updateShape(*self._last_shape)

    @Slot(bool)
    def setResizing(self, resizing: bool) -> None:
        """拖拽调高期间放开整条右侧窗口 mask，避免卡片增高瞬间被旧 mask 裁切。"""
        self._resizing = bool(resizing)
        if self._root is None:
            return
        area = self._place_on_screen()
        if area.isEmpty():
            return
        width = self._root.width() if self._root.width() > 0 else self.WINDOW_WIDTH
        if self._resizing:
            self._root.setMask(QRegion(0, 0, width, area.height()))
        elif self._last_shape is not None:
            self.updateShape(*self._last_shape)

    @Slot(int, "QVariantList")
    def updateShape(self, content_height: int, rects: list[Any]) -> None:
        """固定右侧满高无边框容器，仅用 mask 精确暴露可见卡片与收起标签区域。"""
        if self._root is None:
            self._pending_shape = (int(content_height), list(rects))
            return

        area = self._place_on_screen()
        if area.isEmpty():
            return

        self._last_shape = (int(content_height), list(rects))
        width = self._root.width() if self._root.width() > 0 else self.WINDOW_WIDTH
        height = area.height()
        window_rect = QRegion(0, 0, width, height)

        if self._resizing:
            self._root.setMask(window_rect)
            return

        mask = QRegion()
        for rect in rects:
            try:
                rx, ry, rw, rh = (int(round(float(value))) for value in list(rect)[:4])
            except (TypeError, ValueError):
                continue
            if rw > 0 and rh > 0:
                mask = mask.united(QRegion(rx, ry, rw, rh))
        if mask.isEmpty():
            mask = window_rect
        else:
            mask = mask.intersected(window_rect)
            if mask.isEmpty():
                mask = window_rect
        self._root.setMask(mask)

    @property
    def qml_engine(self):
        return self._rinui.engine

    def _apply_theme(self) -> None:
        try:
            from RinUI import Theme

            self._rinui.setTheme(Theme.Dark if self._controller.darkTheme else Theme.Light)
        except Exception:
            pass

    def release(self) -> None:
        self._relayout_timer.stop()
        self._bind_watched_screen(None)
        self._rinui.release()
