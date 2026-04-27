# compile-context 技术文档

## 0. 文档元信息

| 字段 | 内容 |
| --- | --- |
| skill 名称 | `compile-context` |
| 文档类型 | skill 级技术文档 |
| 所属阶段 | `context_compile` |
| 生产路径入口 | `.claude/skills/compile-context/SKILL.md` |
| CLI 入口 | `python app.py build-permission-pack` / `python app.py retrieve-assets` / `python app.py compile-context` |
| 主实现脚本 | `scripts/compile_context.py` |
| 相关脚本 | `scripts/build_permission_pack.py`、`scripts/retrieve_assets.py`、`scripts/bridge/compiled_pack.py` |
| 相关 agent | `.claude/agents/canon-librarian.md` |
| 字段级 contract 参考 | `scripts/stage_schema_registry.py` |
| 目录级 contract 参考 | `scripts/stage_schema_registry_v2.py` |
| 相关审计 | `scripts/audit_claude_code_setup.py` |

## 1. 模块定位

`compile-context` 是 Novel Engine v2.0.0 中负责“章节上下文编译”的 skill。它把 `scene-room` 产出的权限源文件与 query，同 effective views、章节归档和 DNA 摘要压成 published compiled packs，供 `export-prompt-pack` 与 `draft-chapter` 消费。

这个模块本质上完成三件事：

1. 把 `context_permission_source.json` 封装成正式 `permission_pack.json`
2. 按 canonical query 从 effective views 与最近归档中召回最小相关集，生成 `retrieval_bundle.json`
3. 编译 writer-facing `context_pack.json` 与 audit-facing `context_audit_pack.json`

## 2. 架构定位

### 2.1 所在层级

`compile-context` 位于“场景合同层”和“正文生产层”之间，位置如下：

1. 上游：`scene_beats.json`、`context_permission_source.json`、`context_query.json`
2. 上游视图：`published/effective_views/story_view.json`、`progression_view.json`、`character_view.json`、`world_view.json`、`thread_view.json`
3. 辅助输入：`assets/chapter_archive/*.md`、`source_assets/dna/*.json`
4. 同层辅助：`canon-librarian`
5. 编译链脚本：`build_permission_pack.py`、`retrieve_assets.py`、`compile_context.py`
6. bridge 登记层：`scripts/bridge/compiled_pack.py`
7. 下游消费者：`export-prompt-pack`、`draft-chapter`、`prompt_trace`

### 2.2 架构图

```mermaid
flowchart TD
    A[chapters/chXXX/scene_beats.json] --> B[compile-context skill]
    A2[chapters/chXXX/context_permission_source.json] --> B
    A3[chapters/chXXX/context_query.json] --> B
    A4[published/effective_views/*.json] --> B
    A5[assets/chapter_archive/*.md] --> B
    A6[source_assets/dna/*.json] --> B
    B --> C[canon-librarian]
    C --> D[python app.py build-permission-pack]
    C --> E[python app.py retrieve-assets]
    D --> F[published/compiled/chapters/chXXX/permission_pack.json]
    E --> G[published/compiled/chapters/chXXX/retrieval_bundle.json]
    F --> H[python app.py compile-context]
    G --> H
    H --> I[context_pack.json]
    H --> J[context_audit_pack.json]
    H --> K[compiled_pack_manifest.json]
    I --> L[export-prompt-pack]
    I --> M[draft-chapter]
    J --> N[audit / regressions]
```

### 2.3 设计边界

`compile-context` 不负责以下事项：

1. 不把 hidden canon 无界扩读进 writer-facing pack
2. 不把 legacy `compiled/current_*.json` 作为主 contract
3. 不把完整 `style_dna`、`prose_constraints`、原始分析资产内联到 writer-facing pack
4. 不跳过 `permission_pack` 与 `retrieval_bundle` 直接拼 `context_pack`
5. 不把 `compiled_pack_manifest.partial` 错当成上下文编译失败

## 3. 入口与调用链

### 3.1 Skill 入口

| 层级 | 文件 | 作用 |
| --- | --- | --- |
| skill | `.claude/skills/compile-context/SKILL.md` | 定义安全链：`build-permission-pack -> retrieve-assets -> compile-context` |
| 总契约 | `CLAUDE.md` | 定义 `/compile-context` 的输入、输出与 consumer 边界 |
| 子代理 | `.claude/agents/canon-librarian.md` | 负责最小相关集召回与边界说明 |

### 3.2 CLI 入口

| 命令 | 位置 | 作用 |
| --- | --- | --- |
| `python app.py ensure-prereq <project_id> context_compile --chapter-id <chapter_id>` | `app.py` | 检查上下文编译前置 |
| `python app.py build-permission-pack <project_id> --chapter-id <chapter_id>` | `app.py -> handle_build_permission_pack(...)` | 生成正式章节权限包 |
| `python app.py retrieve-assets <project_id> --chapter-id <chapter_id>` | `app.py -> handle_retrieve_assets(...)` | 生成 retrieval bundle |
| `python app.py compile-context <project_id> --chapter-id <chapter_id>` | `app.py -> handle_compile_context(...)` | 编译 writer/audit context packs |

### 3.3 Python 主调用链

| 顺序 | 函数/脚本 | 作用 |
| --- | --- | --- |
| 1 | `scripts/build_permission_pack.py::build_permission_pack(...)` | 把 `context_permission_source.json` 封装成 `permission_pack.json` |
| 2 | `scripts/retrieve_assets.py::retrieve_assets(...)` | 从 effective views 与最近归档中召回最小相关集 |
| 3 | `app.py::handle_compile_context(args)` | 把 CLI 参数转给 `compile_context(...)` |
| 4 | `scripts/compile_context.py::compile_context(...)` | 读取 story/progression/recent summary/scene beats，生成 context packs |
| 5 | `scripts/compile_context.py::_load_permission_pack(...)` | 优先读取 published compiled permission pack，兼容 fallback 到 legacy mirror 或 source |
| 6 | `scripts/compile_context.py::_build_voice_constraints(...)` | 从 story view 与 DNA 摘要压缩 writer-facing prose 约束 |
| 7 | `scripts/compile_context.py::_payload_boundary(...)` | 生成 writer/audit 分层边界说明 |
| 8 | `scripts/bridge/compiled_pack.py::register_compiled_artifact(...)` | 更新 `compiled_pack_manifest.json`、freshness、readiness |
| 9 | `scripts/common.py::update_workflow_stage(...)` | 推进 workflow 到 `trial_draft` |

## 4. 调用脚本与参数规范

### 4.1 Skill 参数

| 参数 | 类型 | 必填 | 含义 |
| --- | --- | --- | --- |
| `$0` | `project_id` | 是 | 项目目录名 |
| `$1` | `chapter_id` | 否 | 目标章节 id，默认 `ch001` |

### 4.2 `build-permission-pack` / `retrieve-assets` / `compile-context` CLI 参数

| 命令 | 参数 | 类型 | 必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- | --- |
| `build-permission-pack` | `project_id` | `str` | 是 | 无 | 项目目录名 |
| `build-permission-pack` | `--chapter-id` | `str` | 否 | `ch001` | 目标章节 id |
| `retrieve-assets` | `project_id` | `str` | 是 | 无 | 项目目录名 |
| `retrieve-assets` | `--chapter-id` | `str` | 否 | `ch001` | 目标章节 id |
| `compile-context` | `project_id` | `str` | 是 | 无 | 项目目录名 |
| `compile-context` | `--chapter-id` | `str` | 否 | `ch001` | 目标章节 id |

对应函数签名：

```python
def build_permission_pack(project_id: str, chapter_id: str = "ch001") -> dict[str, Any]
def retrieve_assets(project_id: str, chapter_id: str = "ch001") -> dict[str, Any]
def compile_context(project_id: str, chapter_id: str = "ch001") -> dict[str, Any]
```

### 4.3 相关校验命令

```powershell
python app.py ensure-prereq <project_id> context_compile --chapter-id <chapter_id>
python app.py build-permission-pack <project_id> --chapter-id <chapter_id>
python app.py retrieve-assets <project_id> --chapter-id <chapter_id>
python app.py compile-context <project_id> --chapter-id <chapter_id>
python app.py validate-stage-schemas <project_id> --chapter-id <chapter_id>
python app.py run-v200-focused-regressions
python app.py run-v200-acceptance-test
```

## 5. 输入输出文件

### 5.1 输入文件

| 路径 | 来源 | 用途 |
| --- | --- | --- |
| `chapters/<chapter_id>/scene_beats.json` | `scene-room` confirm | 提供正文场景合同 |
| `chapters/<chapter_id>/context_permission_source.json` | `scene-room` confirm | 提供权限源文件 |
| `chapters/<chapter_id>/context_query.json` | `scene-room` confirm | 提供 canonical 检索查询 |
| `published/effective_views/story_view.json` | `story-room` bridge | 提供 story core 摘要与 voice constraints |
| `published/effective_views/progression_view.json` | `story-room` bridge | 提供 arc summary |
| `published/effective_views/character_view.json` | `story-room` bridge | 提供角色公开相关集来源 |
| `published/effective_views/world_view.json` | `story-room` bridge | 提供世界信息相关集来源 |
| `published/effective_views/thread_view.json` | `story-room` bridge | 提供 open hooks 相关集来源 |
| `assets/chapter_archive/*.md` | `update-canon` | 提供最近章节摘要 |
| `source_assets/dna/style_dna.json` | `build-dna` | 提供风格 DNA 摘要 |
| `source_assets/dna/prose_constraints.json` | `build-dna` | 提供 prose 约束 |
| `source_assets/dna/banned_patterns.json` | `build-dna` | 提供 writer-facing 禁用模式 |

### 5.2 正式输出文件

| 路径 | 生成时机 | 说明 |
| --- | --- | --- |
| `published/compiled/chapters/<chapter_id>/permission_pack.json` | `build-permission-pack` 后 | 正式章节权限包 |
| `published/compiled/chapters/<chapter_id>/retrieval_bundle.json` | `retrieve-assets` 后 | 正式检索结果 |
| `published/compiled/chapters/<chapter_id>/context_pack.json` | `compile-context` 后 | writer-facing 上下文包 |
| `published/compiled/chapters/<chapter_id>/context_pack.md` | `compile-context` 后 | writer-facing Markdown 渲染 |
| `published/compiled/chapters/<chapter_id>/context_audit_pack.json` | `compile-context` 后 | audit-facing 上下文包 |
| `published/compiled/chapters/<chapter_id>/context_audit_pack.md` | `compile-context` 后 | audit-facing Markdown 渲染 |
| `published/compiled/chapters/<chapter_id>/compiled_pack_manifest.json` | 每个 compiled artifact 注册后 | 编译产物总清单 |
| `compiled/current_permission_pack.json` | `build-permission-pack` 后 | 兼容 mirror，不是主 contract |
| `compiled/current_context_pack.json` | `compile-context` 后 | 兼容 mirror，不是主 contract |
| `compiled/current_context_audit_pack.json` | `compile-context` 后 | 兼容 mirror，不是主 contract |
| `workflow/progress.json` | `compile-context` 后 | workflow 推进到 `trial_draft` |
| `workflow/current_stage.json` | `compile-context` 后 | 当前阶段状态与推荐下一步 |
| `workflow/view_readiness_report.json` | 每次 artifact 注册后 | compiled pack readiness 摘要 |

## 6. 核心数据结构

### 6.1 `permission_pack.json`

`build_permission_pack(...)` 会在 `context_permission_source.json` 外包一层 compiled pack 元数据。最低关注字段：

| 字段 | 说明 |
| --- | --- |
| `schema_version` | v2 schema 版本 |
| `chapter_id` | 章节 id |
| `stage_id` | 固定为 `context_compile` |
| `stage_name` | 阶段名 |
| `status` | 当前状态，正常为 `ready` |
| `generated_at` | 生成时间 |
| `source_path` | 原始权限源文件路径 |
| `compiled_pack_root` | 章节 compiled pack 目录 |
| `max_reveal_level` | 当前章最大 reveal level |
| `thread_permissions` | 线程权限列表 |
| `character_knowledge_limits` | 角色认知边界 |
| `forbidden_topics` | 禁止话题 |

### 6.2 `retrieval_bundle.json`

`retrieve_assets.py` 会输出 canonical 检索结果。最低关注字段：

| 字段 | 说明 |
| --- | --- |
| `schema_version` | v2 schema 版本 |
| `chapter_id` | 章节 id |
| `status` | `ready` / `degraded` / `schema_drift` |
| `relevant_characters` | 相关角色最小集合 |
| `relevant_world_info` | 相关世界信息最小集合 |
| `relevant_hooks` | 相关开放钩子最小集合 |
| `recent_archives` | 最近两章摘要 |
| `query_contract` | 标准化后的 query contract |
| `source_notes` | 每类召回项的来源说明 |
| `retrieval_health` | 检索健康度与 issues |
| `retrieval_boundary` | 最小相关集与停止边界 |
| `summary_zh` | 中文摘要 |

`retrieval_boundary.minimal_relevant_set` 的当前硬限制为：

1. 角色最多 3 个
2. 世界信息最多 2 条
3. 开放钩子最多 2 条
4. 最近章节最多 2 章

### 6.3 `context_pack.json`

`compile_context.py` 生成的 writer-facing pack 最低关注字段：

| 字段 | 说明 |
| --- | --- |
| `schema_version` | v2 schema 版本 |
| `stage_id` | 固定为 `context_compile` |
| `stage_name` | 阶段名 |
| `status` | `ready` 或 `degraded` |
| `generated_at` | 生成时间 |
| `chapter_id` | 章节 id |
| `pack_role` | 固定为 `writer` |
| `context_source_priority` | 来源优先级列表 |
| `source_notes` | 来源说明 |
| `retrieval_health` | 检索健康度 |
| `retrieval_boundary` | 停止边界 |
| `story_core` | 当前章正文消费者所需的 story core 摘要 |
| `arc_summary` | progression 摘要 |
| `recent_summary` | 最近摘要 |
| `relevant_characters` | 角色最小相关集 |
| `relevant_world_info` | 世界信息最小相关集 |
| `relevant_hooks` | 开放钩子最小相关集 |
| `scene_beats` | 当前章正式 scene beats |
| `voice_constraints` | writer-facing 语言与 prose 约束 |
| `banned_patterns` | writer-facing 禁用模式 |
| `permission_pack` | 当前章权限包 |
| `payload_boundary` | writer/audit 分层边界 |
| `summary_zh` / `summary` | 中文摘要 |

### 6.4 `context_audit_pack.json`

`context_audit_pack` 继承 `context_pack` 主体结构，但会额外包含：

| 字段 | 说明 |
| --- | --- |
| `pack_role` | 固定为 `audit` |
| `audit_assets.style_dna` | 完整 style DNA |
| `audit_assets.prose_constraints` | 完整 prose constraints |
| `audit_assets.banned_patterns` | 完整 banned patterns |
| `writer_pack_path` | 对应 writer pack 路径 |
| `audit_pack_path` | 当前 audit pack 路径 |

writer-facing pack 与 audit-facing pack 的边界由 `payload_boundary` 明示，不允许混写。

### 6.5 `payload_boundary`

`payload_boundary` 用于说明分层边界，最低关注字段：

| 字段 | 说明 |
| --- | --- |
| `writer_pack_path` | writer pack 路径 |
| `audit_pack_path` | audit pack 路径 |
| `writer_only_rule` | writer-facing pack 只保留摘要化约束和最小相关集 |
| `audit_only_summary` | 完整分析资产只保留在 audit pack |
| `audit_payload_count` | 当前 audit payload 数量 |
| `writer_pack_json_chars` | writer pack 字符数 |
| `minimal_relevant_set_complete` | 最小相关集是否满足 |

### 6.6 `compiled_pack_manifest.json`

`register_compiled_artifact(...)` 会持续更新该文件。最低关注字段：

| 字段 | 说明 |
| --- | --- |
| `schema_version` | v2 schema 版本 |
| `chapter_id` | 章节 id |
| `generated_at` | 最近一次 artifact 注册时间 |
| `dependencies` | 当前 compiled pack 依赖 |
| `artifacts` | 已注册 artifacts 字典 |
| `build_id` | 当前 compiled pack build id |
| `status` | `missing` / `partial` / `ready` |
| `consumer_ready` | 是否所有必需 compiled artifacts 均 ready |

这里有一个关键语义：`compiled_pack_manifest` 只有在 `retrieval_bundle`、`permission_pack`、`context_pack`、`prompt_pack` 全部 ready 后才会变成 `ready`。因此仅运行到 `compile-context` 时，manifest 通常仍是 `partial`，这是设计内行为，不是失败。

## 7. 模块流程

### 7.1 检索与权限准备路径

1. 运行 `ensure-prereq context_compile`。
2. skill 侧调用 `canon-librarian`，确认 query、permission source 与检索边界。
3. 执行 `build-permission-pack`，把 source 版本包装为正式 `permission_pack.json`。
4. 执行 `retrieve-assets`，按 canonical query 从 effective views 与最近章节归档中生成 `retrieval_bundle.json`。
5. `compile_context(...)` 内部会再次调用 `retrieve_assets(...)`，保证编译时读取的是最新检索结果。

### 7.2 writer/audit pack 生成路径

1. 读取 `story_view`、`progression_view`、`scene_beats` 和 recent summary。
2. 读取最新 `permission_pack` 与 `retrieval_bundle`。
3. 从 `style_dna`、`prose_constraints` 与 story voice 构建 `voice_constraints`。
4. 从 `banned_patterns.json` 抽取 writer-facing 禁用模式摘要。
5. 生成 `context_source_priority`、`source_notes`、`retrieval_boundary` 与 `payload_boundary`。
6. 写出 `context_pack.json/.md` 与 `context_audit_pack.json/.md`。
7. 同步写出 `compiled/current_context_pack*.json|md` 兼容镜像。

### 7.3 manifest 与 workflow 推进路径

1. 每个 compiled artifact 落盘后都调用 `register_compiled_artifact(...)`。
2. `compiled_pack_manifest.json`、`published/view_freshness.json` 与 `workflow/view_readiness_report.json` 会被同步刷新。
3. `compile_context(...)` 最终把 workflow 推进到 `trial_draft`。
4. 如果 `retrieval_health.passed=true`，推荐下一步为 `export-prompt-pack --mode trial` 与 `draft-chapter --mode trial`。
5. 如果 `retrieval_health.passed=false`，推荐先检查 `retrieval_health`、`payload_boundary` 或执行 `validate-stage-schemas`。

## 8. 模块内部脚本职责拆分

| 文件 | 关键函数/对象 | 职责 |
| --- | --- | --- |
| `.claude/skills/compile-context/SKILL.md` | skill contract | 定义上下文编译安全链 |
| `.claude/agents/canon-librarian.md` | retrieval agent | 定义最小相关集召回与边界说明 |
| `scripts/build_permission_pack.py` | `build_permission_pack(...)` | 生成正式章节权限包 |
| `scripts/retrieve_assets.py` | `retrieve_assets(...)` | 生成 canonical retrieval bundle |
| `scripts/compile_context.py` | `compile_context(...)` | 生成 writer/audit context packs |
| `scripts/compile_context.py` | `_build_voice_constraints(...)` | 压缩 prose 与风格约束 |
| `scripts/compile_context.py` | `_payload_boundary(...)` | 明确 writer/audit 分层边界 |
| `scripts/bridge/compiled_pack.py` | `register_compiled_artifact(...)` | 管理 manifest、freshness、readiness |
| `scripts/stage_schema_registry.py` | `_validate_context_pack(...)` / `_validate_permission_pack(...)` | 字段级 contract 校验 |
| `scripts/stage_schema_registry_v2.py` | compiled pack contracts | 目录级 v2 contract 校验 |

## 9. 关键约束与失败判定

### 9.1 必须满足的约束

1. `context_query` 必须保持 canonical shape，不能引入 richer but non-canonical 字段。
2. writer-facing pack 必须显式写出 `context_source_priority`、`source_notes`、`retrieval_boundary`、`payload_boundary`。
3. writer-facing `voice_constraints` 与 `banned_patterns` 不得内联完整分析原文。
4. hidden 信息只能停留在 permission/audit 边界，不能直接进入 writer pack。
5. published/compiled 目录是主 contract，`compiled/current_*.json` 只是兼容 mirror。
6. `compiled_pack_manifest.partial` 在 `prompt_pack` 未生成前是正常状态。

### 9.2 常见失败点

| 失败点 | 表现 | 处理方式 |
| --- | --- | --- |
| query schema drift | `retrieval_bundle.status=schema_drift` | 回到 `scene-room` 或 producer 修正 canonical query |
| 检索边界过宽 | `retrieval_health` 告警、context pack 变肥 | 检查最小相关集与 stop boundary |
| writer pack 混入 audit 内容 | `validate_context_pack` 失败 | 把完整分析资产留在 `context_audit_pack` |
| 误把 legacy mirror 当主状态层 | 后续 consumer 读到旧数据 | 优先读取 `published/compiled/chapters/<chapter_id>/` |
| 把 manifest partial 当失败 | 误判上下文编译链未完成 | 结合 `prompt_pack` 是否已注册一起看 |

## 10. 校验、审计与回归

### 10.1 审计面

`audit_claude_code_setup.py` 会重点检查：

1. 是否声明 `python app.py build-permission-pack`
2. 是否声明 `python app.py retrieve-assets`
3. 是否声明 `python app.py compile-context`
4. 是否声明 `permission_pack.json`、`retrieval_bundle.json`、`context_pack.json`
5. 是否声明 `canon-librarian` 子代理
6. 是否仍错误把 legacy mirror 当主 contract

### 10.2 回归面

```powershell
python app.py ensure-prereq <project_id> context_compile --chapter-id <chapter_id>
python app.py build-permission-pack <project_id> --chapter-id <chapter_id>
python app.py retrieve-assets <project_id> --chapter-id <chapter_id>
python app.py compile-context <project_id> --chapter-id <chapter_id>
python app.py validate-stage-schemas <project_id> --chapter-id <chapter_id>
python app.py run-v200-focused-regressions
python app.py run-v200-acceptance-test
```

### 10.3 重点观察项

1. `permission_pack.json.source_path` 与 `compiled_pack_root`
2. `retrieval_bundle.json.status`、`retrieval_health`、`retrieval_boundary`
3. `context_pack.json.payload_boundary` 与 `context_source_priority`
4. `context_audit_pack.json.audit_assets` 是否只出现在 audit 层
5. `compiled_pack_manifest.json.status/consumer_ready`
6. workflow 是否推进到 `trial_draft`

## 11. 对下游模块的影响

| 下游模块 | 依赖点 | 影响 |
| --- | --- | --- |
| `export-prompt-pack` | `context_pack.json` | 决定 prompt pack 的正文输入边界 |
| `draft-chapter` | `context_pack.json` | 决定正文 consumer 的实际素材与禁止项 |
| `prompt_trace` | compiled packs 与 retrieval health | 决定上下文编译链的可观测性 |
| `validate-stage-schemas` | current/published compiled packs | 决定 contract 是否被视为 ready |
| `run-v200-*` 回归/验收 | canonical retrieval + payload boundary | 决定 context compile 是否作为正式通过链路 |