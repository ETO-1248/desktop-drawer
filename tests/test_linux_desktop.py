"""Linux（freedesktop / XDG）适配层单元测试。

这些测试在 Windows 上也能运行：涉及平台分支的地方会临时 patch ``sys.platform``。
"""
from __future__ import annotations

import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from desktop_drawer.modules.launcher import linux_desktop
from desktop_drawer.modules.launcher import model as launcher_model
from desktop_drawer.modules.launcher.linux_desktop import (
    desktop_exec_argv,
    find_icon_path,
    launch_desktop_entry,
    parse_desktop_entry,
)
from desktop_drawer.utils import app_paths, autostart


SAMPLE_DESKTOP = """\
[Desktop Entry]
Type=Application
Name=Text Editor
Name[zh_CN]=文本编辑器
Exec=env FOO=1 "/usr/bin/gedit" --new-window %U
Icon=org.gnome.gedit
Path=~
Terminal=false
TryExec=gedit

[Desktop Action new-window]
Name=New Window
Exec=gedit --new-window %U
"""


class LinuxDesktopEntryTest(unittest.TestCase):
    def test_parse_desktop_entry_fields_and_localized_name(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            desktop = Path(tmp) / "org.gnome.gedit.desktop"
            desktop.write_text(SAMPLE_DESKTOP, encoding="utf-8")
            entry = parse_desktop_entry(desktop, locale="zh_CN")
            self.assertIsNotNone(entry)
            assert entry is not None
            self.assertEqual(entry.name, "文本编辑器")
            self.assertEqual(entry.exec_argv, ("env", "FOO=1", "/usr/bin/gedit", "--new-window"))
            self.assertEqual(entry.icon, "org.gnome.gedit")
            self.assertEqual(entry.try_exec, "gedit")
            english = parse_desktop_entry(desktop, locale="en_US")
            assert english is not None
            self.assertEqual(english.name, "Text Editor")

    def test_exec_field_codes_and_quotes(self) -> None:
        self.assertEqual(
            desktop_exec_argv('"/opt/My App/run" --flag %F %% --file=%f'),
            ("/opt/My App/run", "--flag", "%", "--file="),
        )
        self.assertEqual(desktop_exec_argv(""), ())

    def test_launch_desktop_entry_uses_argv_and_workdir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workdir = Path(tmp) / "work"
            workdir.mkdir()
            desktop = Path(tmp) / "demo.desktop"
            workdir_for_desktop = str(workdir).replace("\\", "/")
            desktop.write_text(
                "[Desktop Entry]\nType=Application\nName=Demo\n"
                f"Exec=/bin/echo \"hello world\" %U\nPath={workdir_for_desktop}\n",
                encoding="utf-8",
            )
            calls: list[dict] = []

            def fake_popen(argv, **kwargs):
                calls.append({"argv": argv, **kwargs})
                return object()

            ok, detail = launch_desktop_entry(desktop, spawner=fake_popen)
            self.assertTrue(ok, detail)
            self.assertEqual(calls[0]["argv"], ["/bin/echo", "hello world"])
            self.assertEqual(calls[0]["cwd"], str(workdir))
            self.assertFalse(calls[0]["shell"])

            broken = Path(tmp) / "broken.desktop"
            broken.write_text("[Desktop Entry]\nType=Application\nName=Broken\n", encoding="utf-8")
            self.assertEqual(launch_desktop_entry(broken, spawner=fake_popen), (False, "desktop_entry_no_exec"))

    def test_find_icon_path_in_xdg_hicolor(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_home = Path(tmp) / "data"
            icon = data_home / "icons/hicolor/64x64/apps/demo-app.png"
            icon.parent.mkdir(parents=True)
            icon.write_bytes(b"png")
            linux_desktop._scan_icon_roots.cache_clear()
            try:
                with patch.dict(os.environ, {"XDG_DATA_HOME": str(data_home)}):
                    self.assertEqual(find_icon_path("demo-app"), icon)
                    self.assertIsNone(find_icon_path("no-such-icon-name"))
            finally:
                linux_desktop._scan_icon_roots.cache_clear()

    def test_validate_target_linux_desktop_and_ms_settings(self) -> None:
        self.assertEqual(
            launcher_model.validate_target("ms-settings:", platform_name="win32"), (True, "uri")
        )
        self.assertEqual(
            launcher_model.validate_target("ms-settings:", platform_name="linux"), (False, "uri")
        )
        with tempfile.TemporaryDirectory() as tmp:
            desktop = Path(tmp) / "demo.desktop"
            desktop.write_text(
                "[Desktop Entry]\nType=Application\nName=Demo\nExec=/bin/true\n",
                encoding="utf-8",
            )
            self.assertEqual(
                launcher_model.validate_target(str(desktop), platform_name="linux"), (True, "path")
            )
            broken = Path(tmp) / "broken.desktop"
            broken.write_text("[Desktop Entry]\nType=Application\nName=Broken\n", encoding="utf-8")
            self.assertEqual(
                launcher_model.validate_target(str(broken), platform_name="linux"), (False, "path")
            )

    def test_pin_desktop_copies_and_uses_entry_name(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            src = base / "gedit.desktop"
            src.write_text(SAMPLE_DESKTOP, encoding="utf-8")
            sc_dir = base / "shortcuts"
            with patch.object(launcher_model.sys, "platform", "linux"):
                pinned = launcher_model.pin_dropped_path(src.as_uri(), sc_dir)
            self.assertIsNotNone(pinned)
            assert pinned is not None
            self.assertEqual(pinned["label"], "Text Editor")
            self.assertTrue(pinned["shortcut_path"].endswith(".desktop"))
            self.assertEqual(pinned["target"], pinned["shortcut_path"])
            self.assertTrue(Path(pinned["shortcut_path"]).is_file())
            launcher_model.cleanup_managed_shortcut(pinned, sc_dir)
            self.assertFalse(Path(pinned["shortcut_path"]).exists())

    def test_localized_linux_defaults(self) -> None:
        def tr(key: str) -> str:
            return key

        with patch.object(launcher_model.sys, "platform", "linux"):
            items = launcher_model.localized_default_items(tr)
        self.assertEqual(items[0]["target"], "~")
        self.assertEqual(items[1]["target"], "x-terminal-emulator")
        self.assertTrue(items[3]["target"].startswith("https://github.com/"))


class LinuxSystemIntegrationTest(unittest.TestCase):
    def test_linux_autostart_desktop_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            config_home = Path(tmp) / "config"
            env = {"XDG_CONFIG_HOME": str(config_home)}
            with patch.dict(os.environ, env), patch.object(autostart.sys, "platform", "linux"):
                self.assertTrue(autostart.is_autostart_supported())
                self.assertFalse(autostart.is_autostart_enabled())
                cmd = autostart.build_launch_command()
                self.assertIn("desktop_drawer", cmd)
                ok, detail = autostart.set_autostart_enabled(True)
                self.assertTrue(ok, detail)
                autostart_file = config_home / "autostart" / "deskdrawer.desktop"
                self.assertTrue(autostart_file.is_file())
                text = autostart_file.read_text(encoding="utf-8")
                self.assertIn("[Desktop Entry]", text)
                self.assertIn("Type=Application", text)
                self.assertIn("Exec=", text)
                self.assertNotIn("Terminal=true", text)
                self.assertTrue(autostart.is_autostart_enabled())
                ok, detail = autostart.set_autostart_enabled(False)
                self.assertTrue(ok, detail)
                self.assertFalse(autostart_file.exists())
                self.assertFalse(autostart.is_autostart_enabled())

    def test_app_paths_follow_xdg_on_linux(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            env = {
                "XDG_DATA_HOME": str(base / "data-home"),
                "XDG_CACHE_HOME": str(base / "cache-home"),
                "XDG_STATE_HOME": str(base / "state-home"),
            }
            with patch.dict(os.environ, env), patch.object(app_paths.sys, "platform", "linux"):
                paths = app_paths.resolve_app_paths()
            self.assertEqual(paths.data_root, base / "data-home" / "DeskDrawer" / "data")
            self.assertEqual(paths.cache_root, base / "cache-home" / "DeskDrawer")
            self.assertEqual(paths.logs_root, base / "state-home" / "DeskDrawer" / "logs")
            self.assertEqual(paths.plugin_root, base / "data-home" / "DeskDrawer" / "Plugin")
            self.assertEqual(paths.defaults_root, paths.app_root / "data")

    def test_bootstrap_copies_missing_defaults_only(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            defaults = base / "defaults"
            (defaults / "modules" / "clock").mkdir(parents=True)
            (defaults / "modules" / "clock" / "config.json").write_text("{}", encoding="utf-8")
            (defaults / "layout.json").write_text('{"default": true}', encoding="utf-8")
            (defaults / "plugins").mkdir()
            (defaults / "plugins" / "secret.json").write_text("{}", encoding="utf-8")
            (defaults / "modules" / "launcher" / "shortcuts").mkdir(parents=True)
            (defaults / "modules" / "launcher" / "shortcuts" / "x.lnk").write_text("x", encoding="utf-8")

            data_root = base / "userdata"
            data_root.mkdir()
            (data_root / "layout.json").write_text('{"user": true}', encoding="utf-8")
            paths = app_paths.AppPaths(
                app_root=base / "app",
                data_root=data_root,
                cache_root=base / "cache",
                logs_root=base / "logs",
                plugin_root=base / "Plugin",
                defaults_root=defaults,
            )
            with patch.object(app_paths.sys, "platform", "linux"):
                app_paths.bootstrap_user_data(paths)
            self.assertEqual((data_root / "layout.json").read_text(encoding="utf-8"), '{"user": true}')
            self.assertEqual(
                (data_root / "modules" / "clock" / "config.json").read_text(encoding="utf-8"), "{}"
            )
            self.assertFalse((data_root / "plugins").exists())
            self.assertFalse((data_root / "modules" / "launcher" / "shortcuts").exists())


if __name__ == "__main__":
    unittest.main()
