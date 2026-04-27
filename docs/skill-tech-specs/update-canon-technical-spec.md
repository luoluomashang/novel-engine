# update-canon 技术文档

## 0. 文档元信息

| 字段 | 内容 |
| --- | --- |
| skill 名称 | `update-canon` |
| 文档类型 | skill 级技术文档 |
| 所属阶段 | `canon_update` |
| 生产路径入口 | `.claude/skills/update-canon/SKILL.md` |
| CLI 入口 | `python app.py update-canon` |
| 主实现脚本 | `scripts/update_canon.py` |
| 相关 bridge | `scripts/bridge/rebuild_published_views.py` |
| 目录级 contract 参考 | `scripts/stage_schema_registry_v2.py` |
| 相关审计 | `scripts/audit_claude_code_setup.py` |
| 相关阶段衔接 | `finalize-chapter`、`chapter-room` |

## 1. 模块定位

`update-canon` 是 Novel Engine v2.0.0 中负责“回写真相层”的 skill。它不直接从正文猜状态，而是把 `final.md`、`runtime_facts/chapter_deltas/<chapter_id>.json` 和 `view_change_evidence/<chapter_id>.json` 作为唯一正式输入，完成以下动作：

1. 归档已定稿章节
2. 更新最近摘要
3. 重建 published base/effective views
4. 写出 runtime apply report
5. 推进 workflow 回到下一章 `chapter_planning`
6. 生成下一章的 `seed_only` 骨架

## 2. 架构定位

### 2.1 所在层级

`update-canon` 位于“章节定稿结果层”和“下一章规划入口”之间，位置如下：

1. 上游：`chapters/<chapter_id>/final.md`
2. 上游事实层：`runtime_facts/chapter_deltas/<chapter_id>.json`、`runtime_facts/view_change_evidence/<chapter_id>.json`
3. 正式 materializer：`scripts/update_canon.py`
4. bridge 层：`scripts/bridge/rebuild_published_views.py`
5. 控制平面：`workflow/progress.json`、`workflow/current_stage.json`
6. 下游消费者：下一章 `chapter-room`、`scene-room`、生产验收链路

### 2.2 架构图

```mermaid
flowchart TD
    A[chapters/chXXX/final.md] --> B[update-canon skill]
    A2[runtime_facts/chapter_deltas/chXXX.json] --> B
    A3[runtime_facts/view_change_evidence/chXXX.json] --> B
    B --> C[python app.py update-canon]
    C --> D[assets/chapter_archive/chXXX.md]
    C --> E[logs/recent_summary.md]
    C --> F[runtime_facts/apply_reports/chXXX.json]
    C --> G[rebuild_published_views]
    G --> H[published/base_views/*.json]
    G --> I[published/effective_views/*.json]
    C --> J[workflow/progress.json]
    C --> K[workflow/current_stage.json]
    C --> L[chapters/chYYY/chapter_goal.json]
    C --> M[chapters/chYYY/chapter_outline.json]
    C --> N[chapters/chYYY/scene_beats.json]
```

### 2.3 设计边界

`update-canon` 不负责以下事项：

1. 不绕过 `chapter_deltas` 和 `view_change_evidence` 直接扫 `final.md` 推断状态
2. 不把 legacy canon 文件当主状态层
3. 不把下一章 seed skeleton 当成正式完成的章节规划或场景规划
4. 不跳过 published views rebuild 直接手改 effective views
5. 不在 evidence 缺失时伪造“已完全应用”的结论

## 3. 入口与调用链

### 3.1 Skill 入口

| 层级 | 文件 | 作用 |
| --- | --- | --- |
| skill | `.claude/skills/update-canon/SKILL.md` | 定义 runtime facts 驱动的回写流程 |
| 总契约 | `CLAUDE.md` | 规定 `/update-canon` 的正式输入与下一章衔接边界 |

### 3.2 CLI 入口

| 命令 | 位置 | 作用 |
| --- | --- | --- |
| `python app.py ensure-prereq <project_id> canon_update --chapter-id <chapter_id>` | `app.py` | 检查回写真相层前置 |
| `python app.py update-canon <project_id> --chapter-id <chapter_id>` | `app.py -> handle_update_canon(...)` | 执行 runtime facts 回写与视图重建 |

### 3.3 Python 主调用链

| 顺序 | 函数/脚本 | 作用 |
| --- | --- | --- |
| 1 | `app.py::handle_update_canon(args)` | 把 CLI 参数转给 `update_canon(...)` |
| 2 | `scripts/update_canon.py::update_canon(...)` | 校验正式输入三件套是否存在 |
| 3 | `scripts/update_canon.py::_archive_final_chapter(...)` | 归档 `final.md` 到 `assets/chapter_archive/` |
| 4 | `scripts/update_canon.py::_update_recent_summary(...)` | 把 `summary_for_next_chapter` 写入 `logs/recent_summary.md` |
| 5 | `scripts/bridge/rebuild_published_views.py::rebuild_published_views(...)` | 重建 base/effective views 与 readiness |
| 6 | `scripts/update_canon.py::_write_apply_report(...)` | 写出 runtime apply report |
| 7 | `scripts/update_canon.py::_update_workflow(...)` | 把 workflow 推进回 `chapter_planning` |
| 8 | `scripts/update_canon.py::_prepare_next_chapter(...)` | 生成下一章 `seed_only` 骨架 |

## 4. 调用脚本与参数规范

### 4.1 Skill 参数

| 参数 | 类型 | 必填 | 含义 |
| --- | --- | --- | --- |
| `$0` | `project_id` | 是 | 项目目录名 |
| `$1` | `chapter_id` | 否 | 目标章节 id，默认 `ch001` |

### 4.2 `update-canon` CLI 参数

| 参数 | 类型 | 必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `project_id` | `str` | 是 | 无 | 项目目录名 |
| `--chapter-id` | `str` | 否 | `ch001` | 需要回写的章节 id |

对应函数签名：

```python
def update_canon(
    project_id: str,
    chapter_id: str = "ch001",
) -> dict[str, Any]
```

返回结构（摘要）：

```json
{
  "project_id": "demo_project",
  "chapter_id": "ch001",
  "summary": "已完成 ch001 的 runtime facts 应用..."
}
```

### 4.3 相关校验命令

```powershell
python app.py ensure-prereq <project_id> canon_update --chapter-id <chapter_id>
python app.py update-canon <project_id> --chapter-id <chapter_id>
python app.py validate-stage-schemas <project_id> --chapter-id <chapter_id>
python app.py run-v200-focused-regressions
python app.py run-v200-acceptance-test
python app.py run-v200-production-acceptance --project-id <project_id>
```

## 5. 输入输出文件

### 5.1 输入文件

| 路径 | 来源 | 用途 |
| --- | --- | --- |
| `chapters/<chapter_id>/final.md` | `finalize-chapter` | 归档定稿正文 |
| `runtime_facts/chapter_deltas/<chapter_id>.json` | `finalize-chapter` / runtime facts 层 | 提供正式事实变化、下一章摘要和种子输入 |
| `runtime_facts/view_change_evidence/<chapter_id>.json` | `finalize-chapter` / runtime facts 层 | 提供视图变更证据 |
| `source_assets/story_setup/story_core_asset.json` | 既有 story setup 正式资产 | 为下一章骨架提供主线 promise 输入 |
| `published/effective_views/thread_view.json` | 当前 published views | 为下一章骨架选择 open hook |

### 5.2 正式输出文件

| 路径 | 生成时机 | 说明 |
| --- | --- | --- |
| `assets/chapter_archive/<chapter_id>.md` | update-canon 执行中 | 当前章归档正文 |
| `logs/recent_summary.md` | update-canon 执行中 | 下一章最近摘要 |
| `runtime_facts/apply_reports/<chapter_id>.json` | views rebuild 后 | runtime facts 应用报告 |
| `published/base_views/*.json` | rebuild 后 | 重建后的 base views |
| `published/effective_views/*.json` | rebuild 后 | 重建后的 effective views |
| `published/published_view_registry.json` | rebuild 后 | view registry |
| `published/view_freshness.json` | rebuild 后 | freshness 状态 |
| `published/build_reports/latest_view_build_report.json` | rebuild 后 | 最近一次 view build 报告 |
| `workflow/view_readiness_report.json` | rebuild 后 | readiness 报告 |
| `workflow/progress.json` | update-canon 执行中 | workflow 返回 `chapter_planning` |
| `workflow/current_stage.json` | update-canon 执行中 | 当前阶段与推荐下一步 |
| `chapters/<next_chapter_id>/chapter_goal.json` | update-canon 执行末尾 | 下一章最小骨架 |
| `chapters/<next_chapter_id>/chapter_outline.json` | update-canon 执行末尾 | 下一章最小章纲骨架 |
| `chapters/<next_chapter_id>/scene_beats.json` | update-canon 执行末尾 | 下一章最小 scene skeleton |

## 6. 核心数据结构

### 6.1 `chapter_deltas/<chapter_id>.json`

`update_canon.py` 直接消费的最低关注字段：

| 字段 | 说明 |
| --- | --- |
| `schema_version` | v2 schema 版本 |
| `chapter_id` | 章节 id |
| `facts` | 当前章事实列表 |
| `summary_for_next_chapter` | 最近摘要与下一章任务来源 |
| `relationship_changes` / `relation_changes` | 下一章关系状态来源 |
| `new_world_info` | 下一章信息释放 seed 来源 |
| `new_hooks` | 下一章 hook seed 来源 |
| `status` | runtime facts 状态 |

### 6.2 `view_change_evidence/<chapter_id>.json`

该文件的最低关注字段：

| 字段 | 说明 |
| --- | --- |
| `schema_version` | v2 schema 版本 |
| `chapter_id` | 章节 id |
| `evidence` | 视图变更证据列表 |
| `status` | evidence 状态 |

### 6.3 `apply_reports/<chapter_id>.json`

`_write_apply_report(...)` 生成的最低关注字段：

| 字段 | 说明 |
| --- | --- |
| `schema_version` | v2 schema 版本 |
| `chapter_id` | 章节 id |
| `applied` | 已应用 fact id 列表 |
| `rejected` | 被拒绝 fact id 列表 |
| `conflicted` | 冲突 fact id 列表 |
| `status` | `ready` 或 `partial` |
| `build_id` | 本次 rebuild 的 view build id |
| `summary_zh` | 中文摘要 |

当前实现的一个硬语义是：如果存在 `fact_ids` 但 `evidence` 为空，则 `status=partial`，`rejected` 会退化为全部 `fact_ids`。

### 6.4 workflow 写回结构

`_update_workflow(...)` 会同时写 `workflow/progress.json` 和 `workflow/current_stage.json`，关键字段包括：

| 文件 | 字段 | 说明 |
| --- | --- | --- |
| `workflow/progress.json` | `current_stage_id` | 固定切回 `chapter_planning` |
| `workflow/progress.json` | `current_stage_name` | 固定为 `章节规划` |
| `workflow/progress.json` | `last_completed_chapter` | 当前已完成章节 |
| `workflow/progress.json` | `chapter_count` | 已完成章节数上界 |
| `workflow/progress.json` | `completed_stages` | 补入 `canon_update` |
| `workflow/current_stage.json` | `status` | 固定为 `ready` |
| `workflow/current_stage.json` | `recommended_next` | 固定为 `chapter-room`、`scene-room` |
| `workflow/current_stage.json` | `summary` | 下一步进入下一章规划的摘要 |

### 6.5 下一章 `seed_only` 骨架

`_prepare_next_chapter(...)` 会生成三份最小骨架，且全部带 `seed_only=true`：

| 文件 | 关键字段 | 说明 |
| --- | --- | --- |
| `chapter_goal.json` | `plot_progress`、`relationship_progress`、`information_release`、`story_promise_inputs`、`seed_only` | 下一章最小目标合同 |
| `chapter_outline.json` | `outline`、`contract_validation.seed_only`、`issues`、`seed_only` | 下一章最小章纲骨架 |
| `scene_beats.json` | `beats[0].goal_hint/conflict_hint/information_hint`、`seed_only` | 下一章最小 scene seed |

这些文件的设计目的不是替代 `chapter-room` / `scene-room`，而是保证链路可以无损恢复到下一章正式规划。

### 6.6 rebuild 的副作用

`rebuild_published_views(...)` 不仅会刷新 base/effective views，还会：

1. 重写 `published/published_view_registry.json`
2. 重写 `published/view_freshness.json`
3. 重写 `workflow/view_readiness_report.json`
4. 把各章节 compiled pack freshness 重新标记为 `missing`

这意味着 canon update 之后，后续章节如果要继续写作，需要重新走 compiled pack 链，而不能把旧 compiled context 当成最新真相层。

## 7. 模块流程

### 7.1 前置校验路径

1. 运行 `ensure-prereq canon_update`。
2. 校验 `final.md`、`chapter_delta`、`view_change_evidence` 是否都存在。
3. 任一输入缺失都会直接抛出 `FileNotFoundError`，不做降级推断。

### 7.2 runtime facts 应用路径

1. 把 `final.md` 归档到 `assets/chapter_archive/<chapter_id>.md`。
2. 用 `delta.summary_for_next_chapter` 更新 `logs/recent_summary.md`。
3. 调用 `rebuild_published_views(project_id)` 重建 base/effective views。
4. 根据 `delta.facts` 与 `evidence` 写出 `runtime_facts/apply_reports/<chapter_id>.json`。

### 7.3 workflow 回退与下一章衔接路径

1. workflow 切回 `chapter_planning`。
2. `last_completed_chapter` 与 `chapter_count` 被同步更新。
3. 自动创建下一章目录结构。
4. 生成下一章 `chapter_goal`、`chapter_outline`、`scene_beats` 的 `seed_only` 骨架。
5. 推荐下一步固定为 `chapter-room` 和 `scene-room`，而不是直接进入正文链。

## 8. 模块内部脚本职责拆分

| 文件 | 关键函数/对象 | 职责 |
| --- | --- | --- |
| `.claude/skills/update-canon/SKILL.md` | skill contract | 定义 runtime facts 驱动的回写流程 |
| `scripts/update_canon.py` | `update_canon(...)` | 协调整个 canon update 链 |
| `scripts/update_canon.py` | `_archive_final_chapter(...)` | 归档 final 正文 |
| `scripts/update_canon.py` | `_update_recent_summary(...)` | 更新最近摘要 |
| `scripts/update_canon.py` | `_write_apply_report(...)` | 写 runtime apply report |
| `scripts/update_canon.py` | `_update_workflow(...)` | workflow 切回章节规划 |
| `scripts/update_canon.py` | `_prepare_next_chapter(...)` | 生成下一章 seed skeleton |
| `scripts/bridge/rebuild_published_views.py` | `rebuild_published_views(...)` | 重建 views、freshness、readiness |
| `scripts/stage_schema_registry_v2.py` | runtime_facts / published_views contracts | 目录级 v2 contract 校验 |

## 9. 关键约束与失败判定

### 9.1 必须满足的约束

1. `final.md`、`chapter_delta`、`view_change_evidence` 三者缺一不可。
2. 不允许跳过 runtime facts 和 evidence，直接根据正文推断回写状态。
3. `apply_report.status=ready` 必须建立在 evidence 存在或没有 fact ids 的前提上。
4. 下一章骨架必须显式带 `seed_only=true`，不能伪装成已完成规划。
5. views rebuild 后，旧 compiled packs 不能继续被视为最新真相层消费结果。
6. workflow 回退后，下一章仍需要重新走正式 `chapter-room -> scene-room -> compile-context` 链。

### 9.2 常见失败点

| 失败点 | 表现 | 处理方式 |
| --- | --- | --- |
| 缺少 delta 或 evidence | `update-canon` 直接失败 | 回到上游 `finalize-chapter` 或 runtime facts 产出链补齐 |
| 误把正文当主状态源 | 回写结果无出处、不可审计 | 只认 delta + evidence 组合 |
| apply report 被误判为全量成功 | `status` 与 evidence 不一致 | 检查 `applied/rejected/status` 的组合 |
| 下一章骨架被误当成完成规划 | `ensure-prereq` 误放行后续阶段 | 保持 `seed_only=true`，并回到 `chapter-room` 正式确认 |
| canon update 后继续复用旧 context pack | 正文消费层与最新 effective views 脱节 | 重新执行 compiled pack 链 |

## 10. 校验、审计与回归

### 10.1 审计面

`audit_claude_code_setup.py` 会重点检查：

1. 是否声明 `python app.py update-canon`
2. 是否声明 `runtime_facts/chapter_deltas/<chapter_id>.json`
3. 是否声明 `runtime_facts/view_change_evidence/<chapter_id>.json`
4. 是否声明 `runtime_facts/apply_reports/<chapter_id>.json`
5. 是否仍错误引用 legacy canon 文件作为主状态层

### 10.2 回归面

```powershell
python app.py ensure-prereq <project_id> canon_update --chapter-id <chapter_id>
python app.py update-canon <project_id> --chapter-id <chapter_id>
python app.py validate-stage-schemas <project_id> --chapter-id <chapter_id>
python app.py run-v200-focused-regressions
python app.py run-v200-acceptance-test
python app.py run-v200-production-acceptance --project-id <project_id>
```

### 10.3 重点观察项

1. `runtime_facts/apply_reports/<chapter_id>.json.status`、`applied`、`rejected`
2. `logs/recent_summary.md` 是否和 `summary_for_next_chapter` 对齐
3. `assets/chapter_archive/<chapter_id>.md` 是否生成
4. `workflow/progress.json` 与 `workflow/current_stage.json` 是否切回 `chapter_planning`
5. 下一章骨架是否全部带 `seed_only=true`
6. `published/view_freshness.json` 与 `workflow/view_readiness_report.json` 是否已刷新

## 11. 对下游模块的影响

| 下游模块 | 依赖点 | 影响 |
| --- | --- | --- |
| `chapter-room` | `logs/recent_summary.md`、更新后的 effective views | 决定下一章目标与 brief 吸收起点 |
| `scene-room` | 下一章 `seed_only` 骨架 | 提供可恢复的最小规划起点 |
| `compile-context` | rebuild 后的 effective views | 后续必须基于新真相层重新编译上下文 |
| `run-v200-production-acceptance` | apply report + view rebuild + next skeleton | 决定生产链是否被视为完整闭环 |
| `validate-stage-schemas` | runtime_facts / published_views contracts | 决定回写真相层是否符合 v2 contract |