# DeskDrawer

面向教学大屏与 PC 桌面的非侵入式右侧边栏抽屉。

基于 **Python 3.11+ / PySide6 / RinUI**，采用**无外框、每卡独立抽屉**与全组件独立子包设计，支持单卡独立收起与行为控制、换序（`↑`/`↓`）、高度调整、独立大型设置窗口（总控）、单插件错误隔离与原子存盘。

> **当前状态（`v0.1.0-beta.1`，`deb` 分支）**：Windows 桌面版主要功能已落地——右侧无框抽屉主窗口、**窗口层级驻留（`host/z_order.py`）与多屏/DPI 自适应贴边重算（`window/dpi_utils.py`）**、独立总控设置窗口、RinUI 托盘菜单、7 个官方组件（`clock` / `dday` / `news` / `schedule` / `banner` / `launcher` / `weather`）、**第三方插件完整加载链路与独立「插件」管理页（文件夹 / `.zip` 自动校验安装、热挂载、卸载与墓碑清理）**、**外部编辑器兜底打开与外部修改检测提示**、4 种语言（`zh_CN` / `zh_TW` / `en_US` / `ja_JP`）、主题与全局字体、NTP 校时、开机自启、日志控制、教学安全模式、关于页与更新检查、原子持久化与 Schema 迁移、Windows 打包脚本。**本 `deb` 分支新增 Linux（Debian/Ubuntu）适配与 `.deb` 打包**：XDG 用户目录、`.desktop` 启动器、XDG 开机自启、Linux 侧的 Qt 窗口层级回退和 GitHub Actions 构建工作流。**插件热重载、权限沙箱、全模块统一调度重构与 macOS 适配仍在规划中**。详见 [`ARCHITECTURE.md`](./ARCHITECTURE.md)、[`docs/plugins.md`](./docs/plugins.md) 与 [`docs/handover-notes.md`](./docs/handover-notes.md)。

## 平台支持

- **Windows 10/11 x64 / Windows 11 ARM64**：功能完整（Win32 窗口层级、`.lnk`/`.url` 启动器、注册表自启、Win32 图标提取、低完整性检测）。验证环境：Windows x64 / Python 3.14.0 / PySide6 6.12.1 / RinUI 0.5.0。
- **Linux x64（Debian/Ubuntu 系，本 `deb` 分支）**：PySide6 运行时随 `.deb` 一起打包，不要求系统已安装 Python 或 PySide6；使用 XDG 用户目录、freedesktop `.desktop` 启动器（解析 Name/Exec/Icon/TryExec 与图标主题）和 XDG autostart。窗口层级在 Linux 上使用 Qt 标志回退（`WindowStaysOnBottomHint` 等，取决于窗口管理器）；Wayland 会话下若存在 XWayland 会自动优先走 `xcb`，纯 Wayland 的贴边/置底/区域 mask 可能受限。
- **macOS 尚未适配**。Linux 桌面环境差异较大，托盘（GNOME 需要 AppIndicator 扩展）、窗口层级与输入法需在目标实机上继续验证。

## 本地开发环境

- **解释器**：Python 3.11+（当前验证环境为 Windows x64 / Python 3.14.0；PySide6 6.12.1 支持 `<3.16`）。
- **直接依赖**：`PySide6==6.12.1`、`RinUI==0.5.0`（RinUI 0.5.0 要求 `pyside6>=6.9.3`，并会带入 `darkdetect`、`pywin32` 等传递依赖）。
- **开发工具**：`pytest==9.2.0`、`pytest-qt==4.5.0`、`ruff==0.17.8`。

> 虚拟环境不放进仓库：下面示例把 `.venv` 建在仓库父目录（`..\.venv`），仓库内只保留项目文件。

```powershell
# 在仓库根目录执行（PowerShell）
python -m venv ..\.venv
..\.venv\Scripts\python -m pip install -e ".[dev]"

# 运行测试（tests/ 位于仓库内）
..\.venv\Scripts\python -m pytest tests -q
# 受限沙箱中如遇 pytest 缓存临时目录权限告警，可追加 -p no:cacheprovider

# 启动 DeskDrawer（右侧抽屉主窗口 + 独立总控 + 系统托盘）
..\.venv\Scripts\python -m desktop_drawer.app
# 等价的模块入口：..\.venv\Scripts\python -m desktop_drawer
```

Linux 源码运行（Debian/Ubuntu）：

```bash
python3 -m venv ../.venv
. ../.venv/bin/activate
pip install -e ".[dev]"
QT_QPA_PLATFORM=offscreen pytest tests -q
python -m desktop_drawer.app
```

直接运行源码时，Linux 也会使用 `~/.local/share/DeskDrawer/data` 作为用户配置目录（首次启动从仓库 `data/` 补齐缺失的默认文件），不改写仓库里的默认配置。

## Windows 打包

仓库提供可重复的 PyInstaller `onedir` 打包脚本 [`scripts/build_windows.ps1`](./scripts/build_windows.ps1)（打包工具 PyInstaller 不作为运行期依赖写入 `pyproject.toml`）：

```powershell
# 1. 一次性安装 PyInstaller 到仓库外虚拟环境
..\.venv\Scripts\python -m pip install pyinstaller

# 2. 执行打包（默认输出到仓库外的 ..\dist\DeskDrawer，中间文件在 ..\build\DeskDrawer）
.\scripts\build_windows.ps1

# 可选：自定义 Python 路径 / 输出目录 / 构建后离屏冒烟验证
.\scripts\build_windows.ps1 -PythonExe "..\.venv\Scripts\python.exe" -OutputDir "..\dist" -SmokeTest
```

- **配置复制策略**：脚本从当前仓库 `data/` 复制默认配置，自动排除 `data/plugins/`、`data/modules/launcher/shortcuts/` 以及 `*.bak` / `*.tmp` 等用户运行时数据，并附带 `LICENSE`、`THIRD_PARTY_NOTICES.md` 与 `Plugin/README.md`。
- **部署说明**：分发或拷贝时需将**整个 `DeskDrawer/` 目录**一并复制（不能只拷贝 `DeskDrawer.exe`）；第三方插件直接放入 `DeskDrawer.exe` 同级 `Plugin/<plugin_id>/` 目录即可。

## Linux（deb）打包与安装

本分支面向 Debian / Ubuntu 系 Linux x64（CI 使用 Ubuntu 24.04）。`.deb` 内已打包 PySide6 运行时。请在 Linux 上构建（Windows 不能交叉打包）：

```bash
# 构建机依赖（Ubuntu 24.04 验证）
sudo apt-get install -y python3-venv python3-pip dpkg-dev \
  libegl1 libgl1 libxkbcommon0 libxkbcommon-x11-0 libxcb-cursor0 \
  libxcb-icccm4 libxcb-image0 libxcb-keysyms1 libxcb-randr0 libxcb-render-util0 \
  libxcb-shape0 libxcb-xfixes0 libxcb-xinerama0 libxcb-xkb1 \
  libxcb-render0 libxcb-shm0 libxcb-sync1 libfontconfig1 libfreetype6 \
  libdbus-1-3 libglib2.0-0 fonts-noto-cjk xdg-utils

# 构建（默认在仓库外创建 ../build-deb 与 ../dist-deb）
bash scripts/build_linux_deb.sh

# 安装并启动
sudo apt install ./../dist-deb/DeskDrawer-Linux-x64.deb
deskdrawer
```

- **产物**：`../dist-deb/DeskDrawer-Linux-x64.deb`；安装到 `/opt/deskdrawer/`，注册 `/usr/bin/deskdrawer`、`/usr/share/applications/deskdrawer.desktop` 与 hicolor 图标。
- **用户数据（XDG）**：配置 `~/.local/share/DeskDrawer/data`、第三方插件 `~/.local/share/DeskDrawer/Plugin/<plugin_id>/`、缓存 `~/.cache/DeskDrawer`、日志 `~/.local/state/DeskDrawer/logs`。首次启动从 `/opt/deskdrawer/data` 补齐缺失的默认配置，不覆盖已有文件。
- **开机自启**：写入 `~/.config/autostart/deskdrawer.desktop`（XDG autostart）。
- **启动器**：默认磁贴为文件管理器（`~`）、终端（`x-terminal-emulator`）、问题反馈与项目主页；支持固定 `.desktop`（使用其本地化 Name 与 `Icon=` 主题图标）、文件、文件夹、可执行文件或网址。启动 `.desktop` 按 `Exec=` 的 argv 直接拉起，不经过 shell。
- **Wayland**：`XDG_SESSION_TYPE=wayland` 且存在 `DISPLAY`（XWayland）时自动使用 `xcb`；纯 Wayland 可设置 `QT_QPA_PLATFORM=wayland` 强制原生，但窗口定位/置底/区域 mask 受合成器限制。
- **CI**：`.github/workflows/linux-deb.yml` 在 `ubuntu-24.04` 上运行测试、构建 `.deb`、安装并做离屏启动冒烟，并上传 `DeskDrawer-Linux-deb` 制品。

## 核心特性

- **无外框独立抽屉与窗口层级/多屏自适应**：不包裹外框底板或总标题栏，圆角卡片直接浮在桌面上；窗口透明无边框，并通过区域 mask 只让卡片与边缘标签接收鼠标，其余区域不拦截点击。整列抽屉可统一靠桌面顶部或底部（**默认靠底**）；通过 `host/z_order.py` 支持背景层驻留（默认 `background`）/ 普通 / 置顶三种模式，通过 `window/dpi_utils.py` 支持多显示器选择、拔屏自动回退主屏及 DPI/分辨率变化自动重算贴边。
- **逐抽屉独立行为控制**：**每张卡片即一个独立抽屉**——右上角固定精简 `>` 按钮，点击或右滑仅将该卡片收起为原槽位的右边缘小标签（支持点击/左滑单独拉回），静止态保持极简，悬停显露换序（`↑`/`↓`）、行为设置（齿轮）与底边调高把手（最底部可见卡片的把手移到顶部居中）；**`auto_collapse`（默认关闭）、延迟时间、`allow_swipe`、滑动阈值与防误触死区均按单个抽屉 ID 独立配置**，托盘与总控保留“全部收起 / 全部展开”。
- **集中式总控设置窗口**：通过系统托盘或卡片悬停齿轮调起独立设置窗口，基于 RinUI `FluentWindow` + 左侧导航，包含：
  - **抽屉**：官方 7 个内置抽屉的批量展开/收起、按可见/隐藏/自动收起筛选、逐抽屉进入详情页（模块设置 + 隐藏/折叠 + 外部编辑器打开该组件 `config.json` + 自动收起、延迟、滑动开关、阈值与死区）；
  - **插件**（与“抽屉”同级）：第三方插件专属管理与控制入口——支持从文件夹或 `.zip` 压缩包添加插件（自动防 Zip-Slip 校验、Manifest 与试挂载验证后原子落盘至 `Plugin/<id>/` 并立即热挂载）、打开 `Plugin/` 目录、卸载插件（保留 `data/plugins/` 用户配置）、清理失败/拒载墓碑记录；已安装的第三方插件会同步列在左侧“插件”子菜单下进行独立配置与行为控制；
  - **时间与校时**：本地时间 / NTP 时间来源、服务器、自动同步周期与时区偏移（只计算应用内偏移，**绝不修改操作系统时钟**）；
  - **通用**：界面语言、主题（auto/light/dark）、全局应用字体、列停靠方向、窗口层级、显示屏幕、开机自启、教学安全模式、日志开关与清理、外部编辑器打开 `settings.json` / `layout.json`；
  - **关于**：版本 / Commit / 运行环境信息、GitHub 仓库 / B站主页 / 问题反馈 / 开源许可证入口、可折叠的 MIT 许可证与第三方组件声明、手动与启动自动检查更新。
  - 提供显式保存按钮与 `Ctrl+S`、丢弃草稿（Discard）、未保存修改提示、外部修改检测与冲突确认弹窗、同屏最多 3 条的 Toast 提示；语言/主题先实时作用于当前会话，保存后持久化。
- **多语言支持（i18n）**：核心与各组件子包分别维护 `locales/<lang>.json`（内置 **`zh_CN` / `zh_TW` / `en_US` / `ja_JP`**，按命名空间隔离，支持 `auto` 跟随系统、安全回退链与即时热切换广播，保存后持久化）。
- **全组件独立子包与物理隔离**：
  - 官方内置模块：`src/desktop_drawer/modules/<mod_id>/`（统一含 `__init__.py`、`plugin.py`（导出 `create_plugin()`）、`widget.py`（Python 桥接）、`widget.qml`（内容视图）、`settings.qml`（总控设置页），并按需包含 `model.py` 等业务文件与 `locales/`）
  - 第三方插件：`Plugin/<plugin_id>/`（默认随仓库存在；要求 `plugin.py` 入口与 `create_plugin()`，支持 `widget.qml`、可选 `settings.qml` 与 `locales/`；散落单文件、缺入口、挂载失败或重名冲突在扫描/挂载期拒载并记入墓碑，修复后自动清除）
  - 错误边界与生命周期容器（`host/container.py`），单个组件异常不会拖垮其他抽屉；网络与重 IO 走后台线程，不阻塞 UI。
- **原子持久化、配置隔离与外部编辑器兜底**：用户配置统一存放在 `data/` 下，走防抖 + 临时文件 + `fsync` + `os.replace` 原子写入，损坏自动留存 `.bak` 回退，支持链式 Schema 迁移；支持用系统默认文本编辑器打开 `settings.json`、`layout.json` 及各官方/第三方 `config.json`，回到总控、切页或保存前自动检测外部修改并提示重载或二次确认覆盖（绝不静默覆盖未保存草稿）。缓存与日志分离到 `.cache/` 与 `logs/`。
- **教学安全模式（Safe Mode）**：可在总控“通用”页开关，或启动时加 `--safe-mode`。开启后接管 Qt/QML 消息过滤、屏蔽 Windows 系统级崩溃/错误弹窗；遇到致命异常时尝试静默重启，短时内重启次数超限或拉起失败则直接静默退出；平稳运行 50 秒后重置重启计数。
- **系统集成**：开机自启（Windows `HKCU\...\Run` 注册表键，冻结版用自身 exe，开发版优先 `pythonw.exe`）；NTP 校时（纯 Python SNTP，仅应用内偏移）；GitHub 更新检查（优先检测正式 Release，无 Release 时回退主分支最新提交，可手动或启动自动检查，默认关闭）；日志写入 `logs/deskdrawer.log`，2 MB × 3 份轮转，可在总控关闭或一键删除。

## 内置模块（全部独立子包）

| 模块 | 说明 |
| :--- | :--- |
| `clock` | 时间日期：年/月、日期与星期、时间（分/秒精度可选、12/24 小时制）、**内置中国农历查表（2020–2040，零外部依赖，超出范围自动隐藏）**、左/中/右对齐 |
| `dday` | 倒计日：多条事件（标题、目标日期、自动倒数/正数）、可显示目标日期、按间隔自动轮换与总控编辑 |
| `news` | 公告与资讯：条目含标签、正文与级别（`info` / `success` / `warning` / `urgent`），可设可见条数上限、自动轮换与增删改排序（上下移动） |
| `schedule` | 课表/日程：ClassIsland / CSES 课表导入、ClassIsland 配置导出、单双周轮换、实时上下课进度、课间/教师/已结束课程显示开关、最大可见条数与高度自适应；支持 `.ics` 文件导入、URL 订阅与手动日程事件 |
| `banner` | 文字/标语：多条 Markdown 标语轮换，每条可独立设置换行/横向滚动、字号与颜色预设；展示字体可选系统**全部**已安装字体（默认跟随应用字体） |
| `launcher` | 启动器：4×2 圆角磁贴网格（列数可配），支持文件、文件夹、`.desktop` / `.lnk` / `.url`、网址、命令/协议，单/双击打开可切换；Windows 11 Fluent 图标提取与 Linux 图标主题（`.desktop` 的 `Icon=`）解析、图标覆盖与失效检测 |
| `weather` | 天气：小米天气 / Open-Meteo / MET Norway / wttr.in 多数据源，支持城市搜索、经纬度配置、网络定位、单位切换、刷新间隔、详情与未来三日预报，缓存与失败降级 |

## 目录结构概览

```text
desktop-drawer/
├── ARCHITECTURE.md            # 架构契约（v5）与当前进度
├── THIRD_PARTY_NOTICES.md     # 第三方依赖与协议声明
├── LICENSE                    # MIT
├── docs/
│   ├── examples/hello_counter/# 最小第三方插件示例（DrawerPlugin + ConfigurablePlugin）
│   ├── plugins.md             # 第三方插件开发与接入指南
│   ├── handover-notes.md      # 落地与交接风险提醒
│   └── rinui-notes.md         # RinUI 用法速查与边界约定（活文档）
├── scripts/
│   ├── build_windows.ps1      # Windows PyInstaller onedir 打包脚本
│   └── build_linux_deb.sh     # Linux PyInstaller onedir + .deb 打包脚本
├── packaging/linux/deskdrawer.desktop    # .deb 安装的桌面入口
├── .github/workflows/linux-deb.yml       # Ubuntu 24.04 测试 / 构建 .deb / 冒烟
├── Plugin/                    # 第三方插件安装目录（默认存在，每个插件为独立子包 <plugin_id>/plugin.py）
├── data/                      # 统一用户配置目录（随仓库附默认配置，运行时原子更新）
│   ├── layout.json            # slot_order、尺寸覆写、逐抽屉独立行为与墓碑状态
│   ├── settings.json          # 全局配置（语言、主题、字体、NTP、窗口层级、目标屏幕、自启、安全模式、更新等）
│   ├── modules/<mod_id>/config.json     # 官方组件配置（7 个模块各一份；launcher/shortcuts/ 存放运行时快捷方式副本，不入 Git）
│   └── plugins/<plugin_id>/config.json  # [运行时自动创建] 第三方插件隔离配置
├── tests/                     # unittest 用例（11 个测试文件、78 项）
│   ├── test_clock_module.py
│   ├── test_external_editor.py
│   ├── test_linux_desktop.py
│   ├── test_official_modules.py
│   ├── test_optimizations.py
│   ├── test_platform_and_features.py
│   ├── test_plugin_installer.py
│   ├── test_schedule_and_weather.py
│   ├── test_single_instance.py
│   ├── test_third_party_plugins.py
│   └── test_z_order_and_dpi.py
└── src/desktop_drawer/
    ├── __init__.py / __main__.py / app.py   # 包信息、模块入口、应用装配入口
    ├── assets/                # HarmonyOS Sans 字体与 DR / GitHub 图标
    ├── locales/               # 核心多语言词条（zh_CN / zh_TW / en_US / ja_JP）
    ├── contracts/             # [已落地] 插件契约（含 i18n 只读接口）与存储路径规则
    ├── persistence/           # [已落地] 原子读写与 Schema 迁移
    ├── host/                  # [已落地] manager（双源扫描与持久化）、plugin_installer（文件夹/.zip 校验安装与卸载）、container（错误边界）、context（事件总线与隔离上下文）、z_order（窗口层级驻留）
    ├── utils/                 # [已落地] i18n、assets、app_paths、autostart、ntp_sync、logging_ctl、safe_mode、about_info、external_editor、throttler、single_instance
    ├── window/                # [已落地] 无框抽屉外壳、dpi_utils（多屏/DPI 贴边重算）、系统托盘与独立总控设置窗口
    │   └── qml/               # UiTheme / CardShell / DemoCardContent（无模块内容时的兜底）/ DrawerWindow / SettingsWindow / TrayMenuWindow / MicroButton
    │       ├── settings_pages/ # DrawersPage / PluginsPage / DrawerDetailPage / GeneralPage / TimeSyncPage / AboutPage 及各模块包装页
    │       └── DeskDrawerUI/   # 自定义 QML 控件（ScrollComboBox）
    └── modules/               # [已落地] 7 个官方子包
        ├── clock/             # 时间日期（含 formatter.py、lunar.py）
        ├── dday/              # 倒计日（model.py）
        ├── news/              # 资讯/公告（model.py）
        ├── schedule/          # 日程/课表（model.py、ics_parser.py）
        ├── banner/            # 文字/标语（model.py）
        ├── launcher/          # 启动器（model.py、widget.py；linux_desktop.py 提供 .desktop/图标/启动适配）
        └── weather/           # 天气（model.py 内置多源解析、widget.py 桥接）
```

> `.cache/` 与 `logs/` 是运行时产物（不入 Git）。`Plugin/` 默认随仓库存在；第三方配置目录 `data/plugins/` 在首次保存插件配置时由宿主自动创建，详见 [`docs/plugins.md`](./docs/plugins.md)。

## 文档导航

- [`ARCHITECTURE.md`](./ARCHITECTURE.md)：完整架构契约、独立子包规范、存储约定、已落地能力与后续规划。
- [`docs/plugins.md`](./docs/plugins.md)：第三方插件开发指南与 [`docs/examples/hello_counter/`](./docs/examples/hello_counter/) 示例说明。
- [`docs/handover-notes.md`](./docs/handover-notes.md)：UI 栈桥接、插件防阻塞、配置冲突与多屏 DPI 等落地风险提醒。
- [`docs/rinui-notes.md`](./docs/rinui-notes.md)：RinUI 用法速查与边界约定。
