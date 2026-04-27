---
name: build-dna
description: "根据参考拆解结果编译 style_dna、scene_formulas、reader_hook_map、banned_patterns 和 prose_constraints。Use when source_assets/reference_analysis/reference_summary.json and reports/ already exist."
argument-hint: "<project-id>"
disable-model-invocation: true
---

# 编译创作DNA

## 参数
- `$0`：`project_id`

## 执行步骤
1. 先运行 `python app.py ensure-prereq "$0" story_setup` 前的 DNA 生成前置检查：如果参考拆解结果缺失，立刻停止。
2. 调用 `style-miner` 子代理，基于 `projects/$0/source_assets/reference_analysis/reference_summary.json` 与 `projects/$0/source_assets/reference_analysis/reports/*.json` 直接写入：
	- `projects/$0/source_assets/dna/dna_manifest.json`
	- `projects/$0/source_assets/dna/style_dna.json`
	- `projects/$0/source_assets/dna/scene_formulas.json`
	- `projects/$0/source_assets/dna/reader_hook_map.json`
	- `projects/$0/source_assets/dna/banned_patterns.json`
	- `projects/$0/source_assets/dna/prose_constraints.json`
3. 不要运行 `python app.py build-dna "$0"` 或 `scripts/build_dna.py` 生成内容；这些脚本只保留给测试与回归。
4. 结果要可直接约束后续 `story-room / chapter-room / draft-chapter`。
5. 返回中文摘要，并建议进入 `/story-room`。

## 阶段产物契约
- 输入文件：`projects/$0/source_assets/reference_analysis/reference_summary.json`、`projects/$0/source_assets/reference_analysis/reports/*.json`。
- 输出文件：`projects/$0/source_assets/dna/dna_manifest.json`、`projects/$0/source_assets/dna/style_dna.json`、`scene_formulas.json`、`reader_hook_map.json`、`banned_patterns.json`、`prose_constraints.json`。
- 禁止行为：不要运行 `python app.py build-dna` 或 `scripts/build_dna.py` 代写内容；不要把产物写回旧版 `analysis/` 目录；不要生成只展示结果、无法下游消费的宽泛总结。

