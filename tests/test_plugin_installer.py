"""第三方插件安装器（文件夹 / .zip）、热挂载、卸载与插件管理 UI 测试。"""

from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile
import unittest
import zipfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from tests.test_third_party_plugins import (
    _EXAMPLE_PLUGIN_DIR,
    _OFFICIAL_IDS,
    _ensure_qt_or_stub,
    _write_plugin,
)

_REPO_ROOT = Path(__file__).resolve().parents[1]
_QML_ROOT = _REPO_ROOT / "src" / "desktop_drawer" / "window" / "qml"


def _zip_dir(src_dir: Path, zip_path: Path, *, wrap_root: str | None = None) -> Path:
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for file_path in sorted(src_dir.rglob("*")):
            if file_path.is_dir() or "__pycache__" in file_path.parts:
                continue
            rel = file_path.relative_to(src_dir).as_posix()
            arcname = f"{wrap_root}/{rel}" if wrap_root else rel
            zf.write(file_path, arcname=arcname)
    return zip_path


class PluginInstallerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._has_real_qt = _ensure_qt_or_stub()

    def _make_roots(self, tmp: Path):
        from desktop_drawer.contracts.storage import StorageRoots

        return StorageRoots(
            data_root=tmp / "data",
            cache_root=tmp / ".cache",
            logs_root=tmp / "logs",
        )

    def _make_host(self, tmp: Path, plugin_dir: Path):
        from desktop_drawer.host.manager import HostManager

        roots = self._make_roots(tmp)
        empty_off = tmp / "empty_official"
        empty_off.mkdir(parents=True, exist_ok=True)
        return HostManager(
            roots,
            official_modules_dir=empty_off,
            third_party_plugin_dir=plugin_dir,
        )

    def test_install_from_folder_and_zip_flat_and_wrapped(self) -> None:
        from desktop_drawer.host.plugin_installer import validate_and_install_plugin

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            plugin_dir = root / "Plugin"
            roots = self._make_roots(root)

            # 1. 从仓库示例文件夹安装
            res1 = validate_and_install_plugin(
                _EXAMPLE_PLUGIN_DIR,
                plugin_dir=plugin_dir,
                roots=roots,
                official_ids=set(_OFFICIAL_IDS),
            )
            self.assertTrue(res1.ok, res1.message)
            self.assertEqual(res1.plugin_id, "hello_counter")
            self.assertFalse(res1.replaced)
            self.assertTrue((plugin_dir / "hello_counter" / "plugin.py").is_file())

            # 2. 覆盖更新（平铺 .zip）
            flat_zip = _zip_dir(_EXAMPLE_PLUGIN_DIR, root / "hello_flat.zip", wrap_root=None)
            res2 = validate_and_install_plugin(
                flat_zip,
                plugin_dir=plugin_dir,
                roots=roots,
                official_ids=set(_OFFICIAL_IDS),
            )
            self.assertTrue(res2.ok, res2.message)
            self.assertTrue(res2.replaced)
            self.assertEqual(res2.plugin_id, "hello_counter")

            # 3. 单层子目录包装 .zip（包内目录名可不同于 manifest.id）
            src_staging = root / "src_staging"
            pkg = _write_plugin(src_staging, plugin_id="zip_note", name="压缩包便签")
            wrapped_zip = _zip_dir(pkg, root / "zip_note.zip", wrap_root="zip-note-release-v1")
            res3 = validate_and_install_plugin(
                wrapped_zip,
                plugin_dir=plugin_dir,
                roots=roots,
                official_ids=set(_OFFICIAL_IDS),
            )
            self.assertTrue(res3.ok, res3.message)
            self.assertEqual(res3.plugin_id, "zip_note")
            self.assertTrue((plugin_dir / "zip_note" / "plugin.py").is_file())

    def test_reject_invalid_plugins_and_zip_slip(self) -> None:
        from desktop_drawer.host.plugin_installer import validate_and_install_plugin

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            plugin_dir = root / "Plugin"
            roots = self._make_roots(root)
            official = set(_OFFICIAL_IDS)

            # 1. Zip-Slip 路径穿越
            evil_zip = root / "evil.zip"
            with zipfile.ZipFile(evil_zip, "w") as zf:
                zf.writestr("../escape.txt", "boom")
            res_evil = validate_and_install_plugin(
                evil_zip, plugin_dir=plugin_dir, roots=roots, official_ids=official
            )
            self.assertFalse(res_evil.ok)
            self.assertFalse((root / "escape.txt").exists())

            # 2. 缺少 plugin.py
            empty_dir = root / "empty_folder"
            empty_dir.mkdir()
            res_empty = validate_and_install_plugin(
                empty_dir, plugin_dir=plugin_dir, roots=roots, official_ids=official
            )
            self.assertFalse(res_empty.ok)

            # 3. source 写错（OFFICIAL）
            bad_src = _write_plugin(root / "bad_src", plugin_id="bad_source", source="PluginSource.OFFICIAL")
            res_src = validate_and_install_plugin(
                bad_src, plugin_dir=plugin_dir, roots=roots, official_ids=official
            )
            self.assertFalse(res_src.ok)

            # 4. api_version 不兼容
            bad_api = _write_plugin(root / "bad_api", plugin_id="bad_api", api_version=99)
            res_api = validate_and_install_plugin(
                bad_api, plugin_dir=plugin_dir, roots=roots, official_ids=official
            )
            self.assertFalse(res_api.ok)

            # 5. 与官方 ID 冲突
            conflict = _write_plugin(root / "conflict", plugin_id="clock", name="假冒时钟")
            res_conflict = validate_and_install_plugin(
                conflict, plugin_dir=plugin_dir, roots=roots, official_ids=official
            )
            self.assertFalse(res_conflict.ok)

            # 6. 挂载崩溃
            crash = _write_plugin(root / "crash", plugin_id="crash_plug", raise_on_mount=True)
            res_crash = validate_and_install_plugin(
                crash, plugin_dir=plugin_dir, roots=roots, official_ids=official
            )
            self.assertFalse(res_crash.ok)
            self.assertFalse((plugin_dir / "crash_plug").exists())

    def test_controller_hot_install_uninstall_and_tombstone_clear(self) -> None:
        from desktop_drawer.window.drawer_window import DrawerUiController

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            plugin_dir = root / "Plugin"
            # 启动前放一个损坏插件，制造一条墓碑记录
            _write_plugin(plugin_dir, plugin_id="broken_plug", api_version=99)

            host = self._make_host(root, plugin_dir)
            ctrl = DrawerUiController(host)
            try:
                self.assertEqual(ctrl.thirdPartyPlugins, [])
                self.assertEqual(len(ctrl.pluginTombstones), 1)
                self.assertEqual(ctrl.pluginTombstones[0]["key"], "broken_plug")

                # 1. 热安装 hello_counter（直接从文件夹），应立即出现在 cards 与 thirdPartyPlugins 中
                events: list[tuple[bool, str]] = []
                ctrl.pluginOperationFinished.connect(lambda ok, msg: events.append((ok, msg)))

                ok = ctrl.installPluginFromPath(str(_EXAMPLE_PLUGIN_DIR))
                self.assertTrue(ok)
                self.assertTrue(events and events[-1][0])
                tp_ids = [p["id"] for p in ctrl.thirdPartyPlugins]
                self.assertEqual(tp_ids, ["hello_counter"])
                self.assertIn("hello_counter", [c["id"] for c in ctrl.cards])

                # 修改并保存插件配置，验证卸载后用户配置保留
                bridge = ctrl.cardSettingsBridge("hello_counter")
                self.assertIsNotNone(bridge)
                bridge.setNote("卸载后仍应保留的配置")
                self.assertTrue(ctrl.commitSave())
                cfg_file = root / "data" / "plugins" / "hello_counter" / "config.json"
                self.assertTrue(cfg_file.is_file())

                # 2. 不允许卸载官方模块
                self.assertFalse(ctrl.uninstallThirdPartyPlugin("clock"))

                # 3. 卸载第三方插件：从 cards / thirdPartyPlugins / Plugin/ 移除，但保留 data/plugins/ 配置
                self.assertTrue(ctrl.uninstallThirdPartyPlugin("hello_counter"))
                self.assertEqual(ctrl.thirdPartyPlugins, [])
                self.assertNotIn("hello_counter", [c["id"] for c in ctrl.cards])
                self.assertFalse((plugin_dir / "hello_counter").exists())
                self.assertTrue(cfg_file.is_file())
                saved = json.loads(cfg_file.read_text(encoding="utf-8"))
                self.assertEqual(saved["note"], "卸载后仍应保留的配置")

                # 4. 清除墓碑记录并持久化到 layout.json
                self.assertTrue(ctrl.clearPluginTombstone("broken_plug"))
                self.assertEqual(ctrl.pluginTombstones, [])
                self.assertNotIn("broken_plug", host.load_layout().tombstones)
            finally:
                ctrl.dispose()

    def test_enable_disable_and_safe_plugin_loading_auto_disable(self) -> None:
        from desktop_drawer.window.drawer_window import DrawerUiController

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            plugin_dir = root / "Plugin"
            _write_plugin(plugin_dir, plugin_id="toggle_plug", name="可启停插件")
            _write_plugin(plugin_dir, plugin_id="crash_plug", name="崩溃插件", raise_on_mount=True)

            host = self._make_host(root, plugin_dir)
            ctrl = DrawerUiController(host)
            try:
                # 默认开启安全加载插件：崩溃插件应被自动禁用并持久化到 settings.json
                self.assertTrue(ctrl.safePluginLoading)
                by_id = {p["id"]: p for p in ctrl.thirdPartyPlugins}
                self.assertTrue(by_id["toggle_plug"]["enabled"])
                self.assertFalse(by_id["crash_plug"]["enabled"])
                self.assertIn("crash_plug", host.load_settings().get("disabled_plugins", []))

                # 手动禁用正常插件：卡片移除但保留在插件列表中（enabled=False）
                self.assertTrue(ctrl.setThirdPartyPluginEnabled("toggle_plug", False))
                self.assertNotIn("toggle_plug", [c["id"] for c in ctrl.cards])
                by_id2 = {p["id"]: p for p in ctrl.thirdPartyPlugins}
                self.assertIn("toggle_plug", by_id2)
                self.assertFalse(by_id2["toggle_plug"]["enabled"])

                # 重新启用正常插件：卡片立即热挂载回来
                self.assertTrue(ctrl.setThirdPartyPluginEnabled("toggle_plug", True))
                self.assertIn("toggle_plug", [c["id"] for c in ctrl.cards])
                by_id3 = {p["id"]: p for p in ctrl.thirdPartyPlugins}
                self.assertTrue(by_id3["toggle_plug"]["enabled"])

                # 关闭安全加载插件并保存
                ctrl.setSafePluginLoading(False)
                self.assertFalse(ctrl.safePluginLoading)
                self.assertTrue(ctrl.commitSave())
                self.assertFalse(host.load_settings().get("safe_plugin_loading", True))

                # 热重载第三方插件：原地修改 plugin.py 名称后无需重启即生效
                self.assertFalse(ctrl.reloadThirdPartyPlugin("clock"))
                _write_plugin(plugin_dir, plugin_id="toggle_plug", name="热重载后的插件")
                self.assertTrue(ctrl.reloadThirdPartyPlugin("toggle_plug"))
                reloaded_card = {c["id"]: c for c in ctrl.cards}["toggle_plug"]
                self.assertEqual(reloaded_card["title"], "热重载后的插件")
            finally:
                ctrl.dispose()

    def test_cses_yaml_export_roundtrip(self) -> None:
        from desktop_drawer.modules.schedule.model import (
            default_schedule_config,
            dump_cses_yaml,
            export_cses_schedule,
            import_schedule_file,
        )

        cfg = default_schedule_config()
        self.assertEqual(cfg.get("schedule_format"), "cses")
        cses = export_cses_schedule(cfg)
        self.assertEqual(cses["version"], 1)
        self.assertTrue(len(cses["subjects"]) > 0)
        self.assertTrue(len(cses["schedules"]) > 0)

        yaml_text = dump_cses_yaml(cses)
        self.assertIn("version: 1", yaml_text)
        self.assertIn("subjects:", yaml_text)
        self.assertIn("schedules:", yaml_text)

        with tempfile.TemporaryDirectory() as td:
            yml_path = Path(td) / "default_timetable.yaml"
            yml_path.write_text(yaml_text, encoding="utf-8")
            reloaded, fmt = import_schedule_file(yml_path)
            self.assertEqual(fmt, "CSES")
            self.assertEqual(len(reloaded["class_plans"]), len(cses["schedules"]))

    def test_plugins_qml_and_settings_navigation_wiring(self) -> None:
        settings_qml = (_QML_ROOT / "SettingsWindow.qml").read_text(encoding="utf-8")
        plugins_qml = (_QML_ROOT / "settings_pages" / "PluginsPage.qml").read_text(encoding="utf-8")
        general_qml = (_QML_ROOT / "settings_pages" / "GeneralPage.qml").read_text(encoding="utf-8")
        theme_qml = (_QML_ROOT / "UiTheme.qml").read_text(encoding="utf-8")
        news_qml = (
            _REPO_ROOT / "src" / "desktop_drawer" / "modules" / "news" / "settings.qml"
        ).read_text(encoding="utf-8")

        # 严禁再使用导致侧栏消失与卡死的 Qt.createQmlObject 动态构造 Component
        self.assertNotIn("Qt.createQmlObject", settings_qml)
        self.assertNotIn("pluginPageComponent", settings_qml)
        for token in (
            "pluginsPageUrl",
            "drawerDetailPageUrl",
            "officialOrderKey",
            "_consumeInitialTarget",
            "settings.tab.plugins",
            "onPluginsChanged",
            "onPluginOperationFinished",
        ):
            self.assertIn(token, settings_qml, f"SettingsWindow.qml 缺少 {token}")

        # PluginsPage 与 GeneralPage 均绑定同一「安全加载插件」开关
        for token in (
            "installPluginFromFolder",
            "installPluginFromArchive",
            "openPluginDirectory",
            "ctrl.thirdPartyPlugins",
            "ctrl.pluginTombstones",
            "setThirdPartyPluginEnabled",
            "uninstallThirdPartyPlugin",
            "clearPluginTombstone",
            "ctrl.safePluginLoading",
            "ctrl.setSafePluginLoading",
            "openDrawerDetail",
        ):
            self.assertIn(token, plugins_qml, f"PluginsPage.qml 缺少 {token}")

        self.assertIn("ctrl.safePluginLoading", general_qml)
        self.assertIn("ctrl.setSafePluginLoading", general_qml)

        # 浅色/自定义底色模式下启动器磁贴底色与文字随 surfaceDark 自动适配
        self.assertIn('tileBg: surfaceDark ?', theme_qml)
        self.assertIn('tileInk: surfaceDark ? "#F8FAFC" : "#0F172A"', theme_qml)

        # 资讯公告轮换时间仅保留单一 SpinBox，不再出现冗余预设下拉框
        self.assertNotIn("presetIndexFor", news_qml)
        self.assertIn("id: intervalSpin", news_qml)


if __name__ == "__main__":
    unittest.main()
