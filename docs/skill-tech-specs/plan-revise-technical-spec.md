# plan-revise 技术文档

## 0. 文档元信息

| 字段 | 内容 |
| --- | --- |
| skill 名称 | `plan-revise` |
| 文档类型 | skill 级技术文档 |
| 所属阶段 | `plan_revise` |
| 生产路径入口 | `.claude/skills/plan-revise/SKILL.md` |
| CLI 入口 | 无独立 Python CLI；内部复用 `python app.py chapter-room` / `python app.py scene-room` |
| 主实现面 | `.claude/skills/plan-revise/SKILL.md` + `.claude/agents/plan-reviser.md` |
| 相关 agent | `.claude/agents/plan-reviser.md` |
| 关联 projectors | `scripts/chapter_room.py`、`scripts/scene_room.py` |
| 目录级校验入口 | `scripts/audit_claude_code_setup.py` |
| 相关回归 | `scripts/regression/run_v200_focused_regressions.py`、`scripts/regression/run_v200_acceptance_test.py` |

## 1. 模块定位

`plan-revise` 是 v2.0.0 中独立的规划回修入口。它不直接 materialize 正式 chapter/scene contract，而是把用户反馈、`trial_report.json`、`review_report.json` 或当前 pending proposal 收口成 planning source diff，然后重新走 `chapter-room` 或 `scene-room` 的 canonical projector。

它的职责是：

1. 读取当前 planning source、planning manifest 和用户反馈。
2. 调用 `plan-reviser` 生成 `field_patches`、目标规划类型和建议 scope。
3. 只把 patch 写回 `chapter_plan_source.json` 或 `scene_plan_source.json`。
4. 重新调用 `chapter-room` 或 `scene-room` 生成新的 scoped proposal。
5. 把 confirm 权仍然留给 `confirm-stage`，不直接越权落正式 contract。

## 2. 当前工作流

```mermaid
flowchart TD
    A[trial_report.json / review_report.json / 用户反馈] --> B[plan-revise skill]
    A2[planning_manifest.json] --> B
    A3[chapter_plan_source.json / scene_plan_source.json] --> B
    B --> C[plan-reviser]
    C --> D[field_patches + target_plan_type + scope]
    D --> E[更新 chapter_plan_source.json 或 scene_plan_source.json]
    E --> F{target_plan_type}
    F -->|chapter| G[python app.py chapter-room --plan-source --proposal-scope]
    F -->|scene| H[python app.py scene-room --plan-source --revision-mode]
    G --> I[workflow/pending_confirmations/chapter_planning_chXXX.json]
    H --> J[workflow/pending_confirmations/scene_planning_chXXX.json]
    I --> K[confirm-stage chapter_planning --scope ...]
    J --> L[confirm-stage scene_planning --scope ...]
```

## 3. 设计边界

`plan-revise` 的硬边界如下：

1. 只允许产出 planning source diff，不允许直接 patch `chapter_goal.json`、`chapter_outline.json`、`scene_beats.json`、`context_permission_source.json` 或 `context_query.json`。
2. 所有 revise 结果都必须重新经过 `chapter-room` 或 `scene-room` projector，不能把 patch 当正式 contract 落盘。
3. confirm 仍然必须由用户显式触发；`plan-revise` 不能绕过 pending confirmation。
4. 如果回修的是 chapter 侧且改变了章节合同，必须提示后续 scene 规划可能需要重新生成。
5. 只读当前 planning assets、pending proposals、trial/review 反馈和用户指令；不要回退去读 `source_assets/story_setup/story_core_asset.json`。

## 4. 参数与入口

```text
/plan-revise <project-id> [chapter-id] [target-plan-type] [scope]
```

参数语义：

| 参数 | 说明 |
| --- | --- |
| `project-id` | 项目目录名 |
| `chapter-id` | 目标章节 id，默认 `ch001` |
| `target-plan-type` | `auto` / `chapter` / `scene` |
| `scope` | chapter 侧 `alignment` / `bundle` / `outline-patch`；scene 侧 `bundle` / `beat-patch`；默认 `auto` |

当前实现没有独立 `python app.py plan-revise` 命令；生产路径通过 skill 调用 `plan-reviser`，再复用 `chapter-room` / `scene-room` 的 projector 和 `confirm-stage`。

## 5. 核心输入输出

### 5.1 输入

| 路径 | 用途 |
| --- | --- |
| `projects/<project_id>/workflow/current_stage.json` | 判断当前阶段和下一步 |
| `projects/<project_id>/workflow/progress.json` | 判断当前 proposal / confirm 状态 |
| `projects/<project_id>/chapters/<chapter_id>/planning_manifest.json` | 读取当前 planning source 来源和 trace |
| `projects/<project_id>/chapters/<chapter_id>/chapter_plan_source.json` | chapter 侧 diff 目标 |
| `projects/<project_id>/chapters/<chapter_id>/scene_plan_source.json` | scene 侧 diff 目标 |
| `projects/<project_id>/chapters/<chapter_id>/trial_report.json` | trial gate 暴露的问题来源 |
| `projects/<project_id>/chapters/<chapter_id>/review_report.json` | 审阅阶段暴露的问题来源 |
| `projects/<project_id>/workflow/pending_confirmations/*.json` | 当前待确认 proposal 参考 |

### 5.2 中间产物

`plan-reviser` 至少应输出：

| 字段 | 说明 |
| --- | --- |
| `target_plan_type` | 本轮回修落在 `chapter` 或 `scene` |
| `field_patches` | proposal-only planning source diff |
| `change_reason` | 本轮修改原因 |
| `proposal_scope` / `revision_mode` | 建议的 scoped proposal 范围 |
| `needs_reconfirm` | 是否需要重新确认 |

### 5.3 输出

`plan-revise` 本身不产出正式 contract，它会触发两类输出之一：

1. 新的 `workflow/pending_confirmations/chapter_planning_<chapter_id>.json`
2. 新的 `workflow/pending_confirmations/scene_planning_<chapter_id>.json`

只有在用户后续执行 `confirm-stage` 后，正式 chapter/scene artifacts 才会落盘。

## 6. 关键实现点

### 6.1 目标规划类型判定

默认 `target_plan_type=auto`。判定优先级建议为：

1. 用户显式指定 chapter 或 scene
2. `trial_report.json` / `review_report.json` 中的问题是否主要落在章节职责、章纲结构、beats、permission/query
3. `plan-reviser` 的最终建议

### 6.2 只 patch planning source

回修时只能修改：

1. `chapter_plan_source.json`
2. `scene_plan_source.json`

不能直接改 formal contract。所有 formal 结果都必须重新通过 projector 生成，以确保 `planning_trace`、fallback trace、pending confirmation 元数据和 schema 校验口径保持一致。

### 6.3 Confirm 权限不前移

`plan-revise` 可以生成新 proposal，但不能越过：

1. `workflow/pending_confirmations/*`
2. `confirm-stage chapter_planning --scope ...`
3. `confirm-stage scene_planning --scope ...`

## 7. 回归与验收口径

当前应至少通过：

1. `python app.py audit-claude-code-setup`
2. `python app.py run-v200-focused-regressions`
3. `python app.py run-v200-acceptance-test`

重点检查项：

1. `/plan-revise` 已进入 required skills 集合。
2. skill 文本明确 `plan-reviser`、`field_patches`、`chapter_plan_source.json`、`scene_plan_source.json` 和禁止直接 patch formal contract。
3. `discussion_contract_probe` 已把 `skill.plan-revise.routing` 纳入必过项。
4. acceptance 文案已把 standalone `plan-revise` entry 视为正式链路的一部分。

## 8. 常见失败点

| 失败点 | 表现 | 处理方式 |
| --- | --- | --- |
| 把 trial/review 反馈直接改进正式 contract | proposal trace、pending confirmation 和 schema 口径会断裂 | 始终先 patch planning source，再重新跑 projector |
| chapter 回修后直接继续 compile-context | scene 规划可能已陈旧 | chapter 回修确认后优先考虑重跑 `/scene-room` |
| 未检查 projector primary source | 可能误把 fallback 当结构化输入 | 读取新的 pending confirmation，核对 `*_projector_primary_source` 和 `*_template_fallback_used` |
| 把 `/plan-revise` 当成自动确认入口 | 正式结果越权落盘 | 仍然必须等待用户确认后执行 `confirm-stage` |