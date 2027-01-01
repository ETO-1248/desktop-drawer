"""启动器模块 QML 桥接对象（LauncherBridge）。

支持：
- 桌面/资源管理器拖拽固定（自动在用户数据目录下管理快捷方式）
- 原文件图标提取（QFileIconProvider）+ 自定义图片 / .ico 图标替换 + 重命名
- 单击打开 / 双击打开切换
- 手机文件夹式长按拖拽排序与移除（桌面卡片与总控模拟器共享）
"""

from __future__ import annotations

import hashlib
from pathlib import Path
import sys
from typing import Any
import uuid

from PySide6.QtCore import Property, QFileInfo, QObject, QUrl, Signal, Slot
from PySide6.QtGui import QIcon, QImage, QPixmap
from PySide6.QtWidgets import QFileDialog, QFileIconProvider

from desktop_drawer.contracts.plugin import HostContext

from .linux_desktop import (
    find_desktop_file_for_executable,
    find_icon_path,
    parse_desktop_entry,
)
from .model import (
    VALID_OPEN_TRIGGERS,
    cleanup_managed_shortcut,
    launch_target,
    localized_default_items,
    normalize_launcher_config,
    parse_url_shortcut_icon,
    pin_dropped_path,
    resolve_icon_source_path,
    resolve_modern_win_app_aumid,
    resolve_windows_shortcut,
    validate_target,
)

_IMAGE_ICON_EXTS = frozenset({".ico", ".png", ".jpg", ".jpeg", ".bmp", ".webp"})
_RESOURCE_ICON_EXTS = frozenset({".exe", ".dll", ".ico", ".icl", ".cpl", ".scr"})


def _linux_desktop_pixmap(desktop_path: Path) -> QPixmap:
    """从 Linux .desktop 的 Icon= 字段取图标（主题名或绝对路径）。"""
    entry = parse_desktop_entry(desktop_path)
    if entry is None or not entry.icon:
        return QPixmap()
    icon = QIcon.fromTheme(entry.icon)
    if icon.isNull():
        icon_file = find_icon_path(entry.icon)
        if icon_file is not None:
            icon = QIcon(str(icon_file))
    if icon.isNull():
        return QPixmap()
    return icon.pixmap(64, 64)


def _linux_icon_pixmap(src_path: str) -> QPixmap:
    """Linux 下为 .desktop / 可执行文件解析图标，其余文件返回空让 Qt 图标提供器处理。"""
    path = Path(src_path)
    if not path.is_file():
        return QPixmap()
    if path.suffix.lower() == ".desktop":
        return _linux_desktop_pixmap(path)
    try:
        desktop = find_desktop_file_for_executable(str(path))
    except Exception:
        desktop = None
    if desktop is not None:
        return _linux_desktop_pixmap(desktop)
    return QPixmap()


def _hbitmap_to_qpixmap(hbitmap: int) -> QPixmap:
    """将 32 位 Win32 HBITMAP（如 IShellItemImageFactory 返回图）转为 QPixmap。"""
    if not hbitmap or sys.platform != "win32":
        return QPixmap()
    try:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        gdi32 = ctypes.windll.gdi32

        class BITMAP(ctypes.Structure):
            _fields_ = [
                ("bmType", wintypes.LONG),
                ("bmWidth", wintypes.LONG),
                ("bmHeight", wintypes.LONG),
                ("bmWidthBytes", wintypes.LONG),
                ("bmPlanes", wintypes.WORD),
                ("bmBitsPixel", wintypes.WORD),
                ("bmBits", ctypes.c_void_p),
            ]

        class BITMAPINFOHEADER(ctypes.Structure):
            _fields_ = [
                ("biSize", wintypes.DWORD),
                ("biWidth", wintypes.LONG),
                ("biHeight", wintypes.LONG),
                ("biPlanes", wintypes.WORD),
                ("biBitCount", wintypes.WORD),
                ("biCompression", wintypes.DWORD),
                ("biSizeImage", wintypes.DWORD),
                ("biXPelsPerMeter", wintypes.LONG),
                ("biYPelsPerMeter", wintypes.LONG),
                ("biClrUsed", wintypes.DWORD),
                ("biClrImportant", wintypes.DWORD),
            ]

        user32.GetDC.argtypes = [wintypes.HWND]
        user32.GetDC.restype = wintypes.HDC
        user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
        user32.ReleaseDC.restype = ctypes.c_int
        gdi32.GetObjectW.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p]
        gdi32.GetObjectW.restype = ctypes.c_int
        gdi32.GetDIBits.argtypes = [
            wintypes.HDC,
            wintypes.HBITMAP,
            wintypes.UINT,
            wintypes.UINT,
            ctypes.c_void_p,
            ctypes.c_void_p,
            wintypes.UINT,
        ]
        gdi32.GetDIBits.restype = ctypes.c_int

        bmp = BITMAP()
        if not gdi32.GetObjectW(wintypes.HBITMAP(hbitmap), ctypes.sizeof(BITMAP), ctypes.byref(bmp)):
            return QPixmap()
        width = int(bmp.bmWidth)
        height = abs(int(bmp.bmHeight))
        if width <= 0 or height <= 0:
            return QPixmap()

        bmi = BITMAPINFOHEADER()
        bmi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        bmi.biWidth = width
        bmi.biHeight = -height
        bmi.biPlanes = 1
        bmi.biBitCount = 32
        bmi.biCompression = 0  # BI_RGB

        buf_size = width * height * 4
        buf = (ctypes.c_ubyte * buf_size)()
        hdc = user32.GetDC(0)
        try:
            if not gdi32.GetDIBits(hdc, wintypes.HBITMAP(hbitmap), 0, height, buf, ctypes.byref(bmi), 0):
                return QPixmap()
        finally:
            user32.ReleaseDC(0, hdc)

        raw = bytearray(buf)
        if not any(raw[3::4]):
            for i in range(3, buf_size, 4):
                raw[i] = 255
        img = QImage(bytes(raw), width, height, width * 4, QImage.Format.Format_ARGB32).copy()
        return QPixmap.fromImage(img)
    except Exception:
        return QPixmap()


def _extract_win32_shell_item_pixmap(parsing_name: str, size: int = 64) -> QPixmap:
    """通过原生 COM IShellItemImageFactory::GetImage 提取 Windows 11 现代应用（shell:AppsFolder\\AUMID）高清图标。"""
    if sys.platform != "win32" or not parsing_name:
        return QPixmap()
    try:
        import ctypes
        from ctypes import wintypes

        class GUID(ctypes.Structure):
            _fields_ = [
                ("Data1", wintypes.DWORD),
                ("Data2", wintypes.WORD),
                ("Data3", wintypes.WORD),
                ("Data4", ctypes.c_ubyte * 8),
            ]

        ole32 = ctypes.windll.ole32
        shell32 = ctypes.windll.shell32
        gdi32 = ctypes.windll.gdi32

        ole32.CoInitializeEx.argtypes = [ctypes.c_void_p, wintypes.DWORD]
        ole32.CoInitializeEx.restype = ctypes.c_long
        ole32.CoUninitialize.argtypes = []
        ole32.CoUninitialize.restype = None
        shell32.SHCreateItemFromParsingName.argtypes = [
            wintypes.LPCWSTR,
            ctypes.c_void_p,
            ctypes.POINTER(GUID),
            ctypes.POINTER(ctypes.c_void_p),
        ]
        shell32.SHCreateItemFromParsingName.restype = ctypes.c_long
        gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
        gdi32.DeleteObject.restype = wintypes.BOOL

        # IID_IShellItemImageFactory = {bcc18b79-ba16-442f-80c4-8a59c30c463b}
        iid_factory = GUID(
            0xBCC18B79,
            0xBA16,
            0x442F,
            (ctypes.c_ubyte * 8)(0x80, 0xC4, 0x8A, 0x59, 0xC3, 0x0C, 0x46, 0x3B),
        )

        COINIT_APARTMENTTHREADED = 0x2
        hr_init = ole32.CoInitializeEx(None, COINIT_APARTMENTTHREADED)
        need_uninit = hr_init == 0
        factory_ptr = ctypes.c_void_p(0)
        try:
            hr = shell32.SHCreateItemFromParsingName(
                parsing_name, None, ctypes.byref(iid_factory), ctypes.byref(factory_ptr)
            )
            if hr != 0 or not factory_ptr.value:
                return QPixmap()

            # 读取 COM vtable：[2]=Release, [3]=GetImage(this, SIZE, flags, HBITMAP*)
            vtbl_ptr = ctypes.cast(factory_ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
            release_fn = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtbl_ptr[2])
            get_image_fn = ctypes.WINFUNCTYPE(
                ctypes.c_long,
                ctypes.c_void_p,
                wintypes.SIZE,
                ctypes.c_int,
                ctypes.POINTER(wintypes.HBITMAP),
            )(vtbl_ptr[3])

            try:
                sz = wintypes.SIZE(size, size)
                hbm = wintypes.HBITMAP(0)
                # 优先 SIIGBF_ICONONLY (0x04) 取无底板透明 Fluent 图标，失败再回退 SIIGBF_RESIZETOFIT (0x00)
                for flags in (0x04, 0x00):
                    hbm = wintypes.HBITMAP(0)
                    hr_img = get_image_fn(factory_ptr, sz, flags, ctypes.byref(hbm))
                    if hr_img == 0 and hbm.value:
                        try:
                            pix = _hbitmap_to_qpixmap(int(hbm.value))
                            if not pix.isNull():
                                return pix
                        finally:
                            gdi32.DeleteObject(hbm)
            finally:
                release_fn(factory_ptr)
        finally:
            if need_uninit:
                ole32.CoUninitialize()
    except Exception:
        pass
    return QPixmap()


def _hicon_to_qpixmap(hicon: int) -> QPixmap:
    """将 Win32 HICON 转为带完整透明通道的 QPixmap（64 位句柄安全）。"""
    if not hicon or sys.platform != "win32":
        return QPixmap()
    try:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        gdi32 = ctypes.windll.gdi32

        class ICONINFO(ctypes.Structure):
            _fields_ = [
                ("fIcon", wintypes.BOOL),
                ("xHotspot", wintypes.DWORD),
                ("yHotspot", wintypes.DWORD),
                ("hbmMask", wintypes.HBITMAP),
                ("hbmColor", wintypes.HBITMAP),
            ]

        class BITMAP(ctypes.Structure):
            _fields_ = [
                ("bmType", wintypes.LONG),
                ("bmWidth", wintypes.LONG),
                ("bmHeight", wintypes.LONG),
                ("bmWidthBytes", wintypes.LONG),
                ("bmPlanes", wintypes.WORD),
                ("bmBitsPixel", wintypes.WORD),
                ("bmBits", ctypes.c_void_p),
            ]

        class BITMAPINFOHEADER(ctypes.Structure):
            _fields_ = [
                ("biSize", wintypes.DWORD),
                ("biWidth", wintypes.LONG),
                ("biHeight", wintypes.LONG),
                ("biPlanes", wintypes.WORD),
                ("biBitCount", wintypes.WORD),
                ("biCompression", wintypes.DWORD),
                ("biSizeImage", wintypes.DWORD),
                ("biXPelsPerMeter", wintypes.LONG),
                ("biYPelsPerMeter", wintypes.LONG),
                ("biClrUsed", wintypes.DWORD),
                ("biClrImportant", wintypes.DWORD),
            ]

        user32.GetIconInfo.argtypes = [wintypes.HICON, ctypes.POINTER(ICONINFO)]
        user32.GetIconInfo.restype = wintypes.BOOL
        user32.GetDC.argtypes = [wintypes.HWND]
        user32.GetDC.restype = wintypes.HDC
        user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
        user32.ReleaseDC.restype = ctypes.c_int
        gdi32.GetObjectW.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p]
        gdi32.GetObjectW.restype = ctypes.c_int
        gdi32.GetDIBits.argtypes = [
            wintypes.HDC,
            wintypes.HBITMAP,
            wintypes.UINT,
            wintypes.UINT,
            ctypes.c_void_p,
            ctypes.c_void_p,
            wintypes.UINT,
        ]
        gdi32.GetDIBits.restype = ctypes.c_int
        gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
        gdi32.DeleteObject.restype = wintypes.BOOL

        info = ICONINFO()
        if not user32.GetIconInfo(wintypes.HICON(hicon), ctypes.byref(info)):
            return QPixmap()
        try:
            bmp = BITMAP()
            hbm = info.hbmColor or info.hbmMask
            if not hbm or not gdi32.GetObjectW(hbm, ctypes.sizeof(BITMAP), ctypes.byref(bmp)):
                return QPixmap()
            width = int(bmp.bmWidth)
            height = int(bmp.bmHeight if info.hbmColor else bmp.bmHeight // 2)
            if width <= 0 or height <= 0:
                return QPixmap()

            bmi = BITMAPINFOHEADER()
            bmi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
            bmi.biWidth = width
            bmi.biHeight = -height  # top-down 32bpp BGRA
            bmi.biPlanes = 1
            bmi.biBitCount = 32
            bmi.biCompression = 0  # BI_RGB

            buf_size = width * height * 4
            color_buf = (ctypes.c_ubyte * buf_size)()
            hdc = user32.GetDC(0)
            try:
                if not info.hbmColor:
                    return QPixmap()
                gdi32.GetDIBits(hdc, info.hbmColor, 0, height, color_buf, ctypes.byref(bmi), 0)
                raw = bytearray(color_buf)
                # 兼容旧式 32bpp 图标未写入 Alpha 通道的情况：从 hbmMask 补全不透明度
                if not any(raw[3::4]) and info.hbmMask:
                    mask_buf = (ctypes.c_ubyte * buf_size)()
                    gdi32.GetDIBits(hdc, info.hbmMask, 0, height, mask_buf, ctypes.byref(bmi), 0)
                    for i in range(0, buf_size, 4):
                        raw[i + 3] = 0 if mask_buf[i] else 255
            finally:
                user32.ReleaseDC(0, hdc)

            img = QImage(bytes(raw), width, height, width * 4, QImage.Format.Format_ARGB32).copy()
            return QPixmap.fromImage(img)
        finally:
            if info.hbmColor:
                gdi32.DeleteObject(info.hbmColor)
            if info.hbmMask:
                gdi32.DeleteObject(info.hbmMask)
    except Exception:
        return QPixmap()


def _extract_win32_resource_pixmap(file_path: str, icon_index: int = 0, size: int = 64) -> QPixmap:
    """用 PrivateExtractIconsW 从 .exe/.dll/.ico 提取高清无小箭头图标。"""
    if sys.platform != "win32" or not file_path:
        return QPixmap()
    try:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        user32.PrivateExtractIconsW.argtypes = [
            wintypes.LPCWSTR,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.POINTER(wintypes.HICON),
            ctypes.POINTER(wintypes.UINT),
            wintypes.UINT,
            wintypes.UINT,
        ]
        user32.PrivateExtractIconsW.restype = wintypes.UINT
        user32.DestroyIcon.argtypes = [wintypes.HICON]
        user32.DestroyIcon.restype = wintypes.BOOL

        hicon = wintypes.HICON(0)
        icon_id = wintypes.UINT(0)
        extracted = user32.PrivateExtractIconsW(
            file_path,
            int(icon_index),
            size,
            size,
            ctypes.byref(hicon),
            ctypes.byref(icon_id),
            1,
            0,
        )
        if extracted and hicon.value:
            try:
                return _hicon_to_qpixmap(int(hicon.value))
            finally:
                user32.DestroyIcon(hicon)
    except Exception:
        pass
    return QPixmap()


def _extract_win32_shell_pixmap_no_overlay(file_path: str) -> QPixmap:
    """用 SHGetFileInfoW 提取文件/文件夹/快捷方式图标，刻意不传 SHGFI_LINKOVERLAY 以去掉快捷方式小箭头。"""
    if sys.platform != "win32" or not file_path:
        return QPixmap()
    try:
        import ctypes
        from ctypes import wintypes

        class SHFILEINFOW(ctypes.Structure):
            _fields_ = [
                ("hIcon", wintypes.HICON),
                ("iIcon", ctypes.c_int),
                ("dwAttributes", wintypes.DWORD),
                ("szDisplayName", wintypes.WCHAR * 260),
                ("szTypeName", wintypes.WCHAR * 80),
            ]

        shell32 = ctypes.windll.shell32
        user32 = ctypes.windll.user32
        shell32.SHGetFileInfoW.argtypes = [
            wintypes.LPCWSTR,
            wintypes.DWORD,
            ctypes.POINTER(SHFILEINFOW),
            wintypes.UINT,
            wintypes.UINT,
        ]
        shell32.SHGetFileInfoW.restype = ctypes.c_size_t
        user32.DestroyIcon.argtypes = [wintypes.HICON]
        user32.DestroyIcon.restype = wintypes.BOOL

        SHGFI_ICON = 0x000000100
        SHGFI_LARGEICON = 0x000000000
        sfi = SHFILEINFOW()
        res = shell32.SHGetFileInfoW(
            file_path, 0, ctypes.byref(sfi), ctypes.sizeof(sfi), SHGFI_ICON | SHGFI_LARGEICON
        )
        if res and sfi.hIcon:
            try:
                return _hicon_to_qpixmap(int(sfi.hIcon))
            finally:
                user32.DestroyIcon(sfi.hIcon)
    except Exception:
        pass
    return QPixmap()


class LauncherBridge(QObject):
    """暴露给 launcher widget.qml 与 settings.qml 的状态桥。"""

    tilesChanged = Signal()
    itemsListChanged = Signal()
    configChanged = Signal()
    stringsChanged = Signal()
    draftChanged = Signal()

    def __init__(self, ctx: HostContext, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._ctx = ctx
        self._icon_provider = QFileIconProvider()
        self._icon_url_cache: dict[str, str] = {}
        self._config: dict[str, Any] = normalize_launcher_config(
            ctx.get_config(), default_items=self._localized_defaults()
        )
        self._strings: dict[str, str] = self._collect_strings()

    def _shortcuts_dir(self) -> Path:
        return self._ctx.config_path.parent / "shortcuts"

    def _localized_defaults(self) -> list[dict[str, str]]:
        return localized_default_items(self._ctx.tr)

    def _collect_strings(self) -> dict[str, str]:
        exporter = getattr(self._ctx, "export_strings", None)
        if callable(exporter):
            exported = exporter()
            if isinstance(exported, dict):
                return dict(exported)
        return {}

    def _extract_clean_pixmap(self, src_path: str) -> QPixmap:
        """提取不带快捷方式小箭头的干净图标：优先解析 .lnk/.url 真实目标与图标资源，避免 SHGFI_LINKOVERLAY。"""
        p = Path(src_path)
        suffix = p.suffix.lower()

        if sys.platform.startswith("linux"):
            pix = _linux_icon_pixmap(src_path)
            if not pix.isNull():
                return pix

        if sys.platform == "win32":
            stub_aumid = resolve_modern_win_app_aumid({"target": src_path})
            if stub_aumid:
                pix = _extract_win32_shell_item_pixmap(f"shell:AppsFolder\\{stub_aumid}", 64)
                if not pix.isNull():
                    return pix
            if suffix == ".lnk":
                target_path, icon_file, icon_index = resolve_windows_shortcut(src_path)
                if icon_file:
                    if Path(icon_file).suffix.lower() in _IMAGE_ICON_EXTS and icon_index == 0:
                        pix = QIcon(icon_file).pixmap(64, 64)
                        if not pix.isNull():
                            return pix
                    pix = _extract_win32_resource_pixmap(icon_file, icon_index, 64)
                    if not pix.isNull():
                        return pix
                if target_path:
                    return self._extract_clean_pixmap(target_path)
                # UWP / Store 快捷方式可能无文件 TargetPath：先走 IShellItemImageFactory，再回退 SHGetFileInfoW（无小箭头）
                pix = _extract_win32_shell_item_pixmap(src_path, 64)
                if not pix.isNull():
                    return pix
                pix = _extract_win32_shell_pixmap_no_overlay(src_path)
                if not pix.isNull():
                    return pix
            elif suffix == ".url":
                icon_file, icon_index = parse_url_shortcut_icon(src_path)
                if icon_file:
                    if Path(icon_file).suffix.lower() in _IMAGE_ICON_EXTS and icon_index == 0:
                        pix = QIcon(icon_file).pixmap(64, 64)
                        if not pix.isNull():
                            return pix
                    pix = _extract_win32_resource_pixmap(icon_file, icon_index, 64)
                    if not pix.isNull():
                        return pix
                pix = _extract_win32_shell_pixmap_no_overlay(src_path)
                if not pix.isNull():
                    return pix
            elif suffix in _RESOURCE_ICON_EXTS:
                pix = _extract_win32_resource_pixmap(src_path, 0, 64)
                if not pix.isNull():
                    return pix
            else:
                pix = _extract_win32_shell_pixmap_no_overlay(src_path)
                if not pix.isNull():
                    return pix

        icon = self._icon_provider.icon(QFileInfo(src_path))
        return icon.pixmap(64, 64)

    def _extract_icon_url(self, item: dict[str, Any]) -> str:
        """解析磁贴显示图标 URL：优先自定义图标 → Win11 现代系统应用原生图标 → 无小箭头原文件图标。"""
        override = str(item.get("icon_override") or "").strip()
        if override:
            p = Path(override)
            if p.is_file():
                try:
                    mtime = int(p.stat().st_mtime)
                except OSError:
                    mtime = 0
                cache_key = f"custom:{p}:{mtime}"
                if cache_key in self._icon_url_cache:
                    return self._icon_url_cache[cache_key]
                # .ico 文件先经 QIcon 栅格化为 64x64 PNG 缓存，避免部分 Qt 图像插件解码异常
                if p.suffix.lower() == ".ico":
                    digest = hashlib.md5(cache_key.encode("utf-8")).hexdigest()[:12]
                    out_png = self._ctx.cache_dir / f"ico_{digest}.png"
                    if not out_png.is_file():
                        pix = QIcon(str(p)).pixmap(64, 64)
                        if not pix.isNull():
                            pix.save(str(out_png), "PNG")
                    if out_png.is_file():
                        url = QUrl.fromLocalFile(str(out_png)).toString()
                        self._icon_url_cache[cache_key] = url
                        return url
                url = QUrl.fromLocalFile(str(p)).toString()
                self._icon_url_cache[cache_key] = url
                return url

        # 优先提取 Windows 11 现代内置应用图标（系统设置、计算器、记事本、画图、终端），避免落回 System32 旧版 stub 图标
        aumid = resolve_modern_win_app_aumid(item)
        if aumid and sys.platform == "win32":
            cache_key = f"win11_aumid:{aumid}"
            if cache_key in self._icon_url_cache:
                return self._icon_url_cache[cache_key]
            try:
                digest = hashlib.md5(cache_key.encode("utf-8")).hexdigest()[:12]
                out_png = self._ctx.cache_dir / f"win11_app_{digest}.png"
                if not out_png.is_file():
                    pix = _extract_win32_shell_item_pixmap(f"shell:AppsFolder\\{aumid}", 64)
                    if not pix.isNull():
                        pix.save(str(out_png), "PNG")
                if out_png.is_file():
                    url = QUrl.fromLocalFile(str(out_png)).toString()
                    self._icon_url_cache[cache_key] = url
                    return url
            except Exception:
                pass

        target_raw = str(item.get("target") or "").strip().lower()
        if "github.com/" in target_raw or target_raw.rstrip("/") == "https://github.com":
            from desktop_drawer.utils.assets import github_icon_url

            gh_url = github_icon_url()
            if gh_url:
                return gh_url

        src_path = resolve_icon_source_path(item)
        if not src_path:
            return ""
        try:
            mtime = int(Path(src_path).stat().st_mtime)
        except OSError:
            mtime = 0
        cache_key = f"native_w11:{src_path}:{mtime}"
        if cache_key in self._icon_url_cache:
            return self._icon_url_cache[cache_key]
        try:
            digest = hashlib.md5(cache_key.encode("utf-8")).hexdigest()[:12]
            out_png = self._ctx.cache_dir / f"native_w11_{digest}.png"
            if not out_png.is_file():
                pix = self._extract_clean_pixmap(src_path)
                if not pix.isNull():
                    pix.save(str(out_png), "PNG")
            if out_png.is_file():
                url = QUrl.fromLocalFile(str(out_png)).toString()
                self._icon_url_cache[cache_key] = url
                return url
        except Exception:
            pass
        return ""

    def _fallback_fluent_icon(self, item: dict[str, Any], valid: bool, kind: str) -> str:
        if not valid:
            return "ic_fluent_warning_20_regular"
        target = str(item.get("target") or "").lower()
        if target.startswith("ms-settings:"):
            return "ic_fluent_settings_20_regular"
        if kind == "uri":
            return "ic_fluent_globe_20_regular"
        if kind == "path":
            return "ic_fluent_folder_20_regular"
        return "ic_fluent_apps_20_regular"

    def refresh_locale(self) -> None:
        self._strings = self._collect_strings()
        self.stringsChanged.emit()

    def collect_draft(self) -> dict[str, Any]:
        return {
            **self._config,
            "items": [dict(item) for item in self._config["items"]],
        }

    def apply_config(self, data: dict[str, Any] | None) -> None:
        self._config = normalize_launcher_config(data, default_items=self._localized_defaults())
        self.configChanged.emit()
        self.itemsListChanged.emit()
        self.tilesChanged.emit()

    def stop(self) -> None:
        return

    def _build_tile_payloads(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for idx, item in enumerate(self._config["items"]):
            valid, kind = validate_target(item["target"])
            out.append(
                {
                    "id": item["id"],
                    "label": item["label"],
                    "target": item["target"],
                    "shortcutPath": item.get("shortcut_path", ""),
                    "iconOverride": item.get("icon_override", ""),
                    "iconUrl": self._extract_icon_url(item),
                    "fallbackIcon": self._fallback_fluent_icon(item, valid, kind),
                    "valid": valid,
                    "kind": kind,
                    "index": idx,
                }
            )
        return out

    def _persist_if_requested(self, persist_now: bool) -> None:
        if persist_now:
            try:
                self._ctx.save_config(self.collect_draft(), immediate=False)
            except Exception as exc:
                self._ctx.log("warning", "桌面快捷方式即时保存失败", detail=str(exc))

    # ---------- 属性 ----------
    @Property("QVariantMap", notify=stringsChanged)
    def strings(self) -> dict[str, str]:
        return dict(self._strings)

    @Property(int, notify=configChanged)
    def columns(self) -> int:
        return int(self._config["columns"])

    @Property(str, notify=configChanged)
    def openTrigger(self) -> str:
        return str(self._config["open_trigger"])

    @Property("QVariantList", notify=tilesChanged)
    def tiles(self) -> list[dict[str, Any]]:
        return self._build_tile_payloads()

    @Property("QVariantList", notify=itemsListChanged)
    def editorItems(self) -> list[dict[str, Any]]:
        return self._build_tile_payloads()

    @Property(int, notify=itemsListChanged)
    def itemCount(self) -> int:
        return len(self._config["items"])

    # ---------- 启动与编辑槽 ----------
    @Slot(str, result=bool)
    def launch(self, item_id: str) -> bool:
        for item in self._config["items"]:
            if item["id"] == item_id:
                target = item.get("shortcut_path") or item["target"]
                ok, detail = launch_target(target)
                if not ok:
                    self._ctx.log("warning", "启动器目标执行失败", id=item_id, detail=detail)
                return ok
        return False

    @Slot(int)
    def setColumns(self, cols: int) -> None:
        clamped = max(2, min(5, int(cols)))
        if self._config["columns"] == clamped:
            return
        self._config["columns"] = clamped
        self.configChanged.emit()
        self.tilesChanged.emit()
        self.draftChanged.emit()

    @Slot(str)
    def setOpenTrigger(self, trigger: str) -> None:
        value = trigger if trigger in VALID_OPEN_TRIGGERS else "single"
        if self._config["open_trigger"] == value:
            return
        self._config["open_trigger"] = value
        self.configChanged.emit()
        self.draftChanged.emit()

    @Slot("QVariantList", bool, result=int)
    def addDroppedUrls(self, urls: list[Any], persist_now: bool = False) -> int:
        """接收桌面或资源管理器拖入的一个或多个文件/快捷方式 URL。"""
        added = 0
        sc_dir = self._shortcuts_dir()
        for raw in urls or []:
            text = raw.toString() if hasattr(raw, "toString") else str(raw)
            entry = pin_dropped_path(text, sc_dir)
            if entry is not None:
                self._config["items"].append(entry)
                added += 1
        if added > 0:
            self.itemsListChanged.emit()
            self.tilesChanged.emit()
            self.draftChanged.emit()
            self._persist_if_requested(persist_now)
        return added

    @Slot(result=bool)
    def addFileFromDialog(self) -> bool:
        """弹出系统文件选择器添加应用、快捷方式或文件到启动器。"""
        if sys.platform.startswith("linux"):
            name_filter = (
                "All Files (*);;Desktop Entries (*.desktop);;"
                "AppImages (*.AppImage);;Images (*.png *.svg)"
            )
        else:
            name_filter = "All Files (*.*);;Shortcuts (*.lnk *.url);;Applications (*.exe)"
        path, _flt = QFileDialog.getOpenFileName(
            None,
            self._ctx.tr("launcher.settings.pickFileTitle"),
            "",
            name_filter,
        )
        if not path:
            return False
        return self.addDroppedUrls([path], False) > 0

    @Slot(int, result=bool)
    def pickCustomIcon(self, index: int) -> bool:
        """为指定磁贴选择自定义图片或 .ico 图标文件。"""
        items = self._config["items"]
        if not (0 <= index < len(items)):
            return False
        path, _flt = QFileDialog.getOpenFileName(
            None,
            self._ctx.tr("launcher.settings.pickIconTitle"),
            "",
            "Icons & Images (*.png *.jpg *.jpeg *.ico *.svg *.bmp);;All Files (*.*)",
        )
        if not path:
            return False
        items[index]["icon_override"] = str(path)
        self.itemsListChanged.emit()
        self.tilesChanged.emit()
        self.draftChanged.emit()
        return True

    @Slot(int)
    def resetCustomIcon(self, index: int) -> None:
        items = self._config["items"]
        if not (0 <= index < len(items)) or not items[index].get("icon_override"):
            return
        items[index]["icon_override"] = ""
        self.itemsListChanged.emit()
        self.tilesChanged.emit()
        self.draftChanged.emit()

    @Slot(int, str)
    def renameItem(self, index: int, label: str) -> None:
        items = self._config["items"]
        if not (0 <= index < len(items)):
            return
        clean = str(label).strip() or self._ctx.tr("launcher.settings.newLabel")
        if items[index]["label"] == clean:
            return
        items[index]["label"] = clean
        self.itemsListChanged.emit()
        self.tilesChanged.emit()
        self.draftChanged.emit()

    @Slot(int, str)
    def updateLabel(self, index: int, label: str) -> None:
        items = self._config["items"]
        if not (0 <= index < len(items)):
            return
        clean = str(label).strip() or self._ctx.tr("launcher.settings.newLabel")
        if items[index]["label"] == clean:
            return
        items[index]["label"] = clean
        self.tilesChanged.emit()
        self.draftChanged.emit()

    @Slot(int, str)
    def updateTarget(self, index: int, target: str) -> None:
        items = self._config["items"]
        if not (0 <= index < len(items)):
            return
        clean = str(target).strip()
        if items[index]["target"] == clean:
            return
        items[index]["target"] = clean
        self.tilesChanged.emit()
        self.draftChanged.emit()

    @Slot(int, result=bool)
    def isItemValid(self, index: int) -> bool:
        items = self._config["items"]
        if not (0 <= index < len(items)):
            return False
        valid, _kind = validate_target(items[index]["target"])
        return valid

    @Slot()
    def addItem(self) -> None:
        self._config["items"].append(
            {
                "id": uuid.uuid4().hex[:8],
                "label": self._ctx.tr("launcher.settings.newLabel"),
                "target": "",
                "shortcut_path": "",
                "icon_override": "",
            }
        )
        self.itemsListChanged.emit()
        self.tilesChanged.emit()
        self.draftChanged.emit()

    @Slot(int)
    def removeItem(self, index: int) -> None:
        items = self._config["items"]
        if not (0 <= index < len(items)):
            return
        removed = items.pop(index)
        cleanup_managed_shortcut(removed, self._shortcuts_dir())
        self.itemsListChanged.emit()
        self.tilesChanged.emit()
        self.draftChanged.emit()

    @Slot(str, bool)
    def removeById(self, item_id: str, persist_now: bool = False) -> None:
        items = self._config["items"]
        for idx, item in enumerate(items):
            if item["id"] == item_id:
                removed = items.pop(idx)
                cleanup_managed_shortcut(removed, self._shortcuts_dir())
                self.itemsListChanged.emit()
                self.tilesChanged.emit()
                self.draftChanged.emit()
                self._persist_if_requested(persist_now)
                return

    @Slot(int, int)
    def moveItem(self, index: int, delta: int) -> None:
        self.moveItemTo(index, index + int(delta), False)

    @Slot(int, int, bool)
    def moveItemTo(self, from_index: int, to_index: int, persist_now: bool = False) -> None:
        items = self._config["items"]
        if not (0 <= from_index < len(items) and 0 <= to_index < len(items)):
            return
        if from_index == to_index:
            return
        moved = items.pop(from_index)
        items.insert(to_index, moved)
        self.itemsListChanged.emit()
        self.tilesChanged.emit()
        self.draftChanged.emit()
        self._persist_if_requested(persist_now)
