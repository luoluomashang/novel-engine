# review-chapter 技术文档

## 0. 文档元信息

| 字段 | 内容 |
| --- | --- |
| skill 名称 | `review-chapter` |
| 文档类型 | skill 级技术文档 |
| 所属阶段 | `chapter_review` |
| 生产路径入口 | `.claude/skills/review-chapter/SKILL.md` |
| CLI 入口 | `python app.py review-chapter` |
| 主实现脚本 | `scripts/review_chapter.py` |
| 相关 agent | `.claude/agents/guard-agent.md`、`.claude/agents/annotation-agent.md` |
| 相关辅助脚本 | `scripts/validate_consistency.py`、`scripts/validate_spoiler.py`、`scripts/validate_ai_style.py`、`scripts/annotate_chunks.py` |
| 字段级 contract 参考 | `scripts/stage_schema_registry.py` |
| 目录级 contract 参考 | `scripts/stage_schema_registry_v2.py` |
| 当前实现形态 | Claude Code 生产路径优先走 `guard-agent + annotation-agent`；CLI 脚本主要用于聚合验证和回归 |

## 1. 模块定位

`review-chapter` 是 Novel Engine v2.0.0 中负责“章节审阅”的 skill。它不是改写器，也不是定稿器，而是把当前章 `draft.md` 的一致性、剧透风险、AI 风格和 chunk 级问题压成两类正式产物：

1. `review_report.json`
2. `review_annotations.json`

该模块决定当前章是可以直接进入 `finalize-chapter`，还是必须先进入 `rewrite-chunk`。

## 2. 架构定位

### 2.1 所在层级

`review-chapter` 位于“正文生成层”和“局部重写/定稿层”之间，其上下游如下：

1. 上游：`draft.md`、`logs/draft_metrics_<chapter_id>.json`
2. 上游权限边界：`published/compiled/chapters/<chapter_id>/permission_pack.json`
3. 生产子代理：`guard-agent`、`annotation-agent`
4. CLI 实现：`scripts/review_chapter.py`
5. 正式结果层：`review_report.json`、`review_annotations.json`
6. 下游消费者：`build-rewrite-plan`、`rewrite-chunk`、`finalize-chapter`

### 2.2 架构图

```mermaid
flowchart TD
    A[chapters/chXXX/draft.md] --> B[review-chapter skill]
    A2[published/compiled/chapters/chXXX/permission_pack.json] --> B
    A3[logs/draft_metrics_chXXX.json] --> B
    B --> C[guard-agent]
    B --> D[annotation-agent]
    B --> E[python app.py review-chapter]
    C --> F[review_report.json]
    D --> G[review_annotations.json]
    E --> F
    E --> G
    F --> H[finalize-chapter]
    F --> I[build-rewrite-plan]
    G --> I
```

### 2.3 设计边界

`review-chapter` 不负责以下事项：

1. 不直接修改正文
2. 不绕过 permission pack 做越权审阅
3. 不直接生成 `rewrite_plan.json`
4. 不直接决定 runtime facts 或 canon writeback

## 3. 入口与调用链

### 3.1 Skill 入口

| 层级 | 文件 | 作用 |
| --- | --- | --- |
| skill | `.claude/skills/review-chapter/SKILL.md` | 定义 guard 检查和 chunk 标注流程 |
| 总契约 | `CLAUDE.md` | 规定审阅阶段先 guard，再 annotation |
| 子代理 | `.claude/agents/guard-agent.md` | 负责一致性、剧透和 AI 风格守门 |
| 子代理 | `.claude/agents/annotation-agent.md` | 负责 chunk 切分与结构化标注 |

### 3.2 CLI 入口

| 命令 | 位置 | 作用 |
| --- | --- | --- |
| `python app.py ensure-prereq <project_id> chapter_review --chapter-id <chapter_id>` | `app.py` | 检查审阅前置 |
| `python app.py validate-consistency <project_id> --chapter-id <chapter_id>` | `app.py -> handle_validate_consistency(...)` | 一致性检查 |
| `python app.py validate-spoiler <project_id> --chapter-id <chapter_id>` | `app.py -> handle_validate_spoiler(...)` | 反剧透检查 |
| `python app.py validate-ai-style <project_id> --chapter-id <chapter_id>` | `app.py -> handle_validate_ai_style(...)` | AI 风格检查 |
| `python app.py annotate-chunks <project_id> --chapter-id <chapter_id>` | `app.py -> handle_annotate_chunks(...)` | chunk 标注辅助命令 |
| `python app.py review-chapter <project_id> --chapter-id <chapter_id>` | `app.py -> handle_review_chapter(...)` | 运行 CLI 版章节审阅总控 |

### 3.3 双路径调用链

#### 生产路径

1. skill 调用 `guard-agent` 完成守门检查并产出 `review_report.json`
2. skill 调用 `annotation-agent` 基于 draft 和 guard 结果产出 `review_annotations.json`

#### CLI/回归路径

| 顺序 | 函数/脚本 | 作用 |
| --- | --- | --- |
| 1 | `app.py::handle_review_chapter(args)` | 把 CLI 参数转给 `review_chapter(...)` |
| 2 | `scripts/review_chapter.py::review_chapter(...)` | 组织一致性、剧透、AI 风格和 chunk 标注 |
| 3 | `scripts/validate_consistency.py` | 时间线、关系、设定冲突检查 |
| 4 | `scripts/validate_spoiler.py` | 剧透与越权揭示检查 |
| 5 | `scripts/validate_ai_style.py` | 总结腔、解释腔和模板化检查 |
| 6 | `scripts/annotate_chunks.py::annotate_chunks(...)` | 生成 `review_annotations.json` |
| 7 | `scripts/review_chapter.py::_chapter_diagnostics(...)` | 生成 chunk 级和章节级诊断 |
| 8 | `scripts/common.py::update_workflow_stage(...)` | 根据通过情况推进到 `chapter_finalize` 或 `chunk_rewrite` |

## 4. 调用脚本与参数规范

### 4.1 Skill 参数

| 参数 | 类型 | 必填 | 含义 |
| --- | --- | --- | --- |
| `$0` | `project_id` | 是 | 项目目录名 |
| `$1` | `chapter_id` | 否 | 目标章节 id，默认 `ch001` |

### 4.2 `review-chapter` CLI 参数

| 参数 | 类型 | 必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `project_id` | `str` | 是 | 无 | 项目目录名 |
| `--chapter-id` | `str` | 否 | `ch001` | 目标章节 id |

对应函数签名：

```python
def review_chapter(
    project_id: str,
    chapter_id: str = "ch001",
) -> dict[str, Any]
```

### 4.3 相关校验命令

```powershell
python app.py ensure-prereq <project_id> chapter_review --chapter-id <chapter_id>
python app.py validate-consistency <project_id> --chapter-id <chapter_id>
python app.py validate-spoiler <project_id> --chapter-id <chapter_id>
python app.py validate-ai-style <project_id> --chapter-id <chapter_id>
python app.py review-chapter <project_id> --chapter-id <chapter_id>
```

## 5. 输入输出文件

### 5.1 输入文件

| 路径 | 来源 | 用途 |
| --- | --- | --- |
| `chapters/<chapter_id>/draft.md` | `draft-chapter` | 待审阅正文 |
| `published/compiled/chapters/<chapter_id>/permission_pack.json` | `build-permission-pack` | 审阅权限边界 |
| `logs/draft_metrics_<chapter_id>.json` | `draft-chapter` | 节奏与重复率指标 |

### 5.2 正式输出文件

| 路径 | 生成时机 | 说明 |
| --- | --- | --- |
| `chapters/<chapter_id>/review_report.json` | 审阅完成后 | canonical 审阅报告 |
| `logs/review_report_<chapter_id>.json` | 审阅完成后 | 日志镜像 |
| `chapters/<chapter_id>/review_annotations.json` | 标注完成后 | chunk 级标注 |
| `workflow/progress.json` | 审阅完成后 | 阶段推进结果 |
| `workflow/current_stage.json` | 审阅完成后 | 下一步 `finalize-chapter` 或 `build-rewrite-plan` |

## 6. 核心数据结构

### 6.1 `review_report.json`

`review_chapter.py` 生成的 canonical 报告，最低关注字段：

| 字段 | 说明 |
| --- | --- |
| `schema_version` | v2 schema 版本 |
| `chapter_id` | 章节 id |
| `passed` | 是否通过 |
| `blocking_issue_count` | 阻塞问题数 |
| `meta_blocking_issue_count` | 规划/合同/元话术阻塞数 |
| `style_issue_count` | AI 风格问题数 |
| `draft_char_count` | 正文字数 |
| `reports.consistency` | 一致性报告 |
| `reports.spoiler` | 反剧透报告 |
| `reports.ai_style` | AI 风格报告 |
| `reports.length` | 长度门槛报告 |
| `reports.draft_metrics` | draft 指标 |
| `reports.diagnostics` | 章节级诊断 |
| `issues` | 汇总问题列表 |
| `chunk_count` | chunk 数 |
| `next_action` | `finalize-chapter` 或 `build-rewrite-plan` |
| `summary_zh` | 中文摘要 |

### 6.2 `review_annotations.json`

根据 `annotate_chunks.py` 与 `stage_schema_registry.py`，每个 chunk 最低关注字段：

| 字段 | 说明 |
| --- | --- |
| `chunk_id` | chunk id |
| `source_index` | 原段落索引 |
| `source_text` | 原文片段 |
| `primary_function` | 主功能 |
| `secondary_function` | 次功能列表 |
| `reader_effect` | 读者效果 |
| `must_keep` | 必须保留元素 |
| `optional_adjust` | 可选调整建议 |
| `style_strategy` | 风格策略 |
| `diagnostics` | 诊断指标 |
| `problem_types` | 结构化问题类型 |
| `ai_risk` | AI 风险标签 |
| `rewrite_risk` | 重写风险 |

### 6.3 `reports.diagnostics`

章节级诊断最低关注字段：

| 字段 | 说明 |
| --- | --- |
| `repetition_score` | 重复度评分 |
| `pressure_score` | 压力感评分 |
| `dialogue_effectiveness` | 对白有效度 |
| `information_density` | 信息密度 |
| `pacing_efficiency` | 节奏效率 |
| `ending_hook_strength` | 收尾钩子强度 |
| `exposition_heaviness` | 解释负担 |
| `meta_leak_chunk_count` | 元话术泄漏 chunk 数 |
| `contract_leak_count` | 合同句泄漏数 |
| `problem_type_counts` | 问题类型统计 |
| `rewrite_problem_map` | 问题类型到重写策略的映射 |

## 7. 模块流程

### 7.1 生产路径

1. `guard-agent` 运行三类守门检查并产出结构化结论。
2. `annotation-agent` 基于 draft、guard 结论和 permission pack 切 chunk 并打标签。
3. 形成 canonical `review_report.json` 和 `review_annotations.json`。

### 7.2 CLI/回归路径

1. 读取 `draft.md`。
2. 依次运行一致性、剧透和 AI 风格检查。
3. 调用 `annotate_chunks(...)` 生成 `review_annotations.json`。
4. 结合 `draft_metrics` 生成章节级诊断。
5. 若阻塞问题为零且 AI 风格问题为零，则推进到 `chapter_finalize`；否则推进到 `chunk_rewrite`。

## 8. 模块内部脚本职责拆分

| 文件 | 关键函数/对象 | 职责 |
| --- | --- | --- |
| `.claude/skills/review-chapter/SKILL.md` | skill contract | 定义 guard + annotation 流程 |
| `.claude/agents/guard-agent.md` | production agent | 守门检查与审阅结论 |
| `.claude/agents/annotation-agent.md` | production agent | chunk 标注 |
| `scripts/review_chapter.py` | `review_chapter(...)` | CLI 版章节审阅总控 |
| `scripts/annotate_chunks.py` | `annotate_chunks(...)` | chunk 切分与标注 |
| `scripts/review_chapter.py` | `_chapter_diagnostics(...)` | 章节级评分和重写建议映射 |

## 9. 关键约束与失败判定

### 9.1 必须满足的约束

1. 不允许直接改正文。
2. 审阅必须受 permission pack 约束。
3. `review_report.next_action` 只能在 `finalize-chapter` 和 `build-rewrite-plan` 之间二选一。
4. 长度不足、meta leak 或 AI 风格阻塞时，不得放行定稿。

### 9.2 常见失败点

| 失败点 | 表现 | 处理方式 |
| --- | --- | --- |
| 审阅绕过 permission pack | 越权审阅或错误剧透判定 | 始终以 permission pack 为边界 |
| 只写总评不写 annotations | rewrite 无法落到 chunk | 必须产出 `review_annotations.json` |
| 误放行 meta leak | `finalize-chapter` 再次阻塞 | 在 review 先把 planning/contract/meta leak 记为阻塞 |
| 忽略长度门槛 | 短章误进定稿 | 检查 `draft_char_count` 与最小字数 |

## 10. 校验、审计与回归

### 10.1 审计面

`audit_claude_code_setup.py` 会检查 `/review-chapter` 是否仍走 `guard-agent + annotation-agent` 的生产路径，而不是把 `review_chapter.py` 当 Claude Code 主生产器。

### 10.2 重点观察项

1. `review_report.json.passed`
2. `review_report.json.next_action`
3. `review_report.json.reports.diagnostics`
4. `review_annotations.json.chunks[*].problem_types`
5. workflow 是否推进到 `chapter_finalize` 或 `chunk_rewrite`

## 11. 对下游模块的影响

| 下游模块 | 依赖点 | 影响 |
| --- | --- | --- |
| `build-rewrite-plan` | `review_annotations.json` | 决定如何生成 rewrite tasks |
| `rewrite-chunk` | `review_report.json`、`review_annotations.json` | 决定局部重写目标 |
| `finalize-chapter` | `review_report.json.passed=true` | 决定能否进入定稿 |
