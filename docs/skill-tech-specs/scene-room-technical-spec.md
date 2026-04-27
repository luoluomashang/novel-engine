# scene-room 技术文档

## 0. 文档元信息

| 字段 | 内容 |
| --- | --- |
| skill 名称 | `scene-room` |
| 文档类型 | skill 级技术文档 |
| 所属阶段 | `scene_planning` |
| 生产路径入口 | `.claude/skills/scene-room/SKILL.md` |
| CLI 入口 | `python app.py scene-room` / `python app.py confirm-stage ... scene_planning` |
| 主实现脚本 | `scripts/scene_room.py` |
| 相关 agent | `.claude/agents/scene-architect.md`、`.claude/agents/beat-designer.md`、`.claude/agents/plan-reviser.md` |
| 字段级 contract 参考 | `scripts/stage_schema_registry_v2.py` |
| 目录级校验入口 | `scripts/validate_stage_schemas.py` |
| 相关审计 | `scripts/audit_claude_code_setup.py` |

## 1. 模块定位

`scene-room` 当前不是“按章纲平均扩展 beats 的规则器”，而是“planning-source driven projector”。它负责把 `scene_plan_source` 投影成正式场景规划 proposal，并通过 confirm gate 进入 `context_compile`。

当前职责分成五步：

1. 读取 `chapter_goal.json`、`chapter_outline.json` 和 effective views。
2. 读取默认 `chapters/<chapter_id>/scene_plan_source.json`，或显式接收 `--plan-source`。
3. 用 `scene_plan_source` 投影 `planning_manifest.json`、`scene_beats.json`、`context_permission_source.json`、`context_query.json` proposal。
4. 把 proposal 写入 `workflow/pending_confirmations/scene_planning_<chapter_id>.json`。
5. 通过 `confirm-stage scene_planning --scope ...` 正式确认并推进到 `context_compile`。

## 2. 当前工作流

```mermaid
flowchart TD
    A[chapter_goal.json] --> B[scene-room skill]
    A2[chapter_outline.json] --> B
    A3[published/effective_views/story_view.json] --> B
    A4[published/effective_views/thread_view.json] --> B
    A5[published/effective_views/character_view.json] --> B
    A6[published/effective_views/world_view.json] --> B
    A7[scene_plan_source.json 或外部 plan-source] --> B
    B --> C[scene-architect]
    C --> D[beat-designer]
    D --> E[plan-reviser]
    E --> F[python app.py scene-room]
    F --> G[planning_manifest.json]
    F --> H[scene_beats.json]
    F --> I[context_permission_source.json]
    F --> J[context_query.json]
    F --> K[workflow/pending_confirmations/scene_planning_chXXX.json]
    K --> L[python app.py confirm-stage project_id scene_planning --chapter-id chXXX --scope ...]
    L --> M[scripts/scene_room.py::confirm_scene_room]
    M --> N[context_compile ready]
```

## 3. 设计边界

`scene-room` 的硬边界如下：

1. discussion agents 只能输出 proposal-only 的 `scene_plan_source` 字段和 beat patch，不允许直接 materialize `scene_beats.json`、`context_permission_source.json` 或 `context_query.json`。
2. 正式生效只允许通过 `confirm-stage scene_planning`。
3. fallback 允许存在，但必须通过 `planning_trace.primary_source`、`planning_trace.fallback_used`、`planning_trace.fallback_fields` 显式暴露。
4. canonical query / permission shape 不能漂移到 legacy rich shape。
5. 不直接生成正文、prompt pack 或 runtime facts。

## 4. CLI 与函数签名

### 4.1 `scene-room`

```powershell
python app.py scene-room <project_id> \
  --chapter-id <chapter_id> \
  --plan-source <path> \
  --proposal-scope bundle|beat-patch \
  --revision-mode bundle|beat-patch \
  --discussion-ref <id>
```

参数语义：

| 参数 | 说明 |
| --- | --- |
| `project_id` | 项目目录名 |
| `--chapter-id` | 目标章节 id，默认 `ch001` |
| `--beat-count` | fallback beat 数量目标 |
| `--plan-source` | 可选外部 `scene_plan_source` 路径 |
| `--proposal-scope` | `bundle` / `beat-patch` |
| `--revision-mode` | 与 `proposal-scope` 语义等价的 revision 别名 |
| `--discussion-ref` | 讨论轮次、revision ticket 或 trace id |

当前函数签名：

```python
def scene_room(
    project_id: str,
    chapter_id: str = "ch001",
    beat_count: int = 5,
    plan_source: str | None = None,
    proposal_scope: str = "bundle",
    discussion_ref: str | None = None,
) -> dict[str, Any]
```

### 4.2 `confirm-stage scene_planning`

```powershell
python app.py confirm-stage <project_id> scene_planning \
  --chapter-id <chapter_id> \
  --scope bundle|beat-patch
```

当前函数签名：

```python
def confirm_scene_room(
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
| `chapters/<chapter_id>/chapter_goal.json` | 提供本章任务、关系推进、信息释放边界 |
| `chapters/<chapter_id>/chapter_outline.json` | 提供上游章节结构锚点 |
| `published/effective_views/story_view.json` | 提供 story promise 与 consumer routes |
| `published/effective_views/thread_view.json` | 提供 open hooks 与 foreshadows |
| `published/effective_views/character_view.json` | 提供角色公开目标和知识边界 |
| `published/effective_views/world_view.json` | 提供 public / hidden world facts |
| `chapters/<chapter_id>/scene_plan_source.json` | 默认 planning source |
| 外部 `--plan-source` | 显式 planning source 覆盖路径 |

### 5.2 Proposal 阶段产物

| 路径 | 说明 |
| --- | --- |
| `chapters/<chapter_id>/planning_manifest.json` | planning stage manifest |
| `chapters/<chapter_id>/scene_plan_source.json` | 当前场景 planning source 快照 |
| `chapters/<chapter_id>/scene_beats.json` | scene beats proposal |
| `chapters/<chapter_id>/context_permission_source.json` | permission proposal |
| `chapters/<chapter_id>/context_query.json` | query proposal |
| `workflow/pending_confirmations/scene_planning_<chapter_id>.json` | 待确认 proposal payload |

### 5.3 Confirm 后结果

confirm 成功后，以上 proposal 文件进入正式态，并更新：

1. `workflow/current_stage.json`
2. `workflow/progress.json`
3. `confirmation_context.proposal_scope`
4. `confirmation_context.asset_ids`

## 6. Pending Confirmation 关键字段

`workflow/pending_confirmations/scene_planning_<chapter_id>.json` 至少应包含：

| 字段 | 说明 |
| --- | --- |
| `proposal_id` | 提案 id |
| `proposal_scope` | `bundle` / `beat-patch` |
| `asset_type` | 当前为 `scene_planning` |
| `asset_ids` | 当前为 `[chapter_id]` |
| `target_paths` | 本次 proposal 的 canonical target 列表 |
| `requires_schema_validation` | confirm 后是否需要 schema 校验 |
| `requires_workflow_update` | confirm 后是否需要 workflow 回写 |
| `preview.scene_plan_source_ready` | planning source 是否就绪 |
| `preview.scene_projector_primary_source` | `explicit` / `chapter_file` / `fallback` |
| `preview.scene_template_fallback_used` | 是否使用 fallback |

## 7. 关键实现点

### 7.1 Planning Source 解析

`scripts/scene_room.py::_resolve_scene_plan_source(...)` 负责：

1. 优先读取 `--plan-source`。
2. 其次读取默认 `chapters/<chapter_id>/scene_plan_source.json`。
3. 最后才落到 `_fallback_scene_plan_source(...)`。

### 7.2 Proposal Scope 与 Revision Mode

`scene-room` 同时支持：

1. `--proposal-scope bundle|beat-patch`
2. `--revision-mode bundle|beat-patch`

CLI 层会保证两者不冲突；进入 Python 后统一折叠为 `proposal_scope` 写入 pending confirmation 和 `planning_trace`。

### 7.3 Canonical Shape 守护

`scene_room.py` 会保持以下 canonical consumer 边界不变：

1. `context_permission_source.json` 继续使用 `thread_permissions`、`character_knowledge_limits`、`forbidden_topics`。
2. `context_query.json` 继续使用 `character_ids`、`thread_ids`、`keyword_queries`。
3. richer proposal 字段只能停留在 discussion 层，不能渗到正式 consumer contract。

### 7.4 Validation 口径

`confirm_scene_room(...)` 会以 `active_stage_id="scene_planning"` 调用 `validate_stage_schemas(...)`，确保：

1. 不会被更后阶段的 contract 假拦截。
2. 会显式校验本阶段刚 materialize 的 `scene_plan_source` 和 `scene_beats`。

## 8. 相关 discussion agents

| agent | 作用 |
| --- | --- |
| `scene-architect` | 把章节合同和 effective views 压成 beat strategy、permission/query 意图 |
| `beat-designer` | 产出 proposal-only 的 beat candidates 与节奏拆分建议 |
| `plan-reviser` | 产出最小 field patch、revision mode 建议和 reconfirm 说明 |

这些 agent 都只能停留在 proposal 层，不能直接越过 confirm gate 写正式 contract。

## 9. 回归与验收口径

当前 `scene-room` 相关硬检查包括：

1. `python app.py audit-claude-code-setup`
2. `python app.py run-v200-focused-regressions`
3. `python app.py run-v200-acceptance-test`

focused regressions 会专门检查：

1. 不同 `scene_plan_source` 导出不同 beats。
2. explicit `plan_source` 时 `scene_projector_primary_source=explicit`。
3. fallback 缺失时会显式标记，不会越权覆盖结构化 beat strategy / query / permission 决策。
4. `proposal_scope` 会进入 pending confirmation 和 confirm context。
5. canonical query / permission shape 不漂移。

## 10. 常见失败点

| 失败点 | 表现 | 处理方式 |
| --- | --- | --- |
| 显式给了 `plan_source`，仍然把 `fallback_used=true` 误判成模板覆盖 | 实际只可能补 `revision_notes` 之类的非决策字段 | 优先检查 `planning_trace.fallback_fields` 是否越界到结构字段 |
| `proposal_scope` 与 confirm `--scope` 不一致 | confirm 直接失败 | 重新按同 scope 确认，或重新生成 proposal |
| query 漂成 rich shape | `retrieve-assets` 降级或触发 `schema_drift` | 只输出 `character_ids / thread_ids / keyword_queries` |
| permission 把 hidden truth 写进 `can_write` 或 `knows` | 后续 writer pack 有越权风险 | hidden 层只进入 `forbidden_topics`、`cannot_reveal`、`cannot_know` |
| proposal 未确认就进入 `compile-context` | workflow gate 阻塞 | 必须先执行 `confirm-stage scene_planning` |

## 11. 对下游模块的影响

| 下游模块 | 依赖点 | 影响 |
| --- | --- | --- |
| `build-permission-pack` | `context_permission_source.json` | 决定权限包和 reveal 边界 |
| `retrieve-assets` | `context_query.json` | 决定 canonical 检索召回 |
| `compile-context` | `scene_beats.json`、permission、query | 决定 compiled packs 的结构完整度 |
| `prompt_trace` | `scene_plan_source_ready`、`scene_projector_primary_source`、`scene_template_fallback_used` | 决定规划阶段可观测性 |
| `run-v200-*` 回归/验收 | planning source 与 canonical shape 守护 | 决定场景规划链是否被视为正式通过 |