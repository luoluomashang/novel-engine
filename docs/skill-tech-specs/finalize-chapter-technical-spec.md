# finalize-chapter 技术文档

## 0. 文档元信息

| 字段 | 内容 |
| --- | --- |
| skill 名称 | `finalize-chapter` |
| 文档类型 | skill 级技术文档 |
| 所属阶段 | `chapter_finalize` |
| 生产路径入口 | `.claude/skills/finalize-chapter/SKILL.md` |
| CLI 入口 | `python app.py finalize-chapter` |
| 主实现脚本 | `scripts/finalize_chapter.py` |
| 相关结果消费者 | `scripts/result_consumers/runtime_fact_writer.py`、`scripts/result_consumers/view_change_evidence.py` |
| 目录级 contract 参考 | `scripts/stage_schema_registry_v2.py` |
| 当前实现形态 | Claude Code 生产路径优先由主线程直接写 final 与 runtime facts；CLI 脚本主要用于回归和测试 |
| 相关审计 | `scripts/audit_claude_code_setup.py` |

## 1. 模块定位

`finalize-chapter` 是 Novel Engine v2.0.0 中负责“章节定稿”的 skill。它只在审阅通过后把 `draft.md` 整理成 `final.md`，并同步生成本章的 runtime facts 与 view change evidence，为后续 `update-canon` 提供唯一正式输入。

该模块的核心不是“复制 draft 成 final”，而是：

1. 先做最终 gate 检查
2. 对正文做最后一轮去重、收尾增强和 meta leak 防护
3. 生成 `chapter_delta`、`view_change_evidence` 和 `finalize_report`
4. 把 workflow 推进到 `canon_update`

## 2. 架构定位

### 2.1 所在层级

`finalize-chapter` 位于“章节审阅/重写层”和“runtime facts 回写层”之间，其上下游如下：

1. 上游：`draft.md`、`review_report.json`、`review_annotations.json`
2. 上游消费视图：`published/effective_views/thread_view.json`、`character_view.json`、`relationship_view.json`
3. CLI 实现：`scripts/finalize_chapter.py`
4. 结果消费者：`write_runtime_fact_bundle(...)`、`build_view_change_evidence(...)`
5. 正式结果层：`final.md`、`runtime_facts/chapter_deltas/*.json`、`view_change_evidence/*.json`、`finalize_report.json`
6. 下游消费者：`update-canon`

### 2.2 架构图

```mermaid
flowchart TD
    A[chapters/chXXX/draft.md] --> B[finalize-chapter skill]
    A2[chapters/chXXX/review_report.json] --> B
    A3[chapters/chXXX/review_annotations.json] --> B
    A4[published/effective_views/*.json] --> B
    B --> C[主线程定稿写作]
    B --> D[python app.py finalize-chapter]
    C --> E[final.md]
    D --> E
    E --> F[chapter_delta.json]
    E --> G[view_change_evidence.json]
    F --> H[runtime_fact_writer]
    G --> I[finalize_report.json]
    I --> J[workflow -> canon_update]
    J --> K[update-canon]
```

### 2.3 设计边界

`finalize-chapter` 不负责以下事项：

1. 不在 review 未通过时放行定稿
2. 不跳过 evidence 直接给出回写结论
3. 不直接应用 runtime facts 到 effective views
4. 不写无出处事实

## 3. 入口与调用链

### 3.1 Skill 入口

| 层级 | 文件 | 作用 |
| --- | --- | --- |
| skill | `.claude/skills/finalize-chapter/SKILL.md` | 定义定稿与 runtime facts 产出流程 |
| 总契约 | `CLAUDE.md` | 规定 `finalize-chapter` 之后必须走 `update-canon` |

### 3.2 CLI 入口

| 命令 | 位置 | 作用 |
| --- | --- | --- |
| `python app.py ensure-prereq <project_id> chapter_finalize --chapter-id <chapter_id>` | `app.py` | 检查定稿前置 |
| `python app.py finalize-chapter <project_id> --chapter-id <chapter_id>` | `app.py -> handle_finalize_chapter(...)` | 运行 CLI 版章节定稿 |

### 3.3 双路径调用链

#### 生产路径

1. 主线程读取 `draft.md`、`review_report.json`、`review_annotations.json` 和 effective views。
2. 直接写 `final.md`、`chapter_delta.json`、`view_change_evidence.json`、`finalize_report.json`。

#### CLI/回归路径

| 顺序 | 函数/脚本 | 作用 |
| --- | --- | --- |
| 1 | `app.py::handle_finalize_chapter(args)` | 把 CLI 参数转给 `finalize_chapter(...)` |
| 2 | `scripts/finalize_chapter.py::finalize_chapter(...)` | 执行所有 gate 检查并生成 final 结果 |
| 3 | `scripts/finalize_chapter.py::_polish_final_text(...)` | 去重、压缩和升级章末钩子 |
| 4 | `scripts/finalize_chapter.py::_build_chapter_delta(...)` | 生成事实级 chapter delta |
| 5 | `scripts/result_consumers/view_change_evidence.py::build_view_change_evidence(...)` | 生成视图变更证据 |
| 6 | `scripts/result_consumers/runtime_fact_writer.py::write_runtime_fact_bundle(...)` | 写 runtime facts 正式文件 |
| 7 | `scripts/common.py::update_workflow_stage(...)` | 推进到 `canon_update` |

## 4. 调用脚本与参数规范

### 4.1 Skill 参数

| 参数 | 类型 | 必填 | 含义 |
| --- | --- | --- | --- |
| `$0` | `project_id` | 是 | 项目目录名 |
| `$1` | `chapter_id` | 否 | 目标章节 id，默认 `ch001` |

### 4.2 `finalize-chapter` CLI 参数

| 参数 | 类型 | 必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `project_id` | `str` | 是 | 无 | 项目目录名 |
| `--chapter-id` | `str` | 否 | `ch001` | 目标章节 id |

对应函数签名：

```python
def finalize_chapter(
    project_id: str,
    chapter_id: str = "ch001",
) -> dict[str, Any]
```

### 4.3 相关校验命令

```powershell
python app.py ensure-prereq <project_id> chapter_finalize --chapter-id <chapter_id>
python app.py finalize-chapter <project_id> --chapter-id <chapter_id>
python app.py validate-stage-schemas <project_id> --chapter-id <chapter_id>
```

## 5. 输入输出文件

### 5.1 输入文件

| 路径 | 来源 | 用途 |
| --- | --- | --- |
| `chapters/<chapter_id>/draft.md` | `draft-chapter` / `rewrite-chunk` | 待定稿正文 |
| `chapters/<chapter_id>/review_report.json` | `review-chapter` | 定稿 gate 依据 |
| `chapters/<chapter_id>/review_annotations.json` | `review-chapter` | chunk 级审阅痕迹 |
| `published/effective_views/thread_view.json` | published views | 提供 open hooks |
| `published/effective_views/character_view.json` | published views | 提供角色公开状态 |
| `published/effective_views/relationship_view.json` | published views | 提供关系视图 |

### 5.2 正式输出文件

| 路径 | 生成时机 | 说明 |
| --- | --- | --- |
| `chapters/<chapter_id>/final.md` | 定稿后 | 正式章节正文 |
| `runtime_facts/chapter_deltas/<chapter_id>.json` | 定稿后 | 事实级 delta |
| `runtime_facts/view_change_evidence/<chapter_id>.json` | 定稿后 | 视图变更证据 |
| `chapters/<chapter_id>/finalize_report.json` | 定稿后 | 定稿报告 |
| `workflow/progress.json` | 完成后 | workflow 推进到 `canon_update` |
| `workflow/current_stage.json` | 完成后 | 下一步建议 `update-canon` |

## 6. 核心数据结构

### 6.1 `finalize_report.json`

最低关注字段：

| 字段 | 说明 |
| --- | --- |
| `schema_version` | v2 schema 版本 |
| `chapter_id` | 章节 id |
| `passed` | 是否定稿成功 |
| `issues` | 定稿问题列表 |
| `runtime_fact_outputs` | 本轮写出的 runtime facts 路径 |
| `summary_zh` | 中文摘要 |

### 6.2 `chapter_deltas/<chapter_id>.json`

`_build_chapter_delta(...)` 生成的最低关注字段：

| 字段 | 说明 |
| --- | --- |
| `schema_version` | v2 schema 版本 |
| `chapter_id` | 章节 id |
| `facts` | 事实列表 |
| `field_changes` | 字段级变化 |
| `new_world_info` | 本章新增公开世界信息 |
| `relation_changes` / `relationship_changes` | 关系变化 |
| `resolved_hooks` | 已解决 hook id 列表 |
| `new_hooks` | 新增 hook 列表 |
| `world_rule_updates` | 世界规则公开更新 |
| `character_state_updates` | 角色公开状态更新 |
| `summary_for_next_chapter` | 下一章摘要 |
| `summary_zh` | 中文摘要 |
| `status` | 正常为 `ready` |

### 6.3 `world_rule_updates` / `character_state_updates`

这两个子结构是 CLI 实现里最直接的公开态投影：

| 字段 | 说明 |
| --- | --- |
| `world_rule_updates[].rule` | 本章公开体现的规则或信息 |
| `world_rule_updates[].visibility` | 当前实现固定写 public 公开层 |
| `world_rule_updates[].impact` | 下一章可继续引用的影响说明 |
| `character_state_updates[].character_id` | 角色 id |
| `character_state_updates[].before` | 之前的公开状态 |
| `character_state_updates[].public_state` | 本章结束后的公开状态 |
| `character_state_updates[].updated_in` | 当前实现固定为 `chapter_delta` |

### 6.4 `view_change_evidence/<chapter_id>.json`

目录级 contract 最低要求：

| 字段 | 说明 |
| --- | --- |
| `schema_version` | v2 schema 版本 |
| `chapter_id` | 章节 id |
| `evidence` | 视图变更证据列表 |
| `status` | evidence 状态 |

## 7. 模块流程

### 7.1 gate 检查路径

1. `review_report.passed` 必须为 `true`。
2. `review_report.blocking_issue_count` 必须为 `0`。
3. `draft.md` 不能为空，且字数必须达到 `MIN_FULL_CHAPTER_CJK`。
4. draft 和 final 都不得含规划层/合同层 meta leak。

### 7.2 定稿与事实生成路径

1. 对 `draft.md` 做去重和压缩。
2. 升级章末钩子，形成更清晰的章节收尾。
3. 写出 `final.md`。
4. 从 scene beats、relations、characters、open hooks 和 final text 生成 `chapter_delta`。
5. 生成 `view_change_evidence`。
6. 通过 result consumer 写 runtime facts 正式文件。

### 7.3 workflow 交接路径

1. 生成 `finalize_report.json`。
2. workflow 推进到 `canon_update`。
3. 推荐下一步固定为 `update-canon`。

## 8. 模块内部脚本职责拆分

| 文件 | 关键函数/对象 | 职责 |
| --- | --- | --- |
| `.claude/skills/finalize-chapter/SKILL.md` | skill contract | 定义定稿与 runtime facts 产出流程 |
| `scripts/finalize_chapter.py` | `finalize_chapter(...)` | CLI 版定稿主入口 |
| `scripts/finalize_chapter.py` | `_polish_final_text(...)` | 去重、压缩和章末升级 |
| `scripts/finalize_chapter.py` | `_build_chapter_delta(...)` | 生成事实级 delta |
| `scripts/result_consumers/view_change_evidence.py` | `build_view_change_evidence(...)` | 生成 evidence |
| `scripts/result_consumers/runtime_fact_writer.py` | `write_runtime_fact_bundle(...)` | 落盘 runtime facts |

## 9. 关键约束与失败判定

### 9.1 必须满足的约束

1. review 未通过时禁止定稿。
2. 阻塞性审阅问题未清零时禁止定稿。
3. 正文长度未达最小门槛时禁止定稿。
4. 规划层/合同层泄漏未清理时禁止定稿。
5. runtime facts 必须是事实级变化，evidence 必须能回溯正文锚点。

### 9.2 常见失败点

| 失败点 | 表现 | 处理方式 |
| --- | --- | --- |
| review 未通过 | `ValueError` 直接阻断 | 先回到 `rewrite-chunk` 或 `review-chapter` |
| draft 太短 | 字数门槛未达标 | 回到正文扩写 |
| meta leak 未清除 | 定稿或归档被阻断 | 先清 planning/contract/meta 泄漏 |
| 只写 final 不写 facts/evidence | 无法进入 `update-canon` | 同步生成 delta 与 evidence |

## 10. 校验、审计与回归

### 10.1 审计面

`audit_claude_code_setup.py` 会检查 `/finalize-chapter` 是否仍声明“生产路径由主线程直接产出 final/runtime facts”，而不是把 `finalize_chapter.py` 当 Claude Code 主代写器。

### 10.2 重点观察项

1. `finalize_report.json.passed`
2. `runtime_facts/chapter_deltas/<chapter_id>.json`
3. `runtime_facts/view_change_evidence/<chapter_id>.json`
4. `workflow/current_stage.json` 是否切到 `canon_update`

## 11. 对下游模块的影响

| 下游模块 | 依赖点 | 影响 |
| --- | --- | --- |
| `update-canon` | `final.md`、`chapter_delta`、`view_change_evidence` | 决定 runtime facts 应用是否有权威输入 |
| `run-v200-production-acceptance` | final/runtime facts/evidence | 决定生产验收闭环是否成立 |
