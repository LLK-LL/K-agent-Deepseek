# DeepSeek 适配说明

## 目标

本发行版不是简单把模型名称改成 DeepSeek，而是针对 DeepSeek 在长上下文、工具调用和
推理成本上的特点调整 Agent harness。核心目标是：让模型生成的 LS-DYNA 文件更容易完成
整个 `INTAKE -> SPEC_LOCK -> ... -> REPORT` 闭环，并让失败可定位、可重跑。

## Reasonix 模型配置

Reasonix 使用 OpenAI-compatible provider 连接 DeepSeek：

```toml
default_model = "deepseek/deepseek-v4-pro"

[agent]
temperature = 0.0
planner_model = "deepseek/deepseek-v4-pro"

[[providers]]
name = "deepseek"
kind = "openai"
base_url = "https://api.deepseek.com"
models = ["deepseek-v4-pro", "deepseek-v4-flash"]
api_key_env = "DEEPSEEK_API_KEY"
```

API key 只通过 `DEEPSEEK_API_KEY` 或 Reasonix 自己的凭据存储提供。仓库、安装器、日志和
artifact 都不能包含真实 key。

## 针对 DeepSeek 的执行策略

### 稳定上下文前缀

- 固定 system prompt、工具声明和 skill 路由顺序。
- 将长日志写入文件，聊天上下文只保留短 JSON 索引和结论。
- 不在每一轮重新拼接完整 deck、手册或旧日志。

### 强制阶段状态

- 每次只允许一个状态和一批工具调用。
- 阶段结束必须写入对应 artifact，下一阶段才能开始。
- 修复轮次每次只改一个最小原因，并从 L0 重新验证。

### 工具调用约束

- 通过确定性 Python 脚本生成网格、检查 K 文件和解析结果。
- 模型负责选择和解释，脚本负责格式、路径、数值门槛和证据索引。
- MCP 不可用时使用 `EVIDENCE_BLOCKED`，不以网页搜索或模型记忆补论文。

### 双模型/长任务配置

Reasonix 可以把 planner 和 executor 分成两个 DeepSeek 会话，但二者必须使用相同的
项目 skill、单位和 artifact 契约。长任务通过压缩、检查点和工作区文件恢复，不依赖聊天记录
永久保留完整上下文。

## 与原版的适配差异

原版 K-agent 主要描述可移植的工程流程；DeepSeek 版进一步规定模型如何分阶段调用工具、
何时停止、如何保存短 JSON，以及如何在 Reasonix 中注册 MCP。这些限制不会改变 LS-DYNA
物理质量门，只减少模型跳步和幻觉参数的机会。
