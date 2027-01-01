"""外部编辑器打开校验、外部修改检测、冲突保护与磁盘重载测试。"""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest

from desktop_drawer.contracts.plugin import PluginSource
from desktop_drawer.contracts.storage import StorageRoots
from desktop_drawer.host.manager import HostManager
from desktop_drawer.utils.external_editor import (
    is_within_data_root,
    open_config_in_editor,
    resolve_config_target,
)
from desktop_drawer.utils.logging_ctl import close_logging


class ExternalEditorAndSyncTests(unittest.TestCase):
    def tearDown(self) -> None:
        close_logging()

    def test_path_validation_rejects_traversal_and_missing_file_handling(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            roots = StorageRoots(
                data_root=root / "data",
                cache_root=root / ".cache",
                logs_root=root / "logs",
            )
            roots.data_root.mkdir(parents=True, exist_ok=True)

            # 非法路径穿越必须被拒绝
            with self.assertRaises(ValueError):
                resolve_config_target(roots, "../outside")
            outside = root / "outside.json"
            outside.write_text("{}", encoding="utf-8")
            self.assertFalse(is_within_data_root(outside, roots.data_root))
            ok_out, msg_out = open_config_in_editor(
                outside, data_root=roots.data_root, opener=lambda _p: True
            )
            self.assertFalse(ok_out)
            self.assertIn("data/", msg_out)

            # 文件不存在且无默认工厂时返回失败提示
            missing = resolve_config_target(roots, "clock", source=PluginSource.OFFICIAL)
            ok_miss, _ = open_config_in_editor(
                missing, data_root=roots.data_root, default_factory=None, opener=lambda _p: True
            )
            self.assertFalse(ok_miss)

            # 提供默认工厂时自动原子落盘后再调用系统打开
            opened: list[Path] = []
            ok_create, _ = open_config_in_editor(
                missing,
                data_root=roots.data_root,
                default_factory=lambda: {"show_seconds": True},
                opener=lambda p: (opened.append(p) or True),
            )
            self.assertTrue(ok_create)
            self.assertEqual(opened, [missing])
            self.assertTrue(missing.is_file())
            self.assertEqual(json.loads(missing.read_text(encoding="utf-8")), {"show_seconds": True})

    def test_external_change_detection_clean_reload_and_dirty_conflict_protection(self) -> None:
        from test_third_party_plugins import _ensure_qt_or_stub, _write_plugin

        _ensure_qt_or_stub()
        from desktop_drawer.window.drawer_window import DrawerUiController

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            plugin_dir = root / "Plugin"
            _write_plugin(
                plugin_dir,
                plugin_id="ext_note",
                name="外部编辑测试插件",
                with_settings=True,
            )
            roots = StorageRoots(
                data_root=root / "data",
                cache_root=root / ".cache",
                logs_root=root / "logs",
            )
            empty_off = root / "off"
            empty_off.mkdir()
            host = HostManager(
                roots,
                official_modules_dir=empty_off,
                third_party_plugin_dir=plugin_dir,
            )

            ctrl = DrawerUiController(host)
            try:
                # 首次保存建立完整磁盘基线
                self.assertTrue(ctrl.commitSave())
                self.assertEqual(ctrl.checkExternalChanges(), [])

                # 1. 打开配置路径（settings / layout / third_party 插件）均校验通过
                opened_paths: list[Path] = []
                ok_s, _ = ctrl.open_config_file("settings", opener=lambda p: (opened_paths.append(p) or True))
                ok_l, _ = ctrl.open_config_file("layout", opener=lambda p: (opened_paths.append(p) or True))
                ok_p, _ = ctrl.open_config_file("ext_note", opener=lambda p: (opened_paths.append(p) or True))
                ok_bad, _ = ctrl.open_config_file("../evil", opener=lambda _p: True)
                self.assertTrue(ok_s and ok_l and ok_p)
                self.assertFalse(ok_bad)
                self.assertEqual(opened_paths[0], host.settings_path)
                self.assertEqual(opened_paths[1], host.layout_path)
                self.assertEqual(opened_paths[2], roots.plugin_config_path("ext_note"))

                # 2. 无未保存草稿时：外部修改 settings.json 与插件 config.json -> 检测到变更 -> 用户确认后 reloadFromDisk()
                disk_settings = json.loads(host.settings_path.read_text(encoding="utf-8"))
                disk_settings["theme"] = "light"
                host.settings_path.write_text(
                    json.dumps(disk_settings, ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )
                plugin_cfg_path = roots.plugin_config_path("ext_note")
                plugin_cfg_path.write_text(
                    json.dumps({"note": "edited_externally"}, ensure_ascii=False),
                    encoding="utf-8",
                )

                detected_events: list[tuple[list[str], bool]] = []
                ctrl.externalChangesDetected.connect(
                    lambda files, has_draft: detected_events.append((list(files), bool(has_draft)))
                )
                changed = ctrl.checkExternalChanges()
                self.assertIn("settings.json", changed)
                self.assertIn("plugins/ext_note/config.json", changed)
                self.assertEqual(detected_events[-1][1], False)

                # 用户未确认前不会静默改内存
                self.assertEqual(ctrl.theme, "auto")

                # 用户确认重载后，settings 与插件配置均同步刷新
                self.assertTrue(ctrl.reloadFromDisk())
                self.assertEqual(ctrl.theme, "light")
                self.assertEqual(
                    ctrl._containers["ext_note"].collect_settings_draft().get("note"),
                    "edited_externally",
                )
                self.assertEqual(ctrl.checkExternalChanges(), [])

                # 3. 存在未保存草稿时：外部再次修改 settings.json -> 普通 commitSave 必须拒绝静默覆盖
                ctrl.setTheme("dark")
                self.assertTrue(ctrl.dirty)
                disk_settings["theme"] = "auto"
                host.settings_path.write_text(
                    json.dumps(disk_settings, ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )
                conflicts: list[list[str]] = []
                ctrl.externalSaveConflict.connect(lambda files: conflicts.append(list(files)))

                self.assertFalse(ctrl.commitSave())
                self.assertEqual(len(conflicts), 1)
                self.assertIn("settings.json", conflicts[0])
                # 磁盘内容未被静默覆盖，用户草稿也未被静默丢弃
                self.assertEqual(json.loads(host.settings_path.read_text(encoding="utf-8"))["theme"], "auto")
                self.assertEqual(ctrl.theme, "dark")
                self.assertTrue(ctrl.dirty)

                # 4. 用户二次明确确认覆盖：forceCommitSave() 成功写入并清除冲突基线
                self.assertTrue(ctrl.forceCommitSave())
                self.assertFalse(ctrl.dirty)
                self.assertEqual(json.loads(host.settings_path.read_text(encoding="utf-8"))["theme"], "dark")
                self.assertEqual(ctrl.checkExternalChanges(), [])
            finally:
                ctrl.dispose()


if __name__ == "__main__":
    unittest.main()
