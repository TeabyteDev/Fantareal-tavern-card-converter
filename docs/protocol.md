# Tavern Card Converter service protocol

## Transport

- JSON-RPC 2.0。
- UTF-8 stdin/stdout。
- 每行一个完整 JSON object。
- stdout 只能输出协议消息；诊断日志写入 stderr。
- Host 负责 request timeout、cancel、进程退出和日志收集。

## 生命周期

### `extension.initialize`

必须是启动后的第一个业务请求。

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "extension.initialize",
  "params": {
    "workspace": "C:/.../data/extensions/com.fantareal.tavern-card-converter/session-123",
    "locale": "zh-CN"
  }
}
```

service 创建并只使用：

```text
<workspace>/input/
<workspace>/output/
```

### `extension.health`

返回 extension id、version、protocol 和 initialized 状态。

### `converter.convertCard`

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "converter.convertCard",
  "params": {
    "input": "input/card.png",
    "mode": "general"
  }
}
```

`mode` 为 `role` 或 `general`。返回 summary、warning、sections 和 artifacts。artifact 只包含 workspace 相对路径：

```json
{
  "artifacts": [
    {
      "id": "role-card",
      "kind": "fantareal.role-card",
      "mediaType": "application/json",
      "path": "output/example.json",
      "suggestedName": "example.json"
    }
  ]
}
```

### `converter.convertWorldbook`

参数为 `{ "input": "input/lorebook.json" }`，返回 `fantareal.worldbook` artifact 和字段映射统计。

### `extension.shutdown`

返回确认后，service 正常退出。

## Host bridge

Web UI 不直接读取本地文件，也不启动 service。Host 注入：

```js
window.fantarealExtension.pickInput({ accept: ["image/png"] })
window.fantarealExtension.invoke("converter.convertCard", { input, mode: "general" })
window.fantarealExtension.publishArtifact(artifact)
```

`pickInput` 将用户选择的文件复制到 workspace `input/`，只向 UI 返回相对路径、文件名、大小和可选 preview URL。

## 错误码

| code | 含义 |
|---:|---|
| `-32700` | Parse error |
| `-32600` | Invalid Request |
| `-32601` | Method not found |
| `-32602` | Invalid params |
| `-32603` | Internal error |
| `-32001` | service 尚未 initialize |
| `-32010` | 输入路径越界、文件不存在或类型错误 |
| `-32011` | 文件超过 manifest 限制 |
| `-32020` | 角色卡或世界书解析/转换失败 |

业务错误的 `error.data` 可以包含稳定的 `reason`，但不得包含 workspace 之外的绝对路径。
