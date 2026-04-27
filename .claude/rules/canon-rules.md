# Canon 规则

## 基本原则

1. canon 是唯一真相层，assets 是冷资产层。
2. 公共信息进入 `*_public.json`，隐藏信息进入 `*_hidden.json`。
3. 任何状态更新都以覆盖当前有效状态为准，不追加无效历史。

## 回写要求

1. `chapter_delta.json` 是章节回写唯一入口。
2. `update_canon.py` 负责同步世界信息、人物关系、开放钩子与摘要。
3. 回写完成后必须更新 `workflow/progress.json` 和 `workflow/current_stage.json`。
