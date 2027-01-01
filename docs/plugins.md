# DeskDrawer 第三方插件开发指南

DeskDrawer 采用**全组件独立子包 + QML-first** 架构。任何符合契约的第三方插件放入 `Plugin/` 目录后，启动时会被宿主自动扫描、校验、挂载，并作为一张完整的独立抽屉卡片出现在右侧抽屉列与总控设置窗口中。

## 1. 放置位置

| 运行形态 | 第三方插件目录 |
| :--- | :--- |
| **源码运行** | 仓库根目录下的 `Plugin/<plugin_id>/` |
| **Windows 打包版** | `DeskDrawer.exe` 同级目录下的 `Plugin/<plugin_id>/` |

> `Plugin/` 目录已随仓库默认存在，打包版首次启动也会自动创建；请勿把第三方插件放进 `src/desktop_drawer/modules/`（该目录仅用于官方内置模块）。

## 2. 推荐目录结构

```text
Plugin/
└── hello_counter/                # 目录名必须与 manifest.id 完全一致
    ├── plugin.py                 # [必需] 导出 create_plugin()，返回 DrawerPlugin 实例
    ├── widget.py                 # [推荐] QObject bridge（供 QML 绑定属性/调用槽）
    ├── widget.qml                # [必需] 卡片内容 QML（宿主注入属性 bridge）
    ├── settings.qml              # [可选] 总控设置页 QML 片段（实现 ConfigurablePlugin 时使用）
    └── locales/                  # [可选] 多语言词条（按 third_party:<id> 命名空间隔离）
        ├── zh_CN.json
        └── en_US.json
```

## 3. 契约与 Manifest 注意事项

1. **入口函数**：`plugin.py` 必须导出可调用的 `create_plugin()`，其返回对象必须实现 [`DrawerPlugin`](../src/desktop_drawer/contracts/plugin.py)（`manifest`、`on_mount`、`create_view`、`on_unmount`、`dispose`）。
2. **`manifest.id`**：必须与插件目录名**完全一致**，仅允许 `[A-Za-z0-9._-]+`，且不得与官方模块 ID（`clock`、`dday`、`weather`、`schedule`、`banner`、`news`、`launcher`）重名。
3. **`manifest.source`**：必须显式设为 `PluginSource.THIRD_PARTY`（注意 `PluginManifest.source` 默认为 `PluginSource.OFFICIAL`，不显式指定会被宿主拒载）。
4. **`manifest.api_version`**：当前必须为 `1`。
5. **QML-first 视图**：`create_view(ctx)` 必须返回 `DrawerView(qml_path=..., bridge=...)`，且 `qml_path` 必须指向存在的 `.qml` 文件；不要返回或创建 `QWidget` 或独立原生窗口。
6. **可选设置页（`ConfigurablePlugin`）**：
   - 未实现 `ConfigurablePlugin` 时，插件仍可正常作为卡片显示，并在总控抽屉详情页调整隐藏、折叠、自动收起、延迟与滑动手势等通用行为。
   - 实现 `create_settings_view` / `collect_settings_draft` / `apply_settings` 后，总控会自动挂载自定义 `settings.qml`，并纳入草稿脏状态检测、显式保存（`Ctrl+S`）与放弃修改（Discard）链路。

## 4. 数据隔离与运行时规则

| 资源 | 路径 / 命名空间 | 说明 |
| :--- | :--- | :--- |
| 用户配置 | `data/plugins/<plugin_id>/config.json` | 经 `ctx.get_config()` / `ctx.save_config()` 原子读写，与官方 `data/modules/` 物理隔离 |
| 运行缓存 | `.cache/third_party/<plugin_id>/` | 经 `ctx.cache_dir` 获取，不污染 `data/` |
| 多语言词条 | `third_party:<plugin_id>` | 经 `ctx.tr(key)` 读取，自动回退核心词条与 `en_US`，无法覆盖官方词条 |
| 布局持久化 | `data/layout.json` | 自动参与 `slot_order`、`hidden_slots`、`size_overrides`、`drawer_behaviors`；首次发现默认排在官方 7 个卡片之后 |

- **反阻塞规则**：网络请求与重 IO 必须放在后台线程，禁止在 `on_mount`、`create_view` 或 UI 回调里同步阻塞主线程。
- **错误与墓碑**：扫描拒载或挂载失败的插件不会生成坏卡片，也不会影响官方模块或其他插件；失败原因会记入日志并持久化到 `data/layout.json` 的 `tombstones`。修复插件并重启成功挂载后，宿主会自动清除该插件对应的旧墓碑。

## 5. 快速试用示例插件

仓库内置了最小示例插件 [`docs/examples/hello_counter/`](./examples/hello_counter/)（演示 `DrawerPlugin` + `ConfigurablePlugin` + 隔离配置 + 多语言）。

```powershell
# 在仓库根目录执行（PowerShell）：复制示例到 Plugin/ 目录
New-Item -ItemType Directory -Force -Path .\Plugin | Out-Null
Copy-Item -Recurse -Force .\docs\examples\hello_counter .\Plugin\hello_counter

# 启动 DeskDrawer 即可在右侧抽屉列与总控中看到「示例计数器」
..\.venv\Scripts\python -m desktop_drawer.app
```

测试完毕后删除 `.\Plugin\hello_counter` 即可移除示例插件（注意不要把 `Plugin/` 里的个人测试插件提交进 Git）。

## 6. 当前未实现项（规划中）

- 总控内的插件管理页（可视化启用/禁用、安装/卸载）
- 墓碑可视化清理 UI
- 插件热重载
- 插件签名校验与权限沙箱
- macOS 平台适配（Linux 已由 `deb` 分支提供适配）
