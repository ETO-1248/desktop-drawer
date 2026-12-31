# RinUI 用法速查与边界约定 (`docs/rinui-notes.md`)

> 面向开发者与 AI 工具的**活文档**。RinUI 处于活跃演进中，具体属性、信号与主题 API 须以当前锁定版本及官方文档为准；本文档只锁定 **DeskDrawer 内的使用边界**，并允许开发者与 AI 工具在开发过程中按约定自行补充。

## 0. 自行补充与维护规则（开发者 / AI）

- **允许追加，禁止删底线**：踩到新控件坑、验证过的新属性/信号或新的主题约定后，可直接追加到对应章节或“补充记录区”；DeskDrawer 核心底线（层级策略、`data/` 隔离、保存优先级、降级兜底）未经确认不得改写。
- **注明核对依据**：补充 API 或写法时，尽量标明 **RinUI 版本/日期** 与核对来源（本地包、官方站点或实测结果），避免把未验证猜测写成既定事实。
- **控制体积与去重**：过期或已合并的临时记录及时清理，保持速查表短小精悍；若补充内容涉及架构契约变更，同步更新 `ARCHITECTURE.md`。

## 1. 技术定位与导入边界

- **形态事实**：RinUI 是面向 Qt Quick (QML) 的 Fluent 风格 UI 库，由 PySide 宿主启动并挂载 QML 页面（如 `from RinUI import *` 与 `RinUIWindow("...qml")`）。
- **禁止臆造 API**：AI 生成代码时**不得**凭空捏造 `QWidget` 版 RinUI 控件类名或未核实的主题方法；涉及具体控件属性/信号时，先对照本地已装 `RinUI` 包或 `https://ui.rinlit.cn/`。
- **依赖锁定**：`pyproject.toml` 需锁定 RinUI 版本号，升级前核对受影响页面与主题令牌。
- **当前锁定（2027-01-01 实测）**：`RinUI==0.5.0` + `PySide6==6.12.1`（Windows x64 / Python 3.14.0）。RinUI 的 PyPI 元数据要求 `python>=3.9`、`pyside6>=6.9.3`，并依赖 `darkdetect~=0.8.0` 与 Windows 下的 `pywin32`。

## 2. DeskDrawer 窗口与组件分工

| 界面/组件 | 推荐承载方式 | 边界与禁区 |
| :--- | :--- | :--- |
| **总控设置窗口** (`settings_dialog.py`) | RinUI 导航/页面壳体（如 `NavigationView` 思路）+ 表单控件 | 独立交互窗口；承载全量官方模块设置、`Ctrl+S`/保存按钮、未保存防丢、外部编辑器兜底 |
| **系统托盘** (`tray.py`) | 系统托盘原生菜单 | 仅做调起总控、显隐抽屉、重载与退出，不塞复杂表单 |
| **右侧无框独立抽屉** (`drawer_window.py`) | 透明穿透列承载独立圆角卡片 + 单卡 `>` 收起/边缘标签 + 悬停拖拽换序/调高把手 | 默认背景层驻留（全屏与普通窗口之下）；不包厚重外框；禁止长期 `AlwaysOnTop` |
| **模块/插件卡片** | 契约驱动内容 QML（`DrawerView`：`create_view`） | 仅按 `size_hint` 声明高度上下限；禁止改全局样式或抢 Z-order |

## 3. 主题、图标与触屏/鼠标约定

- **主题与明暗模式**：统一走全局主题配置（浅色/深色/自动），模块与第三方插件**禁止**硬编码覆盖全局 `QApplication` 样式表。
- **图标参考**：优先复用 `IconLib-RinUI` 或统一图标解析/缓存层（写入 `.cache/`），避免在卡片渲染期同步读盘或拉外链。
- **触屏 + 鼠标双通道**：每个独立抽屉均同时保留显式 `>` / 边缘标签按键与可选滑动手势（`allow_swipe`）；手势阈值与防误触死区放在抽屉壳层按卡片 ID 处理，不下沉到单个插件里重复实现。
- **自动收起**：按单个抽屉 ID 独立配置、默认关闭；仅在对应抽屉开启时单独倒计时收起为右边缘标签。

## 4. 插件与总控接入边界

- **状态与配置归属**：UI 层只做展示与草稿编辑；持久化统一走 `persistence/atomic_store.py` 写入 `data/`（官方 `data/modules/<id>/config.json`，第三方 `data/plugins/<id>/config.json`，天气源隔离在 `data/modules/weather/sources.json`）。
- **草稿与外部编辑器冲突**：总控显式保存（按钮 / `Ctrl+S`）权重最高；外部文本编辑器修改权重最低，不得静默覆盖未保存草稿。
- **降级兜底**：第三方插件未实现总控设置面板钩子时，总控自动降级为启停/槽位/墓碑状态与校验/只读视图，不抛异常中断宿主。

## 5. AI 生成代码自检清单

1. 是否把业务/IO/网络逻辑塞进了 UI 层？
2. 是否绕过 `HostContext` 直接读写 `data/` 或全局配置？
3. 是否碰了 Z-order、`AlwaysOnTop` 或全局样式？
4. 是否在引用 RinUI 控件/属性前确认了当前已装版本支持？

## 6. 补充记录区（实测 / 踩坑 / 片段模板）

> 追加条目建议模板：`- [YYYY-MM-DD | RinUI x.y.z | 实测/来源] 主题：现象 -> 结论/规避写法。`

- [2027-01-01 | RinUI 0.5.0 | 实测] 入口细节：`RinUIWindow(qml_path)` 需在 `QApplication` 创建之后实例化；内部会把 RinUI 包目录加入 QML import path，QML 中直接 `import RinUI` 即可使用 `Button` 等组件。
- [2027-01-01 | RinUI 0.5.0 + PySide6 6.12.1 | 实测] 无界面 smoke（QML `Window` + `isRinUIWindow: true` + RinUI `Button`）：在 `QT_QPA_PLATFORM=offscreen` 与原生 `windows` 隐藏窗口下均成功加载（`root_type: QQuickWindow`、`qml_warnings: 0`），并在事件循环中 `release()` 后干净退出（exit 0）。
- [2027-01-01 | RinUI 0.5.0 | 实测] 退出坑：若未运行事件循环就销毁窗口/解释器退出，会出现 `QThread: Destroyed while thread is still running` 并以 `0xC0000409` 崩溃；正式代码必须走 `app.exec()`，并让窗口在退出前完成 `release()`/事件处理。
- [2027-01-01 | RinUI 0.5.0 + pytest-qt 4.5.0 | 实测] `pytest-qt` 下加载 RinUI 窗口的用例在 offscreen 平台可通过，但会话结束时 `pytest-qt` 销毁 `QApplication` 仍报 `QThread: Destroyed while thread is still running` 并以 `0xC0000409` 退出；纯 PySide6 控件与纯 QtQuick 用例均正常退出（exit 0）。当前 GUI 冒烟优先用独立进程运行真实 `app.exec()` 生命周期；引入 `pytest-qt` 自动化时需另行解决/绕开该收尾问题。
- [2027-01-01 | PySide6 6.12.1 | 实测] 受限沙箱内 Qt 尝试写入 `AppData\LocalLow\...\cache` 会报 `QGfxShaderBuilder: Failed to create path`，不影响离屏冒烟加载；真实运行环境需保证 Qt 缓存目录可写。
- [2027-01-01 | RinUI 0.5.0 + PySide6 6.12.1 | 实测] 宿主注入：先 `RinUIWindow(None)`（不加载 QML），把 Python 控制器通过 `engine.rootContext().setContextProperty("ctrl", controller)` 注入，再调用 `load(qml_path)`；自定义 QML 根 `Window` 不需要设置 `isRinUIWindow`，仍可正常加载（不套用 RinUI 原生窗口特效）。
- [2027-01-01 | PySide6 6.12.1 | 实测] QML `Item` 基类已有 `palette` 属性：自定义主题对象若命名为 `palette` 会出现 `Member palette ... overrides a member of the base object` 警告；改用 `colors` 等名称。
- [2027-01-01 | PySide6 6.12.1 | 实测] 退出清理：把 `RinUIWindow.release()` 连接到 `QApplication.aboutToQuit`，避免在 `app.exec()` 结束、`QApplication` 已开始析构后再释放 QML 根对象而产生 `Cannot read property ... of null` 的控制台噪声。
- [2027-01-01 | PySide6 6.12.1 | 实测] 离屏渲染缺少字体时可设 `QT_QPA_FONTDIR=C:\Windows\Fonts`（或目标系统字体目录）加载系统字体；仅用于离屏冒烟/截图，真实桌面平台直接使用系统字体。
- [2027-01-01 | RinUI 0.5.0 | 实测] 原生控件可用：通过 `RinUIWindow(qml)` + `setTheme(Theme.Light)` 加载 `import RinUI` 的 `Button`（含 `highlighted` / `flat`）、`Switch`、`Slider`（`from` / `to` / `stepSize` / `value`）、`ComboBox`、`CheckBox`，原生 Windows 下渲染正常、`qml_warnings: 0`。`Switch` 默认会显示 `On` / `Off` 文案，可用 `checkedText` / `uncheckedText` 覆盖。
- [2027-01-01 | RinUI 0.5.0 | 实测] `Button` 背景使用了 `Qt5Compat.GraphicalEffects` 的 `OpacityMask` 图层；在 `offscreen` 抓图中可能只看到文字、背景丢失，原生 `windows` 平台渲染完整，验收控件外观时以原生渲染为准。
- [2027-01-01 | RinUI 0.5.0 | 实测] `import RinUI` 同时导出了 RinUI 自己的 `Window` / `ApplicationWindow` 类型（带内置标题栏与窗口背景），会覆盖同文件中 `QtQuick.Window` 的同名类型。若在该文件里用 `Window`，需要按 RinUI 窗口属性控制（如 `titleBarHeight`、`titleEnabled`、`minimizeVisible` 等），或显式改名导入。
- [2027-01-01 | RinUI 0.5.0 | 实测] 主窗口与 RinUI 总控窗口可以共享同一个 `RinUIWindow` 的 QML 引擎：总控文件 `import RinUI` 后使用 `Button`/`Switch`/`Slider`/`ComboBox`；但总控窗口的 `RinUIWindow` 也要在 `Theme.Light` / `Theme.Dark` 间跟随切换，RinUI 控件才会同步明暗。
- （待补充：总控表单控件、快捷键绑定与防抖保存的实测经验）
