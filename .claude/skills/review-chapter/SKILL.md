---
name: review-chapter
description: "审阅章节正文，先做 guard 检查，再生成 chunk 标注。Use when draft.md exists and the chapter needs review before finalization."
argument-hint: "<project-id> [chapter-id]"
disable-model-invocation: true
---

# 审阅章节

## 参数
- `$0`：`project_id`
- `$1`：可选，`chapter_id`，默认 `ch001`

## 执行步骤
1. 先运行 `python app.py ensure-prereq "$0" chapter_review --chapter-id "${1:-ch001}"`。
2. 调用 `guard-agent`，运行一致性、剧透和 AI 风格检查，必要时写出审阅结论。
3. 再调用 `annotation-agent`，直接写入 `projects/$0/chapters/${1:-ch001}/review_annotations.json`。
4. 允许调用安全辅助命令：
	- `python app.py validate-consistency "$0" --chapter-id "${1:-ch001}"`
	- `python app.py validate-spoiler "$0" --chapter-id "${1:-ch001}"`
	- `python app.py validate-ai-style "$0" --chapter-id "${1:-ch001}"`
5. 不要运行 `python app.py review-chapter` 作为 Claude Code 主路径。
6. 返回中文摘要，并提示用户选择 accept / tune / rewrite / reject。

## 阶段产物契约
- 输入文件：`projects/$0/chapters/${1:-ch001}/draft.md`、`projects/$0/published/compiled/chapters/${1:-ch001}/permission_pack.json`、`projects/$0/logs/draft_metrics_${1:-ch001}.json`。
- 输出文件：`projects/$0/chapters/${1:-ch001}/review_report.json`、`review_annotations.json`。
- 禁止行为：不要直接改正文；不要绕过 permission pack 做越权审阅；不要把 legacy log mirror 当主 contract。

