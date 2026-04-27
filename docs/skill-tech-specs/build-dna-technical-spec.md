# build-dna 技术文档

## 0. 文档元信息

| 字段 | 内容 |
| --- | --- |
| skill 名称 | `build-dna` |
| 文档类型 | skill 级技术文档 |
| 所属阶段 | `dna_build` |
| 生产路径入口 | `.claude/skills/build-dna/SKILL.md` |
| CLI 入口 | `python app.py build-dna` |
| 主实现脚本 | `scripts/build_dna.py` |
| 相关 agent | `.claude/agents/style-miner.md` |
| 目录级 contract 参考 | `scripts/stage_schema_registry_v2.py` |
| 当前实现形态 | Claude Code 生产路径优先走 `style-miner` 直写 DNA 资产；CLI 脚本主要用于测试、回归和离线生成 |
| 相关审计 | `scripts/audit_claude_code_setup.py` |

## 1. 模块定位

`build-dna` 是 Novel Engine v2.0.0 中负责“编译创作 DNA”的 skill。它把参考拆解结果压成一组可以被 `story-room`、`chapter-room`、`scene-room` 和 `draft-chapter` 直接消费的风格资产，而不是只给一段风格描述。

当前模块同样存在两条实现路径：

1. 生产路径：`style-miner` 直接写入 `source_assets/dna/*.json`
2. CLI/回归路径：`scripts/build_dna.py` 从参考拆解结果合成 DNA 资产与 manifest

## 2. 架构定位

### 2.1 所在层级

`build-dna` 位于 `reference_analysis` 和 `story_setup` 之间，其上下游如下：

1. 上游：`source_assets/reference_analysis/reports/*.json`、`reference_summary.json`
2. 生产子代理：`style-miner`
3. CLI 实现：`scripts/build_dna.py`
4. 正式输出层：`source_assets/dna/`
5. 控制平面：workflow 从 `dna_build` 推进到 `story_setup`
6. 下游消费者：`story-room`、`compile-context`、`draft-chapter`

### 2.2 架构图

```mermaid
flowchart TD
    A[source_assets/reference_analysis/reports/*.json] --> B[build-dna skill]
    A2[source_assets/reference_analysis/reference_summary.json] --> B
    B --> C[style-miner]
    B --> D[python app.py build-dna]
    C --> E[source_assets/dna/style_dna.json]
    D --> E
    E --> F[scene_formulas.json]
    F --> G[reader_hook_map.json]
    G --> H[banned_patterns.json]
    H --> I[prose_constraints.json]
    I --> J[dna_manifest.json]
    J --> K[workflow -> story_setup]
    K --> L[story-room]
```

### 2.3 设计边界

`build-dna` 不负责以下事项：

1. 不直接写 `source_assets/story_setup/`
2. 不直接生成章节合同或正文
3. 不输出只能展示、不能消费的宽泛总结
4. 不改写 `chapters/`、`runtime_facts/`、`workflow/` 之外的下游阶段内容

## 3. 入口与调用链

### 3.1 Skill 入口

| 层级 | 文件 | 作用 |
| --- | --- | --- |
| skill | `.claude/skills/build-dna/SKILL.md` | 定义 DNA 编译步骤与输出契约 |
| 总契约 | `CLAUDE.md` | 规定 `build-dna` 处于 `analyze-reference` 之后、`story-room` 之前 |
| 子代理 | `.claude/agents/style-miner.md` | 负责生产路径的 DNA 资产直写 |

### 3.2 CLI 入口

| 命令 | 位置 | 作用 |
| --- | --- | --- |
| `python app.py ensure-prereq <project_id> dna_build` | `app.py` | 检查 DNA 编译前置 |
| `python app.py build-dna <project_id>` | `app.py -> handle_build_dna(...)` | 运行 CLI 版 DNA 编译脚本 |

### 3.3 双路径调用链

#### 生产路径

1. skill 调用 `style-miner`
2. `style-miner` 读取参考分析资产
3. 直接写入 `style_dna`、`scene_formulas`、`reader_hook_map`、`banned_patterns`、`prose_constraints` 和 `dna_manifest`

#### CLI/回归路径

| 顺序 | 函数/脚本 | 作用 |
| --- | --- | --- |
| 1 | `app.py::handle_build_dna(args)` | 把 CLI 参数转给 `build_dna(...)` |
| 2 | `scripts/build_dna.py::build_dna(...)` | 读取参考汇总与 per-report，编译 DNA 资产 |
| 3 | `scripts/source_assets/source_asset_manifest.py::build_asset_manifest(...)` | 生成 `dna_manifest.json` |
| 4 | `scripts/common.py::update_workflow_stage(...)` | 推进 workflow 到 `story_setup` |

## 4. 调用脚本与参数规范

### 4.1 Skill 参数

| 参数 | 类型 | 必填 | 含义 |
| --- | --- | --- | --- |
| `$0` | `project_id` | 是 | 项目目录名 |

### 4.2 `build-dna` CLI 参数

| 参数 | 类型 | 必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `project_id` | `str` | 是 | 无 | 项目目录名 |

对应函数签名：

```python
def build_dna(project_id: str) -> dict[str, Any]
```

返回结构（摘要）：

```json
{
  "project_id": "demo_project",
  "summary": "已生成可直接消费的创作 DNA、场景公式、读者钩子与禁用模式..."
}
```

### 4.3 相关校验命令

```powershell
python app.py ensure-prereq <project_id> dna_build
python app.py build-dna <project_id>
python app.py validate-stage-schemas <project_id>
```

## 5. 输入输出文件

### 5.1 输入文件

| 路径 | 来源 | 用途 |
| --- | --- | --- |
| `source_assets/reference_analysis/reference_summary.json` | `analyze-reference` | 提供参考汇总 |
| `source_assets/reference_analysis/reports/*.json` | `analyze-reference` | 提供 per-report 风格字段 |
| `source_assets/reference_analysis/reference_manifest.json` | `analyze-reference` | 作为 DNA manifest 的依赖输入 |

### 5.2 正式输出文件

| 路径 | 生成时机 | 说明 |
| --- | --- | --- |
| `source_assets/dna/style_dna.json` | 编译后 | 风格 DNA 主资产 |
| `source_assets/dna/scene_formulas.json` | 编译后 | 场景公式 |
| `source_assets/dna/reader_hook_map.json` | 编译后 | 读者钩子映射 |
| `source_assets/dna/banned_patterns.json` | 编译后 | 禁用模式 |
| `source_assets/dna/prose_constraints.json` | 编译后 | prose 约束 |
| `source_assets/dna/dna_manifest.json` | 编译后 | DNA 资产清单 |
| `workflow/progress.json` | 完成后 | 当前阶段推进到 `story_setup` |
| `workflow/current_stage.json` | 完成后 | 推荐下一步 `story-room` |

## 6. 核心数据结构

### 6.1 `style_dna.json`

由 `build_dna.py` 生成的主资产，最低关注字段：

| 字段 | 说明 |
| --- | --- |
| `schema_version` | v2 schema 版本 |
| `generated_at` | 生成时间 |
| `reference_count` | 参考作品数量 |
| `style_tags` | 风格标签 |
| `core_keywords` | 核心关键词 |
| `style_directives` | 核心风格指令 |
| `prompt_constraints` | prompt 约束列表 |
| `opening_constraints` | 开篇约束 |
| `conflict_escalation_constraints` | 冲突升级约束 |
| `reveal_rhythm_constraints` | 揭示节奏约束 |
| `ending_hook_constraints` | 收尾钩子约束 |
| `forbidden_expressions` | 禁用表达 |
| `dialogue_density_target` | 对白密度目标 |
| `narrative_distance` | 叙述距离 |
| `exposition_ratio` | 说明占比 |
| `action_psychology_ratio` | 动作/心理占比 |
| `prompt_constraint_bundle` | 下游消费者直接读取的压缩约束包 |
| `summary_zh` | 中文摘要 |

### 6.2 `scene_formulas.json`

最低关注字段：

| 字段 | 说明 |
| --- | --- |
| `formulae` | 场景阶段公式列表 |
| `formulae[].phase` | `起手 / 对撞 / 转折 / 收尾` |
| `formulae[].goal` | 对应阶段的目标约束 |
| `summary_zh` | 中文摘要 |

### 6.3 `reader_hook_map.json`

最低关注字段：

| 字段 | 说明 |
| --- | --- |
| `hooks` | 读者钩子列表 |
| `hooks[].hook_type` | 钩子类型 |
| `hooks[].usage` | 使用策略 |
| `summary_zh` | 中文摘要 |

### 6.4 `banned_patterns.json`

最低关注字段：

| 字段 | 说明 |
| --- | --- |
| `patterns` | 风险与禁用模式 |
| `summary_zh` | 中文摘要 |

### 6.5 `prose_constraints.json`

最低关注字段：

| 字段 | 说明 |
| --- | --- |
| `sentence_style` | 句式约束 |
| `dialogue_ratio_target` | 对白比例目标 |
| `show_not_tell` | show-not-tell 规则 |
| `summary_zh` | 中文摘要 |

### 6.6 `dna_manifest.json`

最低关注字段：

| 字段 | 说明 |
| --- | --- |
| `asset_bundle_id` | DNA 资产包 id |
| `producer_stage` | 固定为 `dna_build` |
| `source_files` | 输入参考分析文件 |
| `output_files` | 输出 DNA 文件 |
| `depends_on` | 依赖 `reference_manifest.json` |
| `status` | 正常为 `ready` |

## 7. 模块流程

### 7.1 生产路径

1. 检查参考拆解结果已齐备。
2. `style-miner` 读取参考报告和汇总。
3. 压缩成风格 DNA、场景公式、读者钩子、禁用模式和 prose 约束。
4. 写出 `dna_manifest.json`。

### 7.2 CLI/回归路径

1. 读取 `reference_summary.json` 和全部 `reports/*.json`。
2. 合并风格标签、takeaways、banned risks、constraints 和 profile dicts。
3. 生成 `style_dna.json`。
4. 派生 `scene_formulas.json`、`reader_hook_map.json`、`banned_patterns.json`、`prose_constraints.json`。
5. 生成 `dna_manifest.json`。
6. workflow 推进到 `story_setup`。

## 8. 模块内部脚本职责拆分

| 文件 | 关键函数/对象 | 职责 |
| --- | --- | --- |
| `.claude/skills/build-dna/SKILL.md` | skill contract | 定义 DNA 编译步骤与限制 |
| `.claude/agents/style-miner.md` | production agent | 生产路径直接写 DNA 资产 |
| `scripts/build_dna.py` | `build_dna(...)` | CLI 版 DNA 编译主入口 |
| `scripts/build_dna.py` | `_merge_lists(...)` / `_merge_profile_*` | 合并 per-report 风格字段 |
| `scripts/source_assets/source_asset_manifest.py` | `build_asset_manifest(...)` | 生成 `dna_manifest.json` |

## 9. 关键约束与失败判定

### 9.1 必须满足的约束

1. 输入必须来自结构化参考分析，而不是自由文本总结。
2. 输出资产必须能直接约束 `story-room`、`chapter-room`、`draft-chapter`。
3. DNA 资产必须落在 `source_assets/dna/`。
4. 不允许只产出展示型报告而缺少可消费字段。

### 9.2 常见失败点

| 失败点 | 表现 | 处理方式 |
| --- | --- | --- |
| 缺少 `reference_summary.json` | 直接抛 `FileNotFoundError` | 先完成参考拆解 |
| 缺少 `reports/*.json` | 无法合并 per-report 约束 | 先补齐单本分析报告 |
| 风格约束过宽泛 | 下游 consumer 无法直接使用 | 保留 `prompt_constraint_bundle` 与结构化 profile |
| 把 DNA 写到错误目录 | 后续 story setup 找不到资产 | 统一写入 `source_assets/dna/` |

## 10. 校验、审计与回归

### 10.1 审计面

`audit_claude_code_setup.py` 会检查 `/build-dna` 是否仍声明 `style-miner` 作为生产路径，而不是把 `build_dna.py` 当 Claude Code 主内容生产器。

### 10.2 重点观察项

1. `style_dna.json.prompt_constraint_bundle`
2. `style_dna.json.style_tags` 与 `core_keywords`
3. `prose_constraints.json.dialogue_ratio_target`
4. `dna_manifest.json.status`
5. workflow 是否推进到 `story_setup`

## 11. 对下游模块的影响

| 下游模块 | 依赖点 | 影响 |
| --- | --- | --- |
| `story-room` | `style_dna.json`、`prose_constraints.json` | 决定 story setup 的风格与 reader promise 锚点 |
| `compile-context` | `style_dna.json`、`banned_patterns.json`、`prose_constraints.json` | 决定 writer-facing pack 的 voice constraints |
| `draft-chapter` | `prompt_constraint_bundle`、`scene_formulas` | 决定正文的节奏、开篇与收尾策略 |
