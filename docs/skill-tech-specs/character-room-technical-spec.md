# character-room 技术文档

## 0. 文档元信息

| 字段 | 内容 |
| --- | --- |
| skill 名称 | `character-room` |
| 文档类型 | skill 级技术文档 |
| 所属阶段 | `story_setup` scoped publish |
| 生产路径入口 | `.claude/skills/character-room/SKILL.md` |
| 当前实现形态 | skill + proposal-only agents + `confirm-stage story_setup --scope character-card` |
| 正式发布 CLI | `python app.py confirm-stage <project_id> story_setup --scope character-card --asset-id <character_id>` |
| 主 materializer 脚本 | `scripts/story_room.py` |
| 相关 agent | `.claude/agents/character-designer.md`、`.claude/agents/asset-reviser.md` |
| 相关 builder | `scripts/source_assets/story_asset_builders.py` |
| 相关 bridge | `scripts/bridge/story_setup_compiler.py` |
| 相关 schema | `scripts/stage_schema_registry_v2.py` |
| 相关审计 | `scripts/audit_claude_code_setup.py` |

## 1. 模块定位

`character-room` 是 `story_setup` 阶段的单角色卡增量 skill，负责把“新建角色、修订角色、生命周期变更、重新激活角色”等需求压成 `proposal_scope=character-card` 的待确认提案，并在用户确认后借用 `story_setup` 的 scoped publish 链完成正式 materialize。

这个 skill 的关键特征不是“有一个独立的 Python room 脚本”，而是：

1. proposal 生成发生在 Claude 主线程与 proposal-only agent 协作层。
2. 正式落盘复用 `confirm-stage story_setup --scope character-card`。
3. manifest、`story_thread_pack` 和 published views 的一致性由 `scripts/story_room.py::confirm_story_room(...)` 统一保证。

当前仓库中没有独立的 `scripts/character_room.py`。这是本模块文档必须写明的现状，而不是遗漏。

## 2. 架构定位

### 2.1 所在层级

`character-room` 位于 `story_setup` 的“单资产修订层”，其上下游如下：

1. 上游：`story_setup_brief.json`、`story_core_asset.json`、`character_cards/manifest.json`、目标角色卡 JSON
2. 同层辅助：`character-designer`、`asset-reviser`
3. 控制平面：`workflow/pending_confirmations/story_setup.json`
4. 正式 materializer：`scripts/story_room.py::confirm_story_room(...)`
5. bridge 层：`rebuild_published_views.py` + `story_setup_compiler.py`
6. 下游消费者：`scene-room`、`compile-context`、后续章节级编译链
7. 治理层：`audit-claude-code-setup`、focused regressions、acceptance

### 2.2 架构图

```mermaid
flowchart TD
    A[character-room skill] --> B[读取 brief/core/manifest/当前角色卡]
    B --> C[character-designer 或 asset-reviser]
    C --> D[生成 proposal-only 角色卡内容]
    D --> E[workflow/pending_confirmations/story_setup.json]
    E --> F[python app.py confirm-stage project_id story_setup --scope character-card --asset-id character_id]
    F --> G[scripts/story_room.py::confirm_story_room]
    G --> H[重建 character manifest]
    G --> I[重算 story_thread_pack]
    G --> J[重建 published views]
    J --> K[published/effective_views/character_view.json]
    J --> L[published/effective_views/thread_view.json]
    K --> M[scene-room]
    L --> M
```

### 2.3 设计边界

`character-room` 不负责以下事项：

1. 不直接写正式 `character_cards/<character_id>.json`
2. 不直接修改 `character_cards/manifest.json`
3. 不直接手写 `published/effective_views/character_view.json`
4. 不直接推进到 `chapter-room` 或 `scene-room`
5. 不回退到旧单文件 `character_cards.json`

## 3. 入口与调用链

### 3.1 Skill 入口

| 层级 | 文件 | 作用 |
| --- | --- | --- |
| skill | `.claude/skills/character-room/SKILL.md` | 定义角色卡增量提案的操作步骤、输入输出和禁止行为 |
| 总契约 | `CLAUDE.md` | 定义 `/character-room` 在 `story_setup` scoped publish 中的位置 |
| 子代理 | `.claude/agents/character-designer.md` | 负责 proposal-only 的角色卡设计 |
| 子代理 | `.claude/agents/asset-reviser.md` | 负责 proposal-only 的字段级 patch |

### 3.2 CLI 入口

当前没有独立 `python app.py character-room` 命令。`character-room` 的正式脚本入口只有 confirm 阶段：

| 命令 | 位置 | 作用 |
| --- | --- | --- |
| `python app.py confirm-stage <project_id> story_setup --scope character-card --asset-id <character_id>` | `app.py -> handle_confirm_stage(...)` | 对单角色卡 proposal 做正式 scoped publish |

### 3.3 Python 主调用链

| 顺序 | 函数/脚本 | 作用 |
| --- | --- | --- |
| 1 | Claude 主线程 / `character-designer` / `asset-reviser` | 生成 proposal-only 的角色卡内容或 patch |
| 2 | `scripts/common.py::write_pending_confirmation(...)` | 以 `proposal_scope=character-card` 写入 `workflow/pending_confirmations/story_setup.json` |
| 3 | `app.py::handle_confirm_stage(args)` | 路由到 `confirm_story_room(...)` |
| 4 | `scripts/story_room.py::confirm_story_room(...)` | 校验 scope / asset_id，应用 proposal |
| 5 | `scripts/story_room.py::_rebuild_story_setup_directory_manifests(...)` | 重建 `character_cards/manifest.json` |
| 6 | `scripts/story_room.py::_resynthesize_story_thread_pack(...)` | 以 active-only 规则重算线程包 |
| 7 | `scripts/bridge/rebuild_published_views.py` | 重建 published views |
| 8 | `scripts/validate_stage_schemas.py` | 校验结果是否满足 v2 contract |

## 4. 调用脚本与参数规范

### 4.1 Skill 参数

| 参数 | 类型 | 必填 | 含义 |
| --- | --- | --- | --- |
| `$0` | `project_id` | 是 | 项目目录名 |
| `$1` | `character_id` | 是 | 目标角色 id |
| `$2` | `change-brief` | 否 | 本轮角色卡修订说明 |

### 4.2 正式发布 CLI 参数

| 参数 | 类型 | 必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `project_id` | `str` | 是 | 无 | 项目目录名 |
| `stage_id` | `str` | 是 | 无 | 固定为 `story_setup` |
| `--scope` | `character-card` | 是 | 无 | 固定使用角色卡 scoped publish |
| `--asset-id` | `list[str]` | 是 | `[]` | 目标角色 id，可重复传入，但本 skill 通常传一个 |

对应实际函数签名：

```python
def confirm_story_room(
    project_id: str,
    scope: str = "bundle",
    asset_ids: list[str] | None = None,
) -> dict[str, Any]
```

### 4.3 proposal 写入接口

由于没有独立 `character_room.py`，该 skill 的提案写入接口是控制平面通用接口：

```python
def write_pending_confirmation(
    project_root: Path,
    stage_id: str,
    summary: str,
    proposed_files: list[dict[str, Any]],
    chapter_id: str | None = None,
    preview: dict[str, Any] | None = None,
    proposal_id: str | None = None,
    proposal_scope: str = "bundle",
    asset_type: str | None = None,
    asset_ids: list[str] | None = None,
    target_paths: list[str] | None = None,
    lifecycle_transitions: list[dict[str, Any]] | None = None,
    requires_thread_resynthesis: bool = False,
    requires_view_rebuild: bool = False,
    requires_schema_validation: bool = False,
    requires_workflow_update: bool = False,
) -> Path
```

`character-room` 写 proposal 时建议至少满足：

1. `proposal_scope="character-card"`
2. `asset_type="story_setup"`
3. `asset_ids=["<character_id>"]`
4. `proposed_files` 只包含目标 `character_cards/<character_id>.json`
5. `requires_thread_resynthesis=True`
6. `requires_view_rebuild=True`
7. `requires_schema_validation=True`

### 4.4 相关校验命令

```powershell
python app.py audit-claude-code-setup
python app.py confirm-stage <project_id> story_setup --scope character-card --asset-id <character_id>
python app.py validate-stage-schemas <project_id>
python app.py run-v200-focused-regressions
python app.py run-v200-acceptance-test
```

## 5. 输入输出文件

### 5.1 输入文件

| 路径 | 来源 | 用途 |
| --- | --- | --- |
| `source_assets/story_setup/story_setup_brief.json` | `story-room` | 提供角色设计的故事约束和讨论摘要 |
| `source_assets/story_setup/story_core_asset.json` | `story-room` | 提供主驱动、关系主线、世界压力等上位约束 |
| `source_assets/story_setup/character_cards/manifest.json` | 现有 story setup | 提供 active/inactive/archived 索引 |
| `source_assets/story_setup/character_cards/<character_id>.json` | 现有 story setup | 提供当前目标角色内容 |
| `workflow/pending_confirmations/story_setup.json` | 主线程写入 | confirm 阶段的唯一正式输入 |

### 5.2 正式输出文件

| 路径 | 生成时机 | 说明 |
| --- | --- | --- |
| `workflow/pending_confirmations/story_setup.json` | proposal 生成后 | `proposal_scope=character-card` 的待确认提案 |
| `source_assets/story_setup/character_cards/<character_id>.json` | confirm 后 | 正式角色卡 |
| `source_assets/story_setup/character_cards/manifest.json` | confirm 后 | 重建后的角色卡目录 manifest |
| `source_assets/story_setup/story_thread_pack.json` | confirm 后 | 根据 active 角色和世界条目重算 |
| `source_assets/story_setup/story_setup_manifest.json` | confirm 后 | 记录最近一次 `character-card` 发布 |
| `published/effective_views/character_view.json` | bridge rebuild 后 | 当前有效角色视图 |
| `published/effective_views/relationship_view.json` | bridge rebuild 后 | 关系边投影 |
| `published/effective_views/thread_view.json` | bridge rebuild 后 | 线程与 open hooks 投影 |

## 6. 核心数据结构

### 6.1 `workflow/pending_confirmations/story_setup.json`

`character-room` 使用该通用控制平面文件，但必须满足以下 scoped publish 语义：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `proposal_scope` | `str` | 必须为 `character-card` |
| `asset_ids` | `list[str]` | 必须包含目标 `character_id` |
| `target_paths` | `list[str]` | 只应包含目标角色卡正式路径 |
| `lifecycle_transitions` | `list[object]` | 如果涉及启用/停用/归档，需显式记录 |
| `requires_thread_resynthesis` | `bool` | 角色变化通常需要为 `true` |
| `requires_view_rebuild` | `bool` | 应为 `true` |
| `proposed_files` | `list[object]` | 只包含目标角色卡提案内容 |

### 6.2 `character_cards/<character_id>.json`

最少需要关注以下字段：

| 字段 | 说明 |
| --- | --- |
| `character_id` | 角色 id |
| `lifecycle_status` | `active / inactive / archived` |
| `name` | 角色名 |
| `role` | 角色定位 |
| `public_profile` | 公开层目标、状态、表层身份 |
| `hidden_profile` | 隐藏真相与隐藏压力 |
| `personality_core` | 核心性格 |
| `voice_profile` | 说话与情绪风格 |
| `behavior_rules` | 行为规则 |
| `motivation_stack` | 动机栈 |
| `relationship_edges` | 关系边 |
| `knowledge_boundary` | 知情边界 |
| `world_bindings` | 关联世界条目 |
| `thread_bindings` | 关联线程 |
| `projection_targets` | 将投影到哪些 views |
| `source_discussion_ref` | 来源讨论引用 |

### 6.3 `character_cards/manifest.json`

| 字段 | 说明 |
| --- | --- |
| `active_character_ids` | active 角色列表 |
| `inactive_character_ids` | inactive 角色列表 |
| `archived_character_ids` | archived 角色列表 |
| `default_cast` | 默认 cast |
| `updated_at` | manifest 更新时间 |

### 6.4 `character_view.json`

`story_setup_compiler.py::_character_view(...)` 会把 active 角色卡投影为：

| 字段 | 说明 |
| --- | --- |
| `active_character_ids` | 当前进入 published view 的 active 角色 id |
| `characters[]` | 角色投影结果 |
| `characters[].character_id` | 角色 id |
| `characters[].lifecycle_status` | 生命周期状态 |
| `characters[].public_profile` | 公开层信息 |
| `characters[].hidden_profile` | 隐藏层信息 |
| `characters[].voice_profile` | 声线和对话风格 |
| `characters[].relationship_edges` | 关系边 |
| `characters[].knowledge_boundary` | 知情边界 |
| `summary_zh` | 中文摘要 |

### 6.5 `story_thread_pack.json`

角色卡对线程包最直接的影响点包括：

1. `threads`
2. `open_hooks`
3. `foreshadows`
4. `relationship_milestones`
5. `payoff_windows`
6. `progression_baseline`

只要角色卡的 `lifecycle_status`、`relationship_edges`、`thread_bindings`、`world_bindings` 变化，就必须重新评估这些字段。

## 7. 模块流程

### 7.1 proposal 路径

1. skill 读取 brief、core、角色 manifest 和目标角色卡。
2. 如果是新建/重激活角色，优先调用 `character-designer`。
3. 如果是增量修订，优先调用 `asset-reviser`。
4. 主线程把 proposal-only 内容组装成 `workflow/pending_confirmations/story_setup.json`。
5. proposal 中必须显式写出 `lifecycle_status`。

### 7.2 confirm 发布路径

1. 运行 `confirm-stage <project_id> story_setup --scope character-card --asset-id <character_id>`。
2. `confirm_story_room(...)` 校验 `proposal_scope` 和 `asset_ids`。
3. `apply_pending_confirmation(...)` 把目标角色卡正式写入项目目录。
4. 重建 `character_cards/manifest.json`。
5. 以 active-only 规则重算 `story_thread_pack.json`。
6. 重建 published views。
7. 执行 `validate-stage-schemas(project_id)`。
8. 更新 `workflow/current_stage.json`，通常维持当前阶段，不强制跳到新阶段。

### 7.3 lifecycle 变更路径

角色卡最敏感的修订并不是文本字段，而是 `lifecycle_status` 变更。发生该类变更时，必须同时关注：

1. manifest bucket 是否同步更新
2. `character_view.json` 是否只保留 active 角色
3. `story_thread_pack.json` 的 open hooks / foreshadows 是否同步收缩或重排

## 8. 模块内部脚本职责拆分

| 文件 | 关键函数/对象 | 职责 |
| --- | --- | --- |
| `.claude/skills/character-room/SKILL.md` | skill contract | 定义角色卡增量提案流程 |
| `.claude/agents/character-designer.md` | proposal-only agent | 输出单角色卡结构化定义 |
| `.claude/agents/asset-reviser.md` | proposal-only agent | 输出字段级 patch |
| `scripts/common.py` | `write_pending_confirmation(...)` | 写入 scoped proposal |
| `scripts/story_room.py` | `confirm_story_room(...)` | 统一执行正式发布 |
| `scripts/story_room.py` | `_rebuild_story_setup_directory_manifests(...)` | 目录 manifest 重建 |
| `scripts/story_room.py` | `_resynthesize_story_thread_pack(...)` | 线程包重算 |
| `scripts/bridge/story_setup_compiler.py` | `_character_view(...)` | 角色视图投影 |
| `scripts/audit_claude_code_setup.py` | `audit_claude_code_setup(...)` | 校验 skill contract 是否符合 v2 |

## 9. 关键约束与失败判定

### 9.1 必须满足的约束

1. `lifecycle_status` 必须显式给出，不能依赖隐式默认值
2. proposal 不允许直接修改 ready 状态的 manifest 或 published views
3. 不允许回退到旧版 `character_cards.json`
4. `proposal_scope` 必须是 `character-card`
5. `asset_ids` 必须包含目标 `character_id`

### 9.2 常见失败点

| 失败点 | 表现 | 处理方式 |
| --- | --- | --- |
| proposal 未带 `lifecycle_status` | 审计或主线程复核无法确认真实状态变更 | 在 proposal 中补齐生命周期字段 |
| confirm 时 `asset_id` 不匹配 | `confirm_story_room(...)` 抛出 `待确认 proposal 不包含这些 asset_ids` | 保证 proposal 与 confirm 参数一致 |
| manifest 未重建 | `character_view` 与 manifest 状态集不一致 | 由 confirm 链统一重建目录 manifest |
| inactive 角色仍进入 `character_view` | active-only contract 被破坏 | 只从 manifest 的 active ids 加载视图输入 |
| 角色变更未触发 thread pack 重算 | `open_hooks` / `relationship_milestones` 漂移 | 强制 `requires_thread_resynthesis=true` |

## 10. 校验、审计与回归

### 10.1 审计面

`audit_claude_code_setup.py` 会重点检查：

1. 是否声明 `character-designer`
2. 是否声明 `asset-reviser`
3. 是否声明 `character_cards/manifest.json`
4. 是否声明 `lifecycle_status`
5. 是否声明 `--scope character-card`
6. 是否仍错误引用旧单文件 `character_cards.json`

### 10.2 回归面

建议在角色卡 scoped publish 变更后执行：

```powershell
python app.py audit-claude-code-setup
python app.py confirm-stage <project_id> story_setup --scope character-card --asset-id <character_id>
python app.py validate-stage-schemas <project_id>
python app.py run-v200-focused-regressions
python app.py run-v200-acceptance-test
```

### 10.3 重点观察项

1. `character_cards/manifest.json` 的 `active/inactive/archived` 三组 id
2. `published/effective_views/character_view.json` 的 `active_character_ids`
3. `story_thread_pack.json` 的 `open_hooks`、`foreshadows`、`relationship_milestones`
4. `story_setup_manifest.compile_hints.last_publish.scope=character-card`

## 11. 对下游模块的影响

| 下游模块 | 依赖点 | 影响 |
| --- | --- | --- |
| `scene-room` | `character_view.json`、`thread_view.json` | 决定 beats 中的角色行为边界和关系推进 |
| `compile-context` | `character_view.json` | 决定上下文编译时的角色召回 |
| `draft-chapter` | 间接依赖章节级 compiled packs | 决定正文可见角色状态 |
| `run-v200-*` 回归/验收 | scoped publish + lifecycle correctness | 决定 story setup 技术治理是否通过 |