# DeskDrawer 架构说明 (ARCHITECTURE.md)

- **文档版本**：v5（2027-01-01；历史版本由 Git/GitHub 提交记录维护）
- **项目名称**：DeskDrawer（仓库：`desktop-drawer`，Python 包名：`src/desktop_drawer`）
- **技术栈**：Python 3.11+、PySide6、RinUI（MIT）
- **开源协议**：MIT（第三方依赖与版权声明统一放在 `THIRD_PARTY_NOTICES.md`）
- **核心目标**：面向教学大屏与 PC 桌面的非侵入式右侧无框独立抽屉卡片组（每张卡片即一个可独立控制行为的抽屉），支持单卡收起/拉出、独立大型设置窗口（系统托盘调起）、换序（`↑`/`↓`）、调整高度、全组件独立子包管理、多语言（i18n）、插件错误隔离与崩溃安全存盘。
- **说明时效**：本文件为开发期架构契约与实现现状档案，随实现同步更新；代码定型后保留 `LICENSE`、`THIRD_PARTY_NOTICES.md` 与 `docs/rinui-notes.md` 即可。

## 上游与参考项目链接

- **RinUI（MIT）**：https://github.com/RinLit-233-shiroko/Rin-UI
- **IconLib-RinUI（图标库参考）**：https://github.com/RinLit-233-shiroko/IconLib-RinUI
- **PySide6（Qt 官方绑定，注意协议为 LGPLv3/GPL 而非 MIT）**：https://github.com/qtproject/pyside-setup

> 合规提示：主仓库采用 **MIT**；PySide6 为 LGPLv3/GPL 生态，打包分发时须在 `THIRD_PARTY_NOTICES.md` 与分发说明中核对动态链接与协议要求，不得将其误标为 MIT 依赖。

## 协作与变更规则（给 AI / 开发者）

- **有更好方案先问再定**：遇到更优解、更稳的库用法或实现路径时，先说明取舍并询问确认，不得擅自拍板。
- **改架构必同步档案**：调整目录结构、插件契约、持久化格式、层级策略或第三方接入标准时，必须同步更新 `ARCHITECTURE.md`、`README.md`（及受影响的 `docs/rinui-notes.md`、`docs/handover-notes.md`）。
- **版本历史交由 Git 维护**：修改 `ARCHITECTURE.md` 或关键契约时无需在仓库内另建历史备份文件，直接依赖 Git/GitHub 提交历史回溯。
- **核心底线不降级**：默认背景层驻留（全屏与普通窗口之下）、`slot_order` 唯一真源、原子存盘、**全组件独立子包规范**、多语言词条按命名空间隔离与安全回退、`utils/` 共享复用、`modules/` 与 `Plugin/` 物理隔离、`data/` 内官方/第三方用户配置隔离、第三方插件错误隔离，未经确认不得删改。

## 文档分工与当前实现状态

| 文档 | 职责 |
| :--- | :--- |
| `README.md` | 项目简介、核心特性、官方组件清单与目录概览（与本文件同步） |
| `ARCHITECTURE.md` | 开发期架构契约、目录结构、模块边界与持久化规则 |
| `docs/handover-notes.md` | 落地风险提醒（UI 桥接、插件防阻塞、配置冲突、事件克制、Z-order 与调度） |
| `docs/rinui-notes.md` | RinUI 用法速查与边界约定（活文档，允许按核对依据补充） |

**当前已落地能力**（Windows 桌面版 + Linux `deb` 分支适配；未实现项见文末「当前进度与后续规划」）：

- `pyproject.toml`：打包与依赖配置，已锁定 `PySide6==6.12.1`、`RinUI==0.5.0` 与开发工具（`pytest==9.2.0`、`pytest-qt==4.5.0`、`ruff==0.17.8`），支持 Python 3.11–3.15。
- `src/desktop_drawer/contracts/plugin.py`：插件来源、能力、尺寸约束、`PluginManifest`、`HostContext`（`locale`、`tr(key, **kwargs)`、`config_path`、`cache_dir`、`now_iso()`、`log()`、只读事件 `emit_event` / `subscribe_event`）、`DrawerView(qml_path, bridge)`、QML-first 的 `DrawerPlugin`（`create_view`）与可选 `ConfigurablePlugin`（`create_settings_view` / `collect_settings_draft` / `apply_settings`）协议。
- `src/desktop_drawer/contracts/storage.py`：墓碑原因、写入来源优先级、v4 版 `DrawerBehaviorConfig`（含 `allow_swipe` 与 `collapse_delay_ms: 800`）、整列停靠 `LayoutState.drawer_anchor`（默认 `"bottom"`）、按抽屉 ID 独立键存的行为配置与 `StorageRoots` 隔离路径校验。
- `src/desktop_drawer/host/manager.py`：宿主内核（独立子包扫描、`create_plugin()` 入口、Manifest/API/来源/重名校验与墓碑、组件 locales 命名空间注册、`layout.json` / `settings.json` 的原子读写与迁移）。
- `src/desktop_drawer/host/container.py`：QML-first 的 `PluginContainer` 错误边界（`mount_content` 返回 `DrawerView` / 兜底描述）、生命周期状态机、`SizeHint` 范围计算与总控设置钩子降级；不调用任何 QWidget 高度接口。
- `src/desktop_drawer/host/context.py`：`HostContextImpl` 与 `EventBus`——按 source/id 物理隔离配置与缓存路径，经 `AtomicJsonStore` 读写模块配置，`tr()` 委托 `LocaleManager`，`now_iso()` 使用控制器注入的 `now_provider`（自动带 NTP 偏移）。
- `src/desktop_drawer/persistence/atomic_store.py`：`AtomicJsonStore` 防抖、`fsync`、`os.replace` 原子替换、损坏 `.bak` 留存与外部编辑冲突保护。
- `src/desktop_drawer/persistence/migrations.py`：`SchemaMigrator` 单步链式迁移、默认 `v0 -> v1` 规则（含 `settings.language` 默认值、旧 `main_drawer` 行为配置向各槽位 ID 展开）与旧版散装配置搬运。
- `src/desktop_drawer/app.py`：应用装配入口——启动前读取 `safe_mode`（或命令行 `--safe-mode`）尽早启用安全模式；创建 `QApplication`、加载内置图标与 HarmonyOS Sans 字体；装配 `HostManager`、`DrawerUiController`、`DrawerWindow`、`SettingsDialog` 与 `TrayIcon`，退出时统一释放；平稳运行 50 秒后重置安全模式重启计数。
- `src/desktop_drawer/utils/`：`i18n.py`（命名空间隔离、回退链、插值、`auto` 解析）、`assets.py`（内置字体/图标注册与系统字体枚举）、`app_paths.py`（Windows 便携目录 / Linux XDG 用户目录与默认配置引导）、`autostart.py`（Windows Run 键 + Linux XDG autostart 桌面文件）、`ntp_sync.py`（纯 Python SNTP，仅应用内偏移）、`logging_ctl.py`（2 MB × 3 轮转，可关闭/删除）、`safe_mode.py`（Qt 消息过滤、系统错误弹窗抑制、限频静默重启）、`about_info.py`（版本/Commit/运行环境、许可证、第三方声明、GitHub 更新检查）、`external_editor.py`、`throttler.py`、`single_instance.py`。
- `src/desktop_drawer/locales/`：核心词条 `zh_CN.json`、`zh_TW.json`、`en_US.json`、`ja_JP.json`。
- `src/desktop_drawer/window/drawer_window.py` + `window/qml/`：**右侧抽屉主窗口与控制器**——QML 自绘整列抽屉、卡片壳、单卡收起为右边缘小标签、悬停微工具栏（`↑`/`↓` 换序 + 齿轮设置）、调高把手（最底部可见卡片改到顶部居中）、滑动收起、整列靠顶/靠底且默认靠底；窗口透明无边框并通过区域 mask 只让可见卡片/标签接收鼠标。控制器接入 `HostManager` 读写 `layout.json`/`settings.json` 与各模块 `config.json`，挂载官方模块并注入 `bridge`，负责草稿/脏状态、主题/语言/字体、NTP 校时、自启、日志与更新检查；`DemoCardContent.qml` 仅在模块未提供内容 QML 时兜底。
- `src/desktop_drawer/window/settings_dialog.py` + `window/qml/SettingsWindow.qml` + `window/qml/settings_pages/`：基于 RinUI `FluentWindow` 的独立总控窗口（左侧导航 + 右侧页面）。页面：`DrawersPage`（批量展开/收起、筛选、逐抽屉列表）、`DrawerDetailPage`（通用抽屉详情 + 通过 `cardSettingsUrl` 加载模块 `settings.qml`）及 7 个模块薄包装页、`GeneralPage`（语言/主题/字体/停靠/自启/安全模式/日志）、`TimeSyncPage`（时间来源与 NTP）、`AboutPage`（版本/运行环境/GitHub/许可证/第三方声明/更新）；支持保存、丢弃草稿、`Ctrl+S`、未保存提示与 Toast。
- `src/desktop_drawer/window/tray.py` + `window/qml/TrayMenuWindow.qml`：`QSystemTrayIcon` + RinUI 无边框托盘菜单（打开设置、一键展开、一键收起、重新启动、退出）；左键单击/双击打开总控，右键弹出菜单；RinUI 菜单不可用时回退原生 `QMenu`；Windows 下检测低完整性并提示 UIPI。
- `src/desktop_drawer/modules/`：7 个官方子包全部落地（`clock`、`dday`、`news`、`schedule`、`banner`、`launcher`、`weather`），均实现 `DrawerPlugin` 与 `ConfigurablePlugin`，各含 `settings.qml` 与四种语言 `locales/`，配置位于 `data/modules/<id>/config.json`。
- `tests/`：仓库内 unittest 用例（当前 11 个测试文件、78 项；Windows 上全部通过，Linux 由 CI 运行）。

## 开发者存储约定（用户配置 vs 缓存/日志）

- **唯一用户配置根目录 (`data/`)**：各独立组件（官方模块、第三方插件）的**用户配置文件**（统一使用 `config.json`）一律放在 `data/` 下，禁止写死在代码目录（`src/`、`modules/`、`Plugin/`）或散落到其他自定义路径。
  - 全局与布局配置：`data/layout.json`、`data/settings.json`。
  - 官方模块配置：`data/modules/<mod_id>/config.json`；启动器运行时管理的快捷方式副本位于 `data/modules/launcher/shortcuts/`（属于用户数据，已加入 `.gitignore`）。当前天气模块只使用 `config.json`，天气源为内置适配器，**不存在 `sources.json`**。
  - 第三方插件配置：`data/plugins/<plugin_id>/config.json`；即使插件 ID 与官方重名，也强制落入 `data/plugins/`，禁止越权读写 `data/modules/`。
- **非配置运行时产物（与 `data/` 分离）**：图标缓存、天气响应快照、日历导入解析缓存、临时下载文件与运行日志统一写入独立的缓存/日志目录（默认 `.cache/` 与 `logs/`，或系统应用缓存目录），避免污染用户配置备份与 Git 工作区。
- **内存态为真源与写入优先级 (`SaveSource`)**：
  - 原则：**当前会话内存态为真源，磁盘文件为快照**；`atomic_store.py` 保证单文件原子写，跨文件一致性由宿主在提交期统一协调。
  - 写入来源优先级标记：`settings_hub`（总控显式保存 / `Ctrl+S`）> `drawer_quick`（抽屉高频快调）> `migration`（启动期结构迁移）> `external_editor`（外部文本编辑器兜底，权重最低）。
  - 检测到外部文本编辑器修改时，仅触发**提示重载或二次确认覆盖**，不得在后台静默合并字段，也**绝不**静默覆盖总控中未保存的内存草稿。
- **损坏备份与 Schema 迁移**：
  - 读取损坏的 JSON 时保留 `.bak` 备份（不覆盖已有较新备份，冲突时附加时间戳）并回退默认值。
  - Schema 迁移采用单步链式升级（`v0 -> v1 -> ...`），异常或目标版本低于磁盘版本时返回结构化 `MigrationReport` 并安全回退，避免静默破坏原数据。
- **路径校验与墓碑保留**：
  - 拼接 `<id>` 前统一经 `StorageRoots.validate_component_id` 校验，仅允许 `^[A-Za-z0-9._-]+$`，拒绝 `.`、`..`、路径分隔符与非法文件名字符。
  - 删除/禁用组件时默认保留 `slot_order` 原位与墓碑记录（`disabled` / `missing` / `incompatible_api` / `conflict_name` / `load_error`），彻底清理配置需用户显式确认。
- **默认配置基线（v1）**：
  - `layout.json`：`slot_order`（唯一排序真源）、`hidden_slots`、`drawer_anchor`（整列抽屉统一停靠方向：`"bottom"` 默认靠桌面底部 / `"top"` 靠顶部）、`size_overrides`、`tombstones`、`drawer_behaviors`（**按抽屉/组件 ID 独立键存**，如 `clock`、`dday`、`weather`、`schedule`、`launcher`、`banner`、`news` 及第三方插件 ID；每项含 `auto_collapse: false`、`collapse_delay_ms: 800`、`allow_swipe: true`、`swipe_threshold_px: 48`、`touch_deadzone_px: 12`）。
  - `settings.json`：`theme: "auto"`、`language: "auto"`（跟随系统或显式语言码 `zh_CN` / `zh_TW` / `en_US` / `ja_JP`）、`app_font`、`banner_overflow_mode`（旧版兼容字段）、`z_order_mode: "background"`（支持 `background` / `normal` / `top`，驱动 `host/z_order.py`）、`target_screen: ""`（目标显示器名称，空串表示主屏）、`time_source: "local"`、`ntp_server`、`ntp_auto_sync`、`ntp_interval_min`、`ntp_tz_offset`、`auto_start`、`disable_logs`、`safe_mode`、`auto_check_updates`；另保留早期 `time_sync` 与 `update_channel` 作为兼容字段（关于页已移除更新通道切换 UI，默认按正式 Release 检查并在无 Release 时回退主分支最新提交）。

## 界面与交互拓扑

- **右侧无框独立抽屉组 (`window/drawer_window.py`)**：取消包裹全部卡片的大外框底板与顶部总标题栏；**圆角卡片直接浮在右侧桌面壁纸上纵向排布，空白区域支持点击穿透**。**每张卡片即为一个可独立控制行为的抽屉**：
  - **单卡独立收起与拉出**：每张卡片右上角固定精简 **`>`** 按钮，点击或向右滑动（当该抽屉开启 `allow_swipe` 时）**仅将该卡片单独收起**至屏幕右侧边缘，在其原垂直槽位保留精简右边缘拉出标签（支持点击或左滑单独拉回）。
  - **静止极简 + 悬停显露**：静止态保持纯卡片观感；换序（`↑`/`↓`）、该抽屉行为设置（齿轮）与底边调高把手（最底部可见卡片改到顶部居中）在**悬停 / 触屏激活**时显露。遵循“**能在抽屉调的就在抽屉调**”原则，托盘与总控仍保留“全部收起 / 全部展开”便捷入口。
  - **触屏与鼠标双通道**：显式 `>` / 边缘标签按键与可选滑动手势（`allow_swipe`）并存；按抽屉独立设滑动阈值（`swipe_threshold_px`）与防误触死区（`touch_deadzone_px`），避免与卡片内滚动、调高把手拖动冲突。
  - **逐抽屉独立自动收起**：`auto_collapse` **默认关闭**，开启后仅对应抽屉在指针离开/失焦时独立倒计时收起为右边缘标签，互不干扰。
- **系统托盘与大型独立设置窗口/总控 (`window/tray.py` + `window/settings_dialog.py`)**：通过系统托盘菜单（及卡片悬停齿轮/详情入口）调起独立的左侧大圆角设置窗口，与右侧独立抽屉保持联动。
  - **全量覆盖**：**所有官方模块的全部设置与逐抽屉独立行为页均在总控内可调**；第三方插件通过可选设置面板钩子（`ConfigurablePlugin`）接入总控，未提供钩子时回退到通用抽屉详情页（隐藏/折叠/独立行为设置），不阻断宿主。
  - **显式保存与快捷键**：总控提供明确的**保存**按钮与保存快捷键（如 `Ctrl+S`），经 `persistence/atomic_store.py` 原子写入对应 `config.json`；切换页面、重载或关闭时若存在未保存修改须提示确认。
  - **外部文本编辑器兜底与外部修改检测（已落地）**：总控「通用」页提供打开 `data/settings.json` / `data/layout.json` 入口，抽屉详情页提供打开当前官方模块 `data/modules/<id>/config.json` 或第三方插件 `data/plugins/<id>/config.json` 入口（经 `utils/external_editor.py` 校验路径严格位于 `data/` 内，禁止路径穿越，不拼 shell 命令）。在打开/重新激活总控、切换设置页与点击保存前，控制器自动比对 `settings.json`、`layout.json` 与全部已挂载模块/插件 `config.json` 的 SHA-256 指纹：无未保存草稿时提示是否从磁盘重新加载；有未保存草稿时弹出三选一冲突确认（重新加载放弃草稿 / 保留草稿并二次确认覆盖磁盘 / 取消），绝不静默覆盖外部修改或用户草稿。
  - **全局项（已落地）**：界面语言（`auto` / `zh_CN` / `zh_TW` / `ja_JP` / `en_US`）、主题（auto/light/dark）、应用字体、列停靠方向、窗口层级（`background` / `normal` / `top`）、目标显示器、时间来源与 NTP 校时、开机自启、教学安全模式、日志开关与清理、外部编辑器打开配置文件、关于/许可证/第三方声明与 GitHub 更新检查（手动与启动自动检查，不含更新通道切换 UI）。各模块的专属设置在其抽屉详情页内加载。
- **UI 栈与视图桥接边界（已落地）**：宿主抽屉主窗口采用 Qt Quick (QML) 自绘壳层（`window/qml/DrawerWindow.qml`、`CardShell.qml`）。模块采用 **宿主统一 QML 卡片壳 + 模块内容 QML（经 `Loader` 加载）+ Python `bridge` 对象**，不使用 `QWidget` 内容视图；`DemoCardContent.qml` 仅在模块未提供内容 QML 时兜底。
- **层级与多屏/DPI 停靠策略（已落地，待真机专项验收）**：`host/z_order.py` 拆出期望模式（`background` / `normal` / `top`）与平台生效/降级模式（`EffectiveZOrderMode`），Windows 下默认 `background` 设置 `WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE` 并以 `HWND_BOTTOM` 压在普通与全屏窗口之下，失败或非 Windows 平台安全降级为 Qt 标志（Linux 使用 `WindowStaysOnBottomHint` / `WindowStaysOnTopHint`，取决于窗口管理器）；`window/dpi_utils.py` 负责多屏枚举、目标屏幕选择与拔屏自动回退主屏、负坐标副屏及任务栏避让贴边计算；`DrawerWindow` 监听系统增删屏幕、主屏变更与 DPI/几何变化并防抖重算贴边与层级。双屏热拔插、动态 DPI 缩放、全屏演示与 `Win+D` 仍列为真机待验收项。

## 多语言与国际化 (i18n)

- **统一运行时 (`utils/i18n.py`)**：集中管理当前语言、词条加载、插值格式化与回退链，严禁在业务与 UI 代码中硬编码分散的界面文案。
- **语言包分层与命名空间隔离**：
  - 核心/宿主/托盘/总控词条：`src/desktop_drawer/locales/<lang>.json`（当前内置 `zh_CN.json`、`zh_TW.json`、`en_US.json`、`ja_JP.json`）。
  - 组件级词条：每个独立子包可在自身目录下提供可选 `locales/<lang>.json`（如 `modules/clock/locales/zh_CN.json`、`Plugin/<plugin_id>/locales/en_US.json`），加载期按 `<source>:<id>` 命名空间隔离，防止第三方插件覆盖核心或其他模块词条。当前 7 个官方模块均已提供四种语言。
- **语言选择与回退链**：
  - 全局配置 `data/settings.json` 中的 `language` 默认为 `"auto"`（读取系统 locale，如 `QLocale.system().name()`）。
  - 词条查找按 **当前语言 → 同语言默认变体（如 `zh_HK`/`zh_Hant` → `zh_TW` → `zh_CN`，`ja` → `ja_JP`，`en` → `en_US`）→ 兜底语言（`en_US`）→ 原始 key** 安全回退，缺失词条仅记录告警，**绝不**抛异常中断渲染。
- **热切换与广播**：总控切语言后立即作用于当前会话（`setLanguage` 通过 `HostContext` 事件总线发送只读通知 `language_changed`，主题/时间来源切换同理发送 `theme_changed` / `time_source_changed`），宿主壳层、托盘菜单与已挂载组件同步刷新文案与日期/星期格式；日期/数字本地化遵循当前语言。配置在总控保存（保存按钮 / `Ctrl+S`）后写入 `settings.json`。
- **契约同步状态（已完成）**：`contracts/plugin.py` 的 `HostContext` 已提供只读 `locale` 与 `tr(key, **kwargs)`；`persistence/migrations.py` 的 `settings.json` 默认结构已包含 `language: "auto"`，`layout` 迁移已兼容旧 `main_drawer` 行为配置向逐抽屉 ID 展开。

## 组件架构与独立子包规范

为便于统一发现、资源归档、单独维护、设置页拆分与版本管理，**架构内所有组件（全部官方内置模块与第三方插件）一律采用独立子包目录形态**，不再采用散落单文件模块：

- **官方内置模块 (`src/desktop_drawer/modules/<mod_id>/`)**：
  - 随主包发布，`source = "official"`，配置隔离至 `data/modules/<mod_id>/config.json`。
  - 最小子包结构：`__init__.py`、`plugin.py`（对外入口，必须导出 `create_plugin()` 工厂，返回实现 `DrawerPlugin` 的实例）、`widget.py`（Python 桥接对象与业务数据）、`widget.qml`（卡片内容 QML）；可选 `settings.qml`（总控设置页）、`model.py` 等业务子模块与 `locales/<lang>.json`（组件多语言词条）。
  - 所有官方模块均须实现 `ConfigurablePlugin`，确保全部设置可在总控窗口内调整。
- **第三方插件 (`Plugin/<plugin_id>/`)**：
  - 与内置 `modules/` 物理隔离，`source = "third_party"`，配置隔离至 `data/plugins/<plugin_id>/config.json`。
  - 标准子包结构：`plugin.py`（必需入口，导出 `create_plugin()` 工厂并返回带 `PluginManifest` 的 `DrawerPlugin`）、可选 `widget.py` / `widget.qml` / 设置页文件 / `locales/<lang>.json` / 资源与辅助子模块。
  - 加载器在扫描期先校验 `id` 唯一性、`api_version` 兼容性、安全字符与目录形态；遇到散落单文件、缺少 `plugin.py` 入口或同名冲突时**拒载并记入墓碑与告警日志**，提示按子包规范整理。
- **契约与隔离边界 (`contracts/plugin.py` + `host/container.py`)**：
  - 核心清单：`PluginManifest(id, name, version, api_version, source, capabilities, size_hint, description)`；能力标签限定 `network` / `shell_launch` / `storage` / `schedule_import`。
  - **视图契约（QML-first，已锁定）**：`DrawerPlugin.create_view(ctx) -> DrawerView(qml_path, bridge)`；`ConfigurablePlugin.create_settings_view(ctx) -> DrawerView | None`。宿主统一 `CardShell.qml` 负责卡片外框与全部抽屉行为，模块只提供内容 QML，宿主以初始属性名 `bridge` 注入 Python 桥接对象；模块不得接收 QWidget parent 或自建原生窗口。
  - 生命周期状态机：`idle` → `mounted` → `unmounted` → `disposed`；`PluginContainer.mount_content()` 返回 `DrawerView`，挂载/内容视图异常切换 `faulted` 并返回兜底描述（同时清理已挂载插件），不拖垮整条抽屉。
  - **反阻塞硬规则**：`try/except` 只能隔离 Python 异常，挡不住主线程阻塞、内存泄漏或进程崩溃。网络请求与重 IO 必须走后台 worker 或宿主调度，**严禁**在 `on_mount`、`create_view` 或 UI 回调里同步阻塞；严重异常时优先在总控标记禁用/墓碑并提示重启。
  - **事件总线克制原则**：`HostContext.emit_event` / `subscribe_event` 仅用于只读通知级广播（主题切换、`language_changed`、配置已保存、整点/跨午夜提示等），禁止模块间互发业务指令；`on_unmount` / `dispose` 必须清理所有订阅、定时器与后台句柄。
  - **时间与调度现状**：当前各模块与控制器各自持有 `QTimer`（时钟格式化、天气刷新、标语轮换、课表进度、NTP 定时等）；规划中的统一调度（`utils/time_utils.py`、`utils/throttler.py`）尚未落地。后续应收敛定时器，避免息屏唤醒后扎堆刷新或请求。

### 官方内置组件清单（全部独立子包）

1. **时间日期组件 (`modules/clock/`)** — *官方组件（已落地）*
   - **展示内容**：年/月（`show_year_month`）、日期与星期（`show_date_week`）、时间（`show_seconds` 可选，`use_24_hour` 切换 12/24 小时制）、可选中国农历（`show_lunar`）与左/中/右对齐（`alignment`）。
   - **农历实现**：`lunar.py` 内置 2020–2040 查表，零外部依赖；超出范围返回空字符串并优雅隐藏，不抛异常。
   - **时间来源与本地化**：时间统一经 `HostContext.now_iso()` 获取（由控制器注入的 `now_provider` 提供，自动带本地时间或 NTP 内部偏移）；`formatter.py` 负责本地化日期/星期/时间格式化，词条位于 `modules/clock/locales/<lang>.json`。
   - **配置项**（`data/modules/clock/config.json`，总控可调）：`show_seconds`、`use_24_hour`、`show_lunar`、`show_year_month`、`show_date_week`、`alignment`。
2. **倒计日组件 (`modules/dday/`)**：多条事件（`id`、`title`、`target_date`、`mode`：`auto` / `countdown` / `countup`），支持 `active_id`、`show_target_date`、`auto_rotate` 与 `rotate_interval_sec`；`model.py` 负责日期差值与配置归一化，`widget.py` 驱动跨午夜刷新；总控设置页可新增/删除事件、编辑当前事件并配置轮换。
3. **资讯/公告组件 (`modules/news/`)**：条目含 `tag`、`text`、`level`，支持 `max_visible`、`auto_rotate` 与 `rotate_interval_sec`；`model.py` 做校验与归一化，设置页支持条目新增/删除/上下移动与级别选择。
4. **日程/课表组件 (`modules/schedule/`)**：导入 ClassIsland 与 CSES 课表（JSON / YAML）、导出 ClassIsland 配置，管理课表档案、单双周轮换、科目与时间布局；`widget.py` 计算实时上下课进度与当前课程，支持 `show_breaks`、`show_teacher`、`hide_finished`、`max_visible`（`0` = 按抽屉可用高度自动适配，`>0` 限制条数）、`show_calendar_events`；`ics_parser.py` 与 `model.py` 支持 `.ics` 文件导入、URL 订阅与手动事件，网络拉取在后台线程执行。
5. **文字/标语组件 (`modules/banner/`)**：多条 Markdown 标语轮换（`slides`），全局与每条可配置 `overflow_mode`（`wrap` / `scroll`）、`font_size`、`color_preset`（theme/accent/amber/green/rose），另有 `rotate_interval_sec` 与 `font_family`；`model.py` 负责配置归一化、范围钳制与安全 URL 过滤（外链仅允许 http/https）；`widget.py` 通过 `QFontDatabase.families()` 枚举**系统全部字体**（不做数量截断），空值表示跟随应用字体。顶层 `banner_overflow_mode` 仅作旧版兼容。
6. **启动器组件 (`modules/launcher/`)**：4×2 圆角方块磁贴网格（`columns` 可配，`open_trigger` 支持单/双击打开），条目为 `{id, label, target, shortcut_path, icon_override}`，支持文件、文件夹、`.desktop`、`.lnk`、`.url`、网址、命令与协议（Windows 含 `ms-settings:` 等）；`model.py` 负责快捷方式解析与目标有效性校验，`widget.py` 通过 `IShellItemImageFactory` 等 Win32 API 提取 Windows 11 Fluent 图标并支持图标覆盖；Linux 下由 `linux_desktop.py` 解析 `.desktop` 的 `Name/Name[locale]/Exec/Icon/TryExec/Path/Terminal`，按 `Icon=` 在 XDG/hicolor 图标主题中查找，通过 `Exec` argv 或 `xdg-open` 启动；目标失效时保留条目并提示。
7. **天气组件 (`modules/weather/`)**：内置四个数据源适配器——`xiaomi`（城市，小米天气）、`open_meteo`（经纬度）、`met_norway`（经纬度）、`wttr`（城市）；`model.py` 负责请求构造、响应解析、WMO 天气码映射与单位换算，`widget.py` 在后台线程拉取并缓存到模块缓存目录（`.cache/` 下），支持城市搜索、IP 定位、`auto_locate`、刷新间隔、`unit`、`show_details` 与 `show_forecast`（未来三日预报）；失败时保留缓存并提示。**天气源为内置适配器，仓库中不再有 `sources.json`**；早期“配置驱动源库、增删/试跑/导入导出”的设想列为后续可选项。

## 目录结构

```text
desktop-drawer/
├── LICENSE                        # MIT 许可证
├── THIRD_PARTY_NOTICES.md         # 第三方依赖声明（PySide6、RinUI 等）
├── README.md                      # 项目简介与快速说明（与本文件同步）
├── ARCHITECTURE.md                # 架构契约与当前进度
├── pyproject.toml                 # 打包与依赖配置（锁定 PySide6 / RinUI 版本）
├── data/                          # 用户配置根目录（仓库内置默认配置，运行时原子更新）
│   ├── layout.json                # 槽位排序、尺寸覆写、逐抽屉独立行为与墓碑状态
│   ├── settings.json              # 全局配置（语言、主题、字体、校时、窗口层级、目标屏幕、自启、安全模式等）
│   ├── modules/                   # 官方内置模块用户配置
│   │   ├── clock/config.json
│   │   ├── dday/config.json
│   │   ├── news/config.json
│   │   ├── schedule/config.json
│   │   ├── banner/config.json
│   │   ├── launcher/config.json
│   │   └── weather/config.json    # 天气主配置（数据源、位置、单位、刷新与显示开关）
│   └── plugins/                   # [运行时自动创建] 第三方插件隔离配置（<plugin_id>/config.json）
├── Plugin/                        # 第三方插件安装目录（默认存在，每个插件为独立子包 <plugin_id>/plugin.py）
├── docs/
│   ├── examples/hello_counter/    # 最小第三方插件示例（DrawerPlugin + ConfigurablePlugin）
│   ├── plugins.md                 # 第三方插件开发与接入指南
│   ├── handover-notes.md          # 落地与交接风险提醒
│   └── rinui-notes.md             # RinUI 用法速查与边界约定（活文档）
├── scripts/
│   ├── build_windows.ps1          # Windows PyInstaller onedir 打包脚本
│   └── build_linux_deb.sh         # Linux PyInstaller onedir + .deb 打包脚本（构建机须为 Linux）
├── packaging/linux/deskdrawer.desktop  # .deb 安装的 freedesktop 桌面入口
├── .github/workflows/linux-deb.yml     # Ubuntu 24.04：测试、构建 .deb、离屏冒烟、上传制品
├── tests/                         # 仓库内 unittest 用例（11 个文件、78 项）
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
└── src/
    └── desktop_drawer/
        ├── __init__.py
        ├── __main__.py            # python -m desktop_drawer 入口
        ├── app.py                 # 应用装配、托盘组装与生命周期
        ├── assets/
        │   ├── fonts/             # HarmonyOS Sans（Regular / SC / TC）
        │   └── icons/             # dr_icon.{ico,png,svg}、github_icon.svg
        ├── locales/               # 核心词条：zh_CN / zh_TW / en_US / ja_JP
        ├── contracts/
        │   ├── plugin.py          # QML-first DrawerView、清单、设置钩子、生命周期与 i18n 只读契约
        │   └── storage.py         # slot_order、drawer_anchor、尺寸覆写、隔离路径与逐抽屉行为
        ├── host/
        │   ├── manager.py         # 子包扫描、Manifest 校验、墓碑、locales 注册与配置持久化
        │   ├── plugin_installer.py# 第三方插件文件夹/.zip 安全解压、试挂载校验、原子安装与卸载
        │   ├── container.py       # QML-first 单插件错误边界与 DrawerView 容器
        │   ├── context.py         # HostContextImpl 与 EventBus（隔离配置/缓存、只读广播）
        │   └── z_order.py         # Windows 窗口层级管理（背景层驻留/普通/置顶与降级报告）
        ├── persistence/
        │   ├── atomic_store.py    # 防抖 + 临时文件 + fsync + 原子替换 + 冲突保护
        │   └── migrations.py      # 配置 schema 链式迁移（含旧 main_drawer -> 逐抽屉 ID）
        ├── utils/
        │   ├── about_info.py      # 版本 / Commit / 运行环境、许可证、第三方声明、更新检查
        │   ├── app_paths.py       # Windows 便携目录 / Linux XDG 用户目录与默认配置引导
        │   ├── assets.py          # 内置字体与图标注册、系统字体枚举（带缓存）
        │   ├── autostart.py       # Windows Run 键 / Linux XDG autostart 自启
        │   ├── external_editor.py # data/ 路径安全校验、外部编辑器打开与 SHA-256 外部修改检测
        │   ├── i18n.py            # 多语言加载、命名空间隔离、回退链与语言解析
        │   ├── logging_ctl.py     # 日志启停、轮转、清理与 RinUI 0.5 噪声过滤
        │   ├── ntp_sync.py        # 纯 Python SNTP 偏移计算（不改系统时钟）
        │   ├── safe_mode.py       # 教学安全模式（消息过滤、弹窗抑制、限频静默重启）
        │   └── throttler.py       # 防抖/节流调度器与息屏唤醒抖动守卫（WakeGuard）
        ├── window/
        │   ├── drawer_window.py   # 抽屉主窗口与控制器（持久化、模块/插件挂载、安装/卸载、多屏与层级联动等）
        │   ├── dpi_utils.py       # 多屏枚举、目标屏幕回退与 DPI 变化贴边几何计算
        │   ├── settings_dialog.py # 独立总控窗口宿主（含切页/隐藏内存回收）
        │   ├── tray.py            # 系统托盘图标与菜单
        │   └── qml/
        │       ├── DrawerWindow.qml
        │       ├── CardShell.qml
        │       ├── DemoCardContent.qml   # 模块未提供内容 QML 时的兜底内容
        │       ├── MicroButton.qml
        │       ├── UiTheme.qml
        │       ├── SettingsWindow.qml
        │       ├── TrayMenuWindow.qml
        │       ├── DeskDrawerUI/         # ScrollComboBox.qml、qmldir
        │       └── settings_pages/
        │           ├── DrawersPage.qml
        │           ├── PluginsPage.qml   # 第三方插件管理页（文件夹/.zip 安装、列表、卸载、墓碑清理）
        │           ├── DrawerDetailPage.qml
        │           ├── DrawerClockPage.qml / DrawerDdayPage.qml / DrawerNewsPage.qml
        │           ├── DrawerSchedulePage.qml / DrawerBannerPage.qml
        │           ├── DrawerLauncherPage.qml / DrawerWeatherPage.qml
        │           ├── GeneralPage.qml
        │           ├── TimeSyncPage.qml
        │           └── AboutPage.qml
        └── modules/               # 官方内置模块（全部独立子包，均含 settings.qml 与 locales/）
            ├── clock/             # __init__.py plugin.py formatter.py lunar.py widget.py widget.qml settings.qml
            ├── dday/              # __init__.py plugin.py model.py widget.py widget.qml settings.qml
            ├── news/              # __init__.py plugin.py model.py widget.py widget.qml settings.qml
            ├── schedule/          # __init__.py plugin.py model.py ics_parser.py widget.py widget.qml settings.qml
            ├── banner/            # __init__.py plugin.py model.py widget.py widget.qml settings.qml
            ├── launcher/          # __init__.py plugin.py model.py linux_desktop.py widget.py widget.qml settings.qml
            └── weather/           # __init__.py plugin.py model.py widget.py widget.qml settings.qml
```

> 运行时生成的 `.cache/`（模块缓存、安全模式状态等）与 `logs/`（轮转日志）不入 Git。`Plugin/` 默认随仓库存在；第三方配置目录 `data/plugins/<plugin_id>/` 在首次保存插件配置时由宿主自动创建。

## Linux（`deb` 分支）适配

- **目录与用户数据**：`utils/app_paths.py` 在 Linux 使用 XDG 目录：数据 `$XDG_DATA_HOME/DeskDrawer/data`、插件 `$XDG_DATA_HOME/DeskDrawer/Plugin`、缓存 `$XDG_CACHE_HOME/DeskDrawer`、日志 `$XDG_STATE_HOME/DeskDrawer/logs`；首次启动从安装目录 `data/` 补齐缺失的默认配置（不覆盖用户已有文件）。Windows 保持 exe/仓库旁的便携目录。`app.py` 显式把 `third_party_plugin_dir=paths.plugin_root` 传给 `HostManager`，并在 Linux 自动创建该目录。
- **启动器**：`modules/launcher/linux_desktop.py` 解析 `[Desktop Entry]` 的 `Name` / `Name[locale]`、`Exec`（支持引号、环境变量前缀、字段码移除）、`Icon`、`TryExec`、`Path`、`Terminal`，并支持固定 `.desktop` 时复制到 shortcuts 目录与采用本地化名称；`launch_target` 通过 `Exec` 的 argv 直接拉起（不经过 shell），可执行文件直接启动，文件/文件夹/URL 走 `QDesktopServices`（`xdg-open`）。`validate_target` 在 Linux 校验 `.desktop` 与 `TryExec`，`ms-settings:` 为非 Windows 无效。图标取自 `Icon=`，经 Qt 图标主题与 XDG/hicolor/pixmaps 搜索后按 64px 缓存。Linux 默认磁贴：文件管理器（`~`）、终端（`x-terminal-emulator`）、问题反馈、项目主页。
- **开机自启**：`utils/autostart.py` 在 Linux 写 `$XDG_CONFIG_HOME/autostart/deskdrawer.desktop`（默认 `~/.config/autostart`），`Exec` 按 Desktop Entry 引号规则生成；查询与停用同步读写该文件。Windows 注册表 Run 键逻辑保持不变。
- **窗口层级/显示**：`host/z_order.py` 在 Linux 上以 Qt `WindowStaysOnBottomHint` / `WindowStaysOnTopHint` 回退（`EffectiveZOrderMode.FALLBACK_QT`），实际效果依窗口管理器；`window/dpi_utils.py` 使用 Qt 多屏接口；`app.py` 在 Wayland 会话且存在 XWayland（`DISPLAY`）时默认设置 `QT_QPA_PLATFORM=xcb`，纯 Wayland 可显式使用原生平台但贴边/置底/窗口 mask 会受限。单实例（`fcntl` + `QLocalServer`）、安全模式与托盘使用跨平台实现，Windows 专属分支均以 `sys.platform` 守卫。
- **打包**：`scripts/build_linux_deb.sh` 在 Linux 上创建构建 venv、调用 PyInstaller 生成 onedir，并组装 `/opt/deskdrawer`、`/usr/bin/deskdrawer`、`/usr/share/applications/deskdrawer.desktop`、hicolor 图标、`DEBIAN/control` 与维护脚本，输出 `DeskDrawer-Linux-x64.deb`（可构建于 Linux 的 x64 或 arm64 机器）。`.github/workflows/linux-deb.yml` 在 Ubuntu 24.04 上运行测试、构建 `.deb`、安装并做离屏启动冒烟。
- **仍需实机验证**：不同桌面环境（GNOME 需 AppIndicator 扩展才能显示托盘、KDE/XFCE 等）、X11/Wayland 下的置底/点击穿透/多屏 DPI 与输入法行为；`DEBIAN/control` 的依赖列表按 Debian/Ubuntu 常见包名编写，其他发行版需重新打包。macOS 尚未适配。

## 当前进度与后续规划

**已落地（`v0.1.0-beta.1`）**

- 契约层、宿主内核、持久化与迁移、四语言 i18n、日志、NTP、开机自启、安全模式、更新检查、托盘、右侧抽屉主窗口与独立总控均已实现。
- 7 个官方子包全部交付，各自包含内容视图、桥接对象、`settings.qml` 与四种语言词条。
- **第三方插件完整链路与独立「插件」管理 UI 已落地**：`SettingsWindow.qml` 将第三方插件从「抽屉」拆分至同级「插件」一级导航与子菜单；`host/plugin_installer.py` + `PluginsPage.qml` 支持从文件夹或 `.zip` 压缩包自动防 Zip-Slip 校验、Manifest 与 `PluginContainer` 试挂载验证后原子落盘至 `Plugin/<id>/` 并立即热挂载，支持卸载（保留 `data/plugins/<id>/config.json`）与失败/拒载墓碑清理；完整参与 `layout.json` 持久化与可选 `ConfigurablePlugin` 设置保存；仓库附最小示例插件 `docs/examples/hello_counter/` 与开发指南 `docs/plugins.md`。
- **窗口层级与多屏/DPI 自适应已落地**：`host/z_order.py` 实现 Windows 背景层驻留（`background` / `normal` / `top` 期望模式与平台降级报告）；`window/dpi_utils.py` 实现多屏枚举、目标显示器选择、拔屏自动回退主屏与 DPI/分辨率/任务栏变化自动防抖重算贴边，均已接入总控「通用」页并持久化至 `settings.json`。
- **外部编辑器兜底与 Windows 打包脚本已落地**：`utils/external_editor.py` 提供 `data/` 路径安全校验、外部编辑器打开与 SHA-256 外部修改检测；总控支持无草稿重载与有草稿二次确认覆盖；新增 `scripts/build_windows.ps1` 实现可重复的 PyInstaller `onedir` 构建。
- **性能与内存专项优化已落地**：无子进程 `.git/HEAD` 读取、`CardShell.qml` 隐藏卡片卸载与异步 `Loader`、`SettingsWindow.qml` 原地行刷新与内存回收、`utils/throttler.py`（`Throttler` + `WakeGuard`）、RinUI 0.5 控制台噪声过滤。
- 自动化验证：11 个测试文件、78 项单元测试在 Windows 上全部通过；`ruff check src tests` 0 错误；Linux 侧由 `.github/workflows/linux-deb.yml` 在 Ubuntu 24.04 上运行测试、构建并做安装冒烟。

**待办（尚未实现）**

1. **全模块统一调度重构**：将各模块自持的 `QTimer` 进一步收敛至统一的时钟/调度器，减少息屏唤醒后扎堆刷新。
2. **第三方插件热重载与安全增强**：插件代码热重载、插件签名校验与权限沙箱。
3. **跨平台适配**：macOS 尚未适配；Linux 已由 `deb` 分支提供 x64 适配（XDG、`.desktop` 启动器、XDG autostart、Qt 层级回退），仍需在更多桌面环境/发行版上实机验收。
4. **真机验收**：双屏热拔插、动态 DPI 缩放、全屏演示、`Win+D`、触屏防误触、单卡自动收起与标签拉出、断网/限流降级、语言热切换与回退、外部编辑冲突保护。

## 变更记录

- **v5.3 (2027-01-02，`deb` 分支)**：新增 Linux（Debian/Ubuntu x64）适配——`utils/app_paths.py` 实现 XDG 用户数据/缓存/日志/插件目录与默认配置引导；`modules/launcher/linux_desktop.py` 实现 `.desktop` 解析（Name/Exec/Icon/TryExec/Path/Terminal）、freedesktop 图标主题查找与无 shell 启动；启动器默认磁贴改为 Linux 入口；`utils/autostart.py` 支持 XDG autostart；Wayland+XWayland 下优先 `xcb`；新增 `scripts/build_linux_deb.sh`、`packaging/linux/deskdrawer.desktop`、`.github/workflows/linux-deb.yml` 与 `tests/test_linux_desktop.py`；同步文档与语言词条。
- **v5.2 (2027-01-01)**：修复 Windows 临时目录日志句柄占用（新增 `utils/logging_ctl.py::close_logging()` 并在 `DrawerUiController.dispose()` 与 `app.aboutToQuit` 调用）与 `ruff` E731；统一版本号来源（`pyproject.toml` `0.1.0b1` → `__init__.__version__` → `about_info.APP_VERSION` 展示 `0.1.0-beta.1`）；移除未使用的 `StorageRoots.weather_sources_path()` 与 `updateChannel`/`setUpdateChannel` 死代码；`.gitignore` 增加 `data/modules/launcher/shortcuts/`；实现外部编辑器打开与外部修改检测/冲突确认弹窗；新增 `scripts/build_windows.ps1` 打包脚本；同步 `README.md` 与 `ARCHITECTURE.md`。
- **v5.1 (2027-01-01)**：补齐第三方插件真正可用链路——合法第三方插件自动注册为抽屉卡片并恢复/持久化 `layout.json` 状态、扫描/挂载墓碑安全合并落盘并在修复后自动清除、新增 `docs/examples/hello_counter/` 示例插件与 `docs/plugins.md` 开发指南；总控页切页异步加载与内存回收优化；版本号升级为 `v0.1.0-beta.1`。
- **v5 (2027-01-01)**：文档与实现同步——更新已落地能力与当前状态（7 个官方子包、四语言 i18n、RinUI 托盘菜单、总控分页结构、安全模式、NTP、开机自启、日志、关于/更新检查、42 项测试）；修正存储约定（移除不存在的天气 `sources.json`，补充 `settings.json` 生效字段）；明确背景层 Z-order、多屏/DPI、共享调度与外部编辑器兜底仍为规划项；明确当前卡片交互为悬停 `↑`/`↓` 换序与齿轮设置（v4 中的拖拽换序、`i` 详情与常显编辑把手未在现版本实现）；重写目录树与官方模块清单（天气四内置数据源、日程 ClassIsland/CSES 与 `.ics` 导入/URL 订阅、标语全量系统字体等）；同步更新 `README.md`。
- **v4 (2026-12-31)**：根据 UI/交互原型定稿，将右侧边栏改为**无外框、每卡独立抽屉**形态（取消外层底板与总标题栏，空白区域穿透）；明确每张卡片右上角 `>` 按钮与可选右滑（`allow_swipe`）仅将该卡单独收起为原垂直槽位的右边缘拉出标签，悬停微工具栏承载拖拽换序/`↑↓`/`i` 详情/配置直达与底边调高把手；`layout.json` 的 `drawer_behaviors` 改为按抽屉 ID 独立键存（补入 `allow_swipe` 与默认 `collapse_delay_ms: 800`）；明确 `launcher` 默认采用 4×2 圆角方块磁贴网格；同步更新 `README.md` 与 `docs/rinui-notes.md`。
- **v3 (2026-12-30)**：细化官方时间日期组件 `modules/clock/`（明确包含年/月/日、星期、分/秒精度可选时间、可选开关农历与 `lunar.py` 懒加载适配器）；新增**多语言与国际化 (i18n)** 章节与架构约定（`settings.json` `language: "auto"`、`utils/i18n.py`、核心与组件级 `locales/<lang>.json` 命名空间隔离、回退链与 `language_changed` 热切换广播）；取消 `docs/archive/` 手动备份，历史版本统一由 Git/GitHub 维护。
- **v2 (2026-12-30)**：将所有官方模块与第三方插件统一调整为**独立子包规范**（原 `dday.py`、`news.py` 改为 `dday/`、`news/` 子包，`Plugin/` 统一子包入口）；新增官方时间日期组件 `modules/clock/`（含 `data/modules/clock/config.json` 与极简双层圆角卡片规范）；补齐现有已落地骨架状态、UI 桥接边界、反阻塞规则、`SaveSource` 优先级与事件总线克制原则、目录树补入 `docs/handover-notes.md` 与推荐落地顺序。
