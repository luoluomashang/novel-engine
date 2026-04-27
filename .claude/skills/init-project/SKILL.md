---
name: init-project
description: "初始化一个新的 Novel Engine 项目骨架。Use when creating a fresh project under projects/ before any reference analysis or story setup."
argument-hint: "<project-id> [title] [genre] [platform-target] [hook]"
disable-model-invocation: true
---

# 初始化项目

## 参数
- `$0`：`project_id`
- `$1`：可选，书名
- `$2`：可选，题材
- `$3`：可选，目标平台
- `$4`：可选，一句话卖点

## 执行步骤
1. 若 `$0` 缺失，立即要求用户补齐 `project_id`。
2. 从项目根目录运行：`python app.py bootstrap "$0" --title "${1:-临时书名}" --genre "${2:-未定类型}" --platform-target "${3:-未定平台}" --hook "${4:-}"`。
3. 读取生成后的 `projects/$0/workflow/current_stage.json`、`projects/$0/source_assets/story_setup/story_core_asset.json` 与 `projects/$0/source_assets/story_setup/story_setup_brief.json`，确认初始化成功。
4. 用中文返回摘要，并建议下一步进入 `/analyze-reference` 或 `/story-room`。

## 约束
- 这是结构性步骤，允许调用 `app.py bootstrap`。
- 不要在初始化阶段自行补写用户没有提供的长设定。

## 阶段产物契约
- 输入文件：无既有项目文件；只依赖用户提供的 `project_id`、书名、题材、平台和一句话卖点。
- 输出文件：`projects/$0/workflow/current_stage.json`、`projects/$0/workflow/progress.json`、`projects/$0/source_assets/story_setup/story_core_asset.json`、`projects/$0/source_assets/story_setup/story_setup_brief.json`、`projects/$0/runtime_facts/chapter_deltas/ch001.json` 等 v2 项目骨架文件。
- 禁止行为：不要跳过 bootstrap 直接手搓零散目录；不要回退到旧版 `canon/` 目录；不要在初始化阶段伪造超出用户输入的长篇故事设定。

