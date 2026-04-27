# 故事核心规则

## 目标

保证故事立项、卷状态和长期主线在多会话中保持稳定。

## 执行规则

1. `story_promise.json` 是题材、读者承诺、主线驱动的唯一真相入口。
2. `arc_state.json` 只记录当前卷有效状态，不保存历史废稿。
3. 章节规划必须同时参考 `story_promise.json`、`arc_state.json` 和 `recent_summary.md`。
4. 若故事方向与 `forbidden_drift` 冲突，必须停止生成并回到规划阶段。
