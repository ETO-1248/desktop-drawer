"""第三方插件端到端测试：扫描校验、路径/语言隔离、卡片注册、布局持久化与墓碑合并清理。"""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import types
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_REPO_ROOT = Path(__file__).resolve().parents[1]
_SRC_ROOT = _REPO_ROOT / "src" / "desktop_drawer"
_LOCALES_DIR = _SRC_ROOT / "locales"
_EXAMPLE_PLUGIN_DIR = _REPO_ROOT / "docs" / "examples" / "hello_counter"
_OFFICIAL_IDS = ("clock", "dday", "weather", "schedule", "banner", "news", "launcher")


def _ensure_qt_or_stub() -> bool:
    """若环境已安装 PySide6 + RinUI 则初始化离屏 QApplication；否则注入最小桩供控制器单测。"""
    try:
        from PySide6.QtWidgets import QApplication
        import RinUI  # noqa: F401

        if QApplication.instance() is None:
            QApplication([])
        return True
    except Exception:
        pass

    if "PySide6" not in sys.modules:
        pyside = types.ModuleType("PySide6")
        qtcore = types.ModuleType("PySide6.QtCore")
        qtgui = types.ModuleType("PySide6.QtGui")

        class _SignalInstance:
            def __init__(self) -> None:
                self._slots: list[object] = []

            def connect(self, fn) -> None:
                self._slots.append(fn)

            def emit(self, *args) -> None:
                for fn in list(self._slots):
                    fn(*args)

        class _Signal:
            def __init__(self, *_types) -> None:
                self._name = ""

            def __set_name__(self, _owner, name: str) -> None:
                self._name = f"__sig_{name}"

            def __get__(self, obj, _owner=None):
                if obj is None:
                    return self
                inst = obj.__dict__.get(self._name)
                if inst is None:
                    inst = _SignalInstance()
                    obj.__dict__[self._name] = inst
                return inst

        class _QObject:
            def __init__(self, parent=None) -> None:
                self._parent = parent

            def parent(self):
                return self._parent

            def setParent(self, parent) -> None:
                self._parent = parent

        class _QTimer(_QObject):
            def __init__(self, parent=None) -> None:
                super().__init__(parent)
                self.timeout = _SignalInstance()

            def setSingleShot(self, _val: bool) -> None:
                pass

            def start(self, _ms: int) -> None:
                pass

            def stop(self) -> None:
                pass

            @staticmethod
            def singleShot(_ms: int, _cb) -> None:
                pass

        class _QUrl:
            def __init__(self, s: str = "") -> None:
                self._s = s

            @staticmethod
            def fromLocalFile(path: str) -> "_QUrl":
                return _QUrl(f"file://{path}")

            def toString(self) -> str:
                return self._s

        def _Property(_type, fget=None, **_kwargs):
            if fget is not None:
                return property(fget)
            return lambda fn: property(fn)

        def _Slot(*_args, **_kwargs):
            def _wrap(fn):
                return fn

            return _wrap

        qtcore.Property = _Property  # type: ignore[attr-defined]
        qtcore.QObject = _QObject  # type: ignore[attr-defined]
        qtcore.QRect = object  # type: ignore[attr-defined]
        qtcore.Qt = types.SimpleNamespace()  # type: ignore[attr-defined]
        qtcore.QTimer = _QTimer  # type: ignore[attr-defined]
        qtcore.QUrl = _QUrl  # type: ignore[attr-defined]
        qtcore.Signal = _Signal  # type: ignore[attr-defined]
        qtcore.Slot = _Slot  # type: ignore[attr-defined]

        qtgui.QDesktopServices = types.SimpleNamespace(openUrl=lambda _u: True)  # type: ignore[attr-defined]
        qtgui.QGuiApplication = types.SimpleNamespace(primaryScreen=lambda: None)  # type: ignore[attr-defined]
        qtgui.QRegion = object  # type: ignore[attr-defined]

        sys.modules["PySide6"] = pyside
        sys.modules["PySide6.QtCore"] = qtcore
        sys.modules["PySide6.QtGui"] = qtgui

    if "RinUI" not in sys.modules:
        rinui = types.ModuleType("RinUI")
        rinui.RinUIWindow = object  # type: ignore[attr-defined]
        sys.modules["RinUI"] = rinui

    return False


def _write_plugin(
    plugin_dir: Path,
    *,
    plugin_id: str,
    name: str = "Demo Plugin",
    source: str = "PluginSource.THIRD_PARTY",
    api_version: int = 1,
    min_h: int = 88,
    pref_h: int = 128,
    max_h: int = 240,
    with_qml: bool = True,
    with_settings: bool = False,
    with_locales: bool = False,
    raise_on_create: bool = False,
    raise_on_mount: bool = False,
) -> Path:
    """在临时 Plugin 目录下生成一个可控的第三方插件子包。"""
    pkg = plugin_dir / plugin_id
    pkg.mkdir(parents=True, exist_ok=True)
    pycache = pkg / "__pycache__"
    if pycache.is_dir():
        shutil.rmtree(pycache, ignore_errors=True)
    if with_qml:
        (pkg / "widget.qml").write_text(
            "import QtQuick\nItem { property var bridge: null }\n",
            encoding="utf-8",
        )
    if with_settings:
        (pkg / "settings.qml").write_text(
            "import QtQuick\nColumn { property var bridge: null }\n",
            encoding="utf-8",
        )
    if with_locales:
        loc_dir = pkg / "locales"
        loc_dir.mkdir(parents=True, exist_ok=True)
        (loc_dir / "zh_CN.json").write_text(
            json.dumps(
                {
                    "greeting": f"你好-{plugin_id}",
                    "settings.title": "被隔离的同名键",
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        (loc_dir / "en_US.json").write_text(
            json.dumps({"greeting": f"Hello-{plugin_id}"}, ensure_ascii=False),
            encoding="utf-8",
        )

    settings_methods = ""
    if with_settings:
        settings_methods = """
    def create_settings_view(self, ctx):
        return DrawerView(qml_path=_DIR / "settings.qml", bridge=self._bridge)

    def collect_settings_draft(self):
        return dict(self._draft)

    def apply_settings(self, data):
        if isinstance(data, dict):
            self._draft.update(data)
            self.applied.append(dict(data))
"""

    plugin_code = f"""from pathlib import Path
from PySide6.QtCore import QObject
from desktop_drawer.contracts.plugin import (
    DrawerView,
    PluginManifest,
    PluginSource,
    SizeHint,
)

_DIR = Path(__file__).resolve().parent


class _Bridge(QObject):
    def __init__(self, plugin):
        super().__init__()
        self.plugin = plugin


class _Plugin:
    def __init__(self):
        self._manifest = PluginManifest(
            id={plugin_id!r},
            name={name!r},
            version="0.1.0",
            api_version={api_version},
            source={source},
            size_hint=SizeHint(min_height={min_h}, preferred_height={pref_h}, max_height={max_h}),
        )
        self.ctx = None
        self._bridge = _Bridge(self)
        self._draft = {{"note": "initial"}}
        self.applied = []

    @property
    def manifest(self):
        return self._manifest

    def on_mount(self, ctx):
        self.ctx = ctx
        if {raise_on_mount!r}:
            raise RuntimeError("mount boom")
        cfg = ctx.get_config()
        if isinstance(cfg, dict) and cfg:
            self._draft.update(cfg)

    def create_view(self, ctx):
        return DrawerView(qml_path=_DIR / "widget.qml", bridge=self._bridge)
{settings_methods}
    def on_unmount(self):
        pass

    def dispose(self):
        pass


def create_plugin():
    if {raise_on_create!r}:
        raise RuntimeError("create boom")
    return _Plugin()
"""
    (pkg / "plugin.py").write_text(plugin_code, encoding="utf-8")
    return pkg


class ThirdPartyPluginTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._has_real_qt = _ensure_qt_or_stub()

    def _make_host(self, tmp: Path, plugin_dir: Path, *, empty_official: bool = False):
        from desktop_drawer.contracts.storage import StorageRoots
        from desktop_drawer.host.manager import HostManager

        roots = StorageRoots(
            data_root=tmp / "data",
            cache_root=tmp / ".cache",
            logs_root=tmp / "logs",
        )
        official_dir = tmp / "empty_official" if empty_official else None
        if official_dir is not None:
            official_dir.mkdir(parents=True, exist_ok=True)
        return HostManager(
            roots,
            official_modules_dir=official_dir,
            third_party_plugin_dir=plugin_dir,
        )

    def test_a_scan_and_isolation_paths_and_locale_namespace(self) -> None:
        from desktop_drawer.contracts.plugin import PluginSource
        from desktop_drawer.host.context import EventBus, HostContextImpl
        from desktop_drawer.utils.i18n import LocaleManager

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            plugin_dir = root / "Plugin"
            _write_plugin(
                plugin_dir,
                plugin_id="alpha_widget",
                name="Alpha 小组件",
                with_locales=True,
            )
            host = self._make_host(root, plugin_dir, empty_official=True)
            scan = host.scan()
            self.assertEqual(len(scan.plugins), 1)
            self.assertEqual(scan.tombstones, {})
            discovered = scan.plugins[0]
            self.assertEqual(discovered.manifest.id, "alpha_widget")
            self.assertEqual(discovered.manifest.source, PluginSource.THIRD_PARTY)

            i18n = LocaleManager(_LOCALES_DIR, language="zh_CN")
            registered = host.register_locales(i18n, scan)
            self.assertEqual(registered, 1)

            ctx = HostContextImpl(
                plugin_id="alpha_widget",
                source=PluginSource.THIRD_PARTY,
                roots=host.roots,
                locale_manager=i18n,
                event_bus=EventBus(),
            )
            ctx.save_config({"counter": 7}, immediate=True)
            expected_cfg = root / "data" / "plugins" / "alpha_widget" / "config.json"
            self.assertTrue(expected_cfg.is_file())
            self.assertEqual(ctx.get_config(), {"counter": 7})
            self.assertEqual(
                ctx.cache_dir,
                root / ".cache" / "third_party" / "alpha_widget",
            )
            self.assertTrue(ctx.cache_dir.is_dir())

            # 语言命名空间隔离：插件可读自身词条，但不会覆盖核心词条
            self.assertEqual(ctx.tr("greeting"), "你好-alpha_widget")
            self.assertNotEqual(i18n.tr("settings.title"), "被隔离的同名键")

    def test_b_controller_registers_third_party_cards_and_example_plugin(self) -> None:
        from desktop_drawer.window.drawer_window import DrawerUiController

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            plugin_dir = root / "Plugin"
            # 1. 纯 DrawerPlugin（无 settings.qml）
            _write_plugin(
                plugin_dir,
                plugin_id="plain_note",
                name="纯展示便签",
                min_h=90,
                pref_h=150,
                max_h=260,
                with_settings=False,
            )
            # 2. 复制仓库自带最小示例插件 docs/examples/hello_counter（含 ConfigurablePlugin）
            shutil.copytree(_EXAMPLE_PLUGIN_DIR, plugin_dir / "hello_counter")

            host = self._make_host(root, plugin_dir, empty_official=True)
            ctrl = DrawerUiController(host)
            try:
                cards = {c["id"]: c for c in ctrl.cards}
                ids = [c["id"] for c in ctrl.cards]
                # 首次发现默认排在官方 7 个卡片之后
                self.assertEqual(ids[:7], list(_OFFICIAL_IDS))
                self.assertIn("plain_note", cards)
                self.assertIn("hello_counter", cards)

                plain = cards["plain_note"]
                self.assertEqual(plain["title"], "纯展示便签")
                self.assertEqual(plain["minHeight"], 90)
                self.assertEqual(plain["height"], 150)
                self.assertEqual(plain["maxHeight"], 260)
                self.assertEqual(plain["source"], "third_party")
                self.assertEqual(ctrl.cardSettingsUrl("plain_note"), "")

                hello = cards["hello_counter"]
                self.assertEqual(hello["title"], "示例计数器")
                self.assertEqual(hello["minHeight"], 84)
                self.assertEqual(hello["height"], 112)
                self.assertEqual(hello["maxHeight"], 200)
                self.assertTrue(ctrl.cardSettingsUrl("hello_counter").endswith("settings.qml"))

                # 测试 ConfigurablePlugin 草稿收集与保存落盘到 data/plugins/hello_counter/config.json
                bridge = ctrl.cardSettingsBridge("hello_counter")
                self.assertIsNotNone(bridge)
                bridge.setNote("教学演示便签")
                self.assertTrue(ctrl.dirty)
                self.assertTrue(ctrl.commitSave())
                self.assertFalse(ctrl.dirty)
                saved_cfg = json.loads(
                    (root / "data" / "plugins" / "hello_counter" / "config.json").read_text(encoding="utf-8")
                )
                self.assertEqual(saved_cfg["note"], "教学演示便签")
            finally:
                ctrl.dispose()

    def test_c_layout_persistence_and_restart_recovery_for_third_party(self) -> None:
        from desktop_drawer.contracts.storage import DrawerBehaviorConfig, LayoutState
        from desktop_drawer.window.drawer_window import DrawerUiController

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            plugin_dir = root / "Plugin"
            _write_plugin(
                plugin_dir,
                plugin_id="custom_board",
                name="自定义面板",
                min_h=80,
                pref_h=120,
                max_h=300,
                with_settings=True,
            )
            host = self._make_host(root, plugin_dir, empty_official=True)

            # 预置 layout.json，把第三方卡片排在最前并设置隐藏、高度与独立行为
            preset = LayoutState(
                schema_version=1,
                slot_order=["custom_board", *_OFFICIAL_IDS],
                hidden_slots=["custom_board"],
                drawer_anchor="top",
                size_overrides={"custom_board": 215},
                drawer_behaviors={
                    "custom_board": DrawerBehaviorConfig(
                        auto_collapse=True,
                        collapse_delay_ms=1500,
                        allow_swipe=False,
                        swipe_threshold_px=96,
                        touch_deadzone_px=24,
                    )
                },
            )
            self.assertTrue(host.save_layout(preset).ok)

            ctrl = DrawerUiController(host)
            try:
                ids = [c["id"] for c in ctrl.cards]
                self.assertEqual(ids[0], "custom_board")
                card = ctrl.cards[0]
                self.assertTrue(card["hidden"])
                self.assertEqual(card["height"], 215)
                self.assertTrue(card["autoCollapse"])
                self.assertEqual(card["collapseDelay"], 1500)
                self.assertFalse(card["allowSwipe"])
                self.assertEqual(card["swipeThreshold"], 96)
                self.assertEqual(card["touchDeadzone"], 24)

                # 修改状态（取消隐藏、下移一位、改高度与行为）并保存
                ctrl.setHidden("custom_board", False)
                ctrl.moveBy("custom_board", 1)
                ctrl.setCardHeight("custom_board", 188)
                ctrl.setBehavior("custom_board", "collapseDelay", 1200)
                self.assertTrue(ctrl.commitSave())
            finally:
                ctrl.dispose()

            # 模拟重启：新建控制器应完整恢复修改后的持久化状态
            ctrl2 = DrawerUiController(host)
            try:
                ids2 = [c["id"] for c in ctrl2.cards]
                self.assertEqual(ids2[1], "custom_board")
                card2 = {c["id"]: c for c in ctrl2.cards}["custom_board"]
                self.assertFalse(card2["hidden"])
                self.assertEqual(card2["height"], 188)
                self.assertEqual(card2["collapseDelay"], 1200)
                self.assertFalse(card2["allowSwipe"])
            finally:
                ctrl2.dispose()

    def test_d_invalid_and_conflicting_plugins_rejected_without_breaking_official(self) -> None:
        from desktop_drawer.window.drawer_window import DrawerUiController

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            plugin_dir = root / "Plugin"
            plugin_dir.mkdir(parents=True, exist_ok=True)

            # 1. 缺 plugin.py
            (plugin_dir / "missing_entry").mkdir()
            # 2. source 写错（使用默认 OFFICIAL）
            _write_plugin(plugin_dir, plugin_id="wrong_source", source="PluginSource.OFFICIAL")
            # 3. manifest.id 与目录名不一致
            mismatch_dir = plugin_dir / "dir_name_a"
            mismatch_dir.mkdir()
            (mismatch_dir / "widget.qml").write_text("import QtQuick\nItem {}\n", encoding="utf-8")
            (mismatch_dir / "plugin.py").write_text(
                "from pathlib import Path\n"
                "from desktop_drawer.contracts.plugin import DrawerView, PluginManifest, PluginSource\n"
                "class P:\n"
                "    manifest = PluginManifest(id='other_id', name='X', version='1.0', source=PluginSource.THIRD_PARTY)\n"
                "    def on_mount(self, ctx): pass\n"
                "    def create_view(self, ctx): return DrawerView(Path(__file__).with_name('widget.qml'))\n"
                "    def on_unmount(self): pass\n"
                "    def dispose(self): pass\n"
                "def create_plugin(): return P()\n",
                encoding="utf-8",
            )
            # 4. api_version 不匹配
            _write_plugin(plugin_dir, plugin_id="bad_api", api_version=99)
            # 5. create_plugin 抛异常
            _write_plugin(plugin_dir, plugin_id="crash_create", raise_on_create=True)
            # 6. 与官方 ID 冲突（clock）
            _write_plugin(plugin_dir, plugin_id="clock", name="假冒时钟")

            # 使用真实官方 modules/ 目录，验证官方 7 个模块完全不受影响
            host = self._make_host(root, plugin_dir, empty_official=False)
            ctrl = DrawerUiController(host)
            try:
                ids = [c["id"] for c in ctrl.cards]
                self.assertEqual(ids, list(_OFFICIAL_IDS))
                # 官方 clock 卡片未被第三方假冒覆盖
                clock_card = {c["id"]: c for c in ctrl.cards}["clock"]
                self.assertEqual(clock_card["source"], "official")
                self.assertNotEqual(clock_card["title"], "假冒时钟")

                # layout.json 中记录了所有拒载墓碑，且 clock 冲突墓碑使用隔离键不污染官方 clock
                persisted = host.load_layout()
                tombstones = persisted.tombstones
                for bad_id in ("missing_entry", "wrong_source", "dir_name_a", "bad_api", "crash_create"):
                    self.assertIn(bad_id, tombstones)
                    self.assertEqual(tombstones[bad_id].source.value, "third_party")
                self.assertNotIn("clock", tombstones)
                self.assertIn("third_party:clock", tombstones)
                self.assertEqual(tombstones["third_party:clock"].plugin_id, "clock")
                self.assertEqual(tombstones["third_party:clock"].reason.value, "conflict_name")
            finally:
                ctrl.dispose()

    def test_e_tombstones_persisted_and_cleared_after_plugin_fixed(self) -> None:
        from desktop_drawer.window.drawer_window import DrawerUiController

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            plugin_dir = root / "Plugin"
            # 先放一个 api_version 错误的第三方插件
            _write_plugin(plugin_dir, plugin_id="recoverable_plug", name="可修复插件", api_version=2)
            host = self._make_host(root, plugin_dir, empty_official=True)

            ctrl1 = DrawerUiController(host)
            try:
                self.assertNotIn("recoverable_plug", [c["id"] for c in ctrl1.cards])
                layout1 = host.load_layout()
                self.assertIn("recoverable_plug", layout1.tombstones)
                self.assertEqual(layout1.tombstones["recoverable_plug"].reason.value, "incompatible_api")
            finally:
                ctrl1.dispose()

            # 修复该插件为 api_version=1 后重启
            _write_plugin(plugin_dir, plugin_id="recoverable_plug", name="可修复插件", api_version=1)
            ctrl2 = DrawerUiController(host)
            try:
                self.assertIn("recoverable_plug", [c["id"] for c in ctrl2.cards])
                layout2 = host.load_layout()
                self.assertNotIn("recoverable_plug", layout2.tombstones)
            finally:
                ctrl2.dispose()

    def test_f_mount_failure_or_missing_qml_does_not_create_bad_card(self) -> None:
        from desktop_drawer.window.drawer_window import DrawerUiController

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            plugin_dir = root / "Plugin"
            _write_plugin(plugin_dir, plugin_id="mount_crash", raise_on_mount=True)
            _write_plugin(plugin_dir, plugin_id="no_qml", with_qml=False)
            _write_plugin(plugin_dir, plugin_id="healthy_plug", name="正常第三方")

            host = self._make_host(root, plugin_dir, empty_official=True)
            ctrl = DrawerUiController(host)
            try:
                ids = [c["id"] for c in ctrl.cards]
                self.assertNotIn("mount_crash", ids)
                self.assertNotIn("no_qml", ids)
                self.assertIn("healthy_plug", ids)
                self.assertEqual(ids[:7], list(_OFFICIAL_IDS))

                tombstones = host.load_layout().tombstones
                self.assertIn("mount_crash", tombstones)
                self.assertEqual(tombstones["mount_crash"].reason.value, "load_error")
                self.assertIn("no_qml", tombstones)
                self.assertEqual(tombstones["no_qml"].reason.value, "load_error")
                self.assertNotIn("healthy_plug", tombstones)
            finally:
                ctrl.dispose()


if __name__ == "__main__":
    unittest.main()
