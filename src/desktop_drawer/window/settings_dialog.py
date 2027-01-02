"""DeskDrawer 独立总控设置窗口（按需懒创建、关闭即彻底销毁并记忆窗口大小与位置）。"""

from __future__ import annotations

import gc
import json
import os
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, QTimer, Slot
from PySide6.QtGui import QGuiApplication, QWindow
from RinUI import RinUIWindow, Theme

from desktop_drawer.utils.assets import load_app_icon
from desktop_drawer.window.drawer_window import DrawerUiController

_QML_DIR = Path(__file__).resolve().parent / "qml"
_GEOMETRY_FILENAME = "settings_window_geometry.json"
MIN_SETTINGS_WIDTH = 640
MIN_SETTINGS_HEIGHT = 480


def load_settings_geometry(state_path: Path | None) -> dict[str, Any] | None:
    """从缓存文件读取上次总控窗口大小与位置；不存在或损坏时返回 None。"""
    if state_path is None or not state_path.is_file():
        return None
    try:
        raw = json.loads(state_path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return None
        w = int(raw["width"])
        h = int(raw["height"])
        x = int(raw["x"])
        y = int(raw["y"])
        if w <= 0 or h <= 0:
            return None
        return {
            "x": x,
            "y": y,
            "width": w,
            "height": h,
            "maximized": bool(raw.get("maximized", False)),
        }
    except Exception:
        return None


def save_settings_geometry(state_path: Path | None, geometry: dict[str, Any]) -> bool:
    """原子保存总控窗口大小与位置到缓存文件（不触碰用户设置脏状态）。"""
    if state_path is None:
        return False
    try:
        state_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "x": int(geometry["x"]),
            "y": int(geometry["y"]),
            "width": int(geometry["width"]),
            "height": int(geometry["height"]),
            "maximized": bool(geometry.get("maximized", False)),
        }
        tmp = state_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, state_path)
        return True
    except Exception:
        return False


def clamp_settings_geometry(
    saved: dict[str, Any] | None,
    screen_rect: tuple[int, int, int, int],
) -> tuple[int, int, int, int, bool]:
    """将已保存的窗口几何安全裁剪到当前可用屏幕范围内，防止换屏/改分辨率后跑出屏幕。"""
    sx, sy, sw, sh = screen_rect
    default_w = min(900, max(600, sw - 24))
    default_h = min(920, max(500, sh - 24))
    if not saved:
        return sx + 12, sy + 12, default_w, default_h, False

    min_w = min(MIN_SETTINGS_WIDTH, max(320, sw))
    min_h = min(MIN_SETTINGS_HEIGHT, max(240, sh))
    w = max(min_w, min(sw, int(saved.get("width", default_w))))
    h = max(min_h, min(sh, int(saved.get("height", default_h))))
    x = max(sx, min(sx + max(0, sw - w), int(saved.get("x", sx + 12))))
    y = max(sy, min(sy + max(0, sh - h), int(saved.get("y", sy + 12))))
    maximized = bool(saved.get("maximized", False))
    return x, y, w, h, maximized


class SettingsDialog(QObject):
    """承载 SettingsWindow.qml 的独立窗口：打开时按需创建独立 QML 引擎，关闭后记忆大小并彻底销毁不驻留后台。"""

    def __init__(self, controller: DrawerUiController, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._controller = controller
        self._rinui: RinUIWindow | None = None
        self._root = None
        self._last_geometry: dict[str, Any] | None = load_settings_geometry(self._state_path())
        self._destroy_timer = QTimer(self)
        self._destroy_timer.setSingleShot(True)
        self._destroy_timer.setInterval(150)
        self._destroy_timer.timeout.connect(self._destroy_window)
        controller.themeChanged.connect(self._apply_theme)

    def _state_path(self) -> Path | None:
        host = getattr(self._controller, "_host", None)
        roots = getattr(host, "roots", None)
        cache_root = getattr(roots, "cache_root", None)
        if cache_root is None:
            return None
        return Path(cache_root) / _GEOMETRY_FILENAME

    def _capture_geometry(self) -> None:
        """记录当前窗口的宽高、位置与最大化状态，写入缓存供下次打开恢复。"""
        if self._root is None:
            return
        try:
            vis = self._root.visibility()
            is_maximized = vis == QWindow.Visibility.Maximized
        except Exception:
            is_maximized = False

        try:
            w = int(self._root.width())
            h = int(self._root.height())
            x = int(self._root.x())
            y = int(self._root.y())
        except Exception:
            return

        if w <= 0 or h <= 0:
            return

        if is_maximized and self._last_geometry is not None:
            # 最大化关闭时保留上一次正常态的宽高与坐标，并标记 maximized=True
            geom = dict(self._last_geometry)
            geom["maximized"] = True
        else:
            geom = {
                "x": x,
                "y": y,
                "width": w,
                "height": h,
                "maximized": is_maximized,
            }
        self._last_geometry = geom
        save_settings_geometry(self._state_path(), geom)

    def _ensure_window(self) -> None:
        if self._rinui is not None and self._root is not None:
            return
        # 使用独立私有 QML 引擎（shared_engine=False），关闭窗口调用 release() 时会连同组件缓存与引擎一并彻底回收
        self._rinui = RinUIWindow(None, shared_engine=False)
        self._rinui.engine.addImportPath(str(_QML_DIR))
        self._rinui.engine.rootContext().setContextProperty("ctrl", self._controller)
        self._rinui.engine.rootContext().setContextProperty("settingsHost", self)
        self._rinui.load(str(_QML_DIR / "SettingsWindow.qml"))
        self._root = self._rinui.root_window
        icon = load_app_icon()
        if not icon.isNull() and self._root is not None:
            self._root.setIcon(icon)
        self._place_on_screen()
        self._apply_theme()

    @Slot()
    def scheduleDestroy(self) -> None:
        """总控关闭后先保存窗口大小，再延迟 150ms 彻底销毁窗口与私有 QML 引擎（避开当前 QML JS 调用栈）。"""
        self._capture_geometry()
        if self._rinui is not None:
            self._destroy_timer.start()

    def _destroy_window(self) -> None:
        if self._rinui is None:
            return
        if self._root is not None:
            try:
                if self._root.isVisible():
                    return
            except Exception:
                pass
        self._capture_geometry()
        rinui = self._rinui
        self._rinui = None
        self._root = None
        try:
            rinui.release()
        except Exception:
            pass
        try:
            gc.collect()
        except Exception:
            pass

    @Slot(bool)
    def reclaimMemory(self, full: bool = False) -> None:
        """回收总控切页残留的 QML JS 对象；窗口关闭态直接触发彻底销毁。"""
        if self._rinui is None:
            return
        if full and self._root is not None:
            try:
                if not self._root.isVisible():
                    self._destroy_window()
                    return
            except Exception:
                pass
        engine = getattr(self._rinui, "engine", None)
        if engine is not None:
            try:
                engine.collectGarbage()
            except Exception:
                pass
            if full:
                try:
                    engine.trimComponentCache()
                except Exception:
                    pass
        if full and self._root is not None:
            try:
                if not self._root.isVisible():
                    self._root.releaseResources()
            except Exception:
                pass
        try:
            gc.collect()
        except Exception:
            pass

    @property
    def qml_engine(self):
        return self._rinui.engine if self._rinui is not None else None

    @property
    def is_alive(self) -> bool:
        return self._rinui is not None and self._root is not None

    def _apply_theme(self) -> None:
        if self._rinui is None:
            return
        try:
            self._rinui.setTheme(Theme.Dark if self._controller.darkTheme else Theme.Light)
        except Exception:
            pass

    def _place_on_screen(self) -> bool:
        if self._root is None:
            return False
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return False
        area = screen.availableGeometry()
        x, y, width, height, maximized = clamp_settings_geometry(
            self._last_geometry,
            (area.x(), area.y(), area.width(), area.height()),
        )
        self._root.setWidth(width)
        self._root.setHeight(height)
        self._root.setX(x)
        self._root.setY(y)
        return maximized

    def show_for(self, card_id: str = "") -> None:
        self._destroy_timer.stop()
        was_alive = self.is_alive
        self._ensure_window()
        if self._root is None:
            return
        self._root.setProperty("initialCardId", card_id or "")
        self._root.setVisible(True)
        restore_max = (not was_alive) and bool((self._last_geometry or {}).get("maximized", False))
        try:
            if restore_max:
                self._root.showMaximized()
            else:
                self._root.showNormal()
            self._root.raise_()
        except Exception:
            pass
        self._root.requestActivate()

    def hide(self) -> None:
        self._capture_geometry()
        if self._root is not None:
            try:
                self._root.setVisible(False)
            except Exception:
                pass
        self.scheduleDestroy()

    def release(self) -> None:
        self._destroy_timer.stop()
        self._capture_geometry()
        if self._root is not None:
            try:
                self._root.setVisible(False)
            except Exception:
                pass
        self._destroy_window()
