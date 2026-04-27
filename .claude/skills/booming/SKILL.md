---
name: booming
description: 生成高烈度改局 planning branch proposal，只产出分支提案，不直接写正式 chapter planning 产物。
argument-hint: "<project-id> [chapter-id] [brief]"
disable-model-invocation: true
---

# booming

用于章节规划阶段的高烈度改局分支。它只调用：

```bash
python app.py booming <project_id> --chapter-id <chapter_id> --brief "<强化要求>"
```

约束：

- 只产出 `chapters/<chapter_id>/planning_branches/*.json`。
- 不直接写 `chapter_goal.json`、`chapter_outline.json` 或正式 source assets。
- 用户选择后，再调用 `python app.py merge-planning-branch <project_id> --chapter-id <chapter_id> --branch-file <branch_file>` 生成 `chapter_planning` proposal。

## 阶段产物契约
- 输入文件：`projects/$0/published/effective_views/authoring_view.json`、`projects/$0/chapters/${1:-ch001}/chapter_plan_source.json`、`projects/$0/chapters/${1:-ch001}/chapter_goal.json`。
- 输出文件：`projects/$0/chapters/${1:-ch001}/planning_branches/*.json`，状态为 `proposal`。
- 禁止行为：不要直接写正式 `chapter_goal.json`、`chapter_outline.json`、`scene_beats.json` 或任何 `source_assets/*`；不要绕过 `merge-planning-branch` 和 `confirm-stage`。
