---
name: story-room
description: "根据 DNA 资产生成 story setup proposal，必要时调用 discussion agents，并通过 confirm-stage 落正式 bundle 或 scoped publish。Use when source_assets/dna/* is ready or story setup needs revision."
argument-hint: "<project-id>"
disable-model-invocation: true
---

# 故事立项

## 参数
- `$0`：`project_id`

## 执行步骤
1. 先运行 `python app.py ensure-prereq "$0" story_setup`。
2. 如果本轮是 discussion/proposal 路径，先让 `requirement-analyst` 输出需求摘要，再让 `story-architect`、`character-designer`、`worldbook-designer` 组合生成 proposal fragment；增量修订统一交给 `asset-reviser`。
3. 运行 `python app.py story-room "$0"`，生成 `workflow/pending_confirmations/story_setup.json`。
4. 读取 proposal，确认 `story_setup_brief.json`、`story_core_asset.json`、`character_cards/manifest.json`、`character_cards/<character_id>.json`、`worldbook_entries/manifest.json`、`worldbook_entries/<entry_id>.json`、`story_thread_pack.json` 的预览内容是否成立。
5. 只有在用户明确确认后，运行 `python app.py confirm-stage "$0" story_setup --scope bundle`；如果是后续单资产修订，则运行 `python app.py confirm-stage "$0" story_setup --scope character-card --asset-id "<character_id>"` 或 `python app.py confirm-stage "$0" story_setup --scope worldbook-entry --asset-id "<entry_id>"`。
6. 读取 `projects/$0/source_assets/story_setup/story_setup_brief.json`、`projects/$0/source_assets/story_setup/story_core_asset.json`、`projects/$0/published/effective_views/story_view.json` 与 `projects/$0/workflow/view_readiness_report.json`，确认 story setup 已进入 bridge 可消费态。
7. 返回中文摘要，并建议 bundle 场景进入 `/chapter-room`，单资产场景进入 `/character-room` 或 `/worldbook-room`。

## 阶段产物契约
- 输入文件：`projects/$0/source_assets/dna/style_dna.json`、`projects/$0/source_assets/dna/scene_formulas.json`、`projects/$0/source_assets/dna/reader_hook_map.json`、`projects/$0/source_assets/dna/banned_patterns.json`、`projects/$0/source_assets/dna/prose_constraints.json`。
- 输出文件：先生成 `projects/$0/workflow/pending_confirmations/story_setup.json`；只有在 `confirm-stage` 后，才正式落 `projects/$0/source_assets/story_setup/story_setup_brief.json`、`story_core_asset.json`、`character_cards/manifest.json`、`character_cards/<character_id>.json`、`worldbook_entries/manifest.json`、`worldbook_entries/<entry_id>.json`、`story_thread_pack.json`、`story_setup_manifest.json`。
- 禁止行为：不要绕过 `confirm-stage` 直接把 proposal 当正式资产；不要直接手写 `published/effective_views/*.json`；不要读取或回写旧版 analysis/canon 目录；discussion agents 只能输出 proposal-only 结果，不能直接 materialize 正式 source assets；不要把隐藏真相提前写进公开消费字段。

