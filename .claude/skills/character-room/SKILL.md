---
name: character-room
description: "为单张角色卡生成或修订 proposal，并通过 scoped confirm-stage materialize。Use when a character card needs creation, revision, lifecycle change, or reactivation."
argument-hint: "<project-id> <character-id> [change-brief]"
disable-model-invocation: true
---

# 角色卡增量提案

## 参数
- `$0`：`project_id`
- `$1`：`character_id`
- `$2`：可选，本轮角色卡修订说明

## 执行步骤
1. 读取 `projects/$0/source_assets/story_setup/character_cards/manifest.json`、`projects/$0/source_assets/story_setup/character_cards/$1.json`、`projects/$0/source_assets/story_setup/story_setup_brief.json` 与 `story_core_asset.json`。
2. 新建角色时优先调用 `character-designer`；已有角色增量修订时优先调用 `asset-reviser`。
3. 生成 `proposal_scope=character-card` 的 `workflow/pending_confirmations/story_setup.json`，`proposed_files` 只包含目标 `character_cards/$1.json` 的 proposal 内容；`lifecycle_status` 必须显式给出。
4. 只有在用户明确确认后，运行 `python app.py confirm-stage "$0" story_setup --scope character-card --asset-id "$1"`。
5. 读取 `projects/$0/source_assets/story_setup/character_cards/manifest.json`、`projects/$0/published/effective_views/character_view.json` 与 `projects/$0/source_assets/story_setup/story_thread_pack.json`，确认 scoped publish 已同步 manifest 与 active projection。
6. 返回中文摘要，并说明是否需要继续修订 `/worldbook-room` 或回到 `/story-room`。

## 阶段产物契约
- 输入文件：`projects/$0/source_assets/story_setup/character_cards/manifest.json`、`projects/$0/source_assets/story_setup/character_cards/$1.json`、`projects/$0/source_assets/story_setup/story_setup_brief.json`、`projects/$0/source_assets/story_setup/story_core_asset.json`。
- 输出文件：先生成 `projects/$0/workflow/pending_confirmations/story_setup.json`；只有在 `confirm-stage` 后，才正式落 `projects/$0/source_assets/story_setup/character_cards/$1.json`、`character_cards/manifest.json`、`story_thread_pack.json`、`published/effective_views/character_view.json`。
- 禁止行为：不要回退到旧单文件角色卡产物；不要绕过 `confirm-stage` 直接落正式角色卡；不要漏掉 `lifecycle_status`；不要直接手写 `published/effective_views/character_view.json`。
