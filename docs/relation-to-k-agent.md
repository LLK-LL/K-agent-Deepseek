# K-agent 与 K-agent-Deepseek

## 定位

`K-agent-Deepseek` 是 [K-agent](https://github.com/LLK-LL/K-agent) 的独立发行版，服务于
`Reasonix + DeepSeek`。它不是对上游仓库的原地修改，也不要求用户删除原有的
`lsdyna-kfile` skill；两个 skill 可以同时安装。

## 继承与新增

| 范围 | K-agent | K-agent-Deepseek |
| --- | --- | --- |
| 核心任务 | LS-DYNA K 文件生成、修复、试算、报告 | 保持相同工程任务边界 |
| 原始 skill | `skills/lsdyna-kfile` | 原样保留，作为上游兼容路径 |
| DeepSeek skill | 无专用执行契约 | `skills/lsdyna-kfile-deepseek`，独立状态机和产物校验 |
| 宿主 | Codex CLI、Claude Code | Reasonix CLI，仍保留上游安装入口 |
| 模型假设 | 宿主模型通用 | DeepSeek V4 Pro/Flash，OpenAI-compatible API |
| 上下文策略 | 通用长任务流程 | 稳定前缀、短 JSON artifact、分阶段工具调用，减少 DeepSeek 工具调用漂移 |
| MCP | 复用或注册 `academic-search` | 增加 Reasonix `mcp get/list/add` 和 `[[plugins]]` 配置检测 |
| 安装 | Codex/Claude 安装器 | 新增 Reasonix 一键安装器，不覆盖已有配置 |

## 不变的工程边界

- 模板、单位换算、材料库、L0/L1/L2 质检、求解器证据和最终报告规则继续沿用 K-agent。
- 物理参数、本构、EOS、载荷和边界不能因为 DeepSeek 适配而自动放宽。
- 没有 solver、license 或文献证据时仍必须报告 `WARN`、`FAIL` 或 `BLOCKED`。
- 原始 `skills/lsdyna-kfile` 不会被安装器删除、覆盖或重命名。

## 如何同步上游

上游 K-agent 的通用模板和脚本可以继续独立演进。移植到本发行版时，应区分：

1. 可直接复用的 solver-independent 脚本、模板和参考资料。
2. 需要保持 DeepSeek 稳定性的 skill 文档、状态机和验证脚本。
3. 仅属于宿主的 MCP 注册、配置路径和启动命令。

不要把上游 skill 直接覆盖到 `lsdyna-kfile-deepseek`，否则会丢失 Reasonix/DeepSeek 执行契约。
