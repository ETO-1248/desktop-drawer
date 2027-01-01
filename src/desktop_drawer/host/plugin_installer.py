"""DeskDrawer 第三方插件校验、安装（文件夹 / ZIP 压缩包）与卸载器。

设计要点：
- 支持从本地文件夹或 `.zip` 压缩包安装第三方插件，零额外第三方依赖。
- 压缩包解压前逐项校验防 Zip-Slip 路径穿越，拒绝绝对路径与 `..` 逃逸。
- 安装前在临时隔离目录中执行完整契约校验（`plugin.py`、`create_plugin()`、`PluginManifest`、
  `source=third_party`、`api_version=1`、ID 合法性、不与官方重名、以及临时 `PluginContainer` 挂载与视图 QML 校验），
  全部通过后才原子落盘到 `Plugin/<manifest.id>/`，失败自动回滚不留脏文件。
- 卸载仅移除 `Plugin/<id>/` 代码目录，默认保留 `data/plugins/<id>/config.json` 以免误删用户数据。
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import shutil
import tempfile
import zipfile

from desktop_drawer.contracts.plugin import (
    DrawerPlugin,
    DrawerView,
    PluginManifest,
    PluginSource,
)
from desktop_drawer.contracts.storage import StorageRoots
from desktop_drawer.host.container import PluginContainer
from desktop_drawer.host.context import EventBus, HostContextImpl
from desktop_drawer.host.manager import SUPPORTED_API_VERSION, HostManager
from desktop_drawer.utils.i18n import LocaleManager

_LOCALES_DIR = Path(__file__).resolve().parents[1] / "locales"
_IGNORE_PATTERNS = shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo", ".DS_Store", "Thumbs.db")


@dataclass(frozen=True)
class InstallResult:
    """一次第三方插件校验与安装的结果。"""

    ok: bool
    plugin_id: str = ""
    name: str = ""
    version: str = ""
    target_dir: Path | None = None
    replaced: bool = False
    message: str = ""


def _safe_extract_zip(zip_path: Path, dest_dir: Path) -> None:
    """安全解压 ZIP 到目标目录，阻止任何绝对路径或 `..` 路径穿越。"""
    dest_resolved = dest_dir.resolve()
    with zipfile.ZipFile(zip_path, "r") as zf:
        for info in zf.infolist():
            raw_name = info.filename
            if not raw_name or raw_name.startswith(("/", "\\")):
                raise ValueError(f"压缩包包含非法绝对路径: {raw_name}")
            parts = Path(raw_name).parts
            if ".." in parts:
                raise ValueError(f"压缩包包含非法路径穿越: {raw_name}")
            target = (dest_resolved / raw_name).resolve()
            if not target.is_relative_to(dest_resolved):
                raise ValueError(f"压缩包条目越出目标目录: {raw_name}")
        zf.extractall(dest_resolved)


def _locate_plugin_root(extracted_dir: Path) -> Path | None:
    """在解压目录中定位包含 plugin.py 的插件根目录（支持平铺或单层子目录包装）。"""
    if (extracted_dir / "plugin.py").is_file():
        return extracted_dir
    entries = [
        p
        for p in extracted_dir.iterdir()
        if not p.name.startswith(".") and p.name != "__MACOSX"
    ]
    dirs = [p for p in entries if p.is_dir()]
    if len(dirs) == 1 and (dirs[0] / "plugin.py").is_file():
        return dirs[0]
    return None


def _validate_candidate_dir(
    candidate_dir: Path,
    *,
    roots: StorageRoots,
    official_ids: set[str],
) -> tuple[bool, PluginManifest | None, str]:
    """在隔离临时目录中完整校验候选插件子包（扫描契约 + 试挂载 + 视图 QML 存在性）。"""
    if not (candidate_dir / "plugin.py").is_file():
        return False, None, "目录中缺少必需的 plugin.py 入口文件"

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        tmp_roots = StorageRoots(
            data_root=tmp / "data",
            cache_root=tmp / ".cache",
            logs_root=tmp / "logs",
        )
        empty_off = tmp / "empty_official"
        empty_off.mkdir(parents=True, exist_ok=True)
        stage_plugins = tmp / "Plugin"
        stage_plugins.mkdir(parents=True, exist_ok=True)

        # 第一步：用 HostManager 试加载，提取并校验 manifest
        probe_host = HostManager(
            tmp_roots,
            official_modules_dir=empty_off,
            third_party_plugin_dir=stage_plugins,
        )
        try:
            probe_plugin = probe_host._load_plugin(candidate_dir, PluginSource.THIRD_PARTY)
        except Exception as exc:
            return False, None, f"加载 plugin.py 失败: {exc}"

        manifest = getattr(probe_plugin, "manifest", None)
        if not isinstance(manifest, PluginManifest):
            return False, None, "create_plugin() 返回对象缺少有效的 PluginManifest"
        try:
            roots.validate_component_id(manifest.id)
        except ValueError as exc:
            return False, None, str(exc)
        if manifest.source is not PluginSource.THIRD_PARTY:
            return (
                False,
                None,
                f"manifest.source 必须为 third_party（当前为 {manifest.source.value}）",
            )
        if manifest.api_version != SUPPORTED_API_VERSION:
            return (
                False,
                None,
                f"不支持的 api_version={manifest.api_version}（当前支持 {SUPPORTED_API_VERSION}）",
            )
        if manifest.id in official_ids:
            return False, None, f"插件 ID '{manifest.id}' 与官方内置模块重名，已拒绝安装"
        if not isinstance(probe_plugin, DrawerPlugin):
            return False, None, "create_plugin() 返回对象未实现 DrawerPlugin 契约"

        # 第二步：按标准目录名 <manifest.id> 复制并走完整 HostManager.scan() + PluginContainer 试挂载
        staged_pkg = stage_plugins / manifest.id
        shutil.copytree(candidate_dir, staged_pkg, ignore=_IGNORE_PATTERNS)

        scan = probe_host.scan()
        if scan.tombstones:
            first = next(iter(scan.tombstones.values()))
            return False, None, f"插件校验未通过: {first.detail}"
        if len(scan.plugins) != 1:
            return False, None, "插件扫描未发现可挂载的插件实例"

        discovered = scan.plugins[0]
        i18n = LocaleManager(_LOCALES_DIR, language="auto")
        probe_host.register_locales(i18n, scan)
        ctx = HostContextImpl(
            plugin_id=manifest.id,
            source=PluginSource.THIRD_PARTY,
            roots=tmp_roots,
            locale_manager=i18n,
            event_bus=EventBus(),
        )
        container = PluginContainer(plugin=discovered.plugin, context=ctx)
        try:
            view = container.mount_content()
            if not isinstance(view, DrawerView):
                reason = (
                    container.last_fault.message
                    if container.last_fault is not None
                    else "create_view() 未返回有效 DrawerView"
                )
                return False, None, f"插件试挂载失败: {reason}"
        finally:
            container.dispose()

    return True, manifest, ""


def validate_and_install_plugin(
    source_path: Path,
    *,
    plugin_dir: Path,
    roots: StorageRoots,
    official_ids: set[str],
) -> InstallResult:
    """校验并安装第三方插件（支持目录或 .zip 压缩包）到 Plugin/<manifest.id>/。"""
    src = Path(source_path)
    if not src.exists():
        return InstallResult(ok=False, message=f"所选路径不存在: {src}")

    with tempfile.TemporaryDirectory() as extract_td:
        candidate: Path
        if src.is_dir():
            candidate = src
        elif src.is_file() and src.suffix.lower() == ".zip":
            extract_root = Path(extract_td) / "extracted"
            extract_root.mkdir(parents=True, exist_ok=True)
            try:
                _safe_extract_zip(src, extract_root)
            except (zipfile.BadZipFile, ValueError, OSError) as exc:
                return InstallResult(ok=False, message=f"压缩包解压或安全校验失败: {exc}")
            located = _locate_plugin_root(extract_root)
            if located is None:
                return InstallResult(
                    ok=False,
                    message="压缩包内未找到有效的插件子包（需在顶层或单层子目录中包含 plugin.py）",
                )
            candidate = located
        else:
            return InstallResult(ok=False, message="仅支持选择插件文件夹或 .zip 压缩包")

        ok, manifest, err = _validate_candidate_dir(
            candidate, roots=roots, official_ids=official_ids
        )
        if not ok or manifest is None:
            return InstallResult(ok=False, message=err or "插件校验未通过")

        plugin_dir.mkdir(parents=True, exist_ok=True)
        target_dir = plugin_dir / manifest.id
        staging_dir = plugin_dir / f".staging_{manifest.id}"
        backup_dir = plugin_dir / f".backup_{manifest.id}"

        # 清理可能残留的临时目录
        for stale in (staging_dir, backup_dir):
            if stale.exists():
                shutil.rmtree(stale, ignore_errors=True)

        replaced = target_dir.exists()
        try:
            shutil.copytree(candidate, staging_dir, ignore=_IGNORE_PATTERNS)
            if replaced:
                target_dir.rename(backup_dir)
            staging_dir.rename(target_dir)
            if backup_dir.exists():
                shutil.rmtree(backup_dir, ignore_errors=True)
        except Exception as exc:
            if not target_dir.exists() and backup_dir.exists():
                try:
                    backup_dir.rename(target_dir)
                except OSError:
                    pass
            if staging_dir.exists():
                shutil.rmtree(staging_dir, ignore_errors=True)
            return InstallResult(ok=False, message=f"写入插件目录失败: {exc}")

        action_text = "更新" if replaced else "安装"
        return InstallResult(
            ok=True,
            plugin_id=manifest.id,
            name=manifest.name,
            version=manifest.version,
            target_dir=target_dir,
            replaced=replaced,
            message=f"已成功{action_text}插件「{manifest.name}」({manifest.id})",
        )


def uninstall_plugin(
    plugin_id: str,
    *,
    plugin_dir: Path,
    roots: StorageRoots,
) -> tuple[bool, str]:
    """安全卸载第三方插件代码目录（保留 data/plugins/<id>/config.json 避免误删用户配置）。"""
    try:
        safe_id = roots.validate_component_id(plugin_id)
    except ValueError as exc:
        return False, str(exc)

    target_dir = (plugin_dir / safe_id).resolve()
    base_dir = plugin_dir.resolve()
    if not target_dir.is_relative_to(base_dir) or target_dir == base_dir:
        return False, "非法插件目录路径"
    if not target_dir.exists():
        return False, f"插件目录不存在: {safe_id}"
    try:
        shutil.rmtree(target_dir)
        return True, f"已卸载插件 {safe_id}"
    except OSError as exc:
        return False, f"卸载插件失败: {exc}"
