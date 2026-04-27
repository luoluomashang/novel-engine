# rewrite-chunk 技术文档

## 0. 文档元信息

| 字段 | 内容 |
| --- | --- |
| skill 名称 | `rewrite-chunk` |
| 文档类型 | skill 级技术文档 |
| 所属阶段 | `chunk_rewrite` |
| 生产路径入口 | `.claude/skills/rewrite-chunk/SKILL.md` |
| CLI 入口 | `python app.py build-rewrite-plan` / `python app.py rewrite-chunk` |
| 主实现脚本 | `scripts/rewrite_chunk.py` |
| 相关 agent | `.claude/agents/rewrite-agent.md` |
| 相关辅助脚本 | `scripts/build_rewrite_plan.py`、`scripts/fix_local_continuity.py` |
| 字段级 contract 参考 | `scripts/stage_schema_registry.py` |
| 当前实现形态 | Claude Code 生产路径优先由 `rewrite-agent` 直改正文；CLI 脚本主要用于自动计划、回归和局部修补 |

## 1. 模块定位

`rewrite-chunk` 是 Novel Engine v2.0.0 中负责“定向重写片段”的 skill。它的职责不是整章推倒重写，而是根据 `review_annotations.json` 和 `rewrite_plan.json`，只修正目标 chunk，并在必要时补修邻接衔接。

该模块通常分成两个连续步骤：

1. 生成 `rewrite_plan.json`
2. 根据计划局部改写 `draft.md`，并写 `logs/rewrite_<chapter_id>.json`

## 2. 架构定位

### 2.1 所在层级

`rewrite-chunk` 位于“章节审阅层”和“重新审阅/定稿层”之间，其上下游如下：

1. 上游：`draft.md`、`review_annotations.json`
2. 上游计划：`rewrite_plan.json`
3. 生产子代理：`rewrite-agent`
4. CLI 实现：`scripts/build_rewrite_plan.py`、`scripts/rewrite_chunk.py`
5. 衔接修补：`scripts/fix_local_continuity.py`
6. 下游消费者：`review-chapter`、`finalize-chapter`

### 2.2 架构图

```mermaid
flowchart TD
    A[chapters/chXXX/draft.md] --> B[rewrite-chunk skill]
    A2[chapters/chXXX/review_annotations.json] --> B
    A3[chapters/chXXX/rewrite_plan.json] --> B
    B --> C[rewrite-agent]
    B --> D[python app.py build-rewrite-plan]
    D --> E[rewrite_plan.json]
    C --> F[更新后的 draft.md]
    B --> G[python app.py rewrite-chunk]
    G --> F
    F --> H[fix-local-continuity]
    H --> I[logs/rewrite_chXXX.json]
    I --> J[review-chapter]
```

### 2.3 设计边界

`rewrite-chunk` 不负责以下事项：

1. 不整章推倒重写
2. 不改 canon 或 runtime facts
3. 不忽略 `must_keep` 和 `problem_evidence`
4. 不把 review 阶段问题推迟到 finalize 之后再补

## 3. 入口与调用链

### 3.1 Skill 入口

| 层级 | 文件 | 作用 |
| --- | --- | --- |
| skill | `.claude/skills/rewrite-chunk/SKILL.md` | 定义局部重写阶段的输入、输出与限制 |
| 总契约 | `CLAUDE.md` | 规定局部重写只处理 chunk，不推翻整章结构 |
| 子代理 | `.claude/agents/rewrite-agent.md` | 负责生产路径的局部重写 |

### 3.2 CLI 入口

| 命令 | 位置 | 作用 |
| --- | --- | --- |
| `python app.py ensure-prereq <project_id> chunk_rewrite --chapter-id <chapter_id>` | `app.py` | 检查局部重写前置 |
| `python app.py build-rewrite-plan <project_id> --chapter-id <chapter_id> --mode auto|manual ...` | `app.py -> handle_build_rewrite_plan(...)` | 生成 rewrite 计划 |
| `python app.py rewrite-chunk <project_id> --chapter-id <chapter_id>` | `app.py -> handle_rewrite_chunk(...)` | 执行计划中的 chunk 重写 |
| `python app.py fix-local-continuity <project_id> --chapter-id <chapter_id>` | `app.py -> handle_fix_local_continuity(...)` | 修补邻接衔接 |

### 3.3 双路径调用链

#### 生产路径

1. skill 先确认 `rewrite_plan.json` 已存在，或在用户明确要求下生成计划。
2. `rewrite-agent` 只改计划中选中的 chunk。
3. 必要时调用 `fix-local-continuity` 修补局部衔接。

#### CLI/回归路径

| 顺序 | 函数/脚本 | 作用 |
| --- | --- | --- |
| 1 | `app.py::handle_build_rewrite_plan(args)` | 把 CLI 参数转给 `build_rewrite_plan(...)` |
| 2 | `scripts/build_rewrite_plan.py::build_rewrite_plan(...)` | 基于 review annotations 生成 `rewrite_plan.json` |
| 3 | `app.py::handle_rewrite_chunk(args)` | 把 CLI 参数转给 `rewrite_chunk(...)` |
| 4 | `scripts/rewrite_chunk.py::rewrite_chunk(...)` | 定位目标 chunk 并局部重写 |
| 5 | `scripts/rewrite_chunk.py::_rewrite_text(...)` | 根据 `task_type`、`problem_types` 和 `must_keep` 执行重写 |
| 6 | `scripts/fix_local_continuity.py::fix_local_continuity(...)` | 修补邻接上下文衔接 |

## 4. 调用脚本与参数规范

### 4.1 Skill 参数

| 参数 | 类型 | 必填 | 含义 |
| --- | --- | --- | --- |
| `$0` | `project_id` | 是 | 项目目录名 |
| `$1` | `chapter_id` | 否 | 目标章节 id，默认 `ch001` |

### 4.2 `build-rewrite-plan` CLI 参数

| 参数 | 类型 | 必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `project_id` | `str` | 是 | 无 | 项目目录名 |
| `--chapter-id` | `str` | 否 | `ch001` | 目标章节 id |
| `--mode` | `auto | manual` | 否 | `auto` | 自动或手动计划 |
| `--chunk-id` | `str` | manual 时必填 | `None` | 手动目标 chunk |
| `--action` | `str` | 否 | `rewrite` | 手动动作类型 |
| `--instruction` | `str` | 否 | `None` | 手动指令 |

### 4.3 `rewrite-chunk` CLI 参数

| 参数 | 类型 | 必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `project_id` | `str` | 是 | 无 | 项目目录名 |
| `--chapter-id` | `str` | 否 | `ch001` | 目标章节 id |

对应函数签名：

```python
def build_rewrite_plan(
    project_id: str,
    chapter_id: str = "ch001",
    mode: str = "auto",
    chunk_id: str | None = None,
    action: str = "rewrite",
    instruction: str | None = None,
) -> dict[str, Any]

def rewrite_chunk(
    project_id: str,
    chapter_id: str = "ch001",
) -> dict[str, Any]
```

## 5. 输入输出文件

### 5.1 输入文件

| 路径 | 来源 | 用途 |
| --- | --- | --- |
| `chapters/<chapter_id>/draft.md` | `draft-chapter` | 待局部改写正文 |
| `chapters/<chapter_id>/review_annotations.json` | `review-chapter` | chunk 标注与问题类型来源 |
| `chapters/<chapter_id>/rewrite_plan.json` | `build-rewrite-plan` | 具体重写任务 |
| 用户局部修订要求 | 外部输入 | 手动计划模式下的额外约束 |

### 5.2 正式输出文件

| 路径 | 生成时机 | 说明 |
| --- | --- | --- |
| `chapters/<chapter_id>/rewrite_plan.json` | 生成计划后 | canonical rewrite 计划 |
| `chapters/<chapter_id>/draft.md` | 重写后 | 更新后的正文 |
| `logs/rewrite_<chapter_id>.json` | 重写后 | 重写日志 |

## 6. 核心数据结构

### 6.1 `rewrite_plan.json`

根据 `build_rewrite_plan.py` 与 `stage_schema_registry.py`，每个 task 最低关注字段：

| 字段 | 说明 |
| --- | --- |
| `chunk_id` | 目标 chunk id |
| `action` | 动作类型 |
| `task_type` | 结构化任务类型 |
| `source_problem_type` | 源问题类型 |
| `source_index` | 原段落索引 |
| `instruction` | 具体重写指令 |
| `must_keep` | 必须保留元素 |
| `problem_evidence.problem_types` | 问题类型列表 |
| `problem_evidence.diagnostics` | 诊断信息 |
| `problem_evidence.ai_risk` | AI 风险证据 |
| `priority` | 优先级 |
| `neighbour_fix` | 是否需要邻接修补 |

### 6.2 `logs/rewrite_<chapter_id>.json`

CLI 脚本会写入重写日志，最低关注字段：

| 字段 | 说明 |
| --- | --- |
| `changes` | 变更列表 |
| `changes[].chunk_id` | 被改写的 chunk |
| `changes[].task_type` | 实际执行的 task 类型 |
| `changes[].source_problem_type` | 问题来源 |
| `changes[].instruction` | 使用的指令 |
| `changes[].before_keywords` | 改写前关键词 |
| `changes[].after_keywords` | 改写后关键词 |

### 6.3 `PROBLEM_TYPE_TO_TASK`

自动计划模式会把问题类型映射到标准任务，例如：

1. `planning_leak`
2. `contract_leak`
3. `meta_instruction_leak`
4. `beat_state_leak`
5. `repeated_opening`
6. `flat_exposition`
7. `weak_transition`
8. `blunt_emotion`
9. `missing_hook`
10. `dialogue_same_voice`
11. `over_summary`

## 7. 模块流程

### 7.1 计划生成路径

1. 读取 `review_annotations.json`。
2. `auto` 模式下按 `problem_types` 自动映射 task。
3. `manual` 模式下只为指定 chunk 写单条任务。
4. 保证 `task.chunk_id` 能回溯到 review annotations。

### 7.2 局部重写路径

1. 读取 `draft.md`、`review_annotations.json` 和 `rewrite_plan.json`。
2. 为每个 task 定位目标段落。
3. 根据 `task_type`、`problem_types` 和 `must_keep` 进行局部改写。
4. 记录改写日志。
5. 调用 `fix-local-continuity` 修补邻接衔接。
6. 建议重新进入 `review-chapter`。

## 8. 模块内部脚本职责拆分

| 文件 | 关键函数/对象 | 职责 |
| --- | --- | --- |
| `.claude/skills/rewrite-chunk/SKILL.md` | skill contract | 定义局部重写阶段限制 |
| `.claude/agents/rewrite-agent.md` | production agent | 生产路径局部重写 |
| `scripts/build_rewrite_plan.py` | `build_rewrite_plan(...)` | 生成 rewrite 计划 |
| `scripts/rewrite_chunk.py` | `rewrite_chunk(...)` | 执行局部重写 |
| `scripts/rewrite_chunk.py` | `_rewrite_text(...)` | 应用 task 级改写策略 |
| `scripts/fix_local_continuity.py` | `fix_local_continuity(...)` | 修补邻接衔接 |

## 9. 关键约束与失败判定

### 9.1 必须满足的约束

1. 只改计划中选中的 chunk。
2. 必须保留 `must_keep`。
3. `task.chunk_id` 必须能回溯到 `review_annotations.json`。
4. 重写完成后必须检查邻接衔接。
5. 不允许把局部修补扩散成整章重写。

### 9.2 常见失败点

| 失败点 | 表现 | 处理方式 |
| --- | --- | --- |
| 缺少 rewrite plan | 无法定位要改的 chunk | 先生成 `rewrite_plan.json` |
| 忽略 `must_keep` | 关键情节或线索丢失 | 以 `must_keep` 为硬约束 |
| 不看邻接 chunk | 前后文断裂 | 重写后运行 `fix-local-continuity` |
| 自动计划过度扩张 | 变成全章重写 | 限制 auto task 数量和 chunk 选择 |

## 10. 校验、审计与回归

### 10.1 审计面

`audit_claude_code_setup.py` 会检查 `/rewrite-chunk` 是否仍强调 `rewrite-agent` 直改正文的生产路径，以及是否避免把 `rewrite_chunk.py` 当 Claude Code 主代写器。

### 10.2 重点观察项

1. `rewrite_plan.json.tasks[*].task_type`
2. `rewrite_plan.json.tasks[*].problem_evidence`
3. `logs/rewrite_<chapter_id>.json`
4. 重写后的 `draft.md` 是否仍保留 `must_keep`

## 11. 对下游模块的影响

| 下游模块 | 依赖点 | 影响 |
| --- | --- | --- |
| `review-chapter` | 更新后的 `draft.md` | 决定重审结果 |
| `finalize-chapter` | 通过重审后的 `draft.md` | 决定定稿文本与 runtime facts 质量 |
