# DeskDrawer 落地与交接提醒（必读）

> 本文件用于提醒后续开发者与 AI 工具在实现时避开已知的跨层风险。若涉及契约或架构调整，请同步更新 `ARCHITECTURE.md` 与 `README.md`（版本历史由 Git/GitHub 维护，无需另建备份文件）。

## 1. UI 栈与视图桥接（已锁定）
- RinUI 基于 Qt Quick (QML)。视图契约已锁定为 **QML-first**：宿主统一 `CardShell.qml` 负责卡片外框与全部抽屉行为，模块只提供内容 QML 与 Python 桥接对象。
- 模块通过 `DrawerPlugin.create_view(ctx) -> DrawerView(qml_path, bridge)` 提供卡片内容，通过 `ConfigurablePlugin.create_settings_view(ctx) -> DrawerView | None` 提供总控设置页；宿主以初始属性名 `bridge` 注入桥接对象。不再使用 `create_widget(parent)` / `setMinimumHeight` 等 QWidget 接口，禁止在 `RinUIWindow` 与 `QWidget` 之间硬缝。

## 2. 第三方插件边界：防卡死与禁阻塞
- `host/container.py` 的 `try/except` 只能挡住 Python 异常，挡不住阻塞主线程、内存泄漏或进程崩溃。
- **硬规则**：网络请求与重 IO 必须走后台 worker 或宿主调度，禁止在 `on_mount`、`create_view` 或 UI 回调里同步阻塞。
- 若插件严重异常，优先通过总控标记禁用/墓碑并提示重启，不要盲目重试。

## 3. 配置真源与外部改动冲突
- `atomic_store.py` 保证的是**单文件**原子写，跨 `layout.json`、`settings.json` 与各模块 `config.json` 仍需保持一致性。
- 原则：**当前会话内存态为真源，磁盘文件为快照**。
- 检测到外部文本编辑器修改时，仅触发**提示重载或对比**，不得在后台静默合并字段，也禁止静默覆盖总控未保存草稿。

## 4. 克制使用 `HostContext` 事件总线
- `emit_event` / `subscribe_event` 仅用于**只读通知级广播**（如主题切换、配置已保存、整点提示），禁止模块间互发业务指令形成隐式耦合。
- 挂载期产生的监听必须在 `on_unmount` / `dispose` 中清理干净。

## 5. `z_order` 与多屏 DPI 必须做真机兜底
- “背景层驻留（全屏与普通窗口之下）且不长期 `AlwaysOnTop`”在不同桌面环境/全屏切换/Win+D 下行为差异较大。
- 实现 `host/z_order.py` 时拆出**期望模式 + 降级模式**，并在验收阶段覆盖双屏、DPI 缩放切换与全屏演示场景。

## 6. 统一调度与启动前 Manifest 校验
- `clock`、天气轮询、日历导入刷新与 NTP 校时尽量复用统一的时间/调度服务（`utils/`），避免各模块各自起 `QTimer` 在息屏唤醒后扎堆请求。
- 插件扫描阶段先校验 `id` 唯一性、`api_version` 兼容性与路径安全性，拦截非法清单后再进入挂载流程。
