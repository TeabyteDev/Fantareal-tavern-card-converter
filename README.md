# Fantareal Tavern Card Converter

将 SillyTavern 角色卡 PNG 和 Lorebook JSON 转换为 Fantareal 可导入的数据。

这是面向新 Qt/QML/C++ PC 客户端的独立 Extension 仓库，不包含旧 WebUI 的 FastAPI server，也不会直接写入 Fantareal 的数据目录。

## 能力

- 解析 SillyTavern `tEXt` / `iTXt` `chara` PNG 元数据。
- 转换纯角色卡，并保留无法直接映射的重要字段。
- 拆分角色卡中内嵌的 `character_book` 和 extension 数据。
- 转换 SillyTavern Lorebook / World Info。
- 生成移除 `chara` 元数据的纯 PNG。
- 通过 stdio JSON-RPC 供 Fantareal PC Extension Host 调用。
- 提供 CLI，便于独立测试和排错。

## 仓库结构

```text
fantareal-extension.json    Extension manifest
schemas/                    manifest schema
src/                        conversion core、CLI、JSON-RPC service
web/                        由 PC Host 加载的隔离 Web UI
tests/                      合成 fixture 与协议测试
docs/                       PC 接入与 service 协议
```

## 本地开发

需要 Python 3.11+ 和 [uv](https://docs.astral.sh/uv/)。

```powershell
uv sync --all-groups --no-editable --reinstall-package fantareal-tavern-card-converter
uv run --no-sync pytest
uv run --no-sync ruff check .
```

CLI 示例：

```powershell
uv run --no-sync fantareal-tavern-card-converter card .\card.png --mode general --output .\out
uv run --no-sync fantareal-tavern-card-converter worldbook .\lorebook.json --output .\out
```

service 示例：

```powershell
uv run --no-sync fantareal-tavern-card-converter-service
```

service 从 stdin 接收一行一个 JSON-RPC 2.0 request，从 stdout 返回一行一个 response。详细协议见 [docs/protocol.md](docs/protocol.md)。

这里使用 `--no-editable`，是为了避免 Windows 上包含中文的 checkout 路径被某些 editable `.pth` 工具错误编码。`--reinstall-package` 保证源码变化后重新构建当前 package；后续命令配套使用 `--no-sync`，避免 uv 自动切回 editable 安装。发布后的 wheel 安装同样不依赖源码绝对路径。

## 安全边界

- 用户选中的文件先由 PC Host 复制到 extension workspace。
- service 只接受 workspace 内的相对路径。
- 转换结果只写入 workspace 的 `output/`。
- 最终导入角色卡、世界书或另存为文件，由 PC Host 决定。
- Extension 不申请 network、Chat、model 或主程序数据目录权限。

## 当前状态

仓库目前是 PC Extension Platform v1 的首个参考实现。PC Host 的 installer、runtime provider、Web bridge 和 artifact import 尚需在 Fantareal 主程序中实现。

许可证尚未确定；正式公开仓库前需要由维护者选择。
