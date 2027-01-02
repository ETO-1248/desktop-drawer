"""DeskDrawer 关于页信息、开源许可证读取、第三方组件声明与 GitHub 更新检查工具。"""

from __future__ import annotations

from importlib import metadata
import json
from pathlib import Path
import platform
import re
import subprocess
import sys
from typing import Any
from urllib.request import Request, urlopen

from desktop_drawer import __version__ as PACKAGE_VERSION


def format_display_version(raw: str) -> str:
    """将 PEP 440 版本号（如 0.1.0b1）格式化为易读展示版本（如 0.1.0-beta.1）。"""
    text = str(raw or "").strip().lstrip("vV")
    m = re.fullmatch(r"(\d+(?:\.\d+)*)(a|b|rc)(\d+)", text)
    if m:
        stage = {"a": "alpha", "b": "beta", "rc": "rc"}[m.group(2)]
        return f"{m.group(1)}-{stage}.{m.group(3)}"
    return text or "0.1.0-beta.2"


APP_VERSION = format_display_version(PACKAGE_VERSION)
GITHUB_REPO_OWNER = "ETO-1248"
GITHUB_REPO_NAME = "desktop-drawer"
GITHUB_REPO_URL = f"https://github.com/{GITHUB_REPO_OWNER}/{GITHUB_REPO_NAME}"
GITHUB_ISSUES_URL = f"{GITHUB_REPO_URL}/issues"
GITHUB_RELEASES_URL = f"{GITHUB_REPO_URL}/releases"
BILIBILI_URL = "https://b23.tv/VaU04F1"

_USER_AGENT = f"DeskDrawer/{PACKAGE_VERSION} (https://github.com/ETO-1248/desktop-drawer)"


def _repo_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[3]


def read_app_version() -> str:
    return APP_VERSION


def _read_git_head_fast(repo_root: Path) -> str | None:
    """直接解析 .git/HEAD 与 refs/，避免 Windows 启动期拉起 2 次 git.exe 子进程（耗时 <0.1ms）。"""
    git_entry = repo_root / ".git"
    if not git_entry.exists():
        return "release"
    git_dir = git_entry
    if git_entry.is_file():
        # 支持 git worktree / submodule 的 gitdir 指针文件
        try:
            line = git_entry.read_text(encoding="utf-8").strip()
            if line.lower().startswith("gitdir:"):
                pointed = Path(line.split(":", 1)[1].strip())
                git_dir = pointed if pointed.is_absolute() else (repo_root / pointed).resolve()
        except OSError:
            return None
    head_file = git_dir / "HEAD"
    if not head_file.is_file():
        return None
    try:
        head_text = head_file.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    if not head_text:
        return None
    if head_text.startswith("ref:"):
        ref_rel = head_text.split(":", 1)[1].strip()
        branch = ref_rel.removeprefix("refs/heads/")
        ref_file = git_dir / ref_rel
        sha = ""
        if ref_file.is_file():
            try:
                sha = ref_file.read_text(encoding="utf-8").strip()[:7]
            except OSError:
                sha = ""
        if not sha:
            packed = git_dir / "packed-refs"
            if packed.is_file():
                try:
                    for raw in packed.read_text(encoding="utf-8").splitlines():
                        if raw.startswith("#") or " " not in raw:
                            continue
                        obj_sha, ref_name = raw.split(" ", 1)
                        if ref_name.strip() == ref_rel:
                            sha = obj_sha.strip()[:7]
                            break
                except OSError:
                    pass
        if sha:
            return f"{sha} ({branch})" if branch else sha
        return None
    # detached HEAD 直接包含完整 40 位 SHA
    return head_text[:7]


def read_git_commit(repo_root: Path | None = None) -> str:
    """读取当前仓库短 Commit 与分支名（优先纯文件解析，无 git 环境时返回 'release'/'local'）。"""
    root = repo_root if repo_root is not None else _repo_root()
    fast = _read_git_head_fast(root)
    if fast is not None:
        return fast
    if not (root / ".git").exists():
        return "release"
    try:
        rev = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=str(root),
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=2.0,
        ).strip()
        branch = subprocess.check_output(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=str(root),
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=2.0,
        ).strip()
        if rev and branch:
            return f"{rev} ({branch})"
        return rev or "local"
    except Exception:
        return "local"


def read_runtime_summary() -> str:
    py_ver = platform.python_version()
    parts = [f"Python {py_ver}"]
    for pkg in ("PySide6", "RinUI"):
        try:
            parts.append(f"{pkg} {metadata.version(pkg)}")
        except Exception:
            pass
    return " · ".join(parts)


def read_license_text() -> str:
    path = _repo_root() / "LICENSE"
    if path.is_file():
        try:
            return path.read_text(encoding="utf-8").strip()
        except Exception:
            pass
    return (
        "MIT License\n\n"
        "Copyright (c) 2026 ETO-1248\n\n"
        "Permission is hereby granted, free of charge, to any person obtaining a copy "
        "of this software and associated documentation files (the \"Software\"), to deal "
        "in the Software without restriction."
    )


def third_party_projects() -> list[dict[str, str]]:
    """返回项目使用的开源组件与协议清单。"""
    return [
        {
            "name": "PySide6 (Qt for Python)",
            "license": "LGPL-3.0 / GPL-2.0",
            "url": "https://doc.qt.io/qtforpython-6/",
            "desc": "Cross-platform Qt 6 GUI, QML & system tray bindings",
        },
        {
            "name": "RinUI",
            "license": "MIT License",
            "url": "https://github.com/RinLit-233-shiroko/Rin-UI",
            "desc": "Windows 11 Fluent Design QML component library",
        },
        {
            "name": "Open-Meteo & MET Norway",
            "license": "CC BY 4.0 / Open Data",
            "url": "https://open-meteo.com/",
            "desc": "Keyless global weather forecast & geocoding APIs",
        },
        {
            "name": "ClassIsland & CSES",
            "license": "Open Timetable Ecosystem",
            "url": "https://github.com/ClassIsland/ClassIsland",
            "desc": "Compatible timetable profile & YAML schedule formats",
        },
    ]


def _parse_semver_tuple(raw: str) -> tuple[tuple[int, ...], int, int]:
    """解析版本为 ((major, minor, patch), stage_rank, pre_num)，保证 alpha < beta < rc < 正式版。"""
    text = str(raw or "").strip().lstrip("vV").lower()
    if not text:
        return ((0, 0, 0), 3, 0)
    m = re.match(r"^(\d+(?:\.\d+)*)(?:[-.]?(alpha|a|beta|b|rc)[-.]?(\d*))?", text)
    if not m:
        return ((0, 0, 0), 3, 0)
    nums = [int(part) for part in m.group(1).split(".") if part.isdigit()]
    while len(nums) < 3:
        nums.append(0)
    stage_raw = m.group(2)
    if not stage_raw:
        return (tuple(nums), 3, 0)
    stage_rank = {"a": 0, "alpha": 0, "b": 1, "beta": 1, "rc": 2}.get(stage_raw, 3)
    pre_num = int(m.group(3)) if m.group(3) else 0
    return (tuple(nums), stage_rank, pre_num)


def _http_get_github_json(url: str, timeout: float = 6.0) -> Any:
    req = Request(
        url,
        headers={
            "User-Agent": _USER_AGENT,
            "Accept": "application/vnd.github+json",
        },
    )
    with urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _pick_latest_release(releases: Any) -> tuple[str, str] | None:
    """从 GitHub Releases 列表（含 Pre-release，排除 draft）或单个 Release 对象中选出最高版本。"""
    if isinstance(releases, dict):
        items = [releases]
    elif isinstance(releases, list):
        items = releases
    else:
        return None
    best_tuple: tuple[tuple[int, ...], int, int] | None = None
    best_pair: tuple[str, str] | None = None
    for rel in items:
        if not isinstance(rel, dict) or rel.get("draft"):
            continue
        tag = str(rel.get("tag_name") or "").strip()
        if not tag:
            continue
        ver_tuple = _parse_semver_tuple(tag)
        if best_tuple is None or ver_tuple > best_tuple:
            best_tuple = ver_tuple
            html_url = str(rel.get("html_url") or GITHUB_RELEASES_URL).strip()
            best_pair = (tag, html_url)
    return best_pair


def check_github_updates(
    *,
    channel: str = "release",
    current_version: str = APP_VERSION,
    current_commit: str = "",
    timeout: float = 6.0,
) -> dict[str, Any]:
    """检查 GitHub 最新发行版（含 alpha/beta/rc 预发行版）或 main 分支最新提交。"""
    ch = "main" if str(channel).strip().lower() == "main" else "release"
    if ch == "release":
        try:
            releases = _http_get_github_json(
                f"https://api.github.com/repos/{GITHUB_REPO_OWNER}/{GITHUB_REPO_NAME}/releases?per_page=20",
                timeout=timeout,
            )
            picked = _pick_latest_release(releases)
            if picked is not None:
                tag, html_url = picked
                has_update = _parse_semver_tuple(tag) > _parse_semver_tuple(current_version)
                return {
                    "ok": True,
                    "channel": "release",
                    "has_update": has_update,
                    "latest_label": tag,
                    "url": html_url,
                }
        except Exception:
            # 仓库暂无任何 Release 时自动回退到 main 最新提交比对
            pass

    commit_info = _http_get_github_json(
        f"https://api.github.com/repos/{GITHUB_REPO_OWNER}/{GITHUB_REPO_NAME}/commits/main",
        timeout=timeout,
    )
    sha = str(commit_info.get("sha") or "").strip()[:7]
    html_url = str(commit_info.get("html_url") or GITHUB_REPO_URL).strip()
    local_sha = str(current_commit or "").split("(", 1)[0].strip()[:7]
    has_update = bool(sha and local_sha and local_sha not in ("local", "release") and sha != local_sha)
    return {
        "ok": True,
        "channel": ch,
        "has_update": has_update,
        "latest_label": sha or current_version,
        "url": html_url,
    }
