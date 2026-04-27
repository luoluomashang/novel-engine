---
name: update-canon
description: "把 final.md、runtime facts 和 evidence 应用到 effective views、workflow 与章节归档。Use when a chapter is finalized and ready to persist."
argument-hint: "<project-id> [chapter-id]"
disable-model-invocation: true
---

# 回写真相层

## 参数
- `$0`：`project_id`
- `$1`：可选，`chapter_id`，默认 `ch001`

## 执行步骤
1. 先运行 `python app.py ensure-prereq "$0" canon_update --chapter-id "${1:-ch001}"`。
2. 运行安全辅助命令：`python app.py update-canon "$0" --chapter-id "${1:-ch001}"`。
3. 读取 `projects/$0/runtime_facts/apply_reports/${1:-ch001}.json`、`projects/$0/logs/recent_summary.md`、`workflow/current_stage.json`、`assets/chapter_archive/${1:-ch001}.md`，确认应用完成。
4. 返回中文摘要，并建议进入下一章 `/chapter-room`。

## 阶段产物契约
- 输入文件：`projects/$0/chapters/${1:-ch001}/final.md`、`projects/$0/runtime_facts/chapter_deltas/${1:-ch001}.json`、`view_change_evidence/${1:-ch001}.json`。
- 输出文件：`projects/$0/runtime_facts/apply_reports/${1:-ch001}.json`、`projects/$0/logs/recent_summary.md`、`projects/$0/assets/chapter_archive/${1:-ch001}.md`、`projects/$0/workflow/current_stage.json`、`workflow/progress.json`、下一章 seed skeleton。
- 禁止行为：不要跳过 runtime facts 和 evidence 直接扫正文推断状态；不要写无出处回写；不要把 legacy canon 文件当主状态层。

