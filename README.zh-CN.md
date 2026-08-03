# K-agent-Deepseek

[![许可证：MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Claude Code](https://img.shields.io/badge/Claude%20Code-plugin-blueviolet)](https://docs.anthropic.com/en/docs/claude-code)
[![OpenAI Codex](https://img.shields.io/badge/OpenAI%20Codex-skill-412991)](https://github.com/openai/codex)

> 面向 DeepSeek 优化、可一键部署到 Reasonix 的 K-agent 独立发行版。

K-agent-Deepseek 基于 [K-agent](https://github.com/LLK-LL/K-agent) 构建，保留原项目的
LS-DYNA 模板、确定性脚本、求解器质检门和学术检索流程，并新增独立的
`lsdyna-kfile-deepseek` skill、DeepSeek 执行契约和 Reasonix 非破坏式一键安装器。
它是与 K-agent 并列的独立发行版，不会修改原 K-agent。

**Reasonix + DeepSeek 快速部署：**

```powershell
irm https://raw.githubusercontent.com/LLK-LL/K-agent-Deepseek/main/install-reasonix-deepseek.ps1 | iex
```

安装器只复制 skill、检测/复用已有 `academic-search` MCP，不写入 `DEEPSEEK_API_KEY`。
详见 [Reasonix 部署](docs/reasonix-deployment.md)、[与 K-agent 的关系](docs/relation-to-k-agent.md)
和 [DeepSeek 适配](docs/deepseek-adaptation.md)。

> 把仿真想法变成经过检查、求解器试算并附带验证说明的 LS-DYNA `.k` 文件。

K-agent 是一个 local-first 的智能体技能包和 Claude Code 插件，面向需要稳定、可复用 LS-DYNA 关键字文件工作流的工程团队。本发行版增加了 Reasonix/DeepSeek 执行路径，同时保留原有工程验证边界。

[English README](README.md)

## 它能做什么

- 把不完整的仿真想法收敛成可审阅的《仿真任务书》。
- 覆盖跌落、碰撞、侵彻、成形、ALE 和 SPH 等工况的完整关键字文件编写。
- 使用内置模板和材料库；R16 关键字手册可在本机获取并建立索引，同时以文档化的 R14.1.1 求解器基线为目标。
- 自动生成板、块、圆柱、球和 SPH 等简单几何网格；复杂几何可接收用户提供的网格 include。
- 执行 L0 静态检查、L1 初始化试算和 L2 全程计算，检查能量、沙漏、质量缩放和终止状态。
- 材料参数、边界条件或工况需要文献支撑时，通过 `academic-search` MCP 检索并记录文献名、DOI 和适用性；优先复用用户已有 MCP，仅在缺失时注册内置 fallback。

## 为什么需要它

写出语法正确的关键字文件，不等于得到有用的仿真。真正容易出错的地方通常是隐含假设、单位换算、卡片定宽对齐、接触设置、求解器启动错误和结果解释。K-agent 要求这些决策显式化，并把验证轨迹和生成文件放在同一套工作流中。

## 使用前后

| 没有稳定工作流 | 使用 K-agent |
| --- | --- |
| 模糊需求直接变成一份充满隐含假设的大文件。 | 先收敛任务书，并标出所有假设。 |
| 材料值和单位靠手工复制。 | 从单位感知材料库中取值并换算。 |
| 只做肉眼检查就交付。 | 把静态检查和求解器试算纳入交付门槛。 |
| 后续难以追溯文献参数。 | 可记录 DOI、页码/表格、条件和可信度。 |

## 快速开始

### 环境要求

- Python 3.8+。
- 本机 LS-DYNA，才能执行 L1/L2 求解器验证；默认目标是 ANSYS 2024R2 / LS-DYNA R14.1.1。
- `uv`，仅在需要注册 K-agent 内置文献检索 MCP fallback 时使用。核心技能和静态检查不需要 API key。
- 可选：`pypdf`，用于在手册未随包提供时重建关键字手册索引。

### 安装到 Reasonix + DeepSeek

Windows PowerShell：

```powershell
irm https://raw.githubusercontent.com/LLK-LL/K-agent-Deepseek/main/install-reasonix-deepseek.ps1 | iex
```

如果 Reasonix 不在 `PATH`，可在本地 checkout 中显式指定 CLI：

```powershell
.\install-reasonix-deepseek.ps1 -ReasonixExecutable "D:\CodexCache\reasonix-cli\extracted\reasonix-cli.exe"
```

API key 只放入当前进程或 Reasonix 自己的凭据存储，安装器不会打印或持久化它：

```powershell
$env:DEEPSEEK_API_KEY = "<在当前终端设置>"
reasonix run --auto --model deepseek/deepseek-v4-pro --profile delivery --effort high `
  "Use lsdyna-kfile-deepseek to build and validate the requested LS-DYNA deck."
```

默认模型是 `deepseek/deepseek-v4-pro`；低成本试运行可使用 `deepseek/deepseek-v4-flash`。
首次注册 MCP 后需重启 Reasonix，`academic-search.search_papers` 才会出现在当前会话。

### 安装到 OpenAI Codex CLI

```bat
git clone https://github.com/LLK-LL/K-agent.git
cd K-agent
install-codex.cmd
```

之后显式调用 `$lsdyna-kfile`，或直接描述 LS-DYNA 建模需求让技能自动激活。
安装器会先检测已有 `academic-search` MCP；命中后保留原命令、路径、环境变量和凭据配置，
只有明确未配置时才注册 K-agent 的内部 fallback。

macOS、Linux 或 Git Bash：

```bash
git clone https://github.com/LLK-LL/K-agent.git
cd K-agent
bash install-codex.sh
```

### 安装到 Claude Code

从仓库目录执行一键安装脚本：

```bat
install-claude.cmd
```

macOS、Linux 或 Git Bash 使用 `bash install-claude.sh`。脚本会复用已有
`academic-search` MCP，将当前仓库注册为 Claude marketplace，并安装
`lsdyna-kagent` 插件。脚本完成后重启 Claude Code。

等价的手动插件命令为：

```text
/plugin marketplace add LLK-LL/K-agent
/plugin install lsdyna-kagent@lsdyna-kagent-marketplace
```

### 配置求解器

设置 `LSDYNA_BIN`，MPP 计算还可设置 `LSDYNA_MPIEXEC`；也可以创建 `~/.lsdyna-kagent.json`：

```json
{
  "solver_bin": "C:\\LSDYNA\\bin",
  "mpiexec": "C:\\Program Files\\Microsoft MPI\\Bin\\mpiexec.exe"
}
```

如果官方手册不在本地，执行以下命令下载并建立索引：

```bash
python skills/lsdyna-kfile/scripts/fetch_manuals.py
```

## 使用示例

> 使用 mm-ton-s 单位制，模拟 1 kg 钢块从 1 m 高度跌落到 2 mm 厚 6061 铝板。铝板四边固支，计算 5 ms，并输出变形和能量曲线。

工作流会选择模板、换算材料参数、生成简单网格、组装 deck，并输出验证报告。如果触发文献检索，还会自动列出文献名、DOI、所支持的工程假设和适用性，并区分元数据、摘要与全文定位信息，不把文献值写成项目实测值。

## 验证闭环

```text
仿真任务书 -> 资料和模板选择 -> deck 生成
    -> L0 静态检查 -> L1 初始化试算 -> L2 求解器计算
    -> 质检门槛 -> 输出假设和可调参数说明
```

技能目录下的典型命令：

```bash
python scripts/check_kfile.py model.k
python scripts/run_dyna.py model.k --endcyc 50 --ncpu 4 --timeout 300
python scripts/run_dyna.py model.k --ncpu 4 --timeout 1800
python scripts/parse_results.py . --json report.json
```

求解器验证依赖本机安装、许可证和可用的求解器路径。没有求解器时仍可运行 L0 检查和网格生成，但不能声称 L1/L2 已通过。

## 仓库结构

```text
.
├── .claude-plugin/              # Claude Code 插件和 marketplace 清单
├── agents/                      # 可选的建模子代理定义
├── skills/lsdyna-kfile/         # 与上游兼容的核心技能
│   ├── SKILL.md                 # 主工作流和交付约定
│   ├── references/              # 协议、格式、路由和质检门槛
│   ├── scripts/                 # 网格、单位、检查、求解和解析
│   ├── knowledge/               # 材料库和错误经验
│   ├── templates/               # 跌落、碰撞、侵彻、成形、ALE、SPH
│   └── vendor/                  # search-only academic MCP fallback（不是独立 skill）
├── install-codex.cmd            # Windows 安装脚本
├── install-codex.sh             # macOS/Linux/Git Bash 安装脚本
├── install-claude.cmd           # Windows Claude MCP 条件化初始化
├── install-claude.sh            # macOS/Linux/Git Bash Claude MCP 初始化
├── skills/lsdyna-kfile-deepseek/ # 独立 Reasonix + DeepSeek skill
├── install-reasonix-deepseek.ps1 # Windows Reasonix 一键安装
├── install-reasonix-deepseek.sh  # macOS/Linux Reasonix 一键安装
└── docs/                        # 发布、安全、贡献和 DeepSeek 说明
```

官方手册 PDF 和自动生成的关键字索引被有意从 Git 中排除。这样可以保持仓库轻量，并让用户在本机按自己的授权和网络条件获取手册。

## 安全与隐私

K-agent 面向本地工程工作流。发布或分享生成文件前，请删除 API key、token、cookie、私有路径、原始聊天、未公开研究、客户数据和专有几何。不要把凭据写入技能包；脚本从环境变量或用户本机配置中读取可选服务设置。

发布前检查清单见 [docs/security-and-publishing.md](docs/security-and-publishing.md)。

## 当前状态

当前版本为 v0.3.3。仓库可以作为支持 Codex 和 Claude 一键部署、带 MCP 安装后验证的可移植技能包使用；如果 MCP 初始化、marketplace 注册或插件安装失败，安装器会直接失败，不会把不完整安装报告为成功。文档化的求解器基线是 LS-DYNA R14.1.1，内置手册参考为 R16。材料值属于文献或手册中的代表性值，正式工程结论应使用项目实测数据替换或标定。

## 后续路线

- 增加更多常见冲击和制造工况模板。
- 改进求解器版本兼容性检查和结果报告移植性。
- 扩展证据适配器，同时保持凭据和私有数据留在本机。
- 为更多关键字卡片增加与求解器无关的小型回归样例。

## 参与贡献

欢迎提交示例、模板、文档和验证改进。请勿提交密钥、专有 deck、私有网格、原始聊天或客户数据。提交 Issue 或 Pull Request 前请阅读 [CONTRIBUTING.md](CONTRIBUTING.md)。

## 许可证

本项目采用 [MIT License](LICENSE) 发布。

## 一句话总结

K-agent 是一个 local-first 的 LS-DYNA 编写技能，把自然语言仿真需求变成经过求解器检查、可审计的关键字文件。
