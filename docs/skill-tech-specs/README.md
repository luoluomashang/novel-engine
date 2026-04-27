# skill-tech-specs 索引

## 1. 说明

本目录按 skill 维度整理 Novel Engine v2.0.0 的模块技术文档，覆盖当前 `.claude/skills/` 下全部 15 个工作流入口。

当前覆盖状态：

1. 已覆盖 skill 数：15 / 15
2. 文档样板：`story-room-technical-spec-example.md`
3. 索引角色：统一提供阅读入口、阶段归属、主实现形态和关联文档导航

## 2. 推荐阅读顺序

如果按生产链理解系统，建议按以下顺序阅读：

1. `init-project`
2. `analyze-reference`
3. `build-dna`
4. `story-room`
5. `character-room` / `worldbook-room`
6. `chapter-room`
7. `scene-room`
8. `plan-revise`
9. `compile-context`
10. `draft-chapter`
11. `review-chapter`
12. `rewrite-chunk`
13. `finalize-chapter`
14. `update-canon`

## 3. 文档矩阵

| skill | 所属阶段 | 当前主实现形态 | 主要实现面 | 技术文档 |
| --- | --- | --- | --- | --- |
| `init-project` | `project_init` | skill 直接调用安全 CLI | `bootstrap_project.py` | [init-project-technical-spec.md](init-project-technical-spec.md) |
| `analyze-reference` | `reference_analysis` | Claude Code 生产路径走 agent，CLI 用于回归 | `style-miner` + `analyze_reference.py` | [analyze-reference-technical-spec.md](analyze-reference-technical-spec.md) |
| `build-dna` | `dna_build` | Claude Code 生产路径走 agent，CLI 用于回归 | `style-miner` + `build_dna.py` | [build-dna-technical-spec.md](build-dna-technical-spec.md) |
| `story-room` | `story_setup` | proposal-confirm | `story_room.py` | [story-room-technical-spec-example.md](story-room-technical-spec-example.md) |
| `character-room` | `story_setup` scoped publish | proposal-only + scoped confirm | `confirm_story_room(...)` | [character-room-technical-spec.md](character-room-technical-spec.md) |
| `worldbook-room` | `story_setup` scoped publish | proposal-only + scoped confirm | `confirm_story_room(...)` | [worldbook-room-technical-spec.md](worldbook-room-technical-spec.md) |
| `chapter-room` | `chapter_planning` | planning-source projector + scoped confirm | `chapter_room.py` + planning discussion agents | [chapter-room-technical-spec.md](chapter-room-technical-spec.md) |
| `scene-room` | `scene_planning` | planning-source projector + scoped confirm | `scene_room.py` + planning discussion agents | [scene-room-technical-spec.md](scene-room-technical-spec.md) |
| `plan-revise` | `plan_revise` | planning-source diff router + proposal regeneration | `plan-reviser` + `chapter_room.py` / `scene_room.py` | [plan-revise-technical-spec.md](plan-revise-technical-spec.md) |
| `compile-context` | `context_compile` | 安全 CLI 编译链 | `build_permission_pack.py` + `retrieve_assets.py` + `compile_context.py` | [compile-context-technical-spec.md](compile-context-technical-spec.md) |
| `draft-chapter` | `trial_draft` / `full_draft` | Claude Code 生产路径走 agent，CLI 用于回归 | `draft-writer` + `draft_chapter.py` | [draft-chapter-technical-spec.md](draft-chapter-technical-spec.md) |
| `review-chapter` | `chapter_review` | Claude Code 生产路径走双 agent，CLI 用于回归 | `guard-agent` + `annotation-agent` + `review_chapter.py` | [review-chapter-technical-spec.md](review-chapter-technical-spec.md) |
| `rewrite-chunk` | `chunk_rewrite` | Claude Code 生产路径走 agent，CLI 用于计划与回归 | `rewrite-agent` + `build_rewrite_plan.py` + `rewrite_chunk.py` | [rewrite-chunk-technical-spec.md](rewrite-chunk-technical-spec.md) |
| `finalize-chapter` | `chapter_finalize` | Claude Code 生产路径走主线程，CLI 用于回归 | `finalize_chapter.py` | [finalize-chapter-technical-spec.md](finalize-chapter-technical-spec.md) |
| `update-canon` | `canon_update` | 安全 CLI 回写链 | `update_canon.py` | [update-canon-technical-spec.md](update-canon-technical-spec.md) |

## 4. 关键阅读提示

### 4.1 先区分三类实现形态

当前 skill 文档覆盖的实现并不完全同构，阅读时建议先区分：

1. `proposal-confirm`：`story-room`
2. `planning-source projector + scoped confirm`：`chapter-room`、`scene-room`
3. `planning-source diff router + proposal regeneration`：`plan-revise`
4. `proposal-only + scoped confirm`：`character-room`、`worldbook-room`
5. `agent 生产路径 + CLI 回归路径并存`：`analyze-reference`、`build-dna`、`draft-chapter`、`review-chapter`、`rewrite-chunk`、`finalize-chapter`
6. `安全 CLI 编译/回写链`：`init-project`、`compile-context`、`update-canon`

### 4.2 共享控制平面与 contract 文档

以下文件不是单 skill 文档，但在阅读所有技术文档时会反复出现：

1. [../../CLAUDE.md](../../CLAUDE.md)
2. [../../README.md](../../README.md)
3. [../../scripts/stage_schema_registry_v2.py](../../scripts/stage_schema_registry_v2.py)
4. [../../scripts/validate_stage_schemas.py](../../scripts/validate_stage_schemas.py)

### 4.3 样板说明

`story-room` 文档目前同时承担两种角色：

1. `story_setup` 模块技术文档
2. 后续所有 skill 文档的结构样板

因此文件名保留为 [story-room-technical-spec-example.md](story-room-technical-spec-example.md)，便于继续作为模板复用。

## 5. 维护建议

后续若继续扩展 skill 或修改实现形态，建议同步更新三处：

1. 本索引中的覆盖矩阵
2. 对应 skill 文档中的“当前实现形态”和“入口与调用链”
3. `CLAUDE.md` 与 `audit_claude_code_setup.py` 中的生产路径契约
