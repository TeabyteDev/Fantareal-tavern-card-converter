# Fantareal PC 接入规格

本仓库是 Extension Platform v1 的首个参考插件。主程序接入不依赖旧 WebUI server。

## 主程序最小组件

```text
cpp/extensions/
  extensionmanifest.*
  extensioninstaller.*
  extensionregistry.*
  extensionmanager.*
  extensionpermissions.*
  extensionprocesshost.*
  extensionworkspace.*

qml/extensions/
  ExtensionCenterPage.qml
  ExtensionDetailPage.qml
  ExtensionWebPage.qml
  ExtensionPermissionDialog.qml
```

不要把这些接口继续加入 `FantarealBridge`。建议注册独立 `ExtensionManager` QML singleton。

## GitHub URL 安装

1. 仅接受公开 GitHub HTTPS repository URL。
2. 解析 owner、repo、可选 branch/tag，取得 commit SHA。
3. 下载对应 commit archive 到 `extensions/staging/<transaction-id>/`。
4. 拒绝绝对路径、`..`、软链接、过多文件和超限 archive。
5. 校验 `fantareal-extension.json` 与 schema。
6. 检查 id、version、host API、权限和 entrypoint 文件。
7. 向用户显示来源 URL、commit、权限和“Python 可执行代码”警告。
8. 安装到 `extensions/packages/<id>/<version>-<commit>/`。
9. 在 registry 中切换 active package，保留上一版本用于 rollback。

GitHub source 安装属于 trusted/developer 模式。公开分发建议由 GitHub Release 提供经过 CI 构建的 extension bundle。

## 启用和调用

1. `ExtensionManager` 根据 manifest 准备插件私有 Python runtime。
2. `ExtensionProcessHost` 使用固定解释器和 module 启动 service；manifest 不提供任意 shell command。
3. Host 创建 session workspace，并发送 `extension.initialize`。
4. `ExtensionWebPage` 用隔离 `QWebEngineView` 加载 `web/index.html`。
5. 独立 `QWebEngineProfile` 禁止持久 cookie，默认阻断外部 network request。
6. `QWebChannel` 只暴露 pickInput、invoke、publishArtifact、copyText。
7. 用户选择文件后，Host 复制到 workspace `input/`。
8. service 只写 workspace `output/`，返回 artifact descriptor。
9. Host 校验 artifact 路径、媒体类型和大小后，调用现有卡片/世界书 import 流程。

## 权限解释

| 权限 | Host 行为 |
|---|---|
| `files.user-selected.read` | 只能通过文件选择器复制输入文件 |
| `storage.workspace` | 每次 session 的隔离 input/output 目录 |
| `artifacts.publish` | 提交 artifact descriptor；Host 决定导入或另存为 |

本插件不需要 `network`、`chat.*`、`model.invoke`、`cards.write` 或主程序目录访问。

## 卸载与更新

- disable 时停止 service、关闭 Web page、清理 session workspace。
- update 安装新 package 后切换 active；失败则保持旧版本。
- uninstall 删除 package 和 cache；是否删除持久 data 必须单独询问用户。
- converter 当前没有需要保留的用户 data。

## PC 侧验收标准

- 可从本地目录、ZIP、公开 GitHub URL 安装同一插件。
- 安装前显示 manifest、commit 和三项权限。
- 未授权时不能打开文件选择器或发布 artifact。
- service 超时、崩溃、输出非法 JSON 时 UI 能恢复并显示可读错误。
- 插件不能直接访问 `FantarealBridge`。
- 角色卡 artifact 走现有角色卡 import，世界书 artifact 走现有世界书 import。
- 更新失败可回滚，卸载不影响主程序数据。
