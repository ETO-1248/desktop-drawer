# DeskDrawer 架构说明 (ARCHITECTURE.md)

- **文档版本**：v2（2026-12-30；修改前备份见 `docs/archive/ARCHITECTURE.v1.md`）
- **项目名称**：DeskDrawer（仓库：`desktop-drawer`，Python 包名：`src/desktop_drawer`）
- **技术栈**：Python 3.11+、PySide6、RinUI（MIT）
- **开源协议**：MIT（第三方依赖与版权声明统一放在 `THIRD_PARTY_NOTICES.md`）
- **核心目标**：面向教学大屏与 PC 桌面的非侵入式右侧边栏抽屉，支持卡片折叠、独立大型设置窗口（系统托盘调起）、拖拽换序、调整高度、全组件独立子包管理、插件错误隔离与崩溃安全存盘。
- **说明时效**：本文件为开发期契约（可删）；代码定型后保留 `LICENSE`、`THIRD_PARTY_NOTICES.md` 与 `docs/rinui-notes.md` 即可。

## 上游与参考项目链接

- **RinUI（MIT）**：https://github.com/RinLit-233-shiroko/Rin-UI
- **IconLib-RinUI（图标库参考）**：https://github.com/RinLit-233-shiroko/IconLib-RinUI
- **PySide6（Qt 官方绑定，注意协议为 LGPLv3/GPL 而非 MIT）**：https://github.com/qtproject/pyside-setup

> 合规提示：主仓库采用 **MIT**；PySide6 为 LGPLv3/GPL 生态，打包分发时须在 `THIRD_PARTY_NOTICES.md` 与分发说明中核对动态链接与协议要求，不得将其误标为 MIT 依赖。

## 协作与变更规则（给 AI / 开发者）

- **有更好方案先问再定**：遇到更优解、更稳的库用法或实现路径时，先说明取舍并询问确认，不得擅自拍板。
- **改架构必同步档案**：调整目录结构、插件契约、持久化格式、层级策略或第三方接入标准时，必须同步更新 `ARCHITECTURE.md`、`README.md`（及受影响的 `docs/rinui-notes.md`、`docs/handover-notes.md`）。
- **改前留存备份**：修改 `ARCHITECTURE.md` 或关键契约前，先留一份带版本/时间戳的备份（推荐 `docs/archive/ARCHITECTURE.vX.md`），避免临时备份混入正式发布。
- **核心底线不降级**：默认背景层驻留（全屏与普通窗口之下）、`slot_order` 唯一真源、原子存盘、**全组件独立子包规范**、`utils/` 共享复用、`modules/` 与 `Plugin/` 物理隔离、`data/` 内官方/第三方用户配置隔离、第三方插件错误隔离，未经确认不得删改。

## 文档分工与当前实现状态

| 文档 | 职责 |
| :--- | :--- |
| `README.md` | 项目简介、核心特性、官方组件清单与目录概览（与本文件同步） |
| `ARCHITECTURE.md` | 开发期架构契约、目录结构、模块边界与持久化规则 |
| `docs/handover-notes.md` | 落地风险提醒（UI 桥接、插件防阻塞、配置冲突、事件克制、Z-order 与调度） |
| `docs/rinui-notes.md` | RinUI 用法速查与边界约定（活文档，允许按核对依据补充） |

**当前已落地骨架**（其余模块与窗口壳层待按阶段实现）：

- `src/desktop_drawer/contracts/plugin.py`：插件来源、能力、尺寸约束、`PluginManifest`、`HostContext`、`DrawerPlugin` 与可选 `ConfigurablePlugin` 协议。
- `src/desktop_drawer/contracts/storage.py`：墓碑原因、写入来源优先级、`DrawerBehaviorConfig`、`LayoutState` 与 `StorageRoots` 隔离路径校验。
- `src/desktop_drawer/host/container.py`：`PluginContainer` 错误边界、生命周期状态机、`SizeHint` 钳制与总控设置钩子降级。
- `src/desktop_drawer/persistence/atomic_store.py`：`AtomicJsonStore` 防抖、`fsync`、`os.replace` 原子替换、损坏 `.bak` 留存与外部编辑冲突保护。
- `src/desktop_drawer/persistence/migrations.py`：`SchemaMigrator` 单步链式迁移、默认 `v0 -> v1` 规则与旧版散装配置搬运。

## 开发者存储约定（用户配置 vs 缓存/日志）

- **唯一用户配置根目录 (`data/`)**：各独立组件（官方模块、第三方插件）的**用户配置文件**（统一使用 `config.json`）一律放在 `data/` 下，禁止写死在代码目录（`src/`、`modules/`、`Plugin/`）或散落到其他自定义路径。
  - 全局与布局配置：`data/layout.json`、`data/settings.json`。
  - 官方模块配置：`data/modules/<mod_id>/config.json`；多文件配置同目录隔离（如天气源配置放 `data/modules/weather/sources.json`）。
  - 第三方插件配置：`data/plugins/<plugin_id>/config.json`；即使插件 ID 与官方重名，也强制落入 `data/plugins/`，禁止越权读写 `data/modules/`。
- **非配置运行时产物（与 `data/` 分离）**：图标缓存、天气响应快照、日历导入解析缓存、临时下载文件与运行日志统一写入独立的缓存/日志目录（默认 `.cache/` 与 `logs/`，或系统应用缓存目录），避免污染用户配置备份与 Git 工作区。
- **内存态为真源与写入优先级 (`SaveSource`)**：
  - 原则：**当前会话内存态为真源，磁盘文件为快照**；`atomic_store.py` 保证单文件原子写，跨文件一致性由宿主在提交期统一协调。
  - 写入来源优先级标记：`settings_hub`（总控显式保存 / `Ctrl+S`）> `drawer_quick`（抽屉高频快调）> `migration`（启动期结构迁移）> `external_editor`（外部文本编辑器兜底，权重最低）。
  - 检测到外部文本编辑器修改时，仅触发**提示重载或对比**，不得在后台静默合并字段，也**绝不**静默覆盖总控中未保存的内存草稿。
- **损坏备份与 Schema 迁移**：
  - 读取损坏的 JSON 时保留 `.bak` 备份（不覆盖已有较新备份，冲突时附加时间戳）并回退默认值。
  - Schema 迁移采用单步链式升级（`v0 -> v1 -> ...`），异常或目标版本低于磁盘版本时返回结构化 `MigrationReport` 并安全回退，避免静默破坏原数据。
- **路径校验与墓碑保留**：
  - 拼接 `<id>` 前统一经 `StorageRoots.validate_component_id` 校验，仅允许 `^[A-Za-z0-9._-]+$`，拒绝 `.`、`..`、路径分隔符与非法文件名字符。
  - 删除/禁用组件时默认保留 `slot_order` 原位与墓碑记录（`disabled` / `missing` / `incompatible_api` / `conflict_name` / `load_error`），彻底清理配置需用户显式确认。
- **默认配置基线（v1）**：
  - `layout.json`：`slot_order`（唯一排序真源）、`hidden_slots`、`size_overrides`、`tombstones`、`drawer_behaviors`（默认含 `main_drawer`，`auto_collapse: false`、`collapse_delay_ms: 400`、`swipe_threshold_px: 48`、`touch_deadzone_px: 12`）。
  - `settings.json`：`theme: "auto"`、`z_order_mode: "background"`、`time_sync`（默认 `enabled: false`、`source: "local"`、`mode: "app_offset"`、备用 NTP 列表与同步周期 `sync_interval_min: 60`）。

## 界面与交互拓扑

- **右侧贴边抽屉 (`window/drawer_window.py`)**：纵向堆叠的圆角卡片组，贴屏幕右侧常驻或按需折叠；每张卡片预留 `>` 详情/展开入口、拖拽排序把手和上下边缘调高把手。遵循“**能在抽屉调的就在抽屉调**”原则，只承载高频快调（折叠/展开、换序、调高、点快捷入口、标语切换/悬停暂停）。**兼容触屏与鼠标：滑动展开/收起手势与显式展开/收起按键必须同时存在**，手势需设滑动阈值与防误触死区，避免与卡片内滚动、拖拽换序冲突。**自动收起为可选项、默认关闭**，且可按单个抽屉独立配置（失焦/离开延迟收起仅在对应抽屉开启时生效）。
- **系统托盘与大型独立设置窗口/总控 (`window/tray.py` + `window/settings_dialog.py`)**：通过系统托盘菜单（及必要时的抽屉入口）调起独立的左侧大圆角设置窗口，与右侧抽屉保持联动。
  - **全量覆盖**：**所有官方模块的全部设置均须在总控内可调**；第三方插件通过可选设置面板钩子（`ConfigurablePlugin`）接入总控，未提供钩子或构建异常时自动降级为“启停/槽位/墓碑状态 + 配置校验/只读视图”，不阻断宿主。
  - **显式保存与快捷键**：总控提供明确的**保存**按钮与保存快捷键（如 `Ctrl+S`），经 `persistence/atomic_store.py` 原子写入对应 `config.json`；切换页面、重载或关闭时若存在未保存修改须提示确认。
  - **外部文本编辑器兜底（最低权重）**：总控支持一键用系统文本编辑器打开对应 `config.json`，但该方式优先级最低；外部文件变更仅作低优先级提示与同步（先校验 JSON/结构、防冲突、留 `.bak` 回退），**绝不**静默覆盖总控中未保存的内存草稿。
  - **全局项补齐**：除抽屉快调项外，还统一承载可选 NTP 校时、天气服务商切换与源配置增删/试跑/导入导出、日程导入、主题、层级/降级、插件管理与墓碑清理。
- **UI 栈与视图桥接边界**：RinUI 基于 Qt Quick (QML)，当前骨架中的 `create_widget(parent)` 与 `container.py` 的 `setMinimumHeight` 高度钳制偏向 `QWidget` 思维。批量开发官方模块前须先锁死视图契约：统一为 **QML 组件描述符 + 桥接对象** 或 **宿主统一包裹挂载**，禁止在 `RinUIWindow` 与 `QWidget` 之间硬缝。
- **层级与停靠策略 (`host/z_order.py`)**：抽屉默认驻留在背景/桌面侧层（全屏与普通窗口之下），严禁长期 `AlwaysOnTop`；**自动收起为可选项、默认关闭，且可按单个抽屉独立配置**。实现时拆出 **期望模式 + 平台降级模式**，并在验收期覆盖双屏、DPI 缩放切换、全屏演示与 `Win+D` 场景。独立设置窗口按需调起并可最小化/关闭回托盘，不影响抽屉的默认层级。

## 组件架构与独立子包规范

为便于统一发现、资源归档、单独维护、设置页拆分与版本管理，**架构内所有组件（全部官方内置模块与第三方插件）一律采用独立子包目录形态**，不再采用散落单文件模块：

- **官方内置模块 (`src/desktop_drawer/modules/<mod_id>/`)**：
  - 随主包发布，`source = "official"`，配置隔离至 `data/modules/<mod_id>/config.json`。
  - 最小子包结构：`__init__.py`、`plugin.py`（对外入口，导出清单与插件实现）、`widget.py`（卡片视图/桥接与详情面板）；复杂模块按职责拆分业务文件或可选 `settings_page.py`。
  - 所有官方模块均须实现 `ConfigurablePlugin`，确保全部设置可在总控窗口内调整。
- **第三方插件 (`Plugin/<plugin_id>/`)**：
  - 与内置 `modules/` 物理隔离，`source = "third_party"`，配置隔离至 `data/plugins/<plugin_id>/config.json`。
  - 标准子包结构：`plugin.py`（必需入口）、可选 `widget.py` / `settings_page.py` / 资源与辅助子模块。
  - 加载器在扫描期先校验 `id` 唯一性、`api_version` 兼容性、安全字符与目录形态；遇到散落单文件、缺少 `plugin.py` 入口或同名冲突时**拒载并记入墓碑与告警日志**，提示按子包规范整理。
- **契约与隔离边界 (`contracts/plugin.py` + `host/container.py`)**：
  - 核心清单：`PluginManifest(id, name, version, api_version, source, capabilities, size_hint, description)`；能力标签限定 `network` / `shell_launch` / `storage` / `schedule_import`。
  - 生命周期状态机：`idle` → `mounted` → `unmounted` → `disposed`；挂载/建卡异常切换 `faulted` 并返回兜底视图，不拖垮整条抽屉。
  - **反阻塞硬规则**：`try/except` 只能隔离 Python 异常，挡不住主线程阻塞、内存泄漏或进程崩溃。网络请求与重 IO 必须走后台 worker 或宿主调度，**严禁**在 `on_mount`、`create_widget` 或 UI 回调里同步阻塞；严重异常时优先在总控标记禁用/墓碑并提示重启。
  - **事件总线克制原则**：`HostContext.emit_event` / `subscribe_event` 仅用于只读通知级广播（主题切换、配置已保存、整点/跨午夜提示等），禁止模块间互发业务指令；`on_unmount` / `dispose` 必须清理所有订阅、定时器与后台句柄。
  - **统一时间与调度服务**：`clock`、`weather` 轮询、`schedule` 日历刷新、`banner` 轮换与 `ntp_sync` 尽量复用 `utils/time_utils.py` 与统一调度能力，避免各模块私自起 `QTimer` 造成息屏唤醒后扎堆刷新或请求。

### 官方内置组件清单（全部独立子包）

1. **时间日期组件 (`modules/clock/`)** — *新增官方组件*
   - **视觉定位**：极简大圆角卡片，默认参考双层排版层次——上方弱化辅助行（浅灰、较小字重，默认右对齐，如 `2024 年 9 月`），下方高对比主信息行（大号加粗，默认右对齐，如 `1 日  周日`）；表面底色与文字色自动适配全局浅色/深色主题（浅色下呈柔和半透明白底 + 灰/黑字）。
   - **可选显示与配置**（全部存于 `data/modules/clock/config.json`，可在总控窗口调整）：
     - 极简仅日期模式（默认，贴合双层卡片观感）或附加时间显示（可选 `HH:mm` / `HH:mm:ss`、12/24 小时制、日期/时间分区排布）；
     - 年/月/日/星期显示开关与格式、对齐方式（右对齐 / 左对齐 / 居中）、本机字体与字号比例；
     - 展开/详情入口（`>`）：显示当前时区、时间来源（本地时间 / NTP 偏移状态）及一键跳转总控校时设置。
   - **调度与校时**：统一经 `HostContext.now_iso()` 与 `utils/time_utils.py` 获取格式化时间与跨午夜/整分/整秒调度，自动跟随可选 `utils/ntp_sync.py` 偏移，不私建易漂移定时器。
2. **倒计日组件 (`modules/dday/`)**：由原单文件 `dday.py` 调整为独立子包；负责关键日期倒数/正数展示，复用 `utils/time_utils.py` 日期差值与跨午夜刷新。
3. **资讯/公告组件 (`modules/news/`)**：由原单文件 `news.py` 调整为独立子包；专注公告与资讯展示，不再承载日程/课表逻辑。
4. **日程/课表组件 (`modules/schedule/`)**：独立子包，负责课表、会议与提醒展示，支持导入第三方日历（本地 `.ics`/iCalendar 文件、订阅链接或 JSON/CSV 模板）；异步解析与增量刷新，失效来源保留已缓存日程并标出状态提示，不阻塞 UI。
5. **文字/标语组件 (`modules/banner/`)**：独立子包，支持多条标语轮换（可设间隔、悬停暂停与手动切换）、Markdown 渲染、自定义文字颜色与本机已安装字体选择（`QFontDatabase` 枚举，字体缺失时自动回退默认字体）；禁止自动加载未授权外链图片或危险协议链接。
6. **通用快捷入口组件 (`modules/launcher/`)**：独立子包，统一存储 `{id, label, target, icon_override}`，支持 `.lnk`、`.url`、文件、文件夹、命令/协议；目标失效时保留条目并标出“已失效”，不写死示例。图标提取走异步缓存并写入 `.cache/`。
7. **天气组件 (`modules/weather/`)**：独立子包，以**通用配置驱动适配器 (`providers/generic.py`)** 为核心引擎，所有天气源（默认小米天气 `xiaomi` 预设、备选预设及用户自定义源）均以 JSON 配置形式存放在 `data/modules/weather/` 子目录下（默认 `data/modules/weather/sources.json`），主配置存放在 `data/modules/weather/config.json`，支持在独立设置窗口中新增、编辑、克隆、删除、试跑与导入/导出；接口失效或限流时按 `fallback_order` 自动降级，并保留缓存与状态提示，不阻塞 UI。

## 目录结构

```text
desktop-drawer/
├── LICENSE                        # MIT 许可证
├── THIRD_PARTY_NOTICES.md         # 第三方依赖声明（如 RinUI、PySide6 说明）
├── README.md                      # 项目简介与快速说明（与本文件同步）
├── ARCHITECTURE.md                # 架构契约（供开发者与 AI 工具读取，开发期可删）
├── pyproject.toml                 # 打包与依赖配置（锁定 RinUI 等版本）
├── data/                          # 统一用户配置文件目录（原子存盘）
│   ├── layout.json                # 槽位排序、尺寸覆写、单抽屉行为与墓碑状态
│   ├── settings.json              # 全局与独立设置窗口配置（含可选 NTP 配置）
│   ├── modules/                   # 官方内置模块用户配置目录
│   │   ├── clock/
│   │   │   └── config.json        # 时间日期显示项、格式、对齐与字体设置
│   │   ├── dday/
│   │   │   └── config.json
│   │   ├── news/
│   │   │   └── config.json
│   │   ├── schedule/
│   │   │   └── config.json        # 日程来源列表、导入记录与时区/过滤设置
│   │   ├── banner/
│   │   │   └── config.json
│   │   ├── launcher/
│   │   │   └── config.json
│   │   ├── weather/               # 天气模块专属配置子目录
│   │   │   ├── config.json        # 天气主配置（当前源、降级顺序、位置与凭据）
│   │   │   ├── sources.json       # 天气源配置库（内置预设 + 用户自定义源）
│   │   │   └── .gitkeep
│   │   └── .gitkeep
│   └── plugins/                   # 第三方插件用户配置目录（与官方隔离）
│       └── <plugin_id>/
│           └── config.json
├── .cache/                        # 运行时缓存目录（图标缓存、天气快照、日历解析缓存等，不入 Git）
├── logs/                          # 运行日志目录（按大小轮转、敏感字段脱敏，不入 Git）
├── Plugin/                        # 第三方插件独立目录（与内置 modules/ 分离，全部独立子包）
│   ├── <plugin_id>/               # 第三方插件子包示例
│   │   ├── plugin.py              # 必需：对外插件入口
│   │   ├── widget.py              # 可选：卡片视图/桥接
│   │   └── settings_page.py       # 可选：总控设置面板
│   └── .gitkeep                   # 占位文件，便于空目录纳入 Git
├── docs/
│   ├── handover-notes.md          # 落地与交接风险提醒
│   ├── rinui-notes.md             # RinUI 用法速查与边界约定（活文档）
│   └── archive/                   # 架构档案历史备份（改前留存）
│       ├── ARCHITECTURE.v1.md     # v1 备份
│       └── .gitkeep
└── src/
    └── desktop_drawer/
        ├── __init__.py
        ├── app.py                   # 应用入口、托盘组装、DPI/多屏监听与生命周期
        ├── contracts/
        │   ├── plugin.py            # [已落地] 插件清单、能力声明、尺寸约束、设置钩子与生命周期契约
        │   └── storage.py           # [已落地] slot_order、尺寸覆写、优先级与隔离路径校验
        ├── host/
        │   ├── manager.py           # 扫描 modules/ 与 Plugin/ 子包、清单校验、排序与墓碑保留
        │   ├── container.py         # [已落地] 单插件错误边界与兜底容器
        │   └── z_order.py           # 背景层期望/降级策略与贴边几何计算
        ├── persistence/
        │   ├── atomic_store.py      # [已落地] 防抖 + 临时文件 + fsync + 原子替换 + 冲突保护
        │   └── migrations.py        # [已落地] 配置 schema 链式迁移（含旧散装 JSON 搬运）
        ├── utils/                   # 跨模块共享函数与工具（避免重复造轮子）
        │   ├── paths.py             # 路径安全校验、快捷方式/协议解析与外部打开
        │   ├── time_utils.py        # 日期差值、统一调度/跨午夜刷新与时间格式化
        │   ├── ntp_sync.py          # 可选 NTP 异步校时、偏移计算与本地时间回退
        │   ├── logging.py           # 统一日志前缀、轮转与敏感字段脱敏
        │   └── throttler.py         # 防抖、限流与退避辅助
        ├── window/
        │   ├── tray.py              # 系统托盘图标、菜单与独立设置窗口调起
        │   ├── drawer_window.py     # 右侧抽屉主窗口、触屏/鼠标滑动与按键、拖拽换序、调高与停靠
        │   ├── settings_dialog.py   # 独立大型设置窗口（全量总控、保存/快捷键、外部编辑器兜底）
        │   ├── dpi_utils.py         # DPI 缩放换算与屏幕边界钳制
        │   └── settings_pages/      # 复杂设置子页（按需拆入）
        │       └── weather_providers_page.py # 独立设置窗口内的天气源管理与试跑页
        └── modules/                 # 官方内置模块（随主包发布，全部独立子包）
            ├── clock/               # 时间日期组件（双层极简卡片，可选时间与校时状态）
            │   ├── __init__.py
            │   ├── plugin.py        # 对外插件入口
            │   ├── formatter.py     # 日期/时间/星期格式化与显示选项计算
            │   └── widget.py        # 卡片视图与详情面板
            ├── dday/                # 倒计日组件（独立子包）
            │   ├── __init__.py
            │   ├── plugin.py        # 对外插件入口
            │   └── widget.py        # 倒计日卡片视图与详情面板
            ├── news/                # 资讯/公告组件（独立子包）
            │   ├── __init__.py
            │   ├── plugin.py        # 对外插件入口
            │   └── widget.py        # 公告/资讯卡片视图与详情面板
            ├── schedule/            # 日程/课表组件（支持第三方日历导入）
            │   ├── __init__.py
            │   ├── plugin.py        # 对外插件入口
            │   ├── importers.py     # .ics / JSON / CSV 导入与去重/时区归一化
            │   └── widget.py        # 日程卡片视图与详情面板
            ├── banner/              # 文字/标语轮换组件
            │   ├── __init__.py
            │   ├── plugin.py        # 对外插件入口
            │   ├── renderer.py      # Markdown 转换、颜色校验与本机字体回退
            │   └── widget.py        # 轮换调度、悬停暂停与卡片 UI
            ├── launcher/            # 通用快捷启动组件
            │   ├── __init__.py
            │   ├── plugin.py        # 对外插件入口
            │   ├── resolver.py      # 目标解析与有效性检查
            │   ├── icon_cache.py    # 异步图标提取与缓存（写入 .cache/）
            │   └── widget.py        # 磁贴网格与失效兜底 UI
            └── weather/             # 天气组件（通用配置驱动 + 多源存储）
                ├── __init__.py
                ├── plugin.py        # 对外插件入口与服务商调度
                ├── provider.py      # 统一天气模型、缓存、限流与自动降级
                ├── widget.py        # 卡片视图与详情面板
                └── providers/       # 适配器引擎
                    ├── __init__.py
                    ├── base.py      # 抽象接口与错误分类
                    └── generic.py   # 通用配置驱动适配器（读取 data/modules/weather/ 中源定义）
```

## 建议落地顺序

1. **锁死 UI 栈与基础工具**：确定 RinUI (QML) 视图桥接方式，补齐 `pyproject.toml`（锁定 RinUI 版本）与 `utils/`（优先 `paths.py`、`time_utils.py`、`logging.py`、`throttler.py`、`ntp_sync.py`）。
2. **完成宿主内核与窗口壳层**：实现 `host/manager.py`（仅认独立子包 + Manifest 预校验）、`host/z_order.py`、`window/dpi_utils.py`、`window/tray.py`、`window/drawer_window.py` 与 `window/settings_dialog.py`。
3. **按复杂度递进交付官方子包**：先以 `clock/`、`dday/`、`news/` 验证标准子包骨架与总控设置联调，再推进 `banner/`、`launcher/`、`schedule/`、`weather/`。
4. **真机验收与合规收尾**：覆盖双屏、DPI 缩放、全屏演示、`Win+D`、触屏防误触、断网/限流降级、外部编辑冲突保护与 `THIRD_PARTY_NOTICES.md`。

## 变更记录

- **v2 (2026-12-30)**：备份 v1 至 `docs/archive/ARCHITECTURE.v1.md`；将所有官方模块与第三方插件统一调整为**独立子包规范**（原 `dday.py`、`news.py` 改为 `dday/`、`news/` 子包，`Plugin/` 统一子包入口）；新增官方时间日期组件 `modules/clock/`（含 `data/modules/clock/config.json` 与极简双层圆角卡片规范）；补齐现有已落地骨架状态、UI 桥接边界、反阻塞规则、`SaveSource` 优先级与事件总线克制原则、目录树补入 `docs/handover-notes.md` 与推荐落地顺序。
