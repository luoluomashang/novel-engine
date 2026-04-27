# analyze-reference 技术文档

## 0. 文档元信息

| 字段 | 内容 |
| --- | --- |
| skill 名称 | `analyze-reference` |
| 文档类型 | skill 级技术文档 |
| 所属阶段 | `reference_analysis` |
| 生产路径入口 | `.claude/skills/analyze-reference/SKILL.md` |
| CLI 入口 | `python app.py analyze-reference` |
| 主实现脚本 | `scripts/analyze_reference.py` |
| 相关 agent | `.claude/agents/style-miner.md` |
| 目录级 contract 参考 | `scripts/stage_schema_registry_v2.py` |
| 当前实现形态 | Claude Code 生产路径优先走 `style-miner` 直写；CLI 脚本主要用于测试、回归和离线生成 |
| 相关审计 | `scripts/audit_claude_code_setup.py` |

## 1. 模块定位

`analyze-reference` 是 Novel Engine v2.0.0 中负责“参考作品拆解”的 skill。它的目标不是给出宽泛书评，而是把参考文本压成可供下游 DNA 编译直接消费的结构化分析资产。

当前模块存在两条并行实现路径：

1. 生产路径：`style-miner` 直接读取参考文本并写入 `source_assets/reference_analysis/*`
2. CLI/回归路径：`scripts/analyze_reference.py` 批量生成报告、汇总和 manifest

无论走哪条路径，权威输出目录都应落在 `source_assets/reference_analysis/`。

## 2. 架构定位

### 2.1 所在层级

`analyze-reference` 位于 `init-project` 之后、`build-dna` 之前，其上下游如下：

1. 上游：`references/raw/*`
2. 生产子代理：`style-miner`
3. CLI 实现：`scripts/analyze_reference.py`
4. 正式输出层：`source_assets/reference_analysis/`
5. 控制平面：workflow 从 `reference_analysis` 推进到 `dna_build`
6. 下游消费者：`build-dna`

### 2.2 架构图

```mermaid
flowchart TD
    A[references/raw/*] --> B[analyze-reference skill]
    B --> C[style-miner]
    B --> D[python app.py analyze-reference]
    C --> E[source_assets/reference_analysis/reports/*.json]
    D --> E
    E --> F[reference_summary.json]
    F --> G[reference_manifest.json]
    G --> H[workflow -> dna_build]
    H --> I[build-dna]
```

### 2.3 设计边界

`analyze-reference` 不负责以下事项：

1. 不生成 DNA 资产
2. 不改写 `source_assets/story_setup/`、`chapters/`、`runtime_facts/`
3. 不只读开头几段就下结论
4. 不大段照搬参考原文到资产文件

## 3. 入口与调用链

### 3.1 Skill 入口

| 层级 | 文件 | 作用 |
| --- | --- | --- |
| skill | `.claude/skills/analyze-reference/SKILL.md` | 定义参考拆解阶段的工作流与限制 |
| 总契约 | `CLAUDE.md` | 规定生产路径应优先走 `style-miner` |
| 子代理 | `.claude/agents/style-miner.md` | 负责拆解参考文本和沉淀结构化约束 |

### 3.2 CLI 入口

| 命令 | 位置 | 作用 |
| --- | --- | --- |
| `python app.py ensure-prereq <project_id> reference_analysis` | `app.py` | 检查参考拆解前置 |
| `python app.py analyze-reference <project_id>` | `app.py -> handle_analyze_reference(...)` | 运行 CLI 版参考拆解脚本 |

### 3.3 双路径调用链

#### 生产路径

1. skill 调用 `style-miner`
2. `style-miner` 直接读取 `references/raw/*`
3. 直接写入 `source_assets/reference_analysis/reports/*.json`、`reference_summary.json`、`reference_manifest.json`

#### CLI/回归路径

| 顺序 | 函数/脚本 | 作用 |
| --- | --- | --- |
| 1 | `app.py::handle_analyze_reference(args)` | 把 CLI 参数转给 `analyze_reference(...)` |
| 2 | `scripts/analyze_reference.py::analyze_reference(...)` | 扫描 raw 参考文本并逐本分析 |
| 3 | `scripts/analyze_reference.py::_analyze_single_reference(...)` | 生成单本参考报告 |
| 4 | `scripts/source_assets/source_asset_manifest.py::build_asset_manifest(...)` | 生成 reference manifest |
| 5 | `scripts/common.py::update_workflow_stage(...)` | 推进 workflow 到 `dna_build` |

## 4. 调用脚本与参数规范

### 4.1 Skill 参数

| 参数 | 类型 | 必填 | 含义 |
| --- | --- | --- | --- |
| `$0` | `project_id` | 是 | 项目目录名 |

### 4.2 `analyze-reference` CLI 参数

| 参数 | 类型 | 必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `project_id` | `str` | 是 | 无 | 项目目录名 |

对应函数签名：

```python
def analyze_reference(project_id: str) -> dict[str, Any]
```

返回结构（摘要）：

```json
{
  "project_id": "demo_project",
  "reference_count": 2,
  "summary": "已完成 2 部参考作品的结构化拆解..."
}
```

### 4.3 相关校验命令

```powershell
python app.py ensure-prereq <project_id> reference_analysis
python app.py analyze-reference <project_id>
python app.py validate-stage-schemas <project_id>
```

## 5. 输入输出文件

### 5.1 输入文件

| 路径 | 来源 | 用途 |
| --- | --- | --- |
| `references/raw/*` | 用户导入 | 原始参考文本 |
| `source_assets/reference_analysis/*` | 既有分析资产 | 增量分析时作为参考 |

### 5.2 正式输出文件

| 路径 | 生成时机 | 说明 |
| --- | --- | --- |
| `source_assets/reference_analysis/reports/<reference>.json` | 每本参考分析后 | 单本结构化参考报告 |
| `source_assets/reference_analysis/reference_summary.json` | 全部分析完成后 | 汇总摘要 |
| `source_assets/reference_analysis/reference_manifest.json` | 汇总完成后 | 参考分析资产清单 |
| `workflow/progress.json` | 完成后 | 当前阶段推进到 `dna_build` |
| `workflow/current_stage.json` | 完成后 | 推荐下一步 `build-dna` |

## 6. 核心数据结构

### 6.1 `reports/<reference>.json`

单本参考报告由 `_analyze_single_reference(...)` 生成，最低关注字段：

| 字段 | 说明 |
| --- | --- |
| `reference_name` | 参考文件名 |
| `summary_zh` | 中文摘要 |
| `keywords` | 关键词 |
| `style_tags` | 风格标签 |
| `recommended_takeaways` | 推荐吸收点 |
| `banned_risks` | 需要避免的风险 |
| `opening_patterns` | 开篇模式 |
| `conflict_escalation_patterns` | 冲突升级模式 |
| `reveal_rhythm` | 揭示节奏 |
| `dialogue_density` | 对白密度画像 |
| `paragraph_pressure_modes` | 段落压力模式 |
| `ending_hook_patterns` | 段尾钩子模式 |
| `forbidden_expressions` | 禁用表达 |
| `narrative_distance` | 叙述距离 |
| `exposition_ratio` | 说明占比 |
| `action_psychology_ratio` | 动作与心理占比 |
| `executable_constraints` | 下游可消费约束 |
| `source_excerpt` | 前中后段摘录 |
| `cleaning_report` | 清洗报告 |

### 6.2 `reference_summary.json`

最低关注字段：

| 字段 | 说明 |
| --- | --- |
| `schema_version` | v2 schema 版本 |
| `reference_count` | 参考作品数量 |
| `generated_at` | 生成时间 |
| `references` | 参考作品列表 |
| `combined_keywords` | 合并关键词 |
| `structured_constraints` | 汇总后的可执行约束 |
| `structured_field_coverage` | 本轮覆盖的结构化字段 |
| `cleaning_notes` | 清洗说明 |
| `summary_zh` | 中文摘要 |

### 6.3 `reference_manifest.json`

该文件由通用 `build_asset_manifest(...)` 生成，最低关注字段：

| 字段 | 说明 |
| --- | --- |
| `asset_bundle_id` | 资产包 id |
| `producer_stage` | 固定为 `reference_analysis` |
| `source_files` | 原始参考输入 |
| `content_hashes` | 输入/输出 hash |
| `depends_on` | 依赖，初始为 `references/raw` |
| `status` | 正常为 `ready` |
| `reference_ids` | 参考 id 列表 |

## 7. 模块流程

### 7.1 生产路径

1. 运行 `ensure-prereq reference_analysis`。
2. `style-miner` 至少覆盖参考文本前段、中段、后段。
3. 先清洗站点说明、版权前缀和上传残留。
4. 萃取结构化字段与 executable constraints。
5. 写出 per-report、summary、manifest。

### 7.2 CLI/回归路径

1. 扫描 `references/raw/` 下所有文本文件。
2. 对每个文件运行 `_analyze_single_reference(...)`。
3. 汇总关键词、清洗说明和结构化约束。
4. 生成 `reference_summary.json` 与 `reference_manifest.json`。
5. workflow 推进到 `dna_build`。

## 8. 模块内部脚本职责拆分

| 文件 | 关键函数/对象 | 职责 |
| --- | --- | --- |
| `.claude/skills/analyze-reference/SKILL.md` | skill contract | 定义参考拆解步骤与限制 |
| `.claude/agents/style-miner.md` | production agent | 生产路径直接写参考分析资产 |
| `scripts/analyze_reference.py` | `analyze_reference(...)` | CLI 版参考拆解主入口 |
| `scripts/analyze_reference.py` | `_analyze_single_reference(...)` | 单本参考文本分析 |
| `scripts/source_assets/source_asset_manifest.py` | `build_asset_manifest(...)` | 生成资产清单 |

## 9. 关键约束与失败判定

### 9.1 必须满足的约束

1. 必须覆盖长文本前段、中段、后段。
2. 结论必须可直接驱动 DNA 编译。
3. 输出说明一律中文。
4. 不允许把参考书原句长段照搬进资产文件。

### 9.2 常见失败点

| 失败点 | 表现 | 处理方式 |
| --- | --- | --- |
| raw 目录为空 | 直接抛 `FileNotFoundError` | 先导入参考文本 |
| 只做宽泛点评 | 下游 DNA 不可消费 | 输出结构化字段与 executable constraints |
| 清洗不充分 | 网站说明污染关键词和约束 | 先做 cleaning，再做风格判断 |
| 只读开头 | 节奏、揭示、结尾模式失真 | 强制覆盖前中后段 |

## 10. 校验、审计与回归

### 10.1 审计面

`audit_claude_code_setup.py` 会检查 `/analyze-reference` 是否仍声明 `style-miner` 路径，以及是否避免把 `analyze_reference.py` 当 Claude Code 主生产路径。

### 10.2 重点观察项

1. `reference_summary.json.structured_field_coverage`
2. `reference_summary.json.structured_constraints`
3. `reports/*.json.cleaning_report`
4. workflow 是否推进到 `dna_build`

## 11. 对下游模块的影响

| 下游模块 | 依赖点 | 影响 |
| --- | --- | --- |
| `build-dna` | `reports/*.json`、`reference_summary.json` | 决定 DNA 编译输入是否可操作 |
| `story-room` | 间接依赖可执行约束质量 | 决定 story setup 的风格锚点质量 |
| `draft-chapter` | 间接依赖 opening/conflict/hook 模式 | 决定正文风格是否有来源支撑 |
