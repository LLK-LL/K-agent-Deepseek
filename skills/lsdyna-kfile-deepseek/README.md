# lsdyna-kfile-deepseek

这是面向 Reasonix + DeepSeek 的独立 LS-DYNA skill。它不修改也不依赖执行中的
`skills/lsdyna-kfile`，而是复制其中的确定性脚本、模板、材料和质量参考，并通过
阶段状态机、短 JSON artifact、L0/L1/L2 门和 fail-closed 报告约束模型行为。

## 安装

项目本地使用时，把本目录作为：

```text
<case>/.reasonix/skills/lsdyna-kfile-deepseek/
```

或从仓库根目录执行：

```powershell
.\install-reasonix-deepseek.ps1
```

安装脚本只写 `%APPDATA%\reasonix\skills\lsdyna-kfile-deepseek`，不会删除或覆盖同目录的原版 `lsdyna-kfile`。

## Reasonix 调用

```powershell
reasonix run --auto --model deepseek/deepseek-v4-pro --profile delivery --effort high "Use lsdyna-kfile-deepseek to build and validate the requested LS-DYNA deck."
```

## 文献搜索 MCP

该 skill 自带与原版等价的 search-only `academic-search` fallback，默认检索
CrossRef、PubMed 和 arXiv。安装/运行文献检索前，先复用已有 MCP；确认没有配置时，使用：

```powershell
python "<SKILL_DIR>\scripts\setup_academic_mcp.py" ensure `
  --client reasonix `
  --server-dir "<SKILL_DIR>\vendor\academic-search-mcp" --json
```

如果 Reasonix CLI 不在 PATH，增加 `--executable` 指向 `reasonix-cli.exe`。安装器读取
`%APPDATA%\reasonix\config.toml` 的 `[[plugins]]`，检测到已有 `academic-search` 后只返回
`reused`，不会覆盖原版或已有配置；仅在确认缺失时注册独立 fallback。注册后重启/重新加载
Reasonix 会话，skill 才能调用 `academic-search.search_papers`。文献结果必须记录到任务工作区的
`research/literature-evidence.json`，不可用普通网页搜索或模型记忆替代。

评测 runner 会保存 `result.json`、`stdout.log`、`stderr.log`、`command.json` 和 `summary.json`。

## 验收

所有新建或修复模型必须按 `INTAKE -> SPEC_LOCK -> BASELINE_LOCK -> PLAN_LOCK -> GENERATE -> L0 -> L1 -> L2 -> REPAIR -> REPORT` 执行。缺少 solver、官方/学术证据或不受支持的 S-ALE 耦合参数时，输出 `WARN`、`FAIL` 或 `BLOCKED`，不得以模板历史结果代替本次证据。
