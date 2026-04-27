# 章节规则

## 阶段顺序

1. 章节规划
2. 场景规划
3. 编译上下文
4. 试写正文
5. 生成正文
6. 章节审阅
7. 定向重写
8. 章节定稿
9. 回写真相层

## 文件约束

1. `chapter_goal.json` 负责定义本章必须完成的任务。
2. `scene_beats.json` 是正文组织结构的最小骨架。
3. `context_permission.json` 决定本章可写、可暗示、不可揭示的边界。
4. 任何正文生成都不得绕过 `compiled/current_context_pack.json`。
