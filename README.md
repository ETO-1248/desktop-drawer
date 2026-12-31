# DeskDrawer

面向教学大屏与 PC 桌面的非侵入式右侧边栏抽屉。

基于 **Python 3.11+ / PySide6 / RinUI**，采用**无外框、每卡独立抽屉**与全组件独立子包设计，支持单卡独立收起与行为控制、拖拽换序、高度调整、独立大型设置窗口（总控）、单插件错误隔离与原子存盘。

> **当前状态**：架构契约（v4）与核心契约/容器/持久化骨架已落地，视图契约已锁定为 **QML-first**（`DrawerView(qml_path, bridge)`）；`utils/i18n.py` 与中英文词条、`host/manager.py` 最小内核（子包扫描/Manifest 校验/墓碑/layout 与 settings 原子持久化）已落地；右侧抽屉主窗口、独立总控设置窗口（RinUI 控件）、系统托盘与主题/语言切换已接入，主窗口控制器已接 `HostManager` 持久层，卡片内容暂用演示占位。其余工具层、Z-order/多屏/DPI 与官方组件子包按阶段继续。详情见 [`ARCHITECTURE.md`](./ARCHITECTURE.md) 与 [`docs/handover-notes.md`](./docs/handover-notes.md)。

## 本地开发环境

- **解释器**：Python 3.11+（当前验证环境为 Windows x64 / Python 3.14.0；PySide6 6.12.1 支持 `<3.16`）。
- **直接依赖**：`PySide6==6.12.1`、`RinUI==0.5.0`（RinUI 0.5.0 要求 `pyside6>=6.9.3`，并会带入 `darkdetect`、`pywin32` 等传递依赖）。
- **开发工具**：`pytest==9.2.0`、`pytest-qt==4.5.0`、`ruff==0.17.8`。

> 虚拟环境不放进仓库：下面示例把 `.venv` 建在仓库父目录（`..\.venv`），仓库内只保留项目文件。

```powershell
# 在仓库根目录执行（PowerShell）
python -m venv ..\.venv
..\.venv\Scripts\python -m pip install -e ".[dev]"
# 验收测试位于仓库外的工作区同级 tests\ 目录（不随仓库分发）
..\.venv\Scripts\python -m pytest ..\tests
# 受限沙箱中如遇 pytest 缓存临时目录权限告警，可追加 -p no:cacheprovider

# 运行 DeskDrawer（右侧抽屉主窗口 + 独立总控 + 系统托盘）
..\.venv\Scripts\python -m desktop_drawer.app
```

## 核心特性

- **无外框独立抽屉与非侵入停靠**：不包裹厚重外框底板或总标题栏，圆角卡片直接浮在右侧桌面壁纸上，空白处支持穿透；整列抽屉可统一靠桌面顶部或底部，**默认靠底**；默认驻留在背景/桌面侧层（全屏与普通窗口之下），不长期抢占 `AlwaysOnTop`，支持多屏与 DPI 变化重算贴边坐标。
- **逐抽屉独立行为控制**：**每张卡片即一个独立抽屉**——右上角固定精简 `>` 按钮，点击或右滑仅将该卡片收起为原槽位的右边缘小标签（支持点击/左滑单独拉回），静止态保持极简，悬停显露换序/详情/行为设置/调高把手；**`auto_collapse`（默认关闭）、延迟时间、`allow_swipe`、滑动阈值与防误触死区均按单个抽屉 ID 独立配置**，托盘与总控保留“全部收起/全部展开”。
- **集中式总控设置窗口**：通过系统托盘调起独立左侧大圆角设置窗口，覆盖**逐抽屉独立行为**与官方模块全部设置（含界面语言、主题与 NTP 校时）；支持显式保存按钮与 `Ctrl+S` 快捷键，未保存草稿具备防丢失提示；提供低优先级外部文本编辑器打开 `config.json` 兜底（绝不静默覆盖未保存草稿）。
- **多语言支持（i18n）**：核心与各组件子包分别维护 `locales/<lang>.json`（首发 `zh_CN` / `en_US` 基线，按命名空间隔离，支持 `auto` 跟随系统、安全回退链与 `language_changed` 热切换广播）。
- **全组件独立子包与物理隔离**：
  - 官方内置模块：`src/desktop_drawer/modules/<mod_id>/`（统一含 `__init__.py`、`plugin.py`（导出 `create_plugin()`）、`widget.py`（Python 桥接）、`widget.qml`（内容视图），支持可选 `locales/` 与按需拆分业务文件）
  - 第三方插件：`Plugin/<plugin_id>/`（统一要求 `plugin.py` 入口与 `create_plugin()`，支持可选 `widget.qml` 与 `locales/`；散落单文件、缺入口或重名冲突在扫描期拒载并记入墓碑）
  - 错误边界与生命周期容器（`host/container.py`），单个组件异常不会拖垮其他抽屉；网络与重 IO 禁阻主线程。
- **原子持久化与数据隔离**：用户配置统一存放在 `data/` 下，走防抖 + 临时文件 + `fsync` + `os.replace` 原子写入，损坏自动留存 `.bak` 回退，支持链式 Schema 迁移；缓存与日志分离到 `.cache/` 与 `logs/`。

## 内置模块规划（全部独立子包）

| 模块 | 形态 | 说明 |
| :--- | :--- | :--- |
| `clock` | 子包 | 时间日期组件：包含年/月/日、星期、时间（精确到分或秒可选，支持 12/24 小时制）与可选开关农历；延续极简圆角双层卡片排版并随主题与语言本地化 |
| `dday` | 子包 | 倒计日（关键日期倒数/正数，复用统一时间差值与跨午夜刷新） |
| `news` | 子包 | 公告与资讯展示（不再承载日程/课表逻辑） |
| `schedule` | 子包 | 日程/课表展示，支持导入第三方日历（`.ics` / JSON / CSV） |
| `banner` | 子包 | 多条文字/标语轮换、Markdown 渲染、自定义颜色与本机字体回退 |
| `launcher` | 子包 | 启动器（4×2 圆角方块磁贴网格，默认排在最后/抽屉列最底部；支持 `.lnk`、`.url`、文件、文件夹、命令/协议），失效保留状态提示 |
| `weather` | 子包 | 配置驱动的通用天气适配器引擎，多源定义存于 `data/modules/weather/sources.json` |

## 目录结构概览

```text
desktop-drawer/
├── ARCHITECTURE.md            # 架构契约（v4）与开发落地顺序
├── THIRD_PARTY_NOTICES.md     # 第三方依赖与协议声明
├── docs/
│   ├── handover-notes.md      # 落地与交接风险提醒
│   └── rinui-notes.md         # RinUI 用法速查与边界约定（活文档）
├── data/                      # 统一用户配置目录（原子存盘）
│   ├── layout.json            # slot_order、尺寸覆写、逐抽屉独立行为与墓碑状态
│   ├── settings.json          # 全局配置（含 language、theme、NTP 等）
│   ├── modules/<mod_id>/config.json    # 官方组件配置（含 clock/、weather/sources.json 等）
│   └── plugins/<plugin_id>/config.json # 第三方插件配置（与官方隔离）
├── .cache/                    # 运行时缓存（图标、天气快照、日历缓存等）
├── logs/                      # 运行日志（轮转 + 敏感字段脱敏）
├── Plugin/                    # 第三方插件独立目录（全部 <plugin_id>/ 子包，支持可选 locales/）
└── src/desktop_drawer/
    ├── locales/               # 核心多语言词条（zh_CN.json / en_US.json）
    ├── contracts/             # [已落地] 插件契约（含 i18n 只读接口）与存储路径规则（含 allow_swipe）
    ├── persistence/           # [已落地] 原子读写与 Schema 迁移（含 language 默认值 / 旧 main_drawer 兼容迁移）
    ├── host/                  # 双源子包扫描与持久化（manager 最小实现已落地）、错误边界容器、Z-order 策略
    ├── utils/                 # 共享工具（i18n 已落地；路径校验、时间/统一调度/NTP、日志、节流待补）
    ├── window/                # 无框独立抽屉外壳、系统托盘与独立总控设置窗口（均已落地）
    │   └── qml/               # UiTheme / CardShell / DemoCardContent / DrawerWindow / SettingsWindow / MicroButton
    └── modules/               # 官方内置模块（全部独立子包，均支持可选 locales/）
        ├── clock/             # 时间日期组件（含可选农历 lunar.py）
        ├── dday/              # 倒计日组件
        ├── news/              # 资讯/公告组件
        ├── schedule/          # 日程/课表组件
        ├── banner/            # 文字/标语轮换组件
        ├── launcher/          # 启动器组件（4×2 磁贴）
        └── weather/           # 天气组件
```

## 文档导航

- [`ARCHITECTURE.md`](./ARCHITECTURE.md)：完整架构契约、独立子包规范、存储约定与建议落地顺序。
- [`docs/handover-notes.md`](./docs/handover-notes.md)：UI 栈桥接、插件防阻塞、配置冲突与多屏 DPI 等落地风险提醒。
- [`docs/rinui-notes.md`](./docs/rinui-notes.md)：RinUI 用法速查与边界约定。
