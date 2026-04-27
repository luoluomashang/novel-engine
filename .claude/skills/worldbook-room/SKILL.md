---
name: worldbook-room
description: "为单条世界书资产生成或修订 proposal，并通过 scoped confirm-stage materialize。Use when a worldbook entry needs creation, revision, lifecycle change, or enable/disable updates."
argument-hint: "<project-id> <entry-id> [change-brief]"
disable-model-invocation: true
---

# 世界书增量提案

## 参数
- `$0`：`project_id`
- `$1`：`entry_id`
- `$2`：可选，本轮世界条目修订说明

## 执行步骤
1. 读取 `projects/$0/source_assets/story_setup/worldbook_entries/manifest.json`、`projects/$0/source_assets/story_setup/worldbook_entries/$1.json`、`projects/$0/source_assets/story_setup/story_setup_brief.json` 与 `story_core_asset.json`。
2. 新建条目时优先调用 `worldbook-designer`；已有条目增量修订时优先调用 `asset-reviser`。
3. 生成 `proposal_scope=worldbook-entry` 的 `workflow/pending_confirmations/story_setup.json`，`proposed_files` 只包含目标 `worldbook_entries/$1.json` 的 proposal 内容；`binding_scope`、`enabled`、`lifecycle_status` 必须显式给出。
4. 只有在用户明确确认后，运行 `python app.py confirm-stage "$0" story_setup --scope worldbook-entry --asset-id "$1"`。
5. 读取 `projects/$0/source_assets/story_setup/worldbook_entries/manifest.json`、`projects/$0/published/effective_views/world_view.json` 与 `projects/$0/source_assets/story_setup/story_thread_pack.json`，确认 scoped publish 已同步 manifest 与 active projection。
6. 返回中文摘要，并说明是否需要继续修订 `/character-room` 或回到 `/story-room`。

## 阶段产物契约
- 输入文件：`projects/$0/source_assets/story_setup/worldbook_entries/manifest.json`、`projects/$0/source_assets/story_setup/worldbook_entries/$1.json`、`projects/$0/source_assets/story_setup/story_setup_brief.json`、`projects/$0/source_assets/story_setup/story_core_asset.json`。
- 输出文件：先生成 `projects/$0/workflow/pending_confirmations/story_setup.json`；只有在 `confirm-stage` 后，才正式落 `projects/$0/source_assets/story_setup/worldbook_entries/$1.json`、`worldbook_entries/manifest.json`、`story_thread_pack.json`、`published/effective_views/world_view.json`。
- 禁止行为：不要回退到旧单文件世界书产物；不要绕过 `confirm-stage` 直接落正式世界书条目；不要漏掉 `binding_scope`、`enabled` 或 `lifecycle_status`；不要直接手写 `published/effective_views/world_view.json`。
