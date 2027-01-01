# DeskDrawer 第三方插件目录（`Plugin/`）

将第三方插件的**独立子包文件夹**直接放入本目录，重启 DeskDrawer 后会自动扫描、校验并作为右侧抽屉卡片加载。

## 放置示例

```text
Plugin/
└── hello_counter/        # 文件夹名必须与 plugin.py 中的 manifest.id 一致
    ├── plugin.py         # 必需：导出 create_plugin()，source=PluginSource.THIRD_PARTY
    ├── widget.qml        # 必需：卡片内容 QML
    ├── widget.py         # 推荐：QObject 桥接对象
    ├── settings.qml      # 可选：总控设置页片段
    └── locales/          # 可选：多语言词条（zh_CN.json / en_US.json 等）
```

- 体验示例：可直接将仓库内的 `docs/examples/hello_counter/` 整个文件夹复制到本目录。
- 配置与缓存隔离：插件配置自动保存在 `data/plugins/<插件ID>/config.json`，缓存保存在 `.cache/third_party/<插件ID>/`。
- 完整开发与接入文档见 [`docs/plugins.md`](../docs/plugins.md)。
