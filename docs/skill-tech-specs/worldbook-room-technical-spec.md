# worldbook-room 技术文档

## 0. 文档元信息

| 字段 | 内容 |
| --- | --- |
| skill 名称 | `worldbook-room` |
| 文档类型 | skill 级技术文档 |
| 所属阶段 | `story_setup` scoped publish |
| 生产路径入口 | `.claude/skills/worldbook-room/SKILL.md` |
| 当前实现形态 | skill + proposal-only agents + `confirm-stage story_setup --scope worldbook-entry` |
| 正式发布 CLI | `python app.py confirm-stage <project_id> story_setup --scope worldbook-entry --asset-id <entry_id>` |
| 主 materializer 脚本 | `scripts/story_room.py` |
| 相关 agent | `.claude/agents/worldbook-designer.md`、`.claude/agents/asset-reviser.md` |
| 相关 builder | `scripts/source_assets/story_asset_builders.py` |
| 相关 bridge | `scripts/bridge/story_setup_compiler.py` |
| 相关 schema | `scripts/stage_schema_registry_v2.py` |
| 相关审计 | `scripts/audit_claude_code_setup.py` |

## 1. 模块定位

`worldbook-room` 是 `story_setup` 阶段的单世界条目增量 skill，负责把“新建条目、修订条目、启用/停用、生命周期变更、绑定范围变化”等需求压成 `proposal_scope=worldbook-entry` 的待确认提案，并在确认后借用 `story_setup` 的 scoped publish 链完成正式 materialize。

和 `character-room` 一样，它当前不是独立 Python room 脚本，而是：

1. proposal 由 Claude 主线程与 proposal-only agent 生成
2. 正式发布复用 `confirm-stage story_setup --scope worldbook-entry`
3. manifest、`story_thread_pack`、`world_view` 的一致性由 `confirm_story_room(...)` 统一收口

当前仓库中没有独立的 `scripts/worldbook_room.py`。文档必须保留这一事实。

## 2. 架构定位

### 2.1 所在层级

`worldbook-room` 位于 `story_setup` 的“单世界条目修订层”，上下游如下：

1. 上游：`story_setup_brief.json`、`story_core_asset.json`、`worldbook_entries/manifest.json`、目标世界条目 JSON
2. 同层辅助：`worldbook-designer`、`asset-reviser`
3. 控制平面：`workflow/pending_confirmations/story_setup.json`
4. 正式 materializer：`scripts/story_room.py::confirm_story_room(...)`
5. bridge 层：`rebuild_published_views.py` + `story_setup_compiler.py`
6. 下游消费者：`scene-room`、`retrieve-assets`、`compile-context`
7. 治理层：`audit-claude-code-setup`、focused regressions、acceptance

### 2.2 架构图

```mermaid
flowchart TD
    A[worldbook-room skill] --> B[读取 brief/core/manifest/当前世界条目]
    B --> C[worldbook-designer 或 asset-reviser]
    C --> D[生成 proposal-only 世界条目内容]
    D --> E[workflow/pending_confirmations/story_setup.json]
    E --> F[python app.py confirm-stage project_id story_setup --scope worldbook-entry --asset-id entry_id]
    F --> G[scripts/story_room.py::confirm_story_room]
    G --> H[重建 worldbook manifest]
    G --> I[重算 story_thread_pack]
    G --> J[重建 published views]
    J --> K[published/effective_views/world_view.json]
    J --> L[published/effective_views/thread_view.json]
    K --> M[scene-room / retrieve-assets]
```

### 2.3 设计边界

`worldbook-room` 不负责以下事项：

1. 不直接写正式 `worldbook_entries/<entry_id>.json`
2. 不直接修改 `worldbook_entries/manifest.json`
3. 不直接手写 `published/effective_views/world_view.json`
4. 不绕过 scoped publish 直接改 `story_thread_pack.json`
5. 不回退到旧单文件 `worldbook_entries.json`

## 3. 入口与调用链

### 3.1 Skill 入口

| 层级 | 文件 | 作用 |
| --- | --- | --- |
| skill | `.claude/skills/worldbook-room/SKILL.md` | 定义世界书条目增量提案流程 |
| 总契约 | `CLAUDE.md` | 定义 `/worldbook-room` 在 `story_setup` scoped publish 中的位置 |
| 子代理 | `.claude/agents/worldbook-designer.md` | 输出 proposal-only 条目定义 |
| 子代理 | `.claude/agents/asset-reviser.md` | 输出 proposal-only 字段级 patch |

### 3.2 CLI 入口

当前没有独立 `python app.py worldbook-room` 命令。正式脚本入口只有 confirm 阶段：

| 命令 | 位置 | 作用 |
| --- | --- | --- |
| `python app.py confirm-stage <project_id> story_setup --scope worldbook-entry --asset-id <entry_id>` | `app.py -> handle_confirm_stage(...)` | 对单世界条目 proposal 做正式 scoped publish |

### 3.3 Python 主调用链

| 顺序 | 函数/脚本 | 作用 |
| --- | --- | --- |
| 1 | Claude 主线程 / `worldbook-designer` / `asset-reviser` | 生成 proposal-only 的世界条目内容或 patch |
| 2 | `scripts/common.py::write_pending_confirmation(...)` | 以 `proposal_scope=worldbook-entry` 写入 `workflow/pending_confirmations/story_setup.json` |
| 3 | `app.py::handle_confirm_stage(args)` | 路由到 `confirm_story_room(...)` |
| 4 | `scripts/story_room.py::confirm_story_room(...)` | 校验 scope / asset_id，应用 proposal |
| 5 | `scripts/story_room.py::_rebuild_story_setup_directory_manifests(...)` | 重建 `worldbook_entries/manifest.json` |
| 6 | `scripts/story_room.py::_resynthesize_story_thread_pack(...)` | 以 active-only 规则重算线程包 |
| 7 | `scripts/bridge/rebuild_published_views.py` | 重建 published views |
| 8 | `scripts/validate_stage_schemas.py` | 校验结果是否满足 v2 contract |

## 4. 调用脚本与参数规范

### 4.1 Skill 参数

| 参数 | 类型 | 必填 | 含义 |
| --- | --- | --- | --- |
| `$0` | `project_id` | 是 | 项目目录名 |
| `$1` | `entry_id` | 是 | 目标世界条目 id |
| `$2` | `change-brief` | 否 | 本轮世界条目修订说明 |

### 4.2 正式发布 CLI 参数

| 参数 | 类型 | 必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `project_id` | `str` | 是 | 无 | 项目目录名 |
| `stage_id` | `str` | 是 | 无 | 固定为 `story_setup` |
| `--scope` | `worldbook-entry` | 是 | 无 | 固定使用世界条目 scoped publish |
| `--asset-id` | `list[str]` | 是 | `[]` | 目标条目 id |

对应正式函数签名：

```python
def confirm_story_room(
    project_id: str,
    scope: str = "bundle",
    asset_ids: list[str] | None = None,
) -> dict[str, Any]
```

### 4.3 proposal 写入接口

`worldbook-room` 的 proposal 也复用 `write_pending_confirmation(...)`，但需要满足：

1. `proposal_scope="worldbook-entry"`
2. `asset_ids=["<entry_id>"]`
3. `proposed_files` 只包含 `worldbook_entries/<entry_id>.json`
4. `binding_scope`、`enabled`、`lifecycle_status` 必须在 proposal 中显式存在
5. `requires_thread_resynthesis=True`
6. `requires_view_rebuild=True`

### 4.4 相关校验命令

```powershell
python app.py audit-claude-code-setup
python app.py confirm-stage <project_id> story_setup --scope worldbook-entry --asset-id <entry_id>
python app.py validate-stage-schemas <project_id>
python app.py run-v200-focused-regressions
python app.py run-v200-acceptance-test
```

## 5. 输入输出文件

### 5.1 输入文件

| 路径 | 来源 | 用途 |
| --- | --- | --- |
| `source_assets/story_setup/story_setup_brief.json` | `story-room` | 提供世界观和讨论摘要约束 |
| `source_assets/story_setup/story_core_asset.json` | `story-room` | 提供主驱动、世界压力、读者消费边界 |
| `source_assets/story_setup/worldbook_entries/manifest.json` | 现有 story setup | 提供 active/inactive/archived 索引 |
| `source_assets/story_setup/worldbook_entries/<entry_id>.json` | 现有 story setup | 提供当前目标条目内容 |
| `workflow/pending_confirmations/story_setup.json` | 主线程写入 | confirm 阶段的唯一正式输入 |

### 5.2 正式输出文件

| 路径 | 生成时机 | 说明 |
| --- | --- | --- |
| `workflow/pending_confirmations/story_setup.json` | proposal 生成后 | `proposal_scope=worldbook-entry` 的待确认提案 |
| `source_assets/story_setup/worldbook_entries/<entry_id>.json` | confirm 后 | 正式世界条目 |
| `source_assets/story_setup/worldbook_entries/manifest.json` | confirm 后 | 重建后的世界书 manifest |
| `source_assets/story_setup/story_thread_pack.json` | confirm 后 | 根据 active 资产重算 |
| `source_assets/story_setup/story_setup_manifest.json` | confirm 后 | 记录最近一次 `worldbook-entry` 发布 |
| `published/effective_views/world_view.json` | bridge rebuild 后 | 当前有效世界视图 |
| `published/effective_views/thread_view.json` | bridge rebuild 后 | 线程和伏笔投影 |

## 6. 核心数据结构

### 6.1 `workflow/pending_confirmations/story_setup.json`

`worldbook-room` 使用该通用控制平面文件，但必须满足以下 scoped publish 语义：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `proposal_scope` | `str` | 必须为 `worldbook-entry` |
| `asset_ids` | `list[str]` | 必须包含目标 `entry_id` |
| `target_paths` | `list[str]` | 只应包含目标世界条目正式路径 |
| `requires_thread_resynthesis` | `bool` | 一般应为 `true` |
| `requires_view_rebuild` | `bool` | 应为 `true` |
| `proposed_files` | `list[object]` | 只包含目标世界条目 proposal |

### 6.2 `worldbook_entries/<entry_id>.json`

最少需要关注以下字段：

| 字段 | 说明 |
| --- | --- |
| `entry_id` | 条目 id |
| `lifecycle_status` | `active / inactive / archived` |
| `title` | 条目标题 |
| `entry_type` | 条目类型 |
| `visibility` | `public` / `hidden` |
| `content` | 条目内容 |
| `keys` | 主检索键 |
| `secondary_keys` | 次检索键 |
| `binding_scope` | 绑定范围 |
| `binding_targets` | 绑定目标 |
| `enabled` | 是否启用 |
| `activation_terms` | 激活词 |
| `related_characters` | 关联角色 |
| `related_threads` | 关联线程 |
| `reveal_policy` | 揭示策略 |
| `projection_targets` | 投影目标 views |
| `source_discussion_ref` | 来源讨论引用 |

### 6.3 `worldbook_entries/manifest.json`

| 字段 | 说明 |
| --- | --- |
| `active_entry_ids` | active 条目列表 |
| `inactive_entry_ids` | inactive 条目列表 |
| `archived_entry_ids` | archived 条目列表 |
| `default_enabled_sets` | 默认启用条目集合 |
| `updated_at` | manifest 更新时间 |

### 6.4 `world_view.json`

`story_setup_compiler.py::_world_view(...)` 会把 active 世界条目投影为：

| 字段 | 说明 |
| --- | --- |
| `active_entry_ids` | 当前进入 published view 的 active 条目 id |
| `entries[]` | 世界条目投影结果 |
| `entries[].entry_id` | 条目 id |
| `entries[].lifecycle_status` | 生命周期状态 |
| `entries[].content` | 正式内容 |
| `entries[].binding_scope` | 绑定范围 |
| `entries[].binding_targets` | 绑定目标 |
| `entries[].enabled` | 启用状态 |
| `entries[].related_threads` | 关联线程 |
| `entries[].reveal_policy` | 揭示策略 |
| `summary_zh` | 中文摘要 |

### 6.5 `story_thread_pack.json`

世界条目对线程包最直接的影响点包括：

1. `threads`
2. `open_hooks`
3. `foreshadows`
4. `payoff_windows`
5. `progression_baseline`

特别是 hidden world entries 的 `related_threads`、`reveal_policy`、`enabled`、`lifecycle_status` 变化，都会直接影响 open hooks 和 foreshadow 的数量与形态。

## 7. 模块流程

### 7.1 proposal 路径

1. skill 读取 brief、core、世界书 manifest 和目标条目。
2. 新建条目时优先调用 `worldbook-designer`。
3. 增量修订时优先调用 `asset-reviser`。
4. 主线程把 proposal-only 内容组装成 `workflow/pending_confirmations/story_setup.json`。
5. proposal 中必须显式写出 `binding_scope`、`enabled`、`lifecycle_status`。

### 7.2 confirm 发布路径

1. 运行 `confirm-stage <project_id> story_setup --scope worldbook-entry --asset-id <entry_id>`。
2. `confirm_story_room(...)` 校验 `proposal_scope` 与 `asset_ids`。
3. `apply_pending_confirmation(...)` 把目标世界条目正式写入项目目录。
4. 重建 `worldbook_entries/manifest.json`。
5. 按 active-only 规则重算 `story_thread_pack.json`。
6. 重建 published views。
7. 执行 `validate-stage-schemas(project_id)`。
8. 更新 workflow，通常维持当前阶段。

### 7.3 enable/disable 与 lifecycle 变更路径

世界条目最敏感的变更主要有两类：

1. `enabled` 开关变化
2. `lifecycle_status` 变化

两类变更都不能只看 `world_view.json` 是否变化，还要同步检查：

1. manifest bucket 是否同步更新
2. `story_thread_pack` 的 hooks / foreshadows / payoff windows 是否同步变化
3. `story_setup_manifest.compile_hints.last_publish` 是否记录本次 scoped publish

## 8. 模块内部脚本职责拆分

| 文件 | 关键函数/对象 | 职责 |
| --- | --- | --- |
| `.claude/skills/worldbook-room/SKILL.md` | skill contract | 定义世界条目增量提案流程 |
| `.claude/agents/worldbook-designer.md` | proposal-only agent | 输出单世界条目结构化定义 |
| `.claude/agents/asset-reviser.md` | proposal-only agent | 输出字段级 patch |
| `scripts/common.py` | `write_pending_confirmation(...)` | 写入 scoped proposal |
| `scripts/story_room.py` | `confirm_story_room(...)` | 统一执行正式发布 |
| `scripts/story_room.py` | `_rebuild_story_setup_directory_manifests(...)` | manifest 重建 |
| `scripts/story_room.py` | `_resynthesize_story_thread_pack(...)` | 线程包重算 |
| `scripts/bridge/story_setup_compiler.py` | `_world_view(...)` | 世界视图投影 |
| `scripts/audit_claude_code_setup.py` | `audit_claude_code_setup(...)` | 校验 skill contract 是否符合 v2 |

## 9. 关键约束与失败判定

### 9.1 必须满足的约束

1. `binding_scope`、`enabled`、`lifecycle_status` 必须显式给出
2. proposal 不允许直接写 `world_view.json` 或 `story_thread_pack.json`
3. 不允许回退到旧版 `worldbook_entries.json`
4. `proposal_scope` 必须是 `worldbook-entry`
5. `asset_ids` 必须包含目标 `entry_id`

### 9.2 常见失败点

| 失败点 | 表现 | 处理方式 |
| --- | --- | --- |
| proposal 未带 `binding_scope` 或 `enabled` | 条目消费边界不明确 | 在 proposal 中显式补齐字段 |
| confirm 时 `asset_id` 不匹配 | scoped publish 被拒绝 | 保证 proposal 与 confirm 参数一致 |
| manifest 未重建 | `world_view` 与 manifest 状态集不一致 | 由 confirm 链统一重建 |
| inactive / disabled 条目仍影响线程包 | hooks / foreshadows 漂移 | 强制 active-only / enabled-aware 重算 |
| world skill 仍引用旧单文件路径 | 审计红在 `skill.worldbook-room.v2_only` | 修正文档和路由契约 |

## 10. 校验、审计与回归

### 10.1 审计面

`audit_claude_code_setup.py` 会重点检查：

1. 是否声明 `worldbook-designer`
2. 是否声明 `asset-reviser`
3. 是否声明 `worldbook_entries/manifest.json`
4. 是否声明 `binding_scope`
5. 是否声明 `enabled`
6. 是否声明 `lifecycle_status`
7. 是否声明 `--scope worldbook-entry`

### 10.2 回归面

```powershell
python app.py audit-claude-code-setup
python app.py confirm-stage <project_id> story_setup --scope worldbook-entry --asset-id <entry_id>
python app.py validate-stage-schemas <project_id>
python app.py run-v200-focused-regressions
python app.py run-v200-acceptance-test
```

### 10.3 重点观察项

1. `worldbook_entries/manifest.json` 的三组状态 bucket
2. `published/effective_views/world_view.json` 的 `active_entry_ids`
3. `story_thread_pack.json` 的 `open_hooks` / `foreshadows`
4. `story_setup_manifest.compile_hints.last_publish.scope=worldbook-entry`

## 11. 对下游模块的影响

| 下游模块 | 依赖点 | 影响 |
| --- | --- | --- |
| `scene-room` | `world_view.json`、`thread_view.json` | 决定场景中的世界规则、揭示边界和线索投放 |
| `retrieve-assets` | `world_view.json` | 决定检索层世界信息召回 |
| `compile-context` | `world_view.json` | 决定上下文编译可见世界约束 |
| `run-v200-*` 回归/验收 | scoped publish + thread correctness | 决定 story setup 技术治理是否通过 |