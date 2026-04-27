---
name: compile-context
description: "检索 effective views 与章节归档，并生成当前章节的 published compiled packs。Use when scene beats, context_permission_source, and context_query are ready."
argument-hint: "<project-id> [chapter-id]"
disable-model-invocation: true
---

# 编译章节上下文

## 参数
- `$0`：`project_id`
- `$1`：可选，`chapter_id`，默认 `ch001`

## 执行步骤
1. 先运行 `python app.py ensure-prereq "$0" context_compile --chapter-id "${1:-ch001}"`。
2. 调用 `canon-librarian` 子代理，先完成 effective views 与章节归档的召回判断。
3. 然后依次运行安全辅助命令：
	- `python app.py build-permission-pack "$0" --chapter-id "${1:-ch001}"`
	- `python app.py retrieve-assets "$0" --chapter-id "${1:-ch001}"`
	- `python app.py compile-context "$0" --chapter-id "${1:-ch001}"`
4. 读取 `projects/$0/published/compiled/chapters/${1:-ch001}/permission_pack.json`、`context_pack.json`、`retrieval_bundle.json`，确认编译结果可用。
5. 返回中文摘要，并建议进入 `/draft-chapter`。

## 阶段产物契约
- 输入文件：`projects/$0/chapters/${1:-ch001}/scene_beats.json`、`context_permission_source.json`、`context_query.json`、`projects/$0/published/effective_views/*.json`、`assets/chapter_archive/*.md`。
- 输出文件：`projects/$0/published/compiled/chapters/${1:-ch001}/permission_pack.json`、`context_pack.json`、`context_pack.md`、`retrieval_bundle.json`、`compiled_pack_manifest.json`。
- 禁止行为：不要把 hidden canon 无界扩读进上下文；不要省略 `source_notes`、`context_source_priority`、`retrieval_boundary` 这类边界信息；不要把 legacy mirror 当主 contract。

