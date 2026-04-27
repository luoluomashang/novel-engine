# story-room 技术文档示例

> 文档用途：本文件是按 skill 维度梳理模块技术文档的标准示例。
> 
> 后续所有 skill 模块文档，统一沿用本文件的章节结构、表格粒度、路径表达方式和约束写法。

## 0. 文档元信息

| 字段 | 内容 |
| --- | --- |
| skill 名称 | `story-room` |
| 文档类型 | skill 级技术文档示例 |
| 所属阶段 | `story_setup` |
| 生产路径入口 | `.claude/skills/story-room/SKILL.md` |
| CLI 入口 | `python app.py story-room` / `python app.py confirm-stage ... story_setup` |
| 主实现脚本 | `scripts/story_room.py` |
| 相关 builder | `scripts/source_assets/story_asset_builders.py` |
| 相关 bridge | `scripts/bridge/story_setup_compiler.py` |
| 相关 schema | `scripts/stage_schema_registry_v2.py` |
| 相关审计 | `scripts/audit_claude_code_setup.py` |
| 当前文档角色 | 后续所有 skill 文档的参考样板 |

## 1. 模块定位

`story-room` 是 Novel Engine v2.0.0 中负责“故事立项”的 skill。它的职责不是直接写最终消费视图，而是把用户意图和 DNA 资产收口成一组可确认的 `story_setup` proposal，并在确认后正式 materialize 为目录化 `source_assets/story_setup/*`，再触发 bridge 重建，使 `chapter-room` 和 `scene-room` 获得可消费的 published views。

这个模块同时承担三类职责：

1. proposal 生成：把 DNA、现有 story setup 和用户覆盖参数整理成待确认提案。
2. confirm 发布：把 `workflow/pending_confirmations/story_setup.json` 正式落盘为 source assets。
3. bridge 衔接：重建 manifest、重算 `story_thread_pack`、重建 published views，并推进 workflow。

## 2. 架构定位

### 2.1 所在层级

`story-room` 位于生产路径的“story setup 资产生成层”，上下游关系如下：

1. 上游：`build-dna` 产出的 `source_assets/dna/*.json`
2. 同层辅助：discussion agents（`requirement-analyst`、`story-architect`、`character-designer`、`worldbook-designer`、`asset-reviser`）
3. 正式 materialize：`scripts/story_room.py`
4. bridge 层：`scripts/bridge/story_setup_compiler.py` + `scripts/bridge/rebuild_published_views.py`
5. 下游消费者：`chapter-room`、`scene-room`
6. 治理层：`validate-stage-schemas`、`audit-claude-code-setup`、focused regressions、acceptance

### 2.2 架构图

```mermaid
flowchart TD
    A[source_assets/dna/*.json] --> B[story-room skill]
    B --> C[discussion agents proposal-only]
    B --> D[python app.py story-room]
    D --> E[workflow/pending_confirmations/story_setup.json]
    E --> F[python app.py confirm-stage project_id story_setup]
    F --> G[scripts/story_room.py::confirm_story_room]
    G --> H[rebuild manifests]
    H --> I[resynthesize story_thread_pack]
    I --> J[rebuild_published_views]
    J --> K[published/effective_views/*.json]
    K --> L[chapter-room]
    K --> M[scene-room]
    G --> N[validate-stage-schemas]
    B --> O[audit-claude-code-setup]
```

### 2.3 设计边界

`story-room` 明确不负责以下事项：

1. 不直接手写 `published/effective_views/*.json`
2. 不绕过 `confirm-stage` 直接把 proposal 当正式资产
3. 不直接生成章节级 contract、scene beats 或正文
4. 不复用旧版单文件 `character_cards.json` / `worldbook_entries.json` 口径

## 3. 入口与调用链

### 3.1 Skill 入口

| 层级 | 文件 | 作用 |
| --- | --- | --- |
| skill | `.claude/skills/story-room/SKILL.md` | 定义用户如何调用该模块、允许调用哪些脚本、读取哪些输入、输出哪些阶段产物 |
| 总契约 | `CLAUDE.md` | 定义 `/story-room` 在生产路径中的角色、与 discussion agents / `confirm-stage` / consumer views 的边界 |

### 3.2 CLI 入口

| 命令 | 位置 | 作用 |
| --- | --- | --- |
| `python app.py ensure-prereq <project_id> story_setup` | `app.py` | 检查 story setup 阶段前置是否满足 |
| `python app.py story-room <project_id> ...` | `app.py -> handle_story_room(...)` | 生成待确认 proposal |
| `python app.py confirm-stage <project_id> story_setup --scope ... --asset-id ...` | `app.py -> handle_confirm_stage(...)` | 正式确认并发布 story setup 资产 |

### 3.3 Python 主调用链

| 顺序 | 函数/脚本 | 作用 |
| --- | --- | --- |
| 1 | `app.py::handle_story_room(args)` | 把 CLI 参数转给 `story_room(...)` |
| 2 | `scripts/story_room.py::story_room(...)` | 读取 DNA 和现有 story setup，构造待确认 proposal |
| 3 | `scripts/source_assets/story_asset_builders.py::build_story_setup_assets(...)` | 生成 brief、core、目录化资产、manifest 和 thread pack 预览 |
| 4 | `scripts/common.py::write_pending_confirmation(...)` | 把 proposal 写入 `workflow/pending_confirmations/story_setup.json` |
| 5 | `app.py::handle_confirm_stage(args)` | 路由到 `confirm_story_room(...)` |
| 6 | `scripts/story_room.py::confirm_story_room(...)` | 应用 proposal、重建 manifest、重算线程包、重建 views |
| 7 | `scripts/bridge/rebuild_published_views.py` | 把 source assets 投影成 base/effective views |
| 8 | `scripts/bridge/story_setup_compiler.py::compile_story_setup(...)` | 生成 `story_view` / `character_view` / `world_view` / `thread_view` / `progression_view` |
| 9 | `scripts/validate_stage_schemas.py` | 校验发布结果是否符合 v2 contract |

### 3.4 discussion agents 接线

| agent | 角色 | 输出限制 |
| --- | --- | --- |
| `requirement-analyst` | 收口用户意图、开放问题、假设 | proposal-only |
| `story-architect` | 压成 `story_setup_brief` / `story_core_asset` 提案字段 | proposal-only |
| `character-designer` | 生成单角色卡定义 | proposal-only |
| `worldbook-designer` | 生成单世界条目定义 | proposal-only |
| `asset-reviser` | 生成 field patch / lifecycle 修订提案 | proposal-only |

## 4. 调用脚本与参数规范

### 4.1 Skill 参数

| 参数 | 类型 | 必填 | 含义 |
| --- | --- | --- | --- |
| `$0` | `project_id` | 是 | 项目目录名 |

### 4.2 `story-room` CLI 参数

| 参数 | 类型 | 必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `project_id` | `str` | 是 | 无 | 项目目录名 |
| `--title` | `str` | 否 | `None` | 覆盖书名 |
| `--genre` | `str` | 否 | `None` | 覆盖题材 |
| `--platform-target` | `str` | 否 | `None` | 覆盖目标平台 |
| `--hook` | `str` | 否 | `None` | 覆盖一句话卖点 |
| `--main-drive` | `str` | 否 | `None` | 覆盖主线驱动 |

对应函数签名：

```python
def story_room(
    project_id: str,
    title: str | None = None,
    genre: str | None = None,
    platform_target: str | None = None,
    one_line_hook: str | None = None,
    main_drive: str | None = None,
) -> dict[str, Any]
```

返回结构（摘要）：

```json
{
  "project_id": "demo_project",
  "pending_confirmation": true,
  "summary": "故事立项提案已生成..."
}
```

### 4.3 `confirm-stage story_setup` CLI 参数

| 参数 | 类型 | 必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `project_id` | `str` | 是 | 无 | 项目目录名 |
| `stage_id` | `str` | 是 | 无 | 固定为 `story_setup` |
| `--scope` | `bundle | character-card | worldbook-entry` | 否 | `bundle` | 发布粒度 |
| `--asset-id` | `list[str]` | `scope != bundle` 时必填 | `[]` | asset-level publish 的目标资产 id，可重复传入 |

对应函数签名：

```python
def confirm_story_room(
    project_id: str,
    scope: str = "bundle",
    asset_ids: list[str] | None = None,
) -> dict[str, Any]
```

返回结构（摘要）：

```json
{
  "project_id": "demo_project",
  "summary": "故事立项已确认：bundle 范围的 story setup 资产已正式生效..."
}
```

### 4.4 相关校验命令

| 命令 | 作用 |
| --- | --- |
| `python app.py audit-claude-code-setup` | 校验 skill / agent / CLAUDE contract 是否符合 v2 规则 |
| `python app.py validate-stage-schemas <project_id>` | 校验 story setup 产物是否符合 schema contract |
| `python app.py run-v200-focused-regressions` | 校验 lifecycle / scoped publish / consumer / discussion contract 回归 |
| `python app.py run-v200-acceptance-test` | 校验测试侧 acceptance 主结论 |
| `python app.py run-v200-production-acceptance --project-id ...` | 校验生产侧真实项目链路 |

## 5. 输入输出文件

### 5.1 输入文件

| 路径 | 来源 | 用途 |
| --- | --- | --- |
| `source_assets/dna/style_dna.json` | `build-dna` | 提供风格标签和 prompt constraint bundle |
| `source_assets/dna/prose_constraints.json` | `build-dna` | 提供 prose 约束 |
| `source_assets/story_setup/story_core_asset.json` | 既有 story setup | 增量修订时作为回填来源 |
| `source_assets/story_setup/story_setup_brief.json` | 既有 story setup | 增量修订时作为回填来源 |
| `workflow/pending_confirmations/story_setup.json` | `story_room(...)` | `confirm_story_room(...)` 的唯一正式确认输入 |

### 5.2 正式输出文件

| 路径 | 生成时机 | 说明 |
| --- | --- | --- |
| `workflow/pending_confirmations/story_setup.json` | proposal 生成后 | 待确认 story setup proposal |
| `source_assets/story_setup/story_setup_brief.json` | confirm 后 | 用户意图与约束摘要 |
| `source_assets/story_setup/story_core_asset.json` | confirm 后 | 故事核心资产 |
| `source_assets/story_setup/character_cards/manifest.json` | confirm 后 | 角色卡目录 manifest |
| `source_assets/story_setup/character_cards/<character_id>.json` | confirm 后 | 单角色卡资产 |
| `source_assets/story_setup/worldbook_entries/manifest.json` | confirm 后 | 世界书目录 manifest |
| `source_assets/story_setup/worldbook_entries/<entry_id>.json` | confirm 后 | 单世界书条目 |
| `source_assets/story_setup/story_thread_pack.json` | confirm 后 | active-only 线程包 |
| `source_assets/story_setup/story_setup_manifest.json` | confirm 后 | story setup 资产总清单 |
| `published/base_views/*.json` | bridge rebuild 后 | base views |
| `published/effective_views/*.json` | bridge rebuild 后 | consumer-ready views |
| `workflow/current_stage.json` | confirm 后 | 当前阶段推进结果 |
| `workflow/view_readiness_report.json` | rebuild 后 | view readiness |

## 6. 核心数据结构

### 6.1 `workflow/pending_confirmations/story_setup.json`

控制平面的待确认结构由 `scripts/common.py::write_pending_confirmation(...)` 生成，关键字段如下：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `proposal_id` | `str` | 提案唯一标识 |
| `proposal_scope` | `str` | `bundle` / `character-card` / `worldbook-entry` |
| `asset_type` | `str` | 资产类型，story setup 场景通常为 `story_setup` |
| `asset_ids` | `list[str]` | 本次 proposal 涉及的资产 id |
| `target_paths` | `list[str]` | 本次 proposal 预计写入的正式路径 |
| `lifecycle_transitions` | `list[object]` | 生命周期变化说明 |
| `requires_thread_resynthesis` | `bool` | 是否需要重算 `story_thread_pack` |
| `requires_view_rebuild` | `bool` | 是否需要重建 published views |
| `requires_schema_validation` | `bool` | 是否需要做 schema validation |
| `requires_workflow_update` | `bool` | 是否需要推进 workflow |
| `summary` | `str` | 提案摘要 |
| `preview` | `object` | 轻量预览摘要 |
| `proposed_files` | `list[object]` | 提案文件清单 |
| `updated_at` | `str` | 更新时间 |

### 6.2 `story_setup_brief.json`

最低关注字段：

| 字段 | 说明 |
| --- | --- |
| `title_candidates` | 候选书名 |
| `genre` | 题材 |
| `target_platform` | 目标平台 |
| `core_hook` | 核心卖点 |
| `main_drive` | 主线驱动 |
| `must_have_elements` | 必须出现的元素 |
| `must_avoid_elements` | 必须回避的元素 |
| `tone_preferences` | 调性偏好 |
| `spoiler_boundaries` | 公开层 / 隐藏层边界 |
| `discussion_summary` | discussion 收口摘要 |
| `user_confirmed_constraints` | 已确认用户约束 |

### 6.3 `story_core_asset.json`

最低关注字段：

| 字段 | 说明 |
| --- | --- |
| `title_working` | 工作书名 |
| `genre` | 题材 |
| `platform_target` | 平台目标 |
| `one_line_hook` | 一句话卖点 |
| `main_drive` | 主线驱动 |
| `platform_promise` | 平台兑现策略 |
| `reader_payoff_cycle` | 读者兑现节奏 |
| `long_arc_mystery` | 长线谜团 |
| `power_growth_track` | 能力成长轨迹 |
| `relationship_mainline` | 关系主线 |
| `world_rule_pressure` | 世界规则压力 |
| `forbidden_drift` | 禁止漂移 |
| `reader_emotion_target` | 读者情绪目标 |
| `consumer_routes` | 下游消费者消费映射 |
| `compile_hints` | view 编译提示 |
| `source_notes` | 来源说明 |

### 6.4 `character_cards/manifest.json`

由 `_build_character_manifest(...)` 或 `synthesize_character_manifest(...)` 生成。

| 字段 | 说明 |
| --- | --- |
| `active_character_ids` | 当前 active 角色卡 |
| `inactive_character_ids` | 当前 inactive 角色卡 |
| `archived_character_ids` | 当前 archived 角色卡 |
| `default_cast` | 默认核心 cast |
| `updated_at` | 更新时间 |

### 6.5 `worldbook_entries/manifest.json`

由 `_build_worldbook_manifest(...)` 或 `synthesize_worldbook_manifest(...)` 生成。

| 字段 | 说明 |
| --- | --- |
| `active_entry_ids` | 当前 active 条目 |
| `inactive_entry_ids` | 当前 inactive 条目 |
| `archived_entry_ids` | 当前 archived 条目 |
| `default_enabled_sets` | 默认启用集合 |
| `updated_at` | 更新时间 |

### 6.6 `story_thread_pack.json`

由 `_build_story_thread_pack(...)` 或 `synthesize_story_thread_pack(...)` 生成，且只消费 active 角色卡与 active 世界条目。

| 字段 | 说明 |
| --- | --- |
| `threads` | 当前主线程列表 |
| `open_hooks` | 未兑现钩子 |
| `foreshadows` | 伏笔线索 |
| `relationship_milestones` | 关系里程碑 |
| `payoff_windows` | 各线程 payoff 时间窗 |
| `progression_baseline` | 章节推进基线 |
| `summary_zh` | 中文摘要 |

### 6.7 `story_setup_manifest.json`

该文件是 `story_setup` 的正式资产总清单，最低关注字段如下：

| 字段 | 说明 |
| --- | --- |
| `asset_bundle_id` | 当前资产 bundle id |
| `source_files` | 输入来源 |
| `content_hashes` | 输出文件哈希 |
| `projection_targets` | 要投影的 base/effective views |
| `published_view_targets` | 需要进入 published 层的视图 |
| `consumer_contracts` | `chapter_room` / `scene_room` 消费约定 |
| `compile_hints.asset_layout` | 目录化资产布局说明 |
| `compile_hints.last_publish.scope` | 最近一次发布粒度 |
| `compile_hints.last_publish.asset_ids` | 最近一次发布资产集合 |

### 6.8 下游 published views

`story_setup_compiler.py` 会把 story setup 投影成至少 6 个 consumer-ready views：

| view | 主要字段 |
| --- | --- |
| `story_view.json` | `story_core`、`setup_brief`、`voice_constraints` |
| `character_view.json` | `active_character_ids`、`characters[]` |
| `world_view.json` | `active_entry_ids`、`entries[]` |
| `relationship_view.json` | `relationships[]` |
| `thread_view.json` | `threads`、`open_hooks`、`foreshadows`、`payoff_windows` |
| `progression_view.json` | `progression`、`payoff_windows`、`main_drive` |

## 7. 模块流程

### 7.1 proposal 路径

1. 调用 `ensure-prereq story_setup`
2. 读取 `source_assets/dna/*.json`
3. 必要时由 discussion agents 补充 proposal fragment
4. 调用 `story_room(...)`
5. 通过 `build_story_setup_assets(...)` 生成完整预览结构
6. 调用 `write_pending_confirmation(...)` 写入 `workflow/pending_confirmations/story_setup.json`
7. 更新 `workflow/current_stage.json` 为 `pending_confirmation`

### 7.2 confirm 发布路径

1. 调用 `confirm-stage <project_id> story_setup --scope ... --asset-id ...`
2. `confirm_story_room(...)` 读取 `workflow/pending_confirmations/story_setup.json`
3. `_validate_story_setup_confirmation(...)` 校验 `proposal_scope` 与 `asset_ids`
4. `apply_pending_confirmation(...)` 把 `proposed_files` 正式写入项目目录
5. `_rebuild_story_setup_directory_manifests(...)` 重建角色卡/世界书 manifest
6. `_resynthesize_story_thread_pack(...)` 按 active-only 规则重算线程包
7. 生成新的 `story_setup_manifest.json`
8. 执行 `rebuild_published_views(project_id)`
9. 执行 `validate_stage_schemas(project_id)`
10. 更新 workflow，bundle 发布推进到 `chapter_planning`，scoped publish 维持当前阶段

### 7.3 scoped publish 路径

`story-room` 支持三种发布粒度：

| scope | 场景 | 行为 |
| --- | --- | --- |
| `bundle` | 首次完整 story setup 发布 | 推进到 `chapter_planning` |
| `character-card` | 单角色卡修订 / lifecycle 变更 | 只发布目标角色卡，但仍重建 manifest、thread pack 和 views |
| `worldbook-entry` | 单世界条目修订 / enable-disable / lifecycle 变更 | 只发布目标条目，但仍重建 manifest、thread pack 和 views |

### 7.4 active-only 规则

这是 `story-room` 文档必须单列强调的正式约束：

1. manifest 必须维护 `active / inactive / archived` 三组 id
2. `story_thread_pack` 只能消费 active 角色卡和 active 世界条目
3. `character_view.json` / `world_view.json` 默认只投影 active 资产
4. lifecycle 变更必须在 confirm/materialize 时收口，不能只在 compiler 投影时临时过滤

## 8. 模块内部脚本职责拆分

| 文件 | 关键函数 | 职责 |
| --- | --- | --- |
| `scripts/story_room.py` | `story_room(...)` | 生成待确认 proposal |
| `scripts/story_room.py` | `confirm_story_room(...)` | 正式发布 story setup 并推进 workflow |
| `scripts/story_room.py` | `_rebuild_story_setup_directory_manifests(...)` | 从目录资产重建 manifest |
| `scripts/story_room.py` | `_resynthesize_story_thread_pack(...)` | 以 active-only 规则重算线程包 |
| `scripts/source_assets/story_asset_builders.py` | `build_story_setup_assets(...)` | 汇总构建 story setup 全套预览资产 |
| `scripts/source_assets/story_asset_builders.py` | `_build_character_manifest(...)` / `_build_worldbook_manifest(...)` | 生成目录 manifest |
| `scripts/source_assets/story_asset_builders.py` | `_build_story_thread_pack(...)` | 生成 open hooks、foreshadows、progression baseline |
| `scripts/bridge/story_setup_compiler.py` | `compile_story_setup(...)` | 从 source assets 投影 base views |
| `scripts/validate_stage_schemas.py` | `validate_stage_schemas(...)` | 校验目录契约与 schema |
| `scripts/audit_claude_code_setup.py` | `audit_claude_code_setup(...)` | 校验 skill/agent/CLAUDE contract 是否符合 v2 |

## 9. 关键约束与失败判定

### 9.1 必须满足的约束

1. discussion agents 只能输出 proposal-only 结果
2. `confirm-stage` 是正式 materialize 唯一入口
3. 不允许直接修改 `published/effective_views/*.json`
4. 不允许回到旧版单文件 `character_cards.json` / `worldbook_entries.json`
5. `story_setup_manifest.compile_hints.last_publish` 必须反映最近一次真实发布范围
6. `workflow/current_stage.json.confirmation_context` 必须保存 `proposal_scope`、`asset_ids`、`proposal_file`

### 9.2 常见失败点

| 失败点 | 表现 | 处理方式 |
| --- | --- | --- |
| proposal 未确认就推进下游 | `chapter_planning` 仍被 gate 拦住 | 必须执行 `confirm-stage story_setup` |
| lifecycle 变更未重建 manifest | manifest 与 published views 不一致 | 在 confirm 后重建目录 manifest |
| thread pack 仍消费 inactive 资产 | `open_hooks` / `foreshadows` 与当前状态不一致 | 强制 active-only 重算线程包 |
| skill 文档仍引用旧路径 | 审计红在 `skill.story-room.v2_only` | 修正文档 contract |
| 下游直接读 source assets 而非 effective views | consumer contract 漂移 | 用 audit + regressions 硬拦截 |

## 10. 校验、审计与回归

### 10.1 审计面

`audit_claude_code_setup.py` 至少会验证以下事项：

1. `story-room` skill 是否声明 `python app.py story-room`
2. 是否声明 `python app.py confirm-stage`
3. 是否声明 `requirement-analyst`、`story-architect`、`character-designer`、`worldbook-designer`、`asset-reviser`
4. 是否声明 `character_cards/manifest.json`、`worldbook_entries/manifest.json`
5. 是否声明 `--scope bundle`、`--scope character-card`、`--scope worldbook-entry`
6. 是否仍错误引用旧版 `character_cards.json` / `worldbook_entries.json`

### 10.2 回归面

建议在 story-room 相关变更后至少执行以下命令：

```powershell
python app.py audit-claude-code-setup
python app.py validate-stage-schemas <project_id>
python app.py run-v200-focused-regressions
python app.py run-v200-acceptance-test
python app.py run-v200-production-acceptance --project-id <project_id> --chapter-count 3
```

### 10.3 重点观察项

本模块当前最重要的观察项包括：

1. `story_setup_publish_scope`
2. `story_setup_active_character_count`
3. `story_setup_active_world_entry_count`
4. `story_thread_pack` 是否由 active 资产重算
5. `chapter-room` / `scene-room` 是否通过 effective views 消费 story setup 结果

## 11. 对下游模块的影响

| 下游模块 | 依赖点 | 影响 |
| --- | --- | --- |
| `chapter-room` | `published/effective_views/story_view.json`、`progression_view.json` | 决定章节规划输入的故事承诺和推进基线 |
| `scene-room` | `story_view.json`、`character_view.json`、`world_view.json`、`thread_view.json` | 决定 beats、权限源和查询条件 |
| `compile-context` | `story_view.json` 及其他 effective views | 决定章节级 context pack 边界 |
| `run-v200-*` 回归/验收 | workflow / schema / audit / prompt trace | 决定工程治理结论 |

## 12. 后续所有 skill 文档统一编写规则

从下一份 skill 文档开始，统一使用以下章节结构，不允许缺段：

1. 文档元信息
2. 模块定位
3. 架构定位
4. 入口与调用链
5. 调用脚本与参数规范
6. 输入输出文件
7. 核心数据结构
8. 模块流程
9. 模块内部脚本职责拆分
10. 关键约束与失败判定
11. 校验、审计与回归
12. 对下游模块的影响

统一写作规则如下：

1. 所有参数必须区分 skill 参数、CLI 参数、Python 函数参数三个层级
2. 所有数据结构必须至少列出“最低关注字段”，不要只写文件名
3. 所有流程必须明确 proposal、confirm、publish、consumer 四段链路
4. 所有架构说明都必须写清上游、同层辅助、bridge、下游消费者、治理层
5. 所有文档都必须单列“关键约束与失败判定”，避免只有 happy path
6. 所有文档都必须给出最小验证命令集合

## 13. 适合作为后续梳理对象的 skill 顺序

建议后续按以下顺序继续梳理：

1. `character-room`
2. `worldbook-room`
3. `chapter-room`
4. `scene-room`
5. `compile-context`
6. `update-canon`

原因：它们与 `story-room` 的边界最紧，沿这个顺序写，文档间能直接继承本样板的结构与术语。