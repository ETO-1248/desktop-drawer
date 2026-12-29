# DeskDrawer 架构说明 (ARCHITECTURE.md)

- **项目名称**：DeskDrawer（仓库：`desktop-drawer`，Python 包名：`src/desktop_drawer`）
- **技术栈**：Python 3.11+、PySide6、RinUI（MIT）
- **开源协议**：MIT（第三方依赖与版权声明统一放在 `THIRD_PARTY_NOTICES.md`）
- **核心目标**：面向教学大屏与 PC 桌面的非侵入式右侧边栏抽屉，支持卡片折叠、独立大型设置窗口（系统托盘调起）、拖拽换序、调整高度、插件错误隔离与崩溃安全存盘。
- **说明时效**：本文件为开发期契约（可删）；代码定型后保留 `LICENSE`、`THIRD_PARTY_NOTICES.md` 与 `docs/rinui-notes.md` 即可。

## 上游与参考项目链接

- **RinUI（MIT）**：https://github.com/RinLit-233-shiroko/Rin-UI
- **IconLib-RinUI（图标库参考）**：https://github.com/RinLit-233-shiroko/IconLib-RinUI
- **Class Widgets 2（交互/架构参考）**：https://github.com/RinLit-233-shiroko/Class-Widgets-2
- **Class Widgets 2 Plugin SDK（插件契约参考）**：https://github.com/Class-Widgets/class-widgets-sdk
- **PySide6（Qt 官方绑定，注意协议为 LGPLv3/GPL 而非 MIT）**：https://github.com/qtproject/pyside-setup

> 合规提示：主仓库采用 **MIT**；PySide6 为 LGPLv3/GPL 生态，打包分发时须在 `THIRD_PARTY_NOTICES.md` 与分发说明中核对动态链接与协议要求，不得将其误标为 MIT 依赖。

## 协作与变更规则（给 AI / 开发者）

- **有更好方案先问再定**：遇到更优解、更稳的库用法或实现路径时，先说明取舍并询问确认，不得擅自拍板。
- **改架构必同步档案**：调整目录结构、插件契约、持久化格式、层级策略或第三方接入标准时，必须同步更新 `ARCHITECTURE.md`（及受影响的 `docs/rinui-notes.md`）。
- **改前留存备份**：修改 `ARCHITECTURE.md` 或关键契约前，先留一份带版本/时间戳的备份（推荐 `docs/archive/ARCHITECTURE.vX.md`），避免临时备份混入正式发布。
- **核心底线不降级**：默认背景层驻留（全屏与普通窗口之下）、`slot_order` 唯一真源、原子存盘、单/多文件模块兼容、`utils/` 共享复用、`modules/` 与 `Plugin/` 分离、`data/` 内官方/第三方用户配置隔离、第三方插件错误隔离，未经确认不得删改。

## 开发者存储约定（用户配置 vs 缓存/日志）

- **唯一用户配置根目录 (`data/`)**：各独立组件（官方模块、第三方插件）的**用户配置文件**（统一使用 `config.json`）一律放在 `data/` 下，禁止写死在代码目录（`src/`、`modules/`、`Plugin/`）或散落到其他自定义路径。
  - 全局与布局配置：`data/layout.json`、`data/settings.json`。
  - 官方模块配置：`data/modules/<mod_id>/config.json`；多文件配置同目录隔离（如天气源配置放 `data/modules/weather/sources.json`）。
  - 第三方插件配置：`data/plugins/<plugin_id>/config.json`；即使插件 ID 与官方重名，也强制落入 `data/plugins/`，禁止越权读写 `data/modules/`。
- **非配置运行时产物（与 `data/` 分离）**：图标缓存、天气响应快照、日历导入解析缓存、临时下载文件与运行日志统一写入独立的缓存/日志目录（默认 `.cache/` 与 `logs/`，或系统应用缓存目录），避免污染用户配置备份与 Git 工作区。
- **读写与安全要求**：所有配置读写统一经由 `persistence/atomic_store.py` 做防抖与原子替换；拼接 `<id>` 前必须做路径规范化与目录逃逸校验（禁止 `..`、绝对路径或非法文件名字符）；删除/禁用组件时默认保留 `slot_order` 墓碑，清理配置需用户显式确认。

## 界面与交互拓扑

- **右侧贴边抽屉 (`window/drawer_window.py`)**：纵向堆叠的圆角卡片组，贴屏幕右侧常驻或按需折叠；每张卡片预留 `>` 详情/展开入口、拖拽排序把手和上下边缘调高把手。遵循“**能在抽屉调的就在抽屉调**”原则，只承载高频快调（折叠/展开、换序、调高、点快捷入口、标语切换/悬停暂停）。**兼容触屏与鼠标：滑动展开/收起手势与显式展开/收起按键必须同时存在**，手势需设滑动阈值与防误触死区，避免与卡片内滚动、拖拽换序冲突。**自动收起为可选项、默认关闭**，且可按单个抽屉独立配置（失焦/离开延迟收起仅在对应抽屉开启时生效）。
- **系统托盘与大型独立设置窗口/总控 (`window/tray.py` + `window/settings_dialog.py`)**：通过系统托盘菜单（及必要时的抽屉入口）调起独立的左侧大圆角设置窗口，与右侧抽屉保持联动。
  - **全量覆盖**：**所有官方模块的全部设置均须在总控内可调**；第三方插件通过可选设置面板钩子接入总控，未提供钩子时自动降级为“启停/槽位/墓碑状态 + 配置校验/只读视图”，不阻断宿主。
  - **显式保存与快捷键**：总控提供明确的**保存**按钮与保存快捷键（如 `Ctrl+S`），经 `persistence/atomic_store.py` 原子写入对应 `config.json`；切换页面、重载或关闭时若存在未保存修改须提示确认。
  - **外部文本编辑器兜底（最低权重）**：总控支持一键用系统文本编辑器打开对应 `config.json`，但该方式优先级最低；外部文件变更仅作低优先级同步（先校验 JSON/结构、防冲突、留 `.bak` 回退），**绝不**静默覆盖总控中未保存的内存草稿。
  - **全局项补齐**：除抽屉快调项外，还统一承载可选 NTP 校时、天气服务商切换与源配置增删/试跑/导入导出、日程导入、主题、层级/降级、插件管理与墓碑清理。
- **官方模块与第三方插件分离**：
  - 官方内置模块放在 `src/desktop_drawer/modules/`，按复杂度动态选**单文件**（如 `dday.py`、`news.py`）或**多文件子包**（如 `launcher/`、`weather/`、`banner/`、`schedule/`）。
  - 第三方插件单开 `Plugin/` 目录（支持单文件 `<mod_id>.py` 或子包目录 `<mod_id>/`，默认认 `plugin.py`），与内置模块物理隔离；同名文件与目录冲突时拒载并记入墓碑。
- **日程模块 (`modules/schedule/`)**：独立子包，负责课表、会议与提醒展示，支持导入第三方日历（本地 `.ics`/iCalendar 文件、订阅链接或 JSON/CSV 模板）；异步解析与增量刷新，失效来源保留已缓存日程并标出状态提示，不阻塞 UI。
- **资讯模块 (`modules/news.py`)**：专注公告与资讯展示，不再承载日程/课表逻辑。
- **文字/标语模块 (`modules/banner/`)**：支持多条标语轮换（可设间隔、悬停暂停与手动切换）、Markdown 渲染、自定义文字颜色与本机已安装字体选择（`QFontDatabase` 枚举，字体缺失时自动回退默认字体）；禁止自动加载未授权外链图片或危险协议链接。
- **天气模块 (`modules/weather/`)**：以**通用配置驱动适配器 (`generic.py`)** 为核心引擎，所有天气源（默认小米天气 `xiaomi` 预设、备选预设及用户自定义源）均以 JSON 配置形式存放在 `data/modules/weather/` 子目录下（默认 `data/modules/weather/sources.json`），主配置存放在 `data/modules/weather/config.json`，支持在独立设置窗口中新增、编辑、克隆、删除、试跑与导入/导出；接口失效或限流时按 `fallback_order` 自动降级，并保留缓存与状态提示，不阻塞 UI。
- **通用快捷入口 (`modules/launcher/`)**：统一存储 `{id, label, target, icon_override}`，支持 `.lnk`、`.url`、文件、文件夹、命令/协议；目标失效时保留条目并标出“已失效”，不写死示例。
- **层级与停靠策略 (`host/z_order.py`)**：抽屉默认驻留在背景/桌面侧层（全屏与普通窗口之下），严禁长期 `AlwaysOnTop`；**自动收起为可选项、默认关闭，且可按单个抽屉独立配置**。独立设置窗口按需调起并可最小化/关闭回托盘，不影响抽屉的默认层级。分辨率、DPI 或多屏变化时重算贴边坐标与可视区域钳制。

## 目录结构

```text
desktop-drawer/
├── LICENSE                        # MIT 许可证
├── THIRD_PARTY_NOTICES.md         # 第三方依赖声明（如 RinUI、PySide6 说明）
├── README.md                      # 项目简介与快速说明
├── ARCHITECTURE.md                # 架构契约（供开发者与 AI 工具读取，开发期可删）
├── pyproject.toml                 # 打包与依赖配置
├── data/                          # 统一用户配置文件目录（原子存盘）
│   ├── layout.json                # 槽位排序、尺寸覆写、单抽屉行为与墓碑状态
│   ├── settings.json              # 全局与独立设置窗口配置（含可选 NTP 配置）
│   ├── modules/                   # 官方内置模块用户配置目录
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
├── Plugin/                        # 第三方插件独立目录（与内置 modules/ 分离）
│   └── .gitkeep                   # 占位文件，便于空目录纳入 Git
├── docs/
│   ├── rinui-notes.md             # RinUI 用法速查与边界约定（供 AI 工具参考）
│   └── archive/                   # 架构档案历史备份（改前留存）
│       └── .gitkeep
└── src/
    └── desktop_drawer/
        ├── __init__.py
        ├── app.py                   # 应用入口、托盘组装、DPI/多屏监听与生命周期
        ├── contracts/
        │   ├── plugin.py            # 插件清单、能力声明、尺寸约束、设置钩子与生命周期契约
        │   └── storage.py           # slot_order、尺寸覆写与通用入口/配置数据结构
        ├── host/
        │   ├── manager.py           # 扫描 modules/ 与 Plugin/、校验、排序与墓碑保留
        │   ├── container.py         # 单插件错误边界与兜底组件
        │   └── z_order.py           # 背景层/降级策略与贴边几何计算
        ├── persistence/
        │   ├── atomic_store.py      # 防抖 + 临时文件 + fsync + 原子替换
        │   └── migrations.py        # 配置 schema 版本迁移（含旧散装 JSON 迁移）
        ├── utils/                   # 跨模块共享函数与工具（避免重复造轮子）
        │   ├── paths.py             # 路径安全校验、快捷方式/协议解析与外部打开
        │   ├── time_utils.py        # 日期差值、跨午夜调度与时间格式化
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
        └── modules/                 # 官方内置模块（随主包发布）
            ├── dday.py              # 倒计日模块（单文件起步）
            ├── news.py              # 资讯/公告模块（单文件）
            ├── schedule/            # 日程/课表模块子包（支持第三方日历导入）
            │   ├── plugin.py        # 对外插件入口
            │   ├── importers.py     # .ics / JSON / CSV 导入与去重/时区归一化
            │   └── widget.py        # 日程卡片视图与详情面板
            ├── banner/              # 文字/标语轮换模块子包（多文件）
            │   ├── plugin.py        # 对外插件入口
            │   ├── renderer.py      # Markdown 转换、颜色校验与本机字体回退
            │   └── widget.py        # 轮换调度、悬停暂停与卡片 UI
            ├── launcher/            # 通用快捷启动子包（多文件）
            │   ├── plugin.py        # 对外插件入口
            │   ├── resolver.py      # 目标解析与有效性检查
            │   ├── icon_cache.py    # 异步图标提取与缓存（写入 .cache/）
            │   └── widget.py        # 磁贴网格与失效兜底 UI
            └── weather/             # 天气模块子包（通用配置驱动 + 多源存储）
                ├── plugin.py        # 对外插件入口与服务商调度
                ├── provider.py      # 统一天气模型、缓存、限流与自动降级
                ├── widget.py        # 卡片视图与详情面板
                └── providers/       # 适配器引擎
                    ├── base.py      # 抽象接口与错误分类
                    └── generic.py   # 通用配置驱动适配器（读取 data/modules/weather/ 中源定义）
