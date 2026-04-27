---
name: rewrite-chunk
description: "根据 rewrite plan 和用户意图局部重写正文片段，并修补邻接连续性。Use when review_annotations and rewrite_plan are ready."
argument-hint: "<project-id> [chapter-id]"
disable-model-invocation: true
---

# 定向重写片段

## 参数
- `$0`：`project_id`
- `$1`：可选，`chapter_id`，默认 `ch001`

## 执行步骤
1. 先运行 `python app.py ensure-prereq "$0" chunk_rewrite --chapter-id "${1:-ch001}"`。
2. 若 `rewrite_plan.json` 不存在，先根据 `review_annotations.json` 和用户要求补写计划；只有在用户明确要求自动计划时，才允许调用 `python app.py build-rewrite-plan ...`。
3. 调用 `rewrite-agent`，直接改写 `projects/$0/chapters/${1:-ch001}/draft.md`。
4. 重写完成后，允许调用 `python app.py fix-local-continuity "$0" --chapter-id "${1:-ch001}"` 修补衔接。
5. 不要运行 `python app.py rewrite-chunk` 作为 Claude Code 主路径。
6. 返回中文摘要，并建议重新进入 `/review-chapter`。

## 阶段产物契约
- 输入文件：`projects/$0/chapters/${1:-ch001}/draft.md`、`review_annotations.json`、`rewrite_plan.json`。
- 输出文件：更新后的 `projects/$0/chapters/${1:-ch001}/draft.md`、`projects/$0/logs/rewrite_${1:-ch001}.json`。
- 禁止行为：不要整章推倒重写；不要无视 `must_keep` 和邻接衔接要求；不要把 review 阶段问题留到定稿后再补。

