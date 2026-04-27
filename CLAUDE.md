# Novel Engine v2 规则入口

## Claude Code 入口

- 本项目面向 `novel-engine/` 根目录下的新会话使用 Claude Code。
- 默认主代理由 `.claude/settings.json` 指向 `orchestrator`。
- 工作流入口统一放在 `.claude/skills/<skill-name>/SKILL.md`。
- 文档、skills、命令面统一使用 v2 信息消费分层：`source_assets -> published views / compiled packs -> runtime_facts -> workflow`。
- 当前 v2 回归主入口为 `python app.py run-v200-focused-regressions` 与 `python app.py run-v200-acceptance-test`。

## v2 目录分层

- `source_assets/`：长期稳定的输入资产。故事立项正式产物只落在这里。
- `published/base_views/`：从 source assets 投影出的基础视图。
- `published/effective_views/`：`base views + runtime facts` 合成后的当前有效消费视图。
- `published/compiled/chapters/<chapter_id>/`：按章编译后的 `retrieval_bundle`、`permission_pack`、`context_pack`、`prompt_pack`。
- `runtime_facts/`：章节定稿后生成的事实级 delta、evidence、apply report。
- `workflow/`：阶段能力、freshness、evidence completeness、runtime conflict 等控制平面报告。
- `logs/`：摘要、schema 校验、trace、draft/rewrite 指标等日志。

## 可调用工作流

- `/init-project`：初始化项目骨架，可调用 `python app.py bootstrap ...`。
- `/analyze-reference`：真实参考作品拆解，由 `style-miner` 子代理直写参考分析资产。
- `/build-dna`：创作 DNA 编译，由 `style-miner` 子代理直写 DNA 资产。
- `/story-room`：故事立项，先生成待确认 proposal，经用户确认后再落正式 `source_assets/story_setup/*`。
- `/authoring-room`：写作交互预设与工作流 contract，先生成待确认 proposal，经用户确认后再 scoped publish 到 `source_assets/authoring_setup/*` 并刷新 `published/effective_views/authoring_view.json`。
- `/character-room`：单角色卡 proposal/revise，先生成 `proposal_scope=character-card` 的待确认提案，经用户确认后再做 scoped publish。
- `/worldbook-room`：单世界条目 proposal/revise，先生成 `proposal_scope=worldbook-entry` 的待确认提案，经用户确认后再做 scoped publish。
- `/chapter-room`：章节规划，先生成待确认 proposal，经用户确认后再落正式 `chapter_alignment_card / chapter_goal / chapter_outline`。
- `/scene-room`：场景规划，先生成待确认 proposal，经用户确认后再落正式 `scene_beats / context_permission_source / context_query`。
- `/plan-revise`：规划回修，读取 `trial_report.json`、`review_report.json` 或用户反馈，对 `chapter_plan_source.json` / `scene_plan_source.json` 做 proposal-only diff，并重新生成 scoped planning proposal。
- `/compile-context`：上下文编译，允许调用安全脚本生成章节级 compiled packs。
- `/draft-chapter`：试写或整章生成，由 `draft-writer` 子代理直写正文文件。
- `/review-chapter`：先走 `guard-agent`，再走 `annotation-agent`，生成 canonical `review_report.json` 与 chunk 标注。
- `/rewrite-chunk`：由 `rewrite-agent` 直改正文，并可调用 `fix-local-continuity.py` 修补衔接。
- `/finalize-chapter`：主线程落 `final.md`、`runtime_facts/chapter_deltas/*.json`、`view_change_evidence/*.json`。
- `/update-canon`：允许调用安全脚本应用 runtime facts，刷新 effective views、workflow 与章节归档。

## 默认语言

- 默认输出语言为简体中文。
- 除代码、路径、文件名、JSON key 外，不使用英文作为正文说明语言。
- skill 摘要、审阅意见、错误提示、下一步建议，一律使用中文。

## 核心原则

- 文件是真相，聊天上下文只是缓存。
- `source_assets` 是长期输入层，`effective_views` 是当前有效消费层，`runtime_facts` 是章节结果层。
- orchestrator 只负责调度，不直接生产正文内容。
- discussion 型 subagent 只允许输出 proposal、field patch 或 assumptions/open questions，不能直接 materialize 正式 source assets。
- authoring discussion 型 subagent 只允许输出 proposal、field patch 或 assumptions/open questions，不能直接 materialize `source_assets/authoring_setup`。
- planning discussion 型 subagent 只允许输出 `chapter_plan_source` / `scene_plan_source` 的 proposal fragment、field patch 或 assumptions/open questions，不能直接 materialize 正式 chapter/scene contract。
- 正文生成只能读取章节级 `published/compiled/chapters/<chapter_id>/context_pack.json`、`permission_pack.json` 和 `scene_beats.json`。
- 所有回写必须经过 `runtime facts -> evidence -> effective view rebuild`，禁止无出处回写。

## Claude Code 路径限制

- 不要用 `python app.py draft-chapter`、`review-chapter`、`rewrite-chunk`、`finalize-chapter` 作为 Claude Code 内容生产主路径；这些脚本保留给测试和回归。
- 这些内容脚本现在有代码级硬 gate：默认拒绝真实项目，只有官方回归/验收入口、显式 `--allow-regression-content`，或环境变量 `NOVEL_ENGINE_ALLOW_CONTENT_SCRIPTS=1` 才会放行。 / These content scripts now have a code-level hard gate: real projects are blocked by default, and they only run through official regression/acceptance entrypoints, the explicit `--allow-regression-content` flag, or `NOVEL_ENGINE_ALLOW_CONTENT_SCRIPTS=1`.
- `story-room`、`chapter-room`、`scene-room` 可以作为 proposal 生成器调用，但正式落盘必须额外执行 `confirm-stage`。
- 可调用的安全辅助脚本仅限：`bootstrap`、`ensure-prereq`、`story-room`、`authoring-room`、`chapter-room`、`scene-room`、`confirm-stage`、`build-permission-pack`、`retrieve-assets`、`compile-context`、`validate-consistency`、`validate-spoiler`、`validate-ai-style`、`fix-local-continuity`、`update-canon`、`export-prompt-pack`、`validate-stage-schemas`、`audit-claude-code-setup`、`audit-v2-paths`、`migrate-v2-layout`。
- 规划阶段若走脚本 proposal 路径，必须在用户确认后再推进下一阶段；确认前不得把 proposal 当正式章节合同或 source assets 使用。
- story setup 的正式 materialize 统一通过 `confirm-stage story_setup --scope bundle|character-card|worldbook-entry --asset-id ...`；discussion/proposal 路径不允许直接写 ready 状态。
- authoring_setup 的正式 materialize 统一通过 `confirm-stage authoring_setup --scope bundle|playbook|input-policy|output-policy|failure-mode-policy|branch-registry`；discussion/proposal 路径不允许直接写 `published/effective_views/authoring_view.json`。

## 生产路径与回归路径边界

- 生产路径：通过 `.claude/skills/*/SKILL.md` 和 `.claude/agents/*.md` 按阶段契约推进；其中 story/chapter/scene 允许委托给 proposal 脚本生成待确认结果，但 draft/review/rewrite/final 仍不得委托给脚本代写。
- 回归路径：当前主回归链路使用 `python app.py run-v200-focused-regressions` 与 `python app.py run-v200-acceptance-test`；`run-acceptance`、`run-real-chain-test`、`run-v112-prompt-trace-test`、`run-v115-prompt-trace-test`、`run-v114-focused-regressions`、`run-v114-acceptance-test`、`run-v115-focused-regressions`、`run-v116-focused-regressions` 已降级为 legacy/historical，只用于旧版本回归对照。
- `run-v200-production-acceptance` 也属于受控回归/验收入口，会自动开启内容脚本白名单；不要依赖项目命名绕过默认 gate。 / `run-v200-production-acceptance` is also a controlled regression/acceptance entrypoint and automatically enables the content-script whitelist; do not rely on project naming to bypass the default gate.
- 允许在生产路径中调用的命令，只限不会代写内容的安全辅助命令；一旦命令会直接生成正文、章纲、beats、review 或 final，就必须退回 Claude 主线程或子代理直接写文件。
- 任何新会话都先判断自己处于生产路径还是回归路径，不允许混用同一轮结果。

## 阶段契约速记

- `story-room`：输入 `source_assets/dna/*.json`；先输出待确认 proposal，确认后正式落 `source_assets/story_setup/*`，并触发 bridge 可消费状态；单资产修订则通过 `character-room` / `worldbook-room` 走 scoped publish。
- `authoring-room`：输入 `source_assets/story_setup/*`、`source_assets/authoring_setup/*` 和 `published/effective_views/authoring_view.json`；先输出 `workflow/pending_confirmations/authoring_setup.json`，确认后按 scope 正式落 `project_playbook_asset.json`、`input_interpretation_policy.json`、`output_sidecar_contract.json`、`failure_mode_policy.json`、`planning_branch_registry.json`，并触发 authoring view bridge。
- `character-room`：输入 `story_setup_brief.json`、`story_core_asset.json`、`character_cards/manifest.json` 和目标角色卡；输出 `proposal_scope=character-card` 的待确认 proposal，确认后正式落单卡、manifest、thread pack 与 published views。
- `worldbook-room`：输入 `story_setup_brief.json`、`story_core_asset.json`、`worldbook_entries/manifest.json` 和目标世界条目；输出 `proposal_scope=worldbook-entry` 的待确认 proposal，确认后正式落单条目、manifest、thread pack 与 published views。
- `chapter-room`：输入 `published/effective_views/story_view.json`、`published/effective_views/progression_view.json`、`published/effective_views/authoring_view.json`、`logs/recent_summary.md`、`chapter_plan_source.json`；确认后正式落 `planning_manifest.json`、`chapter_alignment_card.json`、`chapter_goal.json`、`chapter_outline.json`。
- `scene-room`：输入 `chapter_goal.json`、`chapter_outline.json`、`published/effective_views/story_view.json`、`published/effective_views/authoring_view.json`、`thread_view.json`、`character_view.json`、`world_view.json`、`scene_plan_source.json`；确认后正式落 `planning_manifest.json`、`scene_beats.json`、`context_permission_source.json`、`context_query.json`。
- `plan-revise`：输入 `planning_manifest.json`、`chapter_plan_source.json`、`scene_plan_source.json`、当前 pending confirmation，以及可选 `trial_report.json` / `review_report.json`；输出 planning source 的 `field_patches` 和重新生成的 `chapter_planning` 或 `scene_planning` 待确认 proposal，不直接 patch 正式 contract。
- `compile-context`：输入 `scene_beats.json`、`context_permission_source.json`、`context_query.json`、`published/effective_views/*.json`；输出章节级 `retrieval_bundle.json`、`permission_pack.json`、`context_pack.json/.md`、`compiled_pack_manifest.json`。
- `draft-chapter`：输入章节级 `context_pack.json`、`permission_pack.json`、`scene_beats.json`；输出 `trial.md`/`draft.md`、`trial_report.json`、`logs/draft_metrics_*.json`。
- `review-chapter`：输入 `draft.md`、章节级 `permission_pack.json`、`logs/draft_metrics_*.json`；输出 canonical `chapters/<chapter_id>/review_report.json`、`review_annotations.json`。
- `rewrite-chunk`：输入 `draft.md`、`review_annotations.json`、`rewrite_plan.json`；输出更新后的 `draft.md` 和 `logs/rewrite_<chapter>.json`。
- `finalize-chapter`：输入 `draft.md`、canonical `review_report.json`、`review_annotations.json`、effective views；输出 `final.md`、`runtime_facts/chapter_deltas/*.json`、`view_change_evidence/*.json`、`finalize_report.json`。
- `update-canon`：输入 `final.md`、`runtime_facts/chapter_deltas/*.json`、`view_change_evidence/*.json`；输出 `runtime_facts/apply_reports/*.json`、`logs/recent_summary.md`、章节归档、workflow 状态和下一章 seed skeleton。

## 控制平面规则

- `workflow/capability_status.json` 表示阶段能力是否具备。
- `workflow/view_readiness_report.json` 与 `workflow/freshness_report.json` 表示 published views / compiled packs 是否 fresh。
- `workflow/evidence_completeness_report.json` 表示 runtime facts 与 evidence 的完整度。
- `workflow/runtime_conflict_report.json` 表示 runtime apply 或 view build 是否存在冲突。
- `validate-stage-schemas` 是目录契约层面的最终校验入口。

## 审阅与重写规则

- 不允许黑箱式整章覆盖重写。
- 审阅以 chunk 为最小单位。
- 重写时必须读取原 chunk、annotation、用户指令与邻接 chunk。
- review 未通过时禁止 finalize；没有 evidence 的变化禁止 update-canon。

## 子代理职责

- `style-miner`：拆书与 DNA 资产生成。
- `requirement-analyst`：把用户意图收口成 requirement summary、open questions 与 assumptions。
- `story-architect`：把 requirement summary 压成 `story_setup_brief` / `story_core_asset` 提案字段。
- `character-designer`：输出 proposal-only 的单角色卡资产定义。
- `worldbook-designer`：输出 proposal-only 的单世界条目资产定义。
- `playbook-architect`：输出 proposal-only 的 `project_playbook` 写法基线。
- `input-policy-designer`：输出 proposal-only 的 `input_policy` 解释策略。
- `output-contract-designer`：输出 proposal-only 的 `output_policy` / sidecar contract。
- `failure-mode-policy-designer`：输出 proposal-only 的 `failure_mode_policy` 治理规则。
- `branch-mode-designer`：输出 proposal-only 的 `planning_branch_modes` 设计。
- `asset-reviser`：输出 proposal-only 的 field patch，用于角色卡、世界条目、story setup 或 authoring_setup 增量修订。
- `canon-librarian`：从 effective views 与章节归档召回最小必要上下文。
- `chapter-requirement-analyst`：把章节自然语言需求压成 `chapter_plan_source` 的 proposal-only 字段。
- `chapter-architect`：基于 story/progression/recent summary 产出 proposal-only 章节结构与 alignment 决策。
- `scene-architect`：基于 chapter contracts 与 effective views 产出 proposal-only beat 策略、reveal 预算和 query/permission 意图。
- `beat-designer`：输出 proposal-only `beat_candidates` 与节奏拆分建议。
- `plan-reviser`：输出 planning source 的 field patch、proposal_scope / revision_mode 建议与 reconfirm 说明。
- `draft-writer`：只根据章节级 compiled packs 与 beats 直写正文。
- `guard-agent`：运行一致性、反剧透、反模板化检查并产出审查结论。
- `annotation-agent`：输出 `review_annotations.json`。
- `rewrite-agent`：根据 rewrite plan 局部改写正文。

