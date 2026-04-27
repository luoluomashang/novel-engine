---
name: finalize-chapter
description: "把通过审阅的 draft 整理成 final.md，并生成 runtime facts 与 view change evidence。Use when review is complete and the chapter is ready to finalize."
argument-hint: "<project-id> [chapter-id]"
disable-model-invocation: true
---

# 章节定稿

## 参数
- `$0`：`project_id`
- `$1`：可选，`chapter_id`，默认 `ch001`

## 执行步骤
1. 先运行 `python app.py ensure-prereq "$0" chapter_finalize --chapter-id "${1:-ch001}"`。
2. 主线程直接读取 `draft.md`、`review_report.json`、`review_annotations.json` 和 effective views，写入：
	- `projects/$0/chapters/${1:-ch001}/final.md`
	- `projects/$0/runtime_facts/chapter_deltas/${1:-ch001}.json`
	- `projects/$0/runtime_facts/view_change_evidence/${1:-ch001}.json`
	- `projects/$0/chapters/${1:-ch001}/finalize_report.json`
3. runtime facts 必须是事实级变化，evidence 必须带正文锚点。
4. 不要运行 `python app.py finalize-chapter` 作为 Claude Code 主路径。
5. 返回中文摘要，并建议进入 `/update-canon`。

## 阶段产物契约
- 输入文件：`projects/$0/chapters/${1:-ch001}/draft.md`、`projects/$0/chapters/${1:-ch001}/review_report.json`、`review_annotations.json`、`projects/$0/published/effective_views/thread_view.json`、`character_view.json`、`relationship_view.json`。
- 输出文件：`projects/$0/chapters/${1:-ch001}/final.md`、`projects/$0/runtime_facts/chapter_deltas/${1:-ch001}.json`、`view_change_evidence/${1:-ch001}.json`、`projects/$0/chapters/${1:-ch001}/finalize_report.json`。
- 禁止行为：不要在 review 未通过时放行；不要跳过 evidence 直接回写结果；不要写无出处事实。

