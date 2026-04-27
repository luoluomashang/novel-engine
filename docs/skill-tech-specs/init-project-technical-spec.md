# init-project 技术文档

## 0. 文档元信息

| 字段 | 内容 |
| --- | --- |
| skill 名称 | `init-project` |
| 文档类型 | skill 级技术文档 |
| 所属阶段 | `project_init` |
| 生产路径入口 | `.claude/skills/init-project/SKILL.md` |
| CLI 入口 | `python app.py bootstrap` |
| 主实现脚本 | `scripts/bootstrap_project.py` |
| 目录级 contract 参考 | `scripts/stage_schema_registry_v2.py` |
| 当前实现形态 | skill 直接调用 `bootstrap`，由脚本一次性落 v2 目录骨架与占位资产 |
| 相关审计 | `scripts/audit_claude_code_setup.py` |

## 1. 模块定位

`init-project` 是 Novel Engine v2.0.0 中负责“初始化项目骨架”的 skill。它的职责不是补写故事设定，而是基于最少用户输入创建一个满足 v2 目录契约的空项目，使后续 `analyze-reference`、`build-dna`、`story-room` 和章节链路都有固定的起点。

这个模块同时完成三件事：

1. 创建标准目录骨架
2. 写入 source assets、published、runtime facts、workflow 的占位文件
3. 把 workflow 的当前阶段初始化为 `reference_analysis`

## 2. 架构定位

### 2.1 所在层级

`init-project` 位于整条生产链的起点，其上下游如下：

1. 上游：用户输入的 `project_id`、书名、题材、目标平台、一句话卖点
2. 正式 materializer：`scripts/bootstrap_project.py`
3. 控制平面：`workflow/progress.json`、`workflow/current_stage.json`
4. 目录契约层：`source_assets/`、`published/`、`runtime_facts/`、`chapters/`、`logs/`
5. 下游消费者：`analyze-reference`、`build-dna`、`story-room`

### 2.2 架构图

```mermaid
flowchart TD
    A[user project_id/title/genre/platform/hook] --> B[init-project skill]
    B --> C[python app.py bootstrap]
    C --> D[scripts/bootstrap_project.py]
    D --> E[创建 v2 目录骨架]
    D --> F[写 source_assets 占位文件]
    D --> G[写 published 占位 views 与 compiled pack]
    D --> H[写 runtime_facts 占位文件]
    D --> I[写 workflow 初始状态]
    I --> J[current_stage = reference_analysis]
    J --> K[analyze-reference]
```

### 2.3 设计边界

`init-project` 不负责以下事项：

1. 不自动生成长篇故事设定
2. 不跳过 `bootstrap` 直接手搓零散目录
3. 不把占位视图标记成 `consumer_ready`
4. 不直接进入 `story_setup` 或章节级正式内容生产
5. 不把 legacy `canon/` 目录当作当前 v2 权威输出

## 3. 入口与调用链

### 3.1 Skill 入口

| 层级 | 文件 | 作用 |
| --- | --- | --- |
| skill | `.claude/skills/init-project/SKILL.md` | 定义初始化步骤与最少参数 |
| 总契约 | `CLAUDE.md` | 定义 `/init-project` 是生产路径起点 |

### 3.2 CLI 入口

| 命令 | 位置 | 作用 |
| --- | --- | --- |
| `python app.py bootstrap <project_id> --title ... --genre ... --platform-target ... --hook ...` | `app.py -> handle_bootstrap(...)` | 初始化一个新的 v2 项目骨架 |
| `python app.py ensure-prereq <project_id> reference_analysis` | `app.py` | 初始化后检查是否已进入参考拆解起点 |

### 3.3 Python 主调用链

| 顺序 | 函数/脚本 | 作用 |
| --- | --- | --- |
| 1 | `app.py::handle_bootstrap(args)` | 把 CLI 参数转给 `bootstrap_project(...)` |
| 2 | `scripts/bootstrap_project.py::bootstrap_project(...)` | 校验目标目录不存在并开始初始化 |
| 3 | `scripts/bootstrap_project.py::_project_directories(...)` | 生成所有标准目录路径 |
| 4 | `scripts/bootstrap_project.py::_write_json_files(...)` | 写入 v2 JSON 占位产物 |
| 5 | `scripts/bootstrap_project.py::_write_text_files(...)` | 写入 session notes 和空正文文件 |

## 4. 调用脚本与参数规范

### 4.1 Skill 参数

| 参数 | 类型 | 必填 | 含义 |
| --- | --- | --- | --- |
| `$0` | `project_id` | 是 | 项目目录名 |
| `$1` | `title` | 否 | 书名 |
| `$2` | `genre` | 否 | 题材 |
| `$3` | `platform_target` | 否 | 目标平台 |
| `$4` | `hook` | 否 | 一句话卖点 |

### 4.2 `bootstrap` CLI 参数

| 参数 | 类型 | 必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `project_id` | `str` | 是 | 无 | 项目目录名 |
| `--title` | `str` | 否 | `临时书名` | 书名 |
| `--genre` | `str` | 否 | `未定类型` | 题材 |
| `--platform-target` | `str` | 否 | `未定平台` | 目标平台 |
| `--hook` | `str` | 否 | `""` | 一句话卖点 |

对应函数签名：

```python
def bootstrap_project(
    project_id: str,
    title: str,
    genre: str,
    platform_target: str,
    one_line_hook: str,
) -> dict[str, Any]
```

返回结构（摘要）：

```json
{
  "project_id": "demo_project",
  "project_root": ".../projects/demo_project",
  "summary": "已完成项目初始化：demo_project..."
}
```

### 4.3 相关校验命令

```powershell
python app.py bootstrap <project_id> --title "示例项目" --genre "都市异常" --platform-target "番茄男频" --hook "异常第一次发出回应"
python app.py ensure-prereq <project_id> reference_analysis
python app.py audit-claude-code-setup
```

## 5. 输入输出文件

### 5.1 输入文件

`init-project` 没有既有项目文件输入，只依赖用户提供的初始化参数。

### 5.2 正式输出文件

| 路径 | 生成时机 | 说明 |
| --- | --- | --- |
| `references/raw/` | bootstrap 后 | 参考书导入目录 |
| `source_assets/reference_analysis/reference_manifest.json` | bootstrap 后 | 参考拆解资产清单占位 |
| `source_assets/reference_analysis/reference_summary.json` | bootstrap 后 | 参考拆解汇总占位 |
| `source_assets/dna/*.json` | bootstrap 后 | DNA 资产占位 |
| `source_assets/story_setup/story_core_asset.json` | bootstrap 后 | story setup 占位核心资产 |
| `source_assets/story_setup/story_setup_brief.json` | bootstrap 后 | story setup 占位 brief |
| `source_assets/story_setup/character_cards/manifest.json` | bootstrap 后 | 角色卡目录占位 |
| `source_assets/story_setup/worldbook_entries/manifest.json` | bootstrap 后 | 世界书目录占位 |
| `source_assets/story_setup/story_thread_pack.json` | bootstrap 后 | 线程资产占位 |
| `published/base_views/*.json` | bootstrap 后 | base views 占位 |
| `published/effective_views/*.json` | bootstrap 后 | effective views 占位 |
| `published/compiled/chapters/ch001/*.json` | bootstrap 后 | compiled pack 占位 |
| `runtime_facts/chapter_deltas/ch001.json` | bootstrap 后 | runtime facts 占位 |
| `runtime_facts/view_change_evidence/ch001.json` | bootstrap 后 | evidence 占位 |
| `runtime_facts/apply_reports/ch001.json` | bootstrap 后 | apply report 占位 |
| `workflow/progress.json` | bootstrap 后 | 全局 workflow 进度 |
| `workflow/current_stage.json` | bootstrap 后 | 当前阶段初始化为 `reference_analysis` |
| `workflow/capability_status.json` | bootstrap 后 | 阶段能力占位状态 |
| `workflow/view_readiness_report.json` | bootstrap 后 | published views readiness 占位 |
| `workflow/session_notes.md` | bootstrap 后 | 会话笔记占位 |
| `chapters/ch001/draft.md` | bootstrap 后 | 空 draft 占位 |
| `chapters/ch001/final.md` | bootstrap 后 | 空 final 占位 |

## 6. 核心数据结构

### 6.1 `workflow/progress.json`

初始化后最关键的 workflow 字段：

| 字段 | 说明 |
| --- | --- |
| `schema_version` | v2 schema 版本 |
| `project_id` | 项目 id |
| `current_stage_id` | 固定初始化为 `reference_analysis` |
| `current_stage_name` | 固定为 `拆解参考书` |
| `completed_stages` | 初始包含 `project_init` |
| `pending_user_confirmation` | 初始为 `false` |
| `chapter_count` | 初始为 `0` |
| `last_completed_chapter` | 初始为 `null` |
| `updated_at` | 更新时间 |

### 6.2 `workflow/current_stage.json`

最低关注字段：

| 字段 | 说明 |
| --- | --- |
| `stage_id` | `reference_analysis` |
| `stage_name` | `拆解参考书` |
| `status` | `ready` |
| `summary` | 等待导入参考作品的摘要 |
| `recommended_next` | 初始固定为 `analyze-reference` |
| `pending_user_confirmation` | 初始为 `false` |

### 6.3 `story_core_asset.json`

bootstrap 会写入 story setup 的最小占位资产，最低关注字段：

| 字段 | 说明 |
| --- | --- |
| `title_working` | 初始化书名 |
| `genre` | 初始化题材 |
| `platform_target` | 初始化平台 |
| `one_line_hook` | 初始化 hook |
| `main_drive` | 初始为空 |
| `platform_promise` | 初始空对象 |
| `consumer_routes` | 初始空对象 |
| `summary_zh` | 说明尚未完成正式 story setup |

### 6.4 `published/compiled/chapters/ch001/compiled_pack_manifest.json`

bootstrap 会为首章写入 compiled pack 占位 manifest，最低关注字段：

| 字段 | 说明 |
| --- | --- |
| `chapter_id` | 固定为 `ch001` |
| `dependencies` | 首章 compiled pack 的依赖清单 |
| `status` | 初始为 `missing` |
| `consumer_ready` | 初始为 `false` |

### 6.5 章节级占位合同

bootstrap 同时预生成首章的基础章节文件：

1. `chapter_alignment_card.json`
2. `chapter_goal.json`
3. `chapter_outline.json`
4. `scene_beats.json`
5. `context_query.json`
6. `context_permission_source.json`
7. `review_report.json`
8. `review_annotations.json`
9. `rewrite_plan.json`
10. `finalize_report.json`

这些文件都只是结构占位，不代表阶段已经完成。

## 7. 模块流程

### 7.1 初始化路径

1. 接收 `project_id` 和基础元信息。
2. 校验项目目录不存在。
3. 创建 v2 目录结构。
4. 写入 source assets 占位文件。
5. 写入 published views 与 compiled pack 占位文件。
6. 写入 runtime facts 与 workflow 占位文件。
7. 将当前阶段推进到 `reference_analysis`。

### 7.2 占位语义

初始化阶段生成的文件并不是“ready 资产”，而是“结构完备但内容缺失的起始状态”：

1. published views 会带 `status=missing`
2. compiled packs 会带 `status=missing`
3. review / finalize / runtime facts 文件都只保留最小结构
4. 下游仍需经过各阶段正式产出后才能进入消费者链

## 8. 模块内部脚本职责拆分

| 文件 | 关键函数/对象 | 职责 |
| --- | --- | --- |
| `.claude/skills/init-project/SKILL.md` | skill contract | 定义初始化步骤与输入参数 |
| `scripts/bootstrap_project.py` | `bootstrap_project(...)` | 初始化项目骨架 |
| `scripts/bootstrap_project.py` | `_project_directories(...)` | 定义标准目录结构 |
| `scripts/bootstrap_project.py` | `_write_json_files(...)` | 写入 JSON 占位资产 |
| `scripts/bootstrap_project.py` | `_write_text_files(...)` | 写入文本占位文件 |
| `scripts/bootstrap_project.py` | `_published_view_registry(...)` | 初始化 published view registry |

## 9. 关键约束与失败判定

### 9.1 必须满足的约束

1. 目标项目目录必须不存在。
2. 只能基于用户显式输入填充初始化元信息。
3. 初始化后当前阶段必须进入 `reference_analysis`。
4. 所有 views 和 compiled packs 都必须保持占位状态，不能冒充 ready。

### 9.2 常见失败点

| 失败点 | 表现 | 处理方式 |
| --- | --- | --- |
| 项目已存在 | `bootstrap` 直接报错 | 使用新 `project_id` 或先处理旧目录 |
| 手工补目录 | 后续 contract 缺文件或字段 | 始终从 `bootstrap` 创建骨架 |
| 把占位视图当正式视图 | `chapter-room` 或 `scene-room` 输入质量错误 | 等待上游阶段正式产出 |
| 初始化时补写过多设定 | story setup 与用户意图漂移 | 仅保留书名/题材/平台/hook 级别输入 |

## 10. 校验、审计与回归

### 10.1 审计面

`audit_claude_code_setup.py` 会检查 `/init-project` 是否仍走 `bootstrap` 路径，而不是跳过初始化脚本直接写散文件。

### 10.2 重点观察项

1. `workflow/current_stage.json` 是否切到 `reference_analysis`
2. `source_assets/`、`published/`、`runtime_facts/` 是否都已创建
3. `published/view_freshness.json`、`workflow/view_readiness_report.json` 是否仍为 `missing` 占位语义

## 11. 对下游模块的影响

| 下游模块 | 依赖点 | 影响 |
| --- | --- | --- |
| `analyze-reference` | `references/raw/`、`workflow/current_stage.json` | 决定参考拆解起点是否存在 |
| `build-dna` | `source_assets/reference_analysis/` 占位资产 | 决定 DNA 编译的目标目录 |
| `story-room` | `source_assets/story_setup/*` 占位资产 | 决定后续 story setup 的权威写入位置 |
