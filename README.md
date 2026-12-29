# DeskDrawer

面向教学大屏与 PC 桌面的非侵入式右侧边栏抽屉。

基于 **Python 3.11+ / PySide6 / RinUI**，采用模块化与插件隔离设计，支持卡片折叠、拖拽换序、高度调整、独立大型设置窗口（总控）、单插件错误隔离与原子存盘。

> **当前状态**：架构契约与核心骨架已完成，正在按阶段推进宿主内核、窗口外壳与官方模块实现。详情见 [`ARCHITECTURE.md`](./ARCHITECTURE.md)。

## 核心特性

- **非侵入式右侧停靠**：默认驻留在背景/桌面侧层（全屏与普通窗口之下），不长期抢占 `AlwaysOnTop`，支持多屏与 DPI 变化重算贴边坐标。
- **触屏与鼠标双通道**：滑动展开/收起手势与显式按键同时存在；**自动收起为可选项、默认关闭**，且按单个抽屉独立配置。
- **集中式总控设置窗口**：通过系统托盘调起独立设置窗口，覆盖官方模块全部设置；支持显式保存按钮与 `Ctrl+S` 快捷键，未保存草稿具备防丢失提示；提供低优先级外部文本编辑器打开 `config.json` 兜底（不静默覆盖未保存草稿）。
- **官方模块与第三方插件隔离**：
  - 官方内置模块：`src/desktop_drawer/modules/`
  - 第三方插件：`Plugin/`（支持单文件 `<id>.py` 或子包 `<id>/plugin.py`）
  - 错误边界与生命周期容器（`host/container.py`），单个组件异常不会拖垮整条抽屉。
- **原子持久化与数据隔离**：用户配置统一存放在 `data/` 下，走防抖 + 临时文件 + `fsync` + `os.replace` 原子写入，损坏自动留存 `.bak` 回退；缓存与日志分离到 `.cache/` 与 `logs/`。

## 内置模块规划

| 模块 | 形态 | 说明 |
| :--- | :--- | :--- |
| `dday` | 单文件 | 倒计日 |
| `news` | 单文件 | 公告与资讯展示 |
| `schedule` | 子包 | 日程/课表展示，支持导入第三方日历（`.ics` / JSON / CSV） |
| `banner` | 子包 | 多条文字/标语轮换、Markdown 渲染、自定义颜色与本机字体回退 |
| `launcher` | 子包 | 通用快捷入口（`.lnk`、`.url`、文件、文件夹、命令/协议），失效保留状态提示 |
| `weather` | 子包 | 配置驱动的通用天气适配器引擎，多源定义存于 `data/modules/weather/sources.json` |

## 目录结构概览

```text
desktop-drawer/
├── ARCHITECTURE.md            # 架构契约与开发落地顺序
├── THIRD_PARTY_NOTICES.md     # 第三方依赖与协议声明
├── docs/
│   ├── rinui-notes.md         # RinUI 用法速查与边界约定（活文档）
│   └── archive/               # 架构档案历史备份
├── data/                      # 统一用户配置目录（原子存盘）
│   ├── layout.json
│   ├── settings.json
│   ├── modules/<mod_id>/config.json
│   └── plugins/<plugin_id>/config.json
├── .cache/                    # 运行时缓存（图标、天气快照、日历缓存等）
├── logs/                      # 运行日志（轮转 + 敏感字段脱敏）
├── Plugin/                    # 第三方插件独立目录
└── src/desktop_drawer/
    ├── contracts/             # 插件契约与存储路径规则
    ├── persistence/           # 原子读写与 Schema 迁移
    ├── host/                  # 双源扫描、错误边界容器与 Z-order 策略
    ├── utils/                 # 共享工具（路径校验、时间/NTP、日志、节流）
    ├── window/                # 抽屉主窗口、系统托盘与独立总控设置窗口
    └── modules/               # 官方内置模块
