# chapter-room 技术文档

## 0. 文档元信息

| 字段 | 内容 |
| --- | --- |
| skill 名称 | `chapter-room` |
| 文档类型 | skill 级技术文档 |
| 所属阶段 | `chapter_planning` |
| 生产路径入口 | `.claude/skills/chapter-room/SKILL.md` |
| CLI 入口 | `python app.py chapter-room` / `python app.py confirm-stage ... chapter_planning` |
| 主实现脚本 | `scripts/chapter_room.py` |
| 相关 agent | `.claude/agents/chapter-requirement-analyst.md`、`.claude/agents/chapter-architect.md`、`.claude/agents/plan-reviser.md` |
| 字段级 contract 参考 | `scripts/stage_schema_registry_v2.py` |
| 目录级校验入口 | `scripts/validate_stage_schemas.py` |
| 相关审计 | `scripts/audit_claude_code_setup.py` |

## 1. 模块定位

`chapter-room` 当前不是“固定模板章纲生成器”，而是“planning-source driven projector”。它负责把章节讨论结果沉淀成 `chapter_plan_source`，再投影出正式章节规划 proposal，并通过 confirm gate 进入正式态。

当前职责分成五步：

1. 读取 `published/effective_views/story_view.json`、`published/effective_views/progression_view.json`、`logs/recent_summary.md`。
2. 读取默认 `chapters/<chapter_id>/chapter_plan_source.json`，或显式接收 `--plan-source`。
3. 用 `chapter_plan_source` 投影 `planning_manifest.json`、`chapter_alignment_card.json`、`chapter_goal.json`、`chapter_outline.json` proposal。
4. 把 proposal 写入 `workflow/pending_confirmations/chapter_planning_<chapter_id>.json`。
5. 通过 `confirm-stage chapter_planning --scope ...` 正式确认并推进到 `scene_planning`。

`brief` 仍然保留，但现在只作为 fallback 或补充约束输入；真正的 primary input 是 `chapter_plan_source`。

## 2. 当前工作流

```mermaid
flowchart TD
    A[published/effective_views/story_view.json] --> B[chapter-room skill]
    A2[published/effective_views/progression_view.json] --> B
    A3[logs/recent_summary.md] --> B
    A4[chapter_plan_source.json 或外部 plan-source] --> B
    B --> C[chapter-requirement-analyst]
    C --> D[chapter-architect]
    D --> E[plan-reviser]
    E --> F[python app.py chapter-room]
    F --> G[planning_manifest.json]
    F --> H[chapter_alignment_card.json]
    F --> I[chapter_goal.json]
    F --> J[chapter_outline.json]
    F --> K[workflow/pending_confirmations/chapter_planning_chXXX.json]
    K --> L[python app.py confirm-stage project_id chapter_planning --chapter-id chXXX --scope ...]
    L --> M[scripts/chapter_room.py::confirm_chapter_room]
    M --> N[scene_planning ready]
```

## 3. 设计边界

`chapter-room` 的硬边界如下：

1. discussion agents 只能输出 proposal-only 的 planning source 字段，不能直接写正式 `chapter_goal.json` 或 `chapter_outline.json`。
2. 正式生效只允许通过 `confirm-stage chapter_planning`。
3. fallback 允许存在，但必须通过 `planning_trace.primary_source`、`planning_trace.fallback_used`、`planning_trace.fallback_fields` 显式暴露。
4. 不允许回退去读 `source_assets/story_setup/story_core_asset.json`；章节规划只消费 published views、recent summary 和 planning source。
5. 不负责 `scene_beats.json`、compiled packs、正文或 runtime facts。

## 4. CLI 与函数签名

### 4.1 `chapter-room`

```powershell
python app.py chapter-room <project_id> \
  --chapter-id <chapter_id> \
  --plan-source <path> \
  --proposal-scope alignment|bundle|outline-patch \
  --discussion-ref <id>
```

参数语义：

| 参数 | 说明 |
| --- | --- |
| `project_id` | 项目目录名 |
| `--chapter-id` | 目标章节 id，默认 `ch001` |
| `--brief` | 可选自然语言补充要求；当缺少结构化 planning source 时进入 fallback |
| `--plan-source` | 可选外部 `chapter_plan_source` 路径 |
| `--proposal-scope` | `alignment` / `bundle` / `outline-patch` |
| `--discussion-ref` | 讨论轮次、revision ticket 或 trace id |

当前函数签名：

```python
def chapter_room(
    project_id: str,
    chapter_id: str = "ch001",
    brief: str = "",
    plan_source: str | None = None,
    proposal_scope: str = "bundle",
    discussion_ref: str | None = None,
) -> dict[str, Any]
```

### 4.2 `confirm-stage chapter_planning`

```powershell
python app.py confirm-stage <project_id> chapter_planning \
  --chapter-id <chapter_id> \
  --scope alignment|bundle|outline-patch
```

当前函数签名：

```python
def confirm_chapter_room(
    project_id: str,
    chapter_id: str = "ch001",
    scope: str = "bundle",
) -> dict[str, Any]
```

`scope` 必须和 pending confirmation 中的 `proposal_scope` 完全一致，否则 confirm 会被拒绝。

## 5. 核心输入输出

### 5.1 输入

| 路径 | 用途 |
| --- | --- |
| `published/effective_views/story_view.json` | 提供 story core、platform promise、forbidden drift |
| `published/effective_views/progression_view.json` | 提供当前 arc、卷任务与 payoff windows |
| `logs/recent_summary.md` | 提供最近一章的摘要或近况 |
| `chapters/<chapter_id>/chapter_plan_source.json` | 默认 planning source |
| 外部 `--plan-source` | 显式 planning source 覆盖路径 |

### 5.2 Proposal 阶段产物

| 路径 | 说明 |
| --- | --- |
| `chapters/<chapter_id>/planning_manifest.json` | planning stage manifest |
| `chapters/<chapter_id>/chapter_plan_source.json` | 当前章节 planning source 快照 |
| `chapters/<chapter_id>/chapter_alignment_card.json` | alignment proposal |
| `chapters/<chapter_id>/chapter_goal.json` | chapter goal proposal |
| `chapters/<chapter_id>/chapter_outline.json` | chapter outline proposal |
| `workflow/pending_confirmations/chapter_planning_<chapter_id>.json` | 待确认 proposal payload |

### 5.3 Confirm 后结果

confirm 成功后，以上 proposal 文件进入正式态，并更新：

1. `workflow/current_stage.json`
2. `workflow/progress.json`
3. `confirmation_context.proposal_scope`
4. `confirmation_context.asset_ids`

## 6. Pending Confirmation 关键字段

`workflow/pending_confirmations/chapter_planning_<chapter_id>.json` 至少应包含：

| 字段 | 说明 |
| --- | --- |
| `proposal_id` | 提案 id |
| `proposal_scope` | `alignment` / `bundle` / `outline-patch` |
| `asset_type` | 当前为 `chapter_planning` |
| `asset_ids` | 当前为 `[chapter_id]` |
| `target_paths` | 本次 proposal 的 canonical target 列表 |
| `requires_schema_validation` | confirm 后是否需要 schema 校验 |
| `requires_workflow_update` | confirm 后是否需要 workflow 回写 |
| `preview.chapter_plan_source_ready` | planning source 是否就绪 |
| `preview.chapter_projector_primary_source` | `explicit` / `chapter_file` / `fallback` |
| `preview.chapter_template_fallback_used` | 是否使用 fallback |

## 7. 关键实现点

### 7.1 Planning Source 解析

`scripts/chapter_room.py::_resolve_chapter_plan_source(...)` 负责：

1. 优先读取 `--plan-source`。
2. 其次读取默认 `chapters/<chapter_id>/chapter_plan_source.json`。
3. 最后才落到 `_fallback_chapter_plan_source(...)`。

### 7.2 Proposal Scope 进入控制平面

`scripts/common.py::write_pending_confirmation(...)` 现在会把以下元数据一起写入：

1. `proposal_scope`
2. `asset_ids`
3. `target_paths`
4. `requires_schema_validation`
5. `requires_workflow_update`

`confirm_chapter_room(...)` 会先校验 `scope` 与 pending proposal 一致，再允许正式落盘。

### 7.3 Validation 口径

`confirm_chapter_room(...)` 会以 `active_stage_id="chapter_planning"` 调用 `validate_stage_schemas(...)`，确保：

1. 不会被更后阶段的 contract 假拦截。
2. 会显式校验本阶段刚 materialize 的 planning artifacts。

## 8. 相关 discussion agents

| agent | 作用 |
| --- | --- |
| `chapter-requirement-analyst` | 把自然语言需求压成 `chapter_plan_source` 的约束摘要 |
| `chapter-architect` | 基于 story/progression/recent summary 产出章节结构 proposal |
| `plan-reviser` | 产出最小 field patch、proposal scope 建议和 reconfirm 说明 |

这些 agent 都只能停留在 proposal 层，不能直接越过 confirm gate 写正式 contract。

## 9. 回归与验收口径

当前 `chapter-room` 相关硬检查包括：

1. `python app.py audit-claude-code-setup`
2. `python app.py run-v200-focused-regressions`
3. `python app.py run-v200-acceptance-test`

focused regressions 会专门检查：

1. 不同 `chapter_plan_source` 导出不同 outline。
2. explicit `plan_source` 时 `chapter_projector_primary_source=explicit`。
3. fallback 缺失时会显式标记，不会静默覆盖结构化输入。
4. `proposal_scope` 会进入 pending confirmation 和 confirm context。

## 10. 常见失败点

| 失败点 | 表现 | 处理方式 |
| --- | --- | --- |
| 显式给了 `plan_source`，仍然用固定模板思路检查结果 | 误把 `revision_notes` 之类的元字段 fallback 当成结构性回退 | 优先看 `planning_trace.fallback_fields` 是否只落在非决策字段 |
| 未先 confirm 就进入 `scene-room` | workflow gate 阻塞 | 必须先执行 `confirm-stage chapter_planning` |
| `proposal_scope` 与 confirm `--scope` 不一致 | confirm 直接失败 | 重新按同 scope 确认，或重新生成 proposal |
| outline 缺少 `title / goal / conflict / turn / exit_hook` | `scene-room` 下游输入不完整 | 修正 `chapter_plan_source` 或 fallback merge |

## 11. 对下游模块的影响

| 下游模块 | 依赖点 | 影响 |
| --- | --- | --- |
| `scene-room` | `chapter_goal.json`、`chapter_outline.json` | 决定场景规划的合同基础 |
| `prompt_trace` | `chapter_plan_source_ready`、`chapter_projector_primary_source`、`chapter_template_fallback_used` | 决定规划阶段可观测性 |
| `draft-chapter` | 间接依赖 scene 规划结果 | 章节目标如果漂移，会在正文阶段放大 |
| `run-v200-*` 回归/验收 | planning source 与 scope trace | 决定章节规划链是否被视为正式通过 |