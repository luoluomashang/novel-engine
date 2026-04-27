# Novel Engine v2.0.0

Novel Engine 是一个面向长篇网文协作生产的文件型引擎。当前主线已经切到 v2 目录契约，项目状态按以下分层组织：

- `references/raw/`：原始参考书输入
- `source_assets/`：长期稳定的参考分析、DNA、故事立项资产与 `authoring_setup` 写作交互预设
- `published/`：供创作消费的 base views、effective views 和章节级 compiled packs
- `chapters/`：当前章节工作文件，例如 `trial.md`、`draft.md`、`final.md`
- `runtime_facts/`：章节定稿后的 delta、evidence、apply report
- `workflow/`：阶段 gate、freshness、冲突和待确认状态
- `logs/`：审阅、schema、prompt trace、生产验收等日志

故事立项资产在 v2 中使用目录化 contract：`source_assets/story_setup/character_cards/manifest.json` + `character_cards/<character_id>.json`，以及 `source_assets/story_setup/worldbook_entries/manifest.json` + `worldbook_entries/<entry_id>.json`。v2.0.1 额外把 `authoring_setup` 作为第一类 source asset lane，投影到 `published/effective_views/authoring_view.json`，供 chapter/scene/context/prompt/review/finalize 消费。

完整上手说明见 [从零开始使用手册](从零开始使用手册.md)。

## 当前推荐路径

推荐把这个仓库分成两条路径来理解：

- 生产路径：用 Claude Code 技能链推进 `/analyze-reference`、`/build-dna`、`/story-room`、`/authoring-room`、`/chapter-room`、`/scene-room`、`/draft-chapter`、`/review-chapter`、`/rewrite-chunk`、`/finalize-chapter`
- 安全 CLI：只做初始化、前置检查、确认 proposal、编译上下文、导出 prompt、校验和回写，例如 `bootstrap`、`ensure-prereq`、`confirm-stage`、`build-permission-pack`、`retrieve-assets`、`compile-context`、`export-prompt-pack`、`validate-*`、`audit-v2-paths`、`migrate-v2-layout`、`update-canon`
- 回归与验收：统一使用 v2 入口 `run-v200-focused-regressions`、`run-v200-acceptance-test`、`run-v200-production-acceptance`
- 内容脚本隔离：`python app.py draft-chapter`、`review-chapter`、`rewrite-chunk`、`finalize-chapter` 默认拒绝真实项目；只有官方回归/验收入口、显式 `--allow-regression-content`，或环境变量 `NOVEL_ENGINE_ALLOW_CONTENT_SCRIPTS=1` 才会放行。 / Content-script isolation: `python app.py draft-chapter`, `review-chapter`, `rewrite-chunk`, and `finalize-chapter` reject real projects by default; they only run through official regression/acceptance entrypoints, the explicit `--allow-regression-content` flag, or `NOVEL_ENGINE_ALLOW_CONTENT_SCRIPTS=1`.

`story-room`、`authoring-room`、`chapter-room`、`scene-room` 如果走脚本 proposal 路径，正式落盘前必须额外执行 `confirm-stage`。

v2.0.1 新增 `/authoring-room`，用于维护 `project_playbook`、`input_policy`、`output_policy`、`failure_mode_policy`、`planning_branch_modes`。正式确认命令为：

```powershell
python app.py authoring-room demo_novel --scope bundle
python app.py confirm-stage demo_novel authoring_setup --scope bundle
python app.py confirm-stage demo_novel authoring_setup --scope playbook
python app.py confirm-stage demo_novel authoring_setup --scope input-policy
python app.py confirm-stage demo_novel authoring_setup --scope output-policy
python app.py confirm-stage demo_novel authoring_setup --scope failure-mode-policy
python app.py confirm-stage demo_novel authoring_setup --scope branch-registry
```

章节规划阶段还可以生成 planning branch proposal：

```powershell
python app.py booming demo_novel --chapter-id ch001 --brief "提高危机强度"
python app.py same-goal-amplifier demo_novel --chapter-id ch001 --brief "保持章末目标不变，强化过程链"
python app.py merge-planning-branch demo_novel --chapter-id ch001 --branch-file <branch_file>
```

## 快速开始

在 `novel-engine/` 根目录执行：

```powershell
Set-Location e:\opencodeProject\new-novel\novel-engine
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe app.py audit-claude-code-setup
.\.venv\Scripts\python.exe app.py bootstrap demo_novel --title "示例项目" --genre "都市异常" --platform-target "番茄男频" --hook "异常第一次在普通人的日常里发出回应"
```

如果本机没有 `py -3.13`，使用任意 Python 3.11+ 解释器创建 `.venv` 即可。`pyproject.toml` 是依赖真相；`requirements.txt` 保留给不使用 editable install 的环境。

项目创建后，最短主流程如下：

1. 把参考书放进 `projects/demo_novel/references/raw/`
2. 走 `/analyze-reference` 和 `/build-dna`
3. 走 `/story-room`，确认后推进 `story_setup`
4. 可选走 `/authoring-room` 调整写作交互预设，确认后刷新 `authoring_setup`
5. 走 `/chapter-room` 和 `/scene-room`，每一步都确认 proposal
6. 执行 `build-permission-pack`、`retrieve-assets`、`compile-context`、`export-prompt-pack`
7. 通过 Claude Code 子代理走 `/draft-chapter`、`/review-chapter`、`/rewrite-chunk`、`/finalize-chapter`，不要把同名 CLI 当成真实项目的默认生产入口。 / Use Claude Code subagents for `/draft-chapter`, `/review-chapter`, `/rewrite-chunk`, and `/finalize-chapter`; do not treat the same-named CLI commands as the default production path for real projects.
8. 执行 `update-canon`，把章节结果回写到 `runtime_facts/` 和 `published/effective_views/`

## 常用命令

```powershell
python app.py ensure-prereq demo_novel chapter_planning --chapter-id ch001
python app.py authoring-room demo_novel --scope failure-mode-policy
python app.py confirm-stage demo_novel authoring_setup --scope failure-mode-policy
python app.py confirm-stage demo_novel chapter_planning --chapter-id ch001
python app.py build-permission-pack demo_novel --chapter-id ch001
python app.py retrieve-assets demo_novel --chapter-id ch001
python app.py compile-context demo_novel --chapter-id ch001
python app.py export-prompt-pack demo_novel --chapter-id ch001 --mode trial
python app.py update-canon demo_novel --chapter-id ch001
python app.py validate-stage-schemas demo_novel --chapter-id ch001
python app.py audit-v2-paths demo_novel
python app.py run-v201-skill-contract-regression
```

## 回归与生产验收

当前 v2 主入口：

```powershell
.\.venv\Scripts\python.exe app.py run-v200-focused-regressions
.\.venv\Scripts\python.exe app.py run-v200-acceptance-test
.\.venv\Scripts\python.exe app.py run-v201-skill-contract-regression
.\.venv\Scripts\python.exe app.py run-v200-production-acceptance --project-id v200_prod_probe --chapter-count 3
```

- `run-v200-focused-regressions`：输出到工作区根目录的 `test/v2.0.0-test/`
- `run-v200-acceptance-test`：重建 clean fixture，汇总 focused regression 与 legacy 对照报告
- `run-v200-production-acceptance`：在 `projects/<project_id>/` 下走真实三章生产验收，并把 prompt trace、报告和问题记录写到 `logs/production_acceptance/`
- `run-v201-skill-contract-regression`：检查 README、CLAUDE.md、skills、agents、docs、prompt trace 和 audit 的 v2.0.1 wording/path contract
- 如果确需直接调用内容脚本做受控回归，请额外传 `--allow-regression-content`；官方回归/验收入口已自动打开这层白名单。 / If you must call a content script directly for a controlled regression run, add `--allow-regression-content`; the official regression and acceptance entrypoints already enable that whitelist automatically.

最新 focused regression 已额外加入初稿多样性探针，会提前拦截 `draft_chapter` 回退到重复起手或近重复段落的情况，不必等到生产验收才暴露。

## 仓库说明

- `.claude/skills/`：Claude Code 工作流入口
- `.claude/agents/`：代理职责和协作边界
- `projects/`：真实项目目录
- `test/`：回归与验收输出目录
- `scripts/`：CLI、校验器和回归脚本
- `app.py`：命令行入口

## 当前边界

当前版本仍然是文件型工作流，不引入数据库和前端。生产质量依赖目录契约、阶段 gate、review/rewrite 和 runtime facts 回写链路，而不是会话上下文本身。
