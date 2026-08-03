# Reasonix 一键部署

## Windows PowerShell

在已安装 Reasonix 的机器上执行：

```powershell
irm https://raw.githubusercontent.com/LLK-LL/K-agent-Deepseek/main/install-reasonix-deepseek.ps1 | iex
```

本地 checkout 也可以执行：

```powershell
.\install-reasonix-deepseek.ps1
```

如果 CLI 不在 `PATH`：

```powershell
.\install-reasonix-deepseek.ps1 `
  -ReasonixExecutable "D:\CodexCache\reasonix-cli\extracted\reasonix-cli.exe"
```

## macOS/Linux

```bash
curl -fsSL https://raw.githubusercontent.com/LLK-LL/K-agent-Deepseek/main/install-reasonix-deepseek.sh | bash
```

或在本地 checkout 中执行：

```bash
bash ./install-reasonix-deepseek.sh
```

## 安装器行为

1. 定位 `reasonix`/`reasonix-cli` 和 Python。
2. 将 `skills/lsdyna-kfile-deepseek` 复制到 Reasonix 的用户 skill 目录。
3. 调用 `setup_academic_mcp.py ensure --client reasonix`。
4. 先读取 `reasonix mcp get/list` 和全局 `config.toml`。
5. 已有 `academic-search` 返回 `reused`，不执行覆盖。
6. 确认缺失时才注册内置 search-only fallback，并返回 `registered`。

安装器不会：

- 读取、打印或保存 API key。
- 删除或修改 `lsdyna-kfile` 原版 skill。
- 替换已有 MCP 的命令、路径、环境变量或凭据。
- 把失败的安装报告为成功。

## 首次运行

```powershell
$env:DEEPSEEK_API_KEY = "<set-in-your-shell>"
reasonix run --auto --model deepseek/deepseek-v4-pro --profile delivery --effort high `
  "Use lsdyna-kfile-deepseek to build and validate the requested LS-DYNA deck."
```

首次注册 MCP 后重启 Reasonix 会话。用以下命令确认工具状态：

```powershell
reasonix mcp get academic-search
reasonix mcp list
```

没有可用 API key、solver 或文献检索服务时，skill 仍须输出明确的
`BLOCKED`/`EVIDENCE_BLOCKED` 证据，而不是模拟成功。
