# 当前章节上下文审计包

- 章节：ch001
- 状态：degraded
- 类型：audit
- 摘要：已为 ch001 编译上下文：角色 3 个，世界信息 0 条，开放钩子 2 条。 但 retrieval 存在 2 项告警，当前 pack 为降级结果。

## 故事核心
{
  "title_working": "执楔",
  "genre": "都市高武",
  "one_line_hook": "大一穷学生意外持有神明'芯片'，时空权能爽到飞却随时精神崩碎——没人知道为什么偏偏选中他，包括他自己。",
  "reader_emotion_target": [],
  "main_drive": "以普通人之躯硬撑神明之力（每次使用神楔代价为精神崩坏与身体损耗，无死亡硬线），查明来历不明的神楔真相并活到拯救世界那天，以凡人异数完成六大途径无法完成的终局",
  "forbidden_drift": [
    "旁白宣布升级：禁止叙述者口吻宣告'吴黎变强了'，权能成长只能通过实战行动与对话中他人反应体现",
    "总结腔收尾：禁止章末'这件事告诉了他……''他终于明白……'式总结，用行动或钩子收章",
    "文学化情感铺陈：禁止'某种莫名情绪涌上心头'式铺陈，情感只能通过骂人/沉默/笑/具体行为动作呈现",
    "无代价连续爽文：权能使用必须附带代价呈现，禁止连续三章以上无任何代价描写的纯爽段落",
    "独白说教腔：吴黎内心独白必须口语化自嘲，禁止出现正式文学沉思语气或自我升华式独白",
    "悲壮英雄主义结局：终局必须是英雄退休式平凡收尾，禁止以壮烈牺牲或神话化升华结束全书",
    "提前剧透神楔谜底：正式揭示节点前，任何面向读者的叙事均不得明示神楔选中机制的完整逻辑",
    "静态世界观独立铺陈：六大途径与帷幕设定禁止以超过3行的纯说明段呈现，必须嵌入对话或战斗动作中透出"
  ]
}

## 来源优先级
[
  {
    "source": "authoring_contract",
    "priority": 1,
    "reason": "输入解释、sidecar 和 failure-mode policy 是 writer/audit 正式约束。"
  },
  {
    "source": "story_core",
    "priority": 1,
    "reason": "主线承诺和平台约束优先于其他上下文。"
  },
  {
    "source": "permission_pack",
    "priority": 1,
    "reason": "越权边界与禁区必须先于正文消费。"
  },
  {
    "source": "scene_beats",
    "priority": 1,
    "reason": "当前章场景合同直接决定正文骨架。"
  },
  {
    "source": "relevant_characters",
    "priority": 2,
    "reason": "人物相关集只保留当前章出场与冲突需要。"
  },
  {
    "source": "relevant_hooks",
    "priority": 2,
    "reason": "只召回当前 thread 的开放钩子。"
  },
  {
    "source": "relevant_world_info",
    "priority": 3,
    "reason": "世界信息只保留当前关键词命中的最小必要集。"
  },
  {
    "source": "recent_archives",
    "priority": 4,
    "reason": "历史摘要只保留最近两章，不做无界扩读。"
  }
]

## 来源说明
{
  "priority_order": [
    {
      "source": "authoring_contract",
      "priority": 1,
      "reason": "输入解释、sidecar 和 failure-mode policy 是 writer/audit 正式约束。"
    },
    {
      "source": "story_core",
      "priority": 1,
      "reason": "主线承诺和平台约束优先于其他上下文。"
    },
    {
      "source": "permission_pack",
      "priority": 1,
      "reason": "越权边界与禁区必须先于正文消费。"
    },
    {
      "source": "scene_beats",
      "priority": 1,
      "reason": "当前章场景合同直接决定正文骨架。"
    },
    {
      "source": "relevant_characters",
      "priority": 2,
      "reason": "人物相关集只保留当前章出场与冲突需要。"
    },
    {
      "source": "relevant_hooks",
      "priority": 2,
      "reason": "只召回当前 thread 的开放钩子。"
    },
    {
      "source": "relevant_world_info",
      "priority": 3,
      "reason": "世界信息只保留当前关键词命中的最小必要集。"
    },
    {
      "source": "recent_archives",
      "priority": 4,
      "reason": "历史摘要只保留最近两章，不做无界扩读。"
    }
  ],
  "retrieval_sources": {
    "relevant_characters": [
      {
        "id": "lin_chang_xi",
        "source": "context_query.character_ids",
        "reason": "当前章节明确需要的人物相关集。",
        "priority": 2,
        "matched_requests": [
          "lin_chang_xi"
        ]
      },
      {
        "id": "wu_li",
        "source": "context_query.character_ids",
        "reason": "当前章节明确需要的人物相关集。",
        "priority": 2,
        "matched_requests": [
          "wu_li"
        ]
      },
      {
        "id": "ai_fei_nie_er",
        "source": "character_public fallback",
        "reason": "显式人物 query 未命中公开层别名，已按最小相关集回退。",
        "priority": 2,
        "matched_requests": []
      }
    ],
    "relevant_world_info": [],
    "relevant_hooks": [
      {
        "id": "hook_001",
        "source": "context_query.thread_ids",
        "reason": "仅保留与本章 thread / hook 直接相关的开放钩子。",
        "priority": 2,
        "matched_requests": [
          "thread_external_pressure"
        ]
      },
      {
        "id": "hook_002",
        "source": "open_hooks fallback",
        "reason": "显式 hook/thread query 未命中开放钩子条目，已按最小相关集回退。",
        "priority": 2,
        "matched_requests": []
      }
    ],
    "recent_archives": []
  },
  "stop_boundary": "命中角色最多 3 个、世界信息最多 2 条、开放钩子最多 2 条、最近章节最多 2 章后停止扩读。"
}

## Retrieval Health
{
  "passed": false,
  "status": "degraded",
  "issues": [
    "world query 非空，但未命中公开层世界信息；当前结果依赖 fallback。",
    "world query 非空，但 relevant_world_info 为空。"
  ],
  "requested_scopes": {
    "characters": 2,
    "world_info": 7,
    "hooks": 2
  },
  "hit_counts": {
    "characters": 3,
    "world_info": 0,
    "hooks": 2
  }
}

## Payload Boundary
{
  "writer_pack_path": "published/compiled/chapters/ch001/context_pack.json",
  "audit_pack_path": "published/compiled/chapters/ch001/context_audit_pack.json",
  "writer_only_rule": "writer-facing pack 只保留摘要化约束和最小相关集，不内联完整分析原文。",
  "audit_only_summary": "完整分析资产仅保留在 audit pack，用于审计和回归，不进入 writer-facing prompt。",
  "audit_payload_count": 3,
  "writer_pack_json_chars": 3124,
  "minimal_relevant_set_complete": false
}

## 当前卷状态
{
  "current_arc": "第一卷-异常逼近",
  "arc_goal": "以普通人之躯硬撑神明之力，查明神楔来历并活到拯救世界那天",
  "progression_baseline": {
    "current_arc": "第一卷-异常逼近",
    "arc_type": "崛起",
    "arc_goal": "以普通人之躯硬撑神明之力，查明神楔来历并活到拯救世界那天",
    "arc_pressure": [
      "异常暴露得越明显，追索就来得越快。",
      "本章必须让主角感到‘再暴露一次就会被更高层盯上’。"
    ],
    "next_payoff_targets": [
      "首章先立住危险门缝感和异常实锤，不急着直接兑现完整爽点。",
      "本章先把怀疑坐实，不做真正和解。"
    ]
  }
}

## Authoring Contract
{
  "input_policy": {
    "user_agency_mode": "用户输入先解释为世界内动作尝试、对话意图或决策边界，不直接替用户完成不可逆行动。",
    "action_attempt_translation": {
      "default": "把命令式输入转换为角色试图采取的可失败动作。",
      "requires_world_response": true
    },
    "dialogue_integration_mode": "用户给出的台词可改写为角色语气，但不得扩写成用户未授权的立场承诺。",
    "decision_boundary": [
      "生死、背叛、告白、阵营转换等强后果选择必须等待明确确认。",
      "可自动补齐动作前后的合理微反应，但不能替用户做战略级决定。"
    ],
    "auto_action_forbidden_types": [
      "不可逆牺牲",
      "永久关系定性",
      "重大阵营转换",
      "提前揭示隐藏真相"
    ],
    "implicit_expansion_rules": [
      "可补环境反应、动作阻力和对方试探。",
      "可补角色犹豫和代价感，但不能补出新世界事实。"
    ],
    "ooc_filter_rules": [
      "括号说明、系统指令和作者意图不得原样进入正文。",
      "现代平台词、AI 词和规划术语必须转为世界内可感知表达或丢弃。"
    ],
    "retry_when_ambiguous": [
      "用户输入同时可能代表动作和设定改写时，优先生成 proposal 或追问。",
      "输入会改变已确认终点时，不直接写入正式规划。"
    ]
  },
  "output_policy": {
    "summary_policy": {
      "allowed": true,
      "placement": "sidecar_only",
      "forbidden_in_prose": true
    },
    "state_delta_policy": {
      "allowed": true,
      "placement": "sidecar_only",
      "fact_layer_write_requires_finalize": true
    },
    "option_policy": {
      "allowed": true,
      "max_options": 4,
      "must_be_world_actionable": true
    },
    "display_block_policy": {
      "allowed_blocks": [
        "summary",
        "state_delta",
        "options",
        "warnings"
      ],
      "display_only_not_fact": [
        "summary",
        "options",
        "warnings"
      ]
    },
    "trigger_rules": [
      "用户需要选择时允许 options sidecar。",
      "章节或场景结束时允许 summary 和 state_delta sidecar。",
      "正文内部不得插入作者解释块。"
    ],
    "meta_leak_forbidden": [
      "本章功能",
      "读者会看到",
      "作为AI",
      "创作意图是",
      "下面将"
    ],
    "writer_visible_only_blocks": [
      "beat_contract",
      "failure_mode_checklist",
      "planning_notes"
    ],
    "chapter_end_policy": {
      "requires_hook": true,
      "sidecar_after_prose_only": true,
      "no_author_summary_inside_final_paragraph": true
    }
  },
  "failure_mode_policy": {
    "draft_blacklist": [
      "meta_commentary",
      "explanation_tone",
      "user_input_restatement",
      "cliche_templates",
      "modern_register_leak"
    ],
    "hard_banned_patterns": [
      "作为AI",
      "本章主要讲述",
      "为了推动剧情",
      "读者可以看到",
      "接下来他将"
    ],
    "rewrite_not_rephrase_rules": [
      "如果问题是结构性空转，重排行动链，不只替换词语。",
      "如果问题是解释腔，改成角色动作、对话或可见后果。",
      "如果问题是结果先行，先写压力触发，再写角色反应和结果。"
    ],
    "stage_bindings": {
      "chapter_planning": [
        "planning_blacklist",
        "rewrite_not_rephrase_rules"
      ],
      "scene_planning": [
        "planning_blacklist"
      ],
      "draft": [
        "draft_blacklist"
      ],
      "review": [
        "final_review_blacklist",
        "allowlist_exceptions"
      ],
      "finalize": [
        "hard_banned_patterns",
        "rewrite_not_rephrase_rules"
      ]
    }
  },
  "authoring_view_build_id": "view-build:2026-04-26T13:59:11+00:00"
}

## 最近摘要
当前暂无已定稿历史章节。

## 相关角色
[
  {
    "id": "lin_chang_xi",
    "character_id": "lin_chang_xi",
    "name": "林长熙",
    "role": "love_interest_1",
    "appearance": "",
    "current_situation": "主动低调，隐藏守护途径觉醒者身份",
    "known_ability": "守护吴黎，确保他安全",
    "reader_expectation": ""
  },
  {
    "id": "wu_li",
    "character_id": "wu_li",
    "name": "吴黎",
    "role": "protagonist",
    "appearance": "",
    "current_situation": "被动应对中",
    "known_ability": "先活下去，再弄清神楔为何会出现在自己手里",
    "reader_expectation": ""
  },
  {
    "id": "ai_fei_nie_er",
    "character_id": "ai_fei_nie_er",
    "name": "艾菲涅尔·因茨贝特",
    "role": "love_interest_3",
    "appearance": "",
    "current_situation": "以交换生身份进入吴黎的生活半径，对异常现象保持高敏感观察，但不会公开承认自己的真实判断标准。",
    "known_ability": "完成交换学习与学术交流，并以专业名义接触与古代遗迹和异常记录相关的公开线索。",
    "reader_expectation": ""
  }
]

## 相关世界信息
[]

## 当前开放钩子
[
  {
    "id": "hook_001",
    "owner_thread": "thread_external_pressure",
    "description": "大一穷生捡到神明位格核心，时空权能随用随崩，偏偏没人知道为什么是他",
    "priority": "high",
    "status": "open"
  },
  {
    "id": "hook_002",
    "owner_thread": "thread_harem_arc",
    "description": "本章只回答‘异常不是错觉’，不回答‘异常从何而来’。",
    "priority": "medium",
    "status": "open"
  }
]

## 召回停止边界
{
  "minimal_relevant_set": {
    "character_limit": 3,
    "world_info_limit": 2,
    "hook_limit": 2,
    "recent_archive_limit": 2
  },
  "stop_boundary": "命中角色最多 3 个、世界信息最多 2 条、开放钩子最多 2 条、最近章节最多 2 章后停止扩读。"
}

## Scene Beats
[
  {
    "beat_id": 1,
    "beat_type": "opening_pressure",
    "beat_goal": "通过余额144.44等具体数字建立吴黎经济困境底色；以路人对话嵌入超凡公开存在，禁独立说明段。",
    "beat_conflict": "日常摩擦：钱不够用，单子没来，超凡扰动随时可能升级；开篇不从环境或自我介绍起笔。",
    "active_role": "吴黎",
    "visible_action": "刷手机看余额，把手机翻过去扣在手心，等兼职单子",
    "relationship_shift": "主角-关键配角谁都还不敢把话说满，防备只会继续收紧。",
    "information_drop": "路人漠然反应透出超凡底色（≤2行嵌入式），远端更重的余波冲击传来，S2危机条件形成。",
    "emotion_curve": {
      "start": "先把窘迫压住，维持普通人惯性",
      "peak": "余波贴脸，没有选项窗口",
      "end": "局势没有松开，更大的在后面"
    },
    "micro_hook": "地面轻微颤了一下，有人开始跑。吴黎没跑，他往那个方向看了一眼。",
    "exit_state": "地面轻微颤了一下，有人开始跑。吴黎没跑，他往那个方向看了一眼。",
    "goal": "通过余额144.44等具体数字建立吴黎经济困境底色；以路人对话嵌入超凡公开存在，禁独立说明段。",
    "conflict": "日常摩擦：钱不够用，单子没来，超凡扰动随时可能升级；开篇不从环境或自我介绍起笔。",
    "info_release": "路人漠然反应透出超凡底色（≤2行嵌入式），远端更重的余波冲击传来，S2危机条件形成。",
    "hold_back": "隐藏真相仍然不说破",
    "emotion_push": "地面轻微颤了一下，有人开始跑。吴黎没跑，他往那个方向看了一眼。",
    "promise_alignment": {
      "power_growth_track": "",
      "relationship_mainline": "本章先把怀疑坐实，不做真正和解。",
      "world_rule_pressure": "本章必须让主角感到‘再暴露一次就会被更高层盯上’。"
    },
    "writer_view": {
      "objective": "先在眼前压力里稳住自己",
      "visible_action": "刷手机看余额，把手机翻过去扣在手心，等兼职单子",
      "conflict_pressure": "日常摩擦：钱不够用，单子没来，超凡扰动随时可能升级；开篇不从环境或自我介绍起笔",
      "relationship_note": "眼前的人还在互相观察，没人敢先放松警惕",
      "information_event": "路人漠然反应透出超凡底色（≤2行嵌入式），远端更重的余波冲击传来，S2危机条件形成",
      "closing_hook": "地面轻微颤了一下，有人开始跑。吴黎没跑，他往那个方向看了一眼",
      "world_pressure_hint": "‘再暴露一次就会被更高层盯上’",
      "power_note": "",
      "relationship_constraint": "怀疑先被坐实，和解还远"
    },
    "reveal_limit": 1
  },
  {
    "beat_id": 2,
    "beat_type": "anomaly_escalation",
    "beat_goal": "吴黎主动决策激活体内东西完成3米位移；'行吧'内心独白与'脑子里有什么东西猛地一抽，是他主动扯的'必须出现；代价信号（后脑钝痛）初现。",
    "beat_conflict": "余波冲击路径在正经路上，跑不赢，没地方躲，理论上只有一个选项；代价他记得清楚但别无选择。",
    "active_role": "吴黎",
    "visible_action": "在心里说行吧，主动伸手扯体内那个东西；位移后低头看手，跟人群往后退",
    "relationship_shift": "主角-关键配角谁都还不敢把话说满，防备只会继续收紧。",
    "information_drop": "主动扯动体内那个东西，3米内空间位移，路人混乱中目击程度模糊；有人在拍视频（暴露风险前置）。",
    "emotion_curve": {
      "start": "别无选择，只能扯那个东西",
      "peak": "位移完成，代价前兆压上来",
      "end": "代价已在路上，只是还没全落"
    },
    "micro_hook": "后脑勺开始有一点点钝痛。他知道这意味着什么，他只是希望今天的剂量轻一点。",
    "exit_state": "后脑勺开始有一点点钝痛。他知道这意味着什么，他只是希望今天的剂量轻一点。",
    "goal": "吴黎主动决策激活体内东西完成3米位移；'行吧'内心独白与'脑子里有什么东西猛地一抽，是他主动扯的'必须出现；代价信号（后脑钝痛）初现。",
    "conflict": "余波冲击路径在正经路上，跑不赢，没地方躲，理论上只有一个选项；代价他记得清楚但别无选择。",
    "info_release": "主动扯动体内那个东西，3米内空间位移，路人混乱中目击程度模糊；有人在拍视频（暴露风险前置）。",
    "hold_back": "隐藏真相仍然不说破",
    "emotion_push": "后脑勺开始有一点点钝痛。他知道这意味着什么，他只是希望今天的剂量轻一点。",
    "promise_alignment": {
      "power_growth_track": "",
      "relationship_mainline": "本章先把怀疑坐实，不做真正和解。",
      "world_rule_pressure": "本章必须让主角感到‘再暴露一次就会被更高层盯上’。"
    },
    "writer_view": {
      "objective": "先压住异常暴露出来的破绽",
      "visible_action": "在心里说行吧，主动伸手扯体内那个东西；位移后低头看手，跟人群往后退",
      "conflict_pressure": "余波冲击路径在正经路上，跑不赢，没地方躲，理论上只有一个选项；代价他记得清楚但别无选择",
      "relationship_note": "异常一冒头，彼此之间那点警惕立刻更实了",
      "information_event": "主动扯动体内那个东西，3米内空间位移，路人混乱中目击程度模糊；有人在拍视频（暴露风险前置）",
      "closing_hook": "后脑勺开始有一点点钝痛。他知道这意味着什么，他只是希望今天的剂量轻一点",
      "world_pressure_hint": "‘再暴露一次就会被更高层盯上’",
      "power_note": "",
      "relationship_constraint": "怀疑先被坐实，和解还远"
    },
    "reveal_limit": 1
  },
  {
    "beat_id": 3,
    "beat_type": "anomaly_escalation",
    "beat_goal": "代价全面落地：短暂失忆片段（几秒空白，吴黎自己察觉）+ 持续偏头痛（具体生理感受）；'废物'必须出现（恼羞成怒语气非绝望）；S3尾段暴露感压力独立呈现。",
    "beat_conflict": "代价同时压着：失忆空白让他不安，头痛让他撑不住，暴露感让他无法放松；他独自扛，不求助。",
    "active_role": "吴黎",
    "visible_action": "低头看手检查失忆空白，用手指顶住太阳穴，说废物，扫视周围寻找目击者",
    "relationship_shift": "主角-关键配角谁都还不敢把话说满，防备只会继续收紧。",
    "information_drop": "吴黎意识到动作可能被人看见（暴露感从'有人在拍视频'承载，不给答案）；他扫了一眼周围，这个问题悬而未答。",
    "emotion_curve": {
      "start": "硬撑代价，不求助",
      "peak": "失忆空白+头痛+暴露感三重同时压",
      "end": "疑心凝固，暴露问题悬而未答"
    },
    "micro_hook": "他刚把手从墙上拿开，就从另一个方向走来一个人，手里拎着东西，步伐正常，像是什么都没发生过。",
    "exit_state": "他刚把手从墙上拿开，就从另一个方向走来一个人，手里拎着东西，步伐正常，像是什么都没发生过。",
    "goal": "代价全面落地：短暂失忆片段（几秒空白，吴黎自己察觉）+ 持续偏头痛（具体生理感受）；'废物'必须出现（恼羞成怒语气非绝望）；S3尾段暴露感压力独立呈现。",
    "conflict": "代价同时压着：失忆空白让他不安，头痛让他撑不住，暴露感让他无法放松；他独自扛，不求助。",
    "info_release": "吴黎意识到动作可能被人看见（暴露感从'有人在拍视频'承载，不给答案）；他扫了一眼周围，这个问题悬而未答。",
    "hold_back": "隐藏真相仍然不说破",
    "emotion_push": "他刚把手从墙上拿开，就从另一个方向走来一个人，手里拎着东西，步伐正常，像是什么都没发生过。",
    "promise_alignment": {
      "power_growth_track": "",
      "relationship_mainline": "本章先把怀疑坐实，不做真正和解。",
      "world_rule_pressure": "本章必须让主角感到‘再暴露一次就会被更高层盯上’。"
    },
    "writer_view": {
      "objective": "先压住异常暴露出来的破绽",
      "visible_action": "低头看手检查失忆空白，用手指顶住太阳穴，说废物，扫视周围寻找目击者",
      "conflict_pressure": "代价同时压着：失忆空白让他不安，头痛让他撑不住，暴露感让他无法放松；他独自扛，不求助",
      "relationship_note": "异常一冒头，彼此之间那点警惕立刻更实了",
      "information_event": "吴黎意识到动作可能被人看见（暴露感从'有人在拍视频'承载，不给答案）；他扫了一眼周围，这个问题悬而未答",
      "closing_hook": "他刚把手从墙上拿开，就从另一个方向走来一个人，手里拎着东西，步伐正常，像是什么都没发生过",
      "world_pressure_hint": "‘再暴露一次就会被更高层盯上’",
      "power_note": "",
      "relationship_constraint": "怀疑先被坐实，和解还远"
    },
    "reveal_limit": 1
  },
  {
    "beat_id": 4,
    "beat_type": "reverse_hook",
    "beat_goal": "林长熙以日常姿态错位出现；verbal_tic落地（把纸巾递到手边）；'你流鼻血了'轻描淡写陈述；吴黎低头盯纸巾不说话——全章在这个静止画面戛然而止。",
    "beat_conflict": "吴黎刚骂完废物刚勉强站稳，她从另一方向走来表情平静，错位感制造悬念；他们之间没有说破。",
    "active_role": "林长熙",
    "visible_action": "把超市袋子往他手边靠，递出纸巾，头也不回走开",
    "relationship_shift": "主角-关键配角谁都还不敢把话说满，防备只会继续收紧。",
    "information_drop": "她说'你流鼻血了'语气如陈述事实，纸巾递到手边，头也不回走开；吴黎盯着纸巾，章末静止。",
    "emotion_curve": {
      "start": "刚勉强站稳，她平静出现制造错位",
      "peak": "纸巾递来，她知道多少？",
      "end": "全章静止，两条未解悬线压着"
    },
    "micro_hook": "吴黎低头看着那包纸巾，没说话。（全章收尾，此后不加任何内容）",
    "exit_state": "吴黎低头看着那包纸巾，没说话。（全章收尾，此后不加任何内容）。",
    "goal": "林长熙以日常姿态错位出现；verbal_tic落地（把纸巾递到手边）；'你流鼻血了'轻描淡写陈述；吴黎低头盯纸巾不说话——全章在这个静止画面戛然而止。",
    "conflict": "吴黎刚骂完废物刚勉强站稳，她从另一方向走来表情平静，错位感制造悬念；他们之间没有说破。",
    "info_release": "她说'你流鼻血了'语气如陈述事实，纸巾递到手边，头也不回走开；吴黎盯着纸巾，章末静止。",
    "hold_back": "隐藏真相仍然不说破",
    "emotion_push": "吴黎低头看着那包纸巾，没说话。（全章收尾，此后不加任何内容）",
    "promise_alignment": {
      "power_growth_track": "",
      "relationship_mainline": "本章先把怀疑坐实，不做真正和解。",
      "world_rule_pressure": "本章必须让主角感到‘再暴露一次就会被更高层盯上’。"
    },
    "writer_view": {
      "objective": "先在更大的危险落地前做出选择",
      "visible_action": "把超市袋子往他手边靠，递出纸巾，头也不回走开",
      "conflict_pressure": "吴黎刚骂完废物刚勉强站稳，她从另一方向走来表情平静，错位感制造悬念；他们之间没有说破",
      "relationship_note": "眼前这点默契还托不住更大的危险",
      "information_event": "她说'你流鼻血了'语气如陈述事实，纸巾递到手边，头也不回走开；吴黎盯着纸巾，章末静止",
      "closing_hook": "吴黎低头看着那包纸巾，没说话。（全章收尾，此后不加任何内容）",
      "world_pressure_hint": "‘再暴露一次就会被更高层盯上’",
      "power_note": "",
      "relationship_constraint": "怀疑先被坐实，和解还远"
    },
    "reveal_limit": 1
  }
]

## 文风约束
{
  "summary_zh": "已从《天启预报》三段精读中提炼prose层面约束：句子短促、口语化、对话驱动、show-not-tell优先、内心独白自嘲化。可直接用于正文生成的段落级约束。",
  "language_register": "番茄小说",
  "sentence_style": [
    "禁止套娃从句（'他看到他想到他感到……'式结构）。",
    "感叹句和问句大量使用，体现角色情绪，不用平铺直叙的陈述句堆叠。",
    "省略号'……'表示停顿/未尽之意，可单独成行，不需要补全所有省略内容。",
    "数字、货币、余额等现实细节要精确（'144.444元'比'很少的钱'更有喜剧感）。",
    "口语词/俚语可大胆使用（'妈耶'、'特么'、'狗腿'、'他妈的'），与正式语境的反差制造喜感。"
  ],
  "dialogue_density": "场景内对话行占比目标≥60%；每句对话至少承担一个功能（施压/推进/揭示/喜剧点）；禁止连续两句以上无信息量的铺垫性对白。",
  "narrative_distance": "",
  "show_not_tell": [
    "情感用行为表达：'他沉默了很久，然后掏出了钱包'比'他很纠结但还是答应了'更有力。",
    "角色性格用口头禅和惯性行为体现，不用叙述者说'他是个XXX性格的人'。",
    "世界设定用角色反应和生活细节透出（珊瑚云飘在天上→行人习以为常换航线），不用说明段。",
    "权力关系用对话中的称谓和语气体现（'叫我草薙女士，咱俩没那么熟'），不用叙述说'她地位很高'。",
    "主角的贫穷用具体数字和窘迫行为体现（存款144块、含着泪拒绝诱惑），不用'他很穷'一笔带过。"
  ],
  "ending_hook_rule": ""
}

## 禁用模式
{
  "patterns": [
    {
      "id": "总结腔表达",
      "examples": [
        "总之",
        "综上所述",
        "因此",
        "可以说",
        "某种意义上",
        "也就是说",
        "换句话说"
      ],
      "reason": "叙述者越俎代庖替读者总结，打断沉浸感，削弱行动的力量",
      "fix": "删掉总结语，用行动/对话直接呈现结论"
    },
    {
      "id": "文学化情感铺陈",
      "examples": [
        "他不由得感到了某种……",
        "她深深地感受到……",
        "一种莫名的情绪涌上心头"
      ],
      "reason": "与原书口语化自嘲风格完全不符；文学化情感腔让角色显得造作",
      "fix": "改为角色的直接行为反应（骂人/沉默/笑/动作），或口语化内心吐槽"
    },
    {
      "id": "自我说教式总结",
      "examples": [
        "这件事告诉了他……",
        "他终于明白了……",
        "从今以后，他决定……"
      ],
      "reason": "角色像写作文一样自我总结，失去真实感；让情感高潮变成说教",
      "fix": "让行动代替总结，读者自己得出结论"
    },
    {
      "id": "旧式文学情感介词",
      "examples": [
        "不禁",
        "不由自主",
        "情不自禁",
        "忍不住（单独作为情感词使用）"
      ],
      "reason": "旧式情感铺陈词，与本书口语化、网文语感不符",
      "fix": "直接写行为（'他笑了'而非'他不禁笑了'）"
    },
    {
      "id": "说书腔视点词",
      "examples": [
        "只见",
        "但见",
        "却说",
        "话说"
      ],
      "reason": "旧式说书腔，与本书近距离有限视角完全不符",
      "fix": "直接描写角色看到的/感受到的，删掉视点词"
    },
    {
      "id": "叙述者判断词",
      "examples": [
        "显然",
        "自然而然",
        "不言而喻",
        "毋庸置疑"
      ],
      "reason": "叙述者越俎代庖提前给出判断，削弱读者自主推理乐趣",
      "fix": "让情节说话，删掉判断词"
    },
    {
      "id": "连续静态环境描写",
      "examples": [
        "连续5行以上纯粹描写环境/天气/景色，不穿插人物动作或对话"
      ],
      "reason": "原书环境描写极度克制，且总是与动作/对话穿插；纯静态环境块会拖慢节奏",
      "fix": "环境描写嵌入人物动作之间（每2行动作穿插1行环境），或将环境信息放进人物感知里"
    },
    {
      "id": "过度铺垫重要反转",
      "examples": [
        "在揭示大反转之前用超过5行反复暗示即将到来的大事"
      ],
      "reason": "原书反转都是突然到来，不做铺垫预警；过度暗示让读者提前猜到，喜剧效果丧失",
      "fix": "反转前用正常叙事节奏，甚至用错误方向的铺垫（钓鱼式），然后突然切换"
    }
  ],
  "summary_zh": "已从《天启预报》精读中提炼8类禁用模式，核心问题是：总结腔/文学情感腔/说教式总结/旧式视点词。所有禁用模式均与本书口语化、对话驱动、近距离视角的核心风格相冲突。"
}

## 权限包
{
  "schema_version": "2.0.0",
  "chapter_id": "ch001",
  "stage_id": "context_compile",
  "stage_name": "场景规划",
  "status": "ready",
  "generated_at": "2026-04-26T15:27:23+00:00",
  "source_path": "chapters/ch001/context_permission_source.json",
  "compiled_pack_root": "published/compiled/chapters/ch001",
  "max_reveal_level": 1,
  "thread_permissions": [
    {
      "thread_id": "thread_external_pressure",
      "can_write": [
        "大一穷生捡到神明位格核心，时空权能随用随崩，偏偏没人知道为什么是他"
      ],
      "can_hint": [
        "大一穷生捡到神明位格核心，时空权能随用随崩，偏偏没人知道为什么是他"
      ],
      "cannot_reveal": []
    },
    {
      "thread_id": "thread_harem_arc",
      "can_write": [
        "本章只回答‘异常不是错觉’，不回答‘异常从何而来’。"
      ],
      "can_hint": [
        "本章只回答‘异常不是错觉’，不回答‘异常从何而来’。"
      ],
      "cannot_reveal": []
    }
  ],
  "character_knowledge_limits": [
    {
      "character": "吴黎",
      "knows": [
        "体内有某个东西，已主动激活，激活会有代价（失忆片段+偏头痛）",
        "这次位移动作可能被路人看见（暴露风险，他自己的感知）",
        "超凡公开存在（路人的漠然反应，他一直都知道）",
        "林长熙今天刚好在同一区域这一事实"
      ],
      "cannot_know": [
        "体内那个东西的名称、来历、等级",
        "林长熙与自己存在守护关系",
        "外界任何势力已关注到这次异常",
        "这次位移是否真的被记录或上报",
        "代价累积不归零的深层机制"
      ]
    },
    {
      "character": "林长熙",
      "knows": [
        "吴黎在同一区域（她刚好在）",
        "吴黎在流鼻血（可见的身体外显）",
        "吴黎看起来刚经历了什么（外部观察，不明原因）"
      ],
      "cannot_know": [
        "吴黎体内异常的名称和来历",
        "吴黎激活的具体机制",
        "吴黎使用的代价有多重"
      ]
    }
  ],
  "forbidden_topics": [
    "神楔（正文全程禁止出现，含叙述者视角）",
    "守护途径（林长熙身份本章完全不暴露）",
    "选中机制（禁止任何暗示'为什么是吴黎'的叙述）",
    "外部势力察觉（本章不出现任何外部势力对异常的反应）",
    "代价累积不归零（规则层信息禁止出现）",
    "旁白升级宣告（'他的能力觉醒/成长'之类）",
    "总结腔收尾（章末最后画面之后禁止追加任何文字）",
    "文学化情感铺陈（'某种莫名情绪''不由得''只见'等 banned_words）",
    "meta_commentary",
    "explanation_tone",
    "本章功能",
    "读者会看到",
    "作为AI",
    "创作意图是",
    "下面将",
    "user_input_restatement",
    "cliche_templates",
    "modern_register_leak"
  ],
  "planning_source_ref": "scene_plan:ch001:2026-04-26T14:45:00+00:00",
  "planning_trace": {
    "primary_source": "explicit",
    "fallback_used": true,
    "proposal_scope": "bundle",
    "revision_mode": "bundle",
    "fallback_fields": [
      "world_focus"
    ],
    "source_path": "projects\\mynovel\\chapters\\ch001\\scene_plan_source.json",
    "discussion_ref": "{'scene_architect_pass': 'scene-architect:ch001:axis_b:2026-04-26', 'beat_designer_pass': 'beat-designer:ch001:axis_b:v1:2026-04-26'}"
  }
}

## Audit Assets
{
  "style_dna": {
    "schema_version": "2.0.0",
    "generated_at": "2025-07-14T08:00:00+00:00",
    "reference_count": 1,
    "style_tags": [
      "喜剧异能",
      "对话驱动",
      "宏大叙事+小人物视角",
      "三层反转结构",
      "自嘲式内心独白",
      "幽默稀释严肃",
      "近未来都市"
    ],
    "core_keywords": [
      "紧接着",
      "没想到",
      "竟然",
      "许久",
      "于是",
      "……"
    ],
    "style_directives": [
      "宏大威胁场景与主角日常困境双轨并行，落差制造喜剧张力。",
      "对话是叙事主力，每句有功能，密度≥60%。",
      "三层反转是喜剧节奏基本公式，每个重要场景至少用一次。",
      "内心独白口语化、自嘲化，与正式文学叙述腔保持距离。",
      "世界设定嵌入对话/行动，不独立说明。",
      "主角弱点（贫穷/被坑）持续到中后期，是喜剧和情感共鸣的来源。",
      "严肃情感用幽默包裹呈现，不做直接催泪。",
      "结局采用英雄退休式，主角以平凡快乐收尾。"
    ],
    "prompt_constraints": [
      "开篇：先给外部压力，再补背景；禁止从环境铺垫或自我介绍入手。",
      "对话：场景对白占比≥60%，每句有信息量；禁止无功能闲聊对白。",
      "段落：单段≤4行；爆点单行；长描写仅用于宏大叙事节点。",
      "反转：每个重要场景至少一次三层反转；同章不超过两次。",
      "独白：口语化、自嘲化；禁止文学沉思腔。",
      "设定：嵌入对话/行动透出；单次纯说明段≤3行。",
      "收尾：章末钩子轮换（戛然而止/喜剧反转/悬念积压）；禁止主题总结型。",
      "禁用词：总之/综上/因此/可以说/某种意义上/不由得/不禁/只见/但见/显然。"
    ],
    "prompt_constraint_bundle": {
      "opening": "先外部压力后背景，双轨法（宏大+日常），禁止环境/自我介绍起笔。",
      "dialogue": "占比≥60%，每句有功能，禁无效闲聊。",
      "paragraph": "单段≤4行，省略号留白，长段限宏大节点。",
      "reversal": "三层反转（预期→反转1→反转2），每章≤2次，可穿插直球场景。",
      "inner_voice": "口语化自嘲，感叹词/俚语/自问自答均可，禁文学沉思腔。",
      "world_building": "嵌入对话/行动，不独立成段，读者和主角一起发现。",
      "chapter_ending": "戛然而止/喜剧反转/悬念积压三类轮换，禁主题总结型。",
      "finale": "英雄退休式，平凡快乐，可用后世视角闭环，禁悲壮英雄主义结局。",
      "banned_words": "总之 综上 因此 可以说 某种意义上 不由得 不禁 不由自主 只见 但见 显然 自然而然"
    },
    "summary_zh": "已从《天启预报》三段人工精读中提炼出9条核心风格指令和8条即用提示约束，可直接用于章节指令词和正文生成约束。"
  },
  "prose_constraints": {
    "schema_version": "2.0.0",
    "generated_at": "2025-07-14T08:00:00+00:00",
    "sentence_style": [
      "禁止套娃从句（'他看到他想到他感到……'式结构）。",
      "感叹句和问句大量使用，体现角色情绪，不用平铺直叙的陈述句堆叠。",
      "省略号'……'表示停顿/未尽之意，可单独成行，不需要补全所有省略内容。",
      "数字、货币、余额等现实细节要精确（'144.444元'比'很少的钱'更有喜剧感）。",
      "口语词/俚语可大胆使用（'妈耶'、'特么'、'狗腿'、'他妈的'），与正式语境的反差制造喜感。"
    ],
    "dialogue_ratio_target": "场景内对话行占比目标≥60%；每句对话至少承担一个功能（施压/推进/揭示/喜剧点）；禁止连续两句以上无信息量的铺垫性对白。",
    "show_not_tell": [
      "情感用行为表达：'他沉默了很久，然后掏出了钱包'比'他很纠结但还是答应了'更有力。",
      "角色性格用口头禅和惯性行为体现，不用叙述者说'他是个XXX性格的人'。",
      "世界设定用角色反应和生活细节透出（珊瑚云飘在天上→行人习以为常换航线），不用说明段。",
      "权力关系用对话中的称谓和语气体现（'叫我草薙女士，咱俩没那么熟'），不用叙述说'她地位很高'。",
      "主角的贫穷用具体数字和窘迫行为体现（存款144块、含着泪拒绝诱惑），不用'他很穷'一笔带过。"
    ],
    "inner_voice_style": [
      "主角内心独白必须口语化，可以是自问自答、自嘲骂人、幻想未来再自嘲。",
      "内心独白与叙述文字之间不需要特殊标记（如斜体），直接穿插，读者自然能分辨。",
      "不做文学化沉思（'他忽然想到了人生的本质……'），只做当下的实用判断和情绪发泄。",
      "内心独白可以完全错误（主角对情况的误判），制造后续反转空间。"
    ],
    "summary_zh": "已从《天启预报》三段精读中提炼prose层面约束：句子短促、口语化、对话驱动、show-not-tell优先、内心独白自嘲化。可直接用于正文生成的段落级约束。"
  },
  "banned_patterns": {
    "schema_version": "2.0.0",
    "generated_at": "2025-07-14T08:00:00+00:00",
    "patterns": [
      {
        "id": "总结腔表达",
        "examples": [
          "总之",
          "综上所述",
          "因此",
          "可以说",
          "某种意义上",
          "也就是说",
          "换句话说"
        ],
        "reason": "叙述者越俎代庖替读者总结，打断沉浸感，削弱行动的力量",
        "fix": "删掉总结语，用行动/对话直接呈现结论"
      },
      {
        "id": "文学化情感铺陈",
        "examples": [
          "他不由得感到了某种……",
          "她深深地感受到……",
          "一种莫名的情绪涌上心头"
        ],
        "reason": "与原书口语化自嘲风格完全不符；文学化情感腔让角色显得造作",
        "fix": "改为角色的直接行为反应（骂人/沉默/笑/动作），或口语化内心吐槽"
      },
      {
        "id": "自我说教式总结",
        "examples": [
          "这件事告诉了他……",
          "他终于明白了……",
          "从今以后，他决定……"
        ],
        "reason": "角色像写作文一样自我总结，失去真实感；让情感高潮变成说教",
        "fix": "让行动代替总结，读者自己得出结论"
      },
      {
        "id": "旧式文学情感介词",
        "examples": [
          "不禁",
          "不由自主",
          "情不自禁",
          "忍不住（单独作为情感词使用）"
        ],
        "reason": "旧式情感铺陈词，与本书口语化、网文语感不符",
        "fix": "直接写行为（'他笑了'而非'他不禁笑了'）"
      },
      {
        "id": "说书腔视点词",
        "examples": [
          "只见",
          "但见",
          "却说",
          "话说"
        ],
        "reason": "旧式说书腔，与本书近距离有限视角完全不符",
        "fix": "直接描写角色看到的/感受到的，删掉视点词"
      },
      {
        "id": "叙述者判断词",
        "examples": [
          "显然",
          "自然而然",
          "不言而喻",
          "毋庸置疑"
        ],
        "reason": "叙述者越俎代庖提前给出判断，削弱读者自主推理乐趣",
        "fix": "让情节说话，删掉判断词"
      },
      {
        "id": "连续静态环境描写",
        "examples": [
          "连续5行以上纯粹描写环境/天气/景色，不穿插人物动作或对话"
        ],
        "reason": "原书环境描写极度克制，且总是与动作/对话穿插；纯静态环境块会拖慢节奏",
        "fix": "环境描写嵌入人物动作之间（每2行动作穿插1行环境），或将环境信息放进人物感知里"
      },
      {
        "id": "过度铺垫重要反转",
        "examples": [
          "在揭示大反转之前用超过5行反复暗示即将到来的大事"
        ],
        "reason": "原书反转都是突然到来，不做铺垫预警；过度暗示让读者提前猜到，喜剧效果丧失",
        "fix": "反转前用正常叙事节奏，甚至用错误方向的铺垫（钓鱼式），然后突然切换"
      }
    ],
    "summary_zh": "已从《天启预报》精读中提炼8类禁用模式，核心问题是：总结腔/文学情感腔/说教式总结/旧式视点词。所有禁用模式均与本书口语化、对话驱动、近距离视角的核心风格相冲突。"
  }
}

