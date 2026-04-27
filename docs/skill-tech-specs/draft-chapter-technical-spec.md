# draft-chapter 技术文档

## 0. 文档元信息

| 字段 | 内容 |
| --- | --- |
| skill 名称 | `draft-chapter` |
| 文档类型 | skill 级技术文档 |
| 所属阶段 | `trial_draft` / `full_draft` |
| 生产路径入口 | `.claude/skills/draft-chapter/SKILL.md` |
| CLI 入口 | `python app.py draft-chapter` |
| 主实现脚本 | `scripts/draft_chapter.py` |
| 相关 agent | `.claude/agents/draft-writer.md` |
| 相关输入桥接 | `published/compiled/chapters/<chapter_id>/context_pack.json`、`permission_pack.json` |
| 当前实现形态 | Claude Code 生产路径优先由 `draft-writer` 直写；CLI 脚本主要用于回归和测试生成 |
| 相关审计 | `scripts/audit_claude_code_setup.py` |

## 1. 模块定位

`draft-chapter` 是 Novel Engine v2.0.0 中负责“生成试写或整章正文”的 skill。它只消费章节级 compiled packs 和 `scene_beats.json`，不允许越级读取 hidden canon 或 story setup 原始资产。

该模块同时负责两种模式：

1. `trial`：生成试写 `trial.md`，并输出 `trial_report.json`
2. `full`：生成整章 `draft.md`，并把 workflow 推进到 `chapter_review`

## 2. 架构定位

### 2.1 所在层级

`draft-chapter` 位于“上下文编译层”和“章节审阅层”之间，其上下游如下：

1. 上游：`published/compiled/chapters/<chapter_id>/context_pack.json`、`permission_pack.json`
2. 上游章节合同：`chapters/<chapter_id>/scene_beats.json`、`chapter_goal.json`
3. 生产子代理：`draft-writer`
4. CLI 实现：`scripts/draft_chapter.py`
5. 正式结果层：`trial.md`、`draft.md`、`trial_report.json`、`logs/draft_metrics_*.json`
6. 下游消费者：`review-chapter`

### 2.2 架构图

```mermaid
flowchart TD
    A[published/compiled/chapters/chXXX/context_pack.json] --> B[draft-chapter skill]
    A2[published/compiled/chapters/chXXX/permission_pack.json] --> B
    A3[chapters/chXXX/scene_beats.json] --> B
    B --> C[draft-writer]
    B --> D[python app.py draft-chapter --mode trial|full]
    C --> E[trial.md / draft.md]
    D --> E
    E --> F[trial_report.json]
    E --> G[logs/draft_metrics_*.json]
    G --> H[review-chapter]
```

### 2.3 设计边界

`draft-chapter` 不负责以下事项：

1. 不读取 hidden truth 或 `source_assets/story_setup/*`
2. 不跳过 `scene_beats.json` 直接自由发挥
3. 不把 planning meta、prompt pack、beat 合同句直接泄漏到正文
4. 不修改 `runtime_facts/`、`published/effective_views/` 或 workflow 之外的 canon 层

## 3. 入口与调用链

### 3.1 Skill 入口

| 层级 | 文件 | 作用 |
| --- | --- | --- |
| skill | `.claude/skills/draft-chapter/SKILL.md` | 定义正文生成阶段的输入边界和模式 |
| 总契约 | `CLAUDE.md` | 规定正文生成只能读取章节级 compiled packs 和 `scene_beats.json` |
| 子代理 | `.claude/agents/draft-writer.md` | 负责生产路径的 trial/full 正文直写 |

### 3.2 CLI 入口

| 命令 | 位置 | 作用 |
| --- | --- | --- |
| `python app.py ensure-prereq <project_id> trial_draft --chapter-id <chapter_id>` | `app.py` | 检查试写前置 |
| `python app.py ensure-prereq <project_id> full_draft --chapter-id <chapter_id>` | `app.py` | 检查整章前置 |
| `python app.py draft-chapter <project_id> --chapter-id <chapter_id> --mode trial|full` | `app.py -> handle_draft_chapter(...)` | 运行 CLI 版 trial/full 正文生成 |

### 3.3 双路径调用链

#### 生产路径

1. skill 调用 `draft-writer`
2. `draft-writer` 只读取 `context_pack.json`、`permission_pack.json` 和 `scene_beats.json`
3. 直接写 `trial.md` 或 `draft.md`
4. 同步写 `trial_report.json` 或 `logs/draft_metrics_*.json`

#### CLI/回归路径

| 顺序 | 函数/脚本 | 作用 |
| --- | --- | --- |
| 1 | `app.py::handle_draft_chapter(args)` | 把 CLI 参数转给 `draft_chapter(...)` |
| 2 | `scripts/draft_chapter.py::draft_chapter(...)` | 读取 compiled packs、scene beats 和 chapter goal |
| 3 | `scripts/draft_chapter.py::_render_beat_block(...)` | 按 beat 生成段落块 |
| 4 | `scripts/draft_chapter.py::_pad_text(...)` | 把正文扩展到试写或整章字数目标 |
| 5 | `scripts/draft_chapter.py::_build_meta_leak_report(...)` | 检查规划层泄漏 |
| 6 | `scripts/draft_chapter.py::_build_trial_report(...)` | `trial` 模式下生成 gate 报告 |
| 7 | `scripts/draft_chapter.py::_build_draft_metrics(...)` | 生成节奏和重复率指标 |
| 8 | `scripts/common.py::update_workflow_stage(...)` | 推进到 `full_draft` 或 `chapter_review` |

## 4. 调用脚本与参数规范

### 4.1 Skill 参数

| 参数 | 类型 | 必填 | 含义 |
| --- | --- | --- | --- |
| `$0` | `project_id` | 是 | 项目目录名 |
| `$1` | `chapter_id` | 否 | 目标章节 id，默认 `ch001` |
| `$2` | `mode` | 否 | `trial` 或 `full`，默认 `trial` |

### 4.2 `draft-chapter` CLI 参数

| 参数 | 类型 | 必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `project_id` | `str` | 是 | 无 | 项目目录名 |
| `--chapter-id` | `str` | 否 | `ch001` | 目标章节 id |
| `--mode` | `trial | full` | 否 | `trial` | 试写或整章模式 |

对应函数签名：

```python
def draft_chapter(
    project_id: str,
    chapter_id: str = "ch001",
    mode: str = "trial",
) -> dict[str, Any]
```

### 4.3 相关校验命令

```powershell
python app.py ensure-prereq <project_id> trial_draft --chapter-id <chapter_id>
python app.py draft-chapter <project_id> --chapter-id <chapter_id> --mode trial
python app.py ensure-prereq <project_id> full_draft --chapter-id <chapter_id>
python app.py draft-chapter <project_id> --chapter-id <chapter_id> --mode full
```

## 5. 输入输出文件

### 5.1 输入文件

| 路径 | 来源 | 用途 |
| --- | --- | --- |
| `published/compiled/chapters/<chapter_id>/context_pack.json` | `compile-context` | writer-facing 上下文包 |
| `published/compiled/chapters/<chapter_id>/permission_pack.json` | `build-permission-pack` | 权限边界 |
| `chapters/<chapter_id>/scene_beats.json` | `scene-room` | 场景合同 |
| `chapters/<chapter_id>/chapter_goal.json` | `chapter-room` | 章节职责锚点 |
| `published/effective_views/character_view.json` | published views | 提供主角和关键配角名字 |

### 5.2 正式输出文件

| 路径 | 生成时机 | 说明 |
| --- | --- | --- |
| `chapters/<chapter_id>/trial.md` | `trial` 模式 | 试写正文 |
| `chapters/<chapter_id>/draft.md` | `full` 模式 | 整章正文 |
| `chapters/<chapter_id>/trial_report.json` | `trial` 模式 | 试写 gate 报告 |
| `logs/draft_metrics_<chapter_id>_trial.json` | `trial` 模式 | trial 指标 |
| `logs/draft_metrics_<chapter_id>_full.json` | `full` 模式 | full 指标镜像 |
| `logs/draft_metrics_<chapter_id>.json` | `full` 模式 | full 指标主日志 |
| `logs/draft_meta_scan_<chapter_id>_trial.json` | `trial` 模式 | trial 元话术扫描 |
| `logs/draft_meta_scan_<chapter_id>_full.json` | `full` 模式 | full 元话术扫描 |
| `workflow/progress.json` | 生成后 | 阶段推进结果 |
| `workflow/current_stage.json` | 生成后 | 下一步 `full_draft` 或 `chapter_review` |

## 6. 核心数据结构

### 6.1 `trial_report.json`

`trial` 模式下最关键的数据结构，由 `_build_trial_report(...)` 生成：

| 字段 | 说明 |
| --- | --- |
| `chapter_id` | 章节 id |
| `mode` | 固定为 `trial` |
| `passed` | 是否通过 trial gate |
| `summary` | 中文摘要 |
| `coverage` | beat 数、段落数、字数覆盖 |
| `meta_leak_scan` | 规划层泄漏扫描结果 |
| `structure_breakpoints` | 结构断点 |
| `pacing_breakpoints` | 节奏断点 |
| `revision_suggestions` | 回修建议 |
| `revision_route` | 下一阶段与推荐命令 |

### 6.2 `draft_metrics_*.json`

`_build_draft_metrics(...)` 生成的最低关注字段：

| 字段 | 说明 |
| --- | --- |
| `mode` | `trial` 或 `full` |
| `paragraph_count` | 段落数 |
| `cjk_characters` | 正文字数 |
| `scene_strategy_coverage` | 各 beat_type 覆盖数 |
| `conflict_paragraph_ratio` | 冲突段落比例 |
| `dialogue_paragraph_ratio` | 对白段落比例 |
| `information_release_paragraph_ratio` | 信息释放段落比例 |
| `ending_hook_strength` | 收尾钩子强度 |
| `repeated_opening_rate` | 起手重复率 |
| `approx_duplicate_paragraph_rate` | 近重复段率 |
| `meta_leak_count` | 元话术问题数 |

### 6.3 `meta_leak_scan`

`_build_meta_leak_report(...)` 生成的最低关注字段：

| 字段 | 说明 |
| --- | --- |
| `passed` | 是否未检测到规划层泄漏 |
| `issue_count` | 泄漏问题数 |
| `issues[].issue_type` | 泄漏类型 |
| `issues[].count` | 命中次数 |
| `issues[].sample` | 示例片段 |
| `summary` | 中文摘要 |

### 6.4 `revision_route`

`trial_report.revision_route` 有两种语义：

1. 通过时：`next_stage=full_draft`，推荐直接继续整章生成
2. 未通过时：`next_stage=plan_revise`，推荐优先进入独立的 `/plan-revise` 回修入口，由它决定 patch `chapter_plan_source.json` 还是 `scene_plan_source.json`，再重新试写

## 7. 模块流程

### 7.1 生产路径

1. 检查当前章 compiled packs 已 ready。
2. `draft-writer` 仅读取 writer-facing context、permission pack 和 scene beats。
3. 生成 `trial.md` 或 `draft.md`。
4. 同步写 trial report 或 draft metrics。

### 7.2 CLI/回归路径

1. 优先读取 `published/compiled/chapters/<chapter_id>/context_pack.json` 和 `permission_pack.json`。
2. 若缺失，兼容回退到 `compiled/current_context_pack.json` 和 `compiled/current_permission_pack.json`。
3. 按 selected beats 渲染段落块。
4. 检查元话术泄漏。
5. `trial` 模式生成 `trial_report.json` 并决定去 `full_draft` 或 `plan_revise`。
6. `full` 模式生成 `draft.md` 并推进到 `chapter_review`。

### 7.3 试写 gate 规则

trial gate 当前至少会检查：

1. 是否有足够段落承接 beats
2. 是否形成明确试写钩子
3. 是否达到目标字数
4. 是否存在对白参与度不足
5. 是否存在重复起手
6. 是否存在 planning/meta 泄漏

## 8. 模块内部脚本职责拆分

| 文件 | 关键函数/对象 | 职责 |
| --- | --- | --- |
| `.claude/skills/draft-chapter/SKILL.md` | skill contract | 定义正文生成的输入边界与模式 |
| `.claude/agents/draft-writer.md` | production agent | 生产路径直接写正文 |
| `scripts/draft_chapter.py` | `draft_chapter(...)` | CLI 版正文生成主入口 |
| `scripts/draft_chapter.py` | `_build_trial_report(...)` | 生成 trial gate 报告 |
| `scripts/draft_chapter.py` | `_build_draft_metrics(...)` | 生成结构/节奏指标 |
| `scripts/draft_chapter.py` | `_build_meta_leak_report(...)` | 扫描规划层泄漏 |

## 9. 关键约束与失败判定

### 9.1 必须满足的约束

1. 只允许读取章节级 `context_pack`、`permission_pack` 和 `scene_beats`。
2. 不允许提前揭示 permission pack 未授权的信息。
3. 不允许把 beat 合同句、planning 标签、prompt 元话术写进正文。
4. `full` 模式必须在 trial 或等价上下文准备完成后进行。

### 9.2 常见失败点

| 失败点 | 表现 | 处理方式 |
| --- | --- | --- |
| compiled pack 缺失 | 读取失败或回退到兼容镜像 | 生产路径优先保证 published compiled pack 就绪 |
| planning/meta 泄漏 | `meta_leak_scan.issue_count > 0` | 回收合同句和提示语 |
| 试写对白不足 | trial gate 不通过 | 为试探类 beat 补对白 |
| 起手重复 | `repeated_opening_rate` 偏高 | 调整开段句法和动作起手 |
| 跳过 beat 合同 | 正文结构发散 | 始终按 beats 展开 |

## 10. 校验、审计与回归

### 10.1 审计面

`audit_claude_code_setup.py` 会检查 `/draft-chapter` 是否仍把 `draft-writer` 作为生产主路径，而不是把 `draft_chapter.py` 当 Claude Code 代写器。

### 10.2 重点观察项

1. `trial_report.json.passed`
2. `trial_report.json.revision_route`
3. `logs/draft_metrics_<chapter_id>*.json`
4. `logs/draft_meta_scan_<chapter_id>*.json`
5. workflow 是否推进到 `full_draft` 或 `chapter_review`

## 11. 对下游模块的影响

| 下游模块 | 依赖点 | 影响 |
| --- | --- | --- |
| `review-chapter` | `draft.md`、`draft_metrics_*.json` | 决定审阅输入质量 |
| `rewrite-chunk` | `draft.md` | 决定后续局部重写的基础文本 |
| `finalize-chapter` | `draft.md` | 决定 runtime facts 和 evidence 的来源文本 |
