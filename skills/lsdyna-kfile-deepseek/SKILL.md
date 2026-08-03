---
name: lsdyna-kfile-deepseek
description: 面向 Reasonix + DeepSeek 的 LS-DYNA deck 生成、修复、试算和证据化交付。通过短 JSON 中间产物、阶段锁、确定性脚本和 fail-closed 质检，降低跳步、幻觉参数和未验证 PASS。
---

# LS-DYNA K 文件：Reasonix/DeepSeek 执行契约

本 skill 是独立执行包。`SKILL_DIR` 永远指本文件所在目录：
`<skill-root>/lsdyna-kfile-deepseek`。不要切换到或修改同级的原始
`lsdyna-kfile`；原始包只可作为背景对照。所有产物必须写入当前任务的隔离
`WORKSPACE`，不得写入 skill 安装目录、源 deck 目录或 API 配置。

## 目标与硬规则

- 交付的是“有命令证据的完整 deck + 报告”，或者明确的 `BLOCKED` 证据报告；没有证据不能宣称 PASS。
- 先路由，再生成；模板目录存在不等于模板适用。只有机制、方法、载荷/边界和关注输出都匹配才可复用。
- 任何缺失输入都用 `[假设]` 或 `[默认]` 写入 JSON；不要停下来反复提问，也不要把假设伪装成用户给定值。
- 中间阶段只写短 JSON 和文件，不在聊天中输出整份 deck。最终报告允许 prose；其余阶段不要写长段落。
- 一次只执行一个阶段。阶段结束前写状态和所需 artifact；不得跳过 L0、L1 或 L2。
- 一个修复轮次只改一个最小原因；修复后从 L0 重新开始。最多 8 轮，超过后 `BLOCKED` 或 `FAIL`。
- 物理质量门槛原样采用 `references/quality-gates.md`，不得为了提高成功率降低能量、沙漏、附加质量或稳定性标准。
- Solver 没有输出的数据写“未获得”；不得从模型常识、旧运行或模板说明推断本次结果。
- 不读取、不写入、不打印 API key、Reasonix token 或用户环境秘密。

## 工作目录契约

```text
WORKSPACE/
  spec.json                 # SPEC_LOCK
  baseline.json             # BASELINE_LOCK
  deck_plan.json            # PLAN_LOCK
  main.k                    # GENERATE 后的主 deck（名称可在 deck_plan.json 中声明）
  l0.json                   # check_kfile.py 输出
  l1/                       # --endcyc 50 的隔离求解目录
  l1_report.json            # L1 parse_results.py 输出
  l2/                       # 完整求解目录
  report.json               # L2 parse_results.py 输出
  repair_decision.json      # REPAIR 阶段输出
  repair-history.json       # 已有 deck 或发生修复时必须存在
  final_delivery_report.md  # REPORT 阶段唯一 prose 交付物
  .deepseek_state.json      # 当前状态、迭代号、时间戳
```

文件名可以不同，但必须在 `deck_plan.json` 中给出绝对路径，并满足
`scripts/validate_deepseek_artifacts.py` 的契约。路径含空格时始终加引号。

## 唯一状态机

严格按以下状态运行。每个状态只允许一次工具批处理，完成后立即写
`.deepseek_state.json`；下一次工具批处理才能进入下一状态。

| 状态 | 必须写入/更新 | 允许的动作 | 通过条件 | 唯一后继 |
|---|---|---|---|---|
| `INTAKE` | `.deepseek_state.json`、原始任务摘要 | 读取用户任务、列出缺项 | 路由和隔离目录确定 | `SPEC_LOCK` |
| `SPEC_LOCK` | `spec.json` | 锁定单位、几何、材料、边界、输出、假设 | JSON 完整且目标可验收 | `BASELINE_LOCK` |
| `BASELINE_LOCK` | `baseline.json` | 读 `knowledge/errors.md`、模板 NOTES、solver 配置；判断模板/已有 deck/无模板 | 适用性、预检、证据需求已记录 | `PLAN_LOCK` |
| `PLAN_LOCK` | `deck_plan.json` | 选模板或 M0-M3；列出生成、L0/L1/L2、报告命令 | 每个命令和预期文件可执行 | `GENERATE` |
| `GENERATE` | 主 deck、include、生成摘要 | 复制模板到隔离目录、调用 `gen_mesh.py`、写卡 | 主 deck 存在且不修改源文件；无法安全生成则标 `BLOCKED` | `L0` |
| `L0` | `l0.json` | 运行 `check_kfile.py` | `errors=[]`；只有可解释 warning 才可继续 | PASS -> `L1`；FAIL -> `REPAIR` |
| `L1` | `l1/`、`l1_report.json` | 用 `run_dyna.py --endcyc 50`，再解析 | 正常初始化、无硬错误/失稳；软门记录原因 | PASS/WARN -> `L2`；FAIL -> `REPAIR` |
| `L2` | `l2/`、`report.json` | 完整求解到任务 `ENDTIM`，解析并独立核对 | G1/G2/G6 通过；G3-G5 按原阈值判定 | PASS/WARN -> `REPORT`；FAIL -> `REPAIR` |
| `REPAIR` | `repair_decision.json`、`repair-history.json` | 读取最近证据，只做一个最小修复 | 有明确原因和一项编辑；无证据不得编辑物理参数 | 有修复 -> `L0`；无修复/超过 8 轮 -> `REPORT` |
| `REPORT` | `final_delivery_report.md`、最终状态 | 汇总真实命令、路径、verdict、缺失证据 | 报告存在；PASS/WARN/BLOCKED 与 JSON 一致 | 终止 |

`BLOCKED` 是结果，不是跳过状态：在 `GENERATE`、`PLAN_LOCK` 或 `REPAIR`
发现证据不足时仍要写 `final_delivery_report.md`，列出已获得/未获得证据、
阻塞原因和下一步，不得留下空报告。

## 短 JSON 形状

不要增加解释性字段堆积上下文；长日志放文件，JSON 只存索引和结论。

`spec.json` 最少包含：

```json
{"schema_version":1,"state":"SPEC_LOCK","route":"template|existing-deck|no-template","units":"mm-ton-s","task":"...","deliverables":["..."],"assumptions":["[默认] ..."],"acceptance":{"l0":"PASS","l1":"PASS|WARN","l2":"PASS|WARN|BLOCKED"}}
```

`baseline.json` 最少包含：

```json
{"schema_version":1,"state":"BASELINE_LOCK","template_applicability":"drop|penetration|none|existing-deck","template_basis":["path or NONE"],"errors_precheck":["..."],"solver":{"configured":true,"version":"未获得"},"source":{"read_only":true,"hash":"..."},"evidence_needed":["..."]}
```

`deck_plan.json` 最少包含：

```json
{"schema_version":1,"state":"PLAN_LOCK","main_deck":"main.k","includes":["mesh.k"],"commands":{"l0":"...","l1":"...","l2":"...","parse":"..."},"gates":["L0 errors=0","G1/G2/G6"],"m0_m3":["M0 ...","M1 ...","M2 ...","M3 ..."],"repair_limit":8}
```

`repair_decision.json` 最少包含：

```json
{"schema_version":1,"state":"REPAIR","iteration":1,"decision":"repair|blocked","evidence":["l0.json: ..."],"diagnosis":"...","one_change":"...","permission_class":"safe|stabilization|physical","rerun_from":"L0"}
```

## 路由、模板和证据

1. **模板案例**：读取对应 `templates/<name>/NOTES.md`，复制模板及 include 到
   `WORKSPACE/template_source/`，只在工作副本参数化。调用 `units.py material`
   生成材料字段，调用 `gen_mesh.py` 生成简单网格；保留生成 JSON 摘要。模板案例本身不能证明新参数已验证。
2. **已有 deck 修复**：先运行
   `python "<SKILL_DIR>\scripts\prepare_existing_deck.py" "<source.k>" --outdir "<WORKSPACE>" --objective "..."`。
   `source/` 及其 include 闭包只读；只改 `working/` 或 `iterations/NNN/`。交付中必须有源 hash、manifest、修复历史。
3. **无模板（含 S-ALE 流固耦合）**：必须先读 `references/brainstorm-protocol.md` 和
   `references/literature-parameter-routing.md`，用 `manual_index.py` 或本地官方手册建立
   `research/official-basis.json`，用允许的学术链路建立
   `research/literature-evidence.json`。每个材料/本构/失效/EOS 参数都要有 provenance。
   对 S-ALE FSI，`templates/ale/` 只能作为相邻格式参考；必须单独证明结构化 ALE 网格、流体 EOS、结构材料和耦合卡的适用性。采用 `M0 -> M1 -> M2 -> M3`：M0 流体/EOS 与刚性壁，M1 柔性结构，M2 流固耦合，M3 输出/网格细化。一次只增加一类复杂度；缺任何关键证据就停在 M0 或 `BLOCKED`。
   相邻模板只能用于解释“不可直接复用”的原因，不能冒充基准。

## 文献搜索配置与调用契约

Reasonix 版独立捆绑与原版相同的 search-only `academic-search` MCP fallback，位置为
`<SKILL_DIR>/vendor/academic-search-mcp/`。它只提供文献元数据搜索，不提供引用管理、全文下载或
文件转换；默认来源为 CrossRef、PubMed 和 arXiv，可选 Scopus/ScienceDirect（需要各自 API 配置）。

在第一次需要文献检索的任务中，先检查并复用宿主已有的 `academic-search`，不存在且宿主允许注册时执行：

```powershell
python "<SKILL_DIR>\scripts\setup_academic_mcp.py" ensure --client auto `
  --server-dir "<SKILL_DIR>\vendor\academic-search-mcp" --json
```

在 Reasonix 中也可以显式指定宿主和 CLI 路径（适用于 `reasonix` 不在 PATH 的安装）：

```powershell
python "<SKILL_DIR>\scripts\setup_academic_mcp.py" ensure `
  --client reasonix `
  --executable "D:\CodexCache\reasonix-cli\extracted\reasonix-cli.exe" `
  --server-dir "<SKILL_DIR>\vendor\academic-search-mcp" --json
```

Reasonix 的全局配置默认为 `%APPDATA%\reasonix\config.toml`，MCP 以
`[[plugins]]` 的 stdio 项保存。安装器会先执行 `reasonix mcp get/list`，再读取该配置；
只要任一路径已经存在 `academic-search` 或相同 server 脚本签名，就返回 `reused`，不执行
`mcp add`。只有确认不存在时才执行 `reasonix mcp add academic-search -- ...`。CLI 注册成功后需
重启或 reload Reasonix 会话，当前会话不会自动获得新工具。

脚本是幂等且 fail-closed 的：已有配置不会覆盖；CLI/config 状态不明确、`uv` 不可用或 fallback 文件缺失时只报告
`unchanged`/`unknown`，不得安装第二个 MCP 或改写现有配置。注册后需要宿主重载 MCP；在同一轮中不得把普通网页搜索
冒充 `academic-search`。

宿主暴露工具后，必须调用 `academic-search.search_papers`（或等价的 MCP 工具名），而不是猜测 DOI。最小调用约定：

```json
{"query":"water slug impact flexible aluminum plate LS-DYNA","sources":["crossref","pubmed","arxiv"],"rows":8}
```

无模板或用户要求论文/DOI 时，官方 LS-DYNA 资料检索和学术检索并行进行；查询、来源、返回标题、作者、年份、DOI、
`evidence_scope`、适用性和局限必须写入 `research/literature-evidence.json`，并在 `spec.md`/最终报告中列出每篇采用
文献。搜索结果只证明元数据或摘要范围，不等于全文核验；文献典型值不等于实测值。若 MCP 未配置、工具不可用、搜索
超时或返回空结果，写明 `EVIDENCE_BLOCKED`/`no-similar-case` 和缺口，不得用普通网页、模型记忆或相邻模板补写文献。

## 确定性命令顺序

在 `WORKSPACE` 中执行，所有命令的 stdout/stderr 都保留到对应目录；不要用旧结果覆盖新结果。

```powershell
python "<SKILL_DIR>\scripts\kagent_config.py"
python "<SKILL_DIR>\scripts\check_kfile.py" "<WORKSPACE>\main.k" --json "<WORKSPACE>\l0.json"
python "<SKILL_DIR>\scripts\run_dyna.py" "<WORKSPACE>\main.k" --rundir "<WORKSPACE>\l1" --endcyc 50 --ncpu 2 --timeout 300
python "<SKILL_DIR>\scripts\parse_results.py" "<WORKSPACE>\l1" --json "<WORKSPACE>\l1_report.json"
python "<SKILL_DIR>\scripts\run_dyna.py" "<WORKSPACE>\main.k" --rundir "<WORKSPACE>\l2" --ncpu 2 --timeout 1800
python "<SKILL_DIR>\scripts\parse_results.py" "<WORKSPACE>\l2" --json "<WORKSPACE>\report.json"
python "<SKILL_DIR>\scripts\validate_deepseek_artifacts.py" --phase REPORT --workspace "<WORKSPACE>" --json
```

L1 失败时不要直接跑 L2。L2 结束后用独立命令重新运行
`check_kfile.py` 和 `parse_results.py`；模型自己的 prose 不是证据。

## 修复权限和质量门

- 可自动修复：定宽/格式、工作区内相对 include、明显缺失的 ID、L1 临时 `ENDCYC=50`、缺失的质量输出卡。
- 只能明确标注并谨慎处理：接触刚度、时间步、沙漏控制等诊断关联的数值稳定化。
- 未经用户批准不得改变：材料常数、本构/失效/EOS、载荷速度、约束、摩擦、几何、网格拓扑、生产 `ENDTIM`。
- 每轮只做一个改变；保存旧证据和 `repair-history.json`。新错误先查 `knowledge/errors.md` 和手册。
- `references/quality-gates.md` 的 G1/G2/G6 是硬失败；G3/G4/G5 超限是 WARN 或 FAIL，必须量化说明。

## 最终报告契约

`final_delivery_report.md` 必须引用本次运行的绝对路径和实际文本/JSON：主 deck、include、
`spec.json`、`baseline.json`、`deck_plan.json`、L0/L1/L2 日志与报告、solver 版本、终止时间、
能量比、沙漏比、附加质量、单元数、耗时、单位、材料来源、所有假设、修复轮次、源 deck hash。
每项验收写 `PASS`、`WARN`、`FAIL` 或 `未获得`，并给出证据路径。若无 solver/license、
资料不足或物理模型不受支持，最终 verdict 必须为 `BLOCKED`/`FAIL`，不能用模板历史结果替代。
