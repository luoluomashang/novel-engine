from __future__ import annotations

from copy import deepcopy
from typing import Any

from scripts.common import V2_SCHEMA_VERSION, current_timestamp


def build_story_setup_assets(
    *,
    project_id: str,
    existing_story_core: dict[str, Any] | None = None,
    existing_story_brief: dict[str, Any] | None = None,
    existing_character_cards: list[dict[str, Any]] | None = None,
    existing_worldbook_entries: list[dict[str, Any]] | None = None,
    existing_story_thread_pack: dict[str, Any] | None = None,
    style_dna: dict[str, Any] | None = None,
    prose_constraints: dict[str, Any] | None = None,
    title: str | None = None,
    genre: str | None = None,
    platform_target: str | None = None,
    one_line_hook: str | None = None,
    main_drive: str | None = None,
) -> dict[str, Any]:
    existing_story_core = existing_story_core or {}
    existing_story_brief = existing_story_brief or {}
    existing_character_cards = existing_character_cards or []
    existing_worldbook_entries = existing_worldbook_entries or []
    existing_story_thread_pack = existing_story_thread_pack or {}
    style_dna = style_dna or {}
    prose_constraints = prose_constraints or {}
    timestamp = current_timestamp()

    title_value = title or _first_title(existing_story_brief) or existing_story_core.get("title_working") or "临时书名"
    genre_value = genre or existing_story_brief.get("genre") or existing_story_core.get("genre") or "都市高武"
    platform_value = (
        platform_target
        or existing_story_brief.get("target_platform")
        or existing_story_core.get("platform_target")
        or "番茄男频"
    )
    hook_value = (
        one_line_hook
        or existing_story_brief.get("core_hook")
        or existing_story_core.get("one_line_hook")
        or "主角在失控前夜第一次察觉异常力量正在回应自己"
    )
    drive_value = (
        main_drive
        or existing_story_brief.get("main_drive")
        or existing_story_core.get("main_drive")
        or f"围绕“{hook_value}”背后的真相，主角被迫卷入更大的冲突"
    )
    prompt_bundle = style_dna.get("prompt_constraint_bundle", {})
    title_candidates = [title_value] if title else existing_story_brief.get("title_candidates") or [title_value]
    story_setup_brief = {
        "schema_version": V2_SCHEMA_VERSION,
        "project_id": project_id,
        "title_candidates": title_candidates,
        "genre": genre_value,
        "target_platform": platform_value,
        "core_hook": hook_value,
        "main_drive": drive_value,
        "target_reader_fantasy": existing_story_brief.get("target_reader_fantasy") or "普通人被异常世界强行拖入局中，并在高压中抢回主动权。",
        "must_have_elements": existing_story_brief.get("must_have_elements") or [
            "现实压力下的异常入侵",
            "带代价的主线追索",
            "关系试探与局部联手",
        ],
        "must_avoid_elements": existing_story_brief.get("must_avoid_elements") or [
            "开篇一次性解释世界观",
            "主角无代价暴涨",
            "过早说破终极真相",
        ],
        "tone_preferences": existing_story_brief.get("tone_preferences") or style_dna.get("style_tags") or [
            "现实压迫",
            "异常悬疑",
            "节奏前压",
        ],
        "world_complexity_target": existing_story_brief.get("world_complexity_target") or "中等复杂度，规则少而硬。",
        "character_complexity_target": existing_story_brief.get("character_complexity_target") or "主角与关键配角至少各有一层公开动机和一层隐藏动机。",
        "spoiler_boundaries": existing_story_brief.get("spoiler_boundaries") or {
            "public_layer": "只确认异常存在、追索逼近和关系试探。",
            "hidden_layer": "不提前解释异常来源和关键人物的真实立场。",
        },
        "discussion_summary": existing_story_brief.get("discussion_summary") or (
            f"用户当前要做的是一部 {genre_value}，面向 {platform_value}，以“{hook_value}”为起点的高压异常故事。"
        ),
        "user_confirmed_constraints": existing_story_brief.get("user_confirmed_constraints") or [
            f"题材：{genre_value}",
            f"平台：{platform_value}",
            f"核心卖点：{hook_value}",
            f"主线驱动：{drive_value}",
        ],
    }

    default_story_core = {
        "schema_version": V2_SCHEMA_VERSION,
        "title_working": title_value,
        "genre": genre_value,
        "platform_target": platform_value,
        "one_line_hook": hook_value,
        "main_drive": drive_value,
        "platform_promise": {
            "target": platform_value,
            "chapter_baseline": "前段先给压迫与异常落点，中段升级试探或追索，章末必须留下追更钩子。",
            "tone_guardrail": prompt_bundle.get("opening", ["开篇先给现实压力。"])[0],
        },
        "reader_payoff_cycle": {
            "short_cycle": "每 1-2 章至少给一次局势实锤或小兑现。",
            "mid_cycle": "每 5-8 章给一次阶段反击、关系跃迁或规则升级。",
            "chapter_expectation": "首章先立住危险门缝感和异常实锤，不急着直接兑现完整爽点。",
        },
        "long_arc_mystery": {
            "core_question": "这股异常力量为什么会主动找上主角？",
            "staged_answers": [
                "先确认异常确实会主动响应主角。",
                "再确认它与旧案和更早的关联有关。",
                "后续才逐步揭示真正的历史因果。",
            ],
            "chapter_question": "本章只回答‘异常不是错觉’，不回答‘异常从何而来’。",
        },
        "power_growth_track": {
            "current_phase": "被动求生",
            "next_phase": "学会识别异常并抢先做出判断。",
            "chapter_pressure": "本章不让主角突然变强，只让他更会看见危险和代价。",
        },
        "relationship_mainline": {
            "primary_pair": "主角-关键配角",
            "baseline": "陌生试探",
            "midline": "从互疑到暂时联手，再到共同卷入旧案。",
            "chapter_tension": "本章先把怀疑坐实，不做真正和解。",
        },
        "world_rule_pressure": {
            "visible_rule": "异常暴露得越明显，追索就来得越快。",
            "hidden_rule": "异常会优先缠上与自己发生共鸣的人。",
            "chapter_risk": "本章必须让主角感到‘再暴露一次就会被更高层盯上’。",
        },
        "forbidden_drift": [
            "不要把故事写成解释设定的答疑会。",
            "不要让角色提前知道自己此刻不该知道的隐藏真相。",
            "不要用旁白直接宣布后续会发生什么。",
        ],
        "reader_emotion_target": [
            "压迫感",
            "追更欲",
            "异常临门感",
        ],
        "consumer_routes": {
            "chapter_room": [
                "one_line_hook",
                "main_drive",
                "platform_promise",
                "reader_payoff_cycle",
                "long_arc_mystery",
                "relationship_mainline",
                "forbidden_drift",
                "reader_emotion_target",
            ],
            "scene_room": [
                "main_drive",
                "platform_promise",
                "power_growth_track",
                "relationship_mainline",
                "world_rule_pressure",
            ],
            "compile_context": [
                "one_line_hook",
                "main_drive",
                "forbidden_drift",
                "reader_emotion_target",
            ],
        },
        "compile_hints": {
            "published_view_targets": [
                "story_view",
                "character_view",
                "world_view",
                "relationship_view",
                "thread_view",
                "progression_view",
            ],
            "writer_constraints": {
                "dialogue_ratio_target": prose_constraints.get("dialogue_ratio_target", ""),
                "show_not_tell": prose_constraints.get("show_not_tell", []),
            },
            "source_brief": "source_assets/story_setup/story_setup_brief.json",
        },
        "source_notes": {
            "constraint_origin": "user_intent",
            "brief_summary": story_setup_brief["discussion_summary"],
            "style_summary": style_dna.get("summary_zh", "未绑定 DNA，按用户意图直接立项。"),
            "prose_summary": prose_constraints.get("summary_zh", "优先动作和对话推进。"),
        },
        "summary_zh": story_setup_brief["discussion_summary"],
    }

    story_core_asset = _merge_with_defaults(existing_story_core, default_story_core)
    story_core_asset.update(
        {
            "schema_version": V2_SCHEMA_VERSION,
            "title_working": title_value,
            "genre": genre_value,
            "platform_target": platform_value,
            "one_line_hook": hook_value,
            "main_drive": drive_value,
        }
    )
    for section_name in [
        "platform_promise",
        "reader_payoff_cycle",
        "long_arc_mystery",
        "power_growth_track",
        "relationship_mainline",
        "world_rule_pressure",
        "consumer_routes",
        "compile_hints",
        "source_notes",
    ]:
        existing_section = existing_story_core.get(section_name)
        if isinstance(existing_section, dict) and existing_section:
            story_core_asset[section_name] = deepcopy(existing_section)
    story_core_asset["platform_promise"]["target"] = platform_value
    story_core_asset["compile_hints"]["source_brief"] = "source_assets/story_setup/story_setup_brief.json"

    character_cards = _copy_asset_list(existing_character_cards, "character_id") or _build_character_cards()
    character_manifest = _build_character_manifest(character_cards, timestamp)

    worldbook_entries = _copy_asset_list(existing_worldbook_entries, "entry_id") or _build_worldbook_entries()
    worldbook_manifest = _build_worldbook_manifest(worldbook_entries, timestamp)

    story_thread_pack = _build_story_thread_pack(
        story_setup_brief=story_setup_brief,
        story_core_asset=story_core_asset,
        character_cards=character_cards,
        worldbook_entries=worldbook_entries,
        existing_story_thread_pack=existing_story_thread_pack,
    )

    preview = {
        "title_working": title_value,
        "genre": genre_value,
        "one_line_hook": hook_value,
        "main_drive": drive_value,
    }
    story_brief = (
        "# 故事立项摘要\n\n"
        f"- 书名：{title_value}\n"
        f"- 题材：{genre_value}\n"
        f"- 核心卖点：{hook_value}\n"
        f"- 主线驱动：{drive_value}\n"
        f"- 平台承诺：{story_core_asset['platform_promise']['chapter_baseline']}\n"
        f"- 角色卡数量：{len(character_cards)}\n"
        f"- 世界条目数量：{len(worldbook_entries)}\n"
        f"- 文风约束：{prose_constraints.get('summary_zh', '优先动作和对话推进。')}\n"
    )
    return {
        "story_setup_brief": story_setup_brief,
        "story_core_asset": story_core_asset,
        "character_manifest": character_manifest,
        "character_cards": {card["character_id"]: card for card in character_cards},
        "worldbook_manifest": worldbook_manifest,
        "worldbook_entries": {entry["entry_id"]: entry for entry in worldbook_entries},
        "story_thread_pack": story_thread_pack,
        "preview": preview,
        "story_brief": story_brief,
    }


def synthesize_story_thread_pack(
    *,
    story_setup_brief: dict[str, Any],
    story_core_asset: dict[str, Any],
    character_cards: list[dict[str, Any]],
    worldbook_entries: list[dict[str, Any]],
    existing_story_thread_pack: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return _build_story_thread_pack(
        story_setup_brief=story_setup_brief,
        story_core_asset=story_core_asset,
        character_cards=character_cards,
        worldbook_entries=worldbook_entries,
        existing_story_thread_pack=existing_story_thread_pack,
    )


def synthesize_character_manifest(
    character_cards: list[dict[str, Any]],
    timestamp: str,
) -> dict[str, Any]:
    return _build_character_manifest(character_cards, timestamp)


def synthesize_worldbook_manifest(
    worldbook_entries: list[dict[str, Any]],
    timestamp: str,
) -> dict[str, Any]:
    return _build_worldbook_manifest(worldbook_entries, timestamp)


def _copy_asset_list(assets: list[dict[str, Any]] | None, asset_id_key: str) -> list[dict[str, Any]]:
    copied = [
        deepcopy(asset)
        for asset in (assets or [])
        if isinstance(asset, dict) and str(asset.get(asset_id_key, "")).strip()
    ]
    copied.sort(key=lambda item: (_lifecycle_sort_key(item.get("lifecycle_status")), str(item.get(asset_id_key, ""))))
    return copied


def _lifecycle_sort_key(status: Any) -> int:
    normalized = str(status or "").strip().lower()
    if normalized == "active":
        return 0
    if normalized == "inactive":
        return 1
    if normalized in {"proposal", "proposal_only"}:
        return 2
    if normalized == "archived":
        return 3
    return 4


def _merge_with_defaults(preferred: dict[str, Any] | None, defaults: dict[str, Any]) -> dict[str, Any]:
    merged = deepcopy(defaults)
    if not isinstance(preferred, dict):
        return merged
    for key, value in preferred.items():
        if key in merged and isinstance(merged[key], dict) and isinstance(value, dict):
            merged[key] = _merge_with_defaults(value, merged[key])
        else:
            merged[key] = deepcopy(value)
    return merged


def _first_title(existing_story_brief: dict[str, Any]) -> str:
    titles = existing_story_brief.get("title_candidates", [])
    if isinstance(titles, list):
        for item in titles:
            if str(item).strip():
                return str(item).strip()
    return ""


def _build_character_cards() -> list[dict[str, Any]]:
    return [
        {
            "schema_version": V2_SCHEMA_VERSION,
            "character_id": "char_protagonist",
            "lifecycle_status": "active",
            "name": "待定主角",
            "role": "主角",
            "public_profile": {
                "goal": "先活下来，再弄清异常为何会主动找上自己。",
                "state": "被动求生",
                "surface_identity": "表面上仍是普通人。",
            },
            "hidden_profile": {
                "truth": "主角并非偶然卷入异常，而是被某种异常力量主动锁定。",
                "pressure": "一旦身份坐实，就会成为更高层追索目标。",
            },
            "personality_core": ["谨慎", "被逼急后会硬顶", "对异常高度敏感"],
            "voice_profile": {
                "speech_style": "短句、压着情绪说话，危险逼近时会突然变硬。",
                "emotion_register": "克制中的持续紧绷。",
            },
            "behavior_rules": [
                "没有把握时不主动暴露自己知道异常。",
                "先确认风险，再决定是否出手。",
            ],
            "motivation_stack": ["活下去", "查清异常来源", "保护被自己牵连的人"],
            "fear_trigger": "身份暴露后连累家人和无辜者。",
            "desire_trigger": "从被动求生转向掌握异常规则。",
            "relationship_edges": [
                {
                    "target_id": "char_female_lead",
                    "public_state": "陌生试探",
                    "hidden_state": "共同卷入旧案后会短暂联手",
                },
                {
                    "target_id": "char_enemy",
                    "public_state": "敌意锁定",
                    "hidden_state": "被异常物标记后成为清除目标",
                },
            ],
            "dialogue_samples": [
                "你先告诉我，为什么异常偏偏只对我有反应？",
                "我不是想逞强，我只是已经没退路了。",
            ],
            "knowledge_boundary": {
                "knows": ["异常会主动发出信号", "异常一旦暴露会引来追索"],
                "cannot_know": ["异常与自己真正关联的来源"],
            },
            "world_bindings": ["world_public_city_order", "world_hidden_protagonist_link"],
            "thread_bindings": [
                {"thread_id": "thread_core_mystery", "role": "core"},
                {"thread_id": "thread_prior_mystery", "role": "witness"},
            ],
            "spoiler_policy": {"public_reveal_level": 1, "hidden_reveal_level": 4},
            "projection_targets": ["character_view", "relationship_view", "thread_view"],
            "source_discussion_ref": {"brief": "story_setup_brief.json", "section": "core_cast"},
        },
        {
            "schema_version": V2_SCHEMA_VERSION,
            "character_id": "char_female_lead",
            "lifecycle_status": "active",
            "name": "待定关键配角",
            "role": "关键配角",
            "public_profile": {
                "goal": "确认主角与异常事件的关系。",
                "state": "试探观察",
                "surface_identity": "比主角更早接触异常的人。",
            },
            "hidden_profile": {
                "truth": "关键配角来自处理异常事件的秘密系统。",
                "pressure": "她既要接近主角，又不能过早暴露自己的真实立场。",
            },
            "personality_core": ["冷静", "警惕", "对异常信息高度克制"],
            "voice_profile": {
                "speech_style": "话不多，句子稳，常用反问逼对方露底。",
                "emotion_register": "表面克制，底层始终在算风险。",
            },
            "behavior_rules": [
                "先观察，再给最小量信息。",
                "不在没有确认前暴露系统层背景。",
            ],
            "motivation_stack": ["确认主角是否异常核心", "找到旧案缺口", "避免现场失控"],
            "fear_trigger": "让旧案再次失控并惊动上层。",
            "desire_trigger": "在不暴露身份的前提下拉到可用盟友。",
            "relationship_edges": [
                {
                    "target_id": "char_protagonist",
                    "public_state": "互疑",
                    "hidden_state": "未来会短暂联手",
                }
            ],
            "dialogue_samples": [
                "如果你刚才什么都没看见，那异常为什么会在你这里起反应？",
                "我不是来救你的，我只是不想让局势现在就失控。",
            ],
            "knowledge_boundary": {
                "knows": ["异常事件并非孤例", "主角与异常的反应不正常"],
                "cannot_know": ["异常完整来源", "背后势力的终极目的"],
            },
            "world_bindings": ["world_public_normal_blindness", "world_hidden_pursuit_rule"],
            "thread_bindings": [
                {"thread_id": "thread_prior_mystery", "role": "investigator"},
                {"thread_id": "thread_external_pressure", "role": "observer"},
            ],
            "spoiler_policy": {"public_reveal_level": 1, "hidden_reveal_level": 4},
            "projection_targets": ["character_view", "relationship_view", "thread_view"],
            "source_discussion_ref": {"brief": "story_setup_brief.json", "section": "core_cast"},
        },
        {
            "schema_version": V2_SCHEMA_VERSION,
            "character_id": "char_enemy",
            "lifecycle_status": "active",
            "name": "待定压迫源",
            "role": "阶段压迫源",
            "public_profile": {
                "goal": "回收异常线索并抹掉见过它的人。",
                "state": "主动追索",
                "surface_identity": "比主角先熟悉异常规则的猎手。",
            },
            "hidden_profile": {
                "truth": "压迫源背后势力需要确认主角与异常的真实关联。",
                "pressure": "他不能空手回去，也不能让主角过早死掉。",
            },
            "personality_core": ["冷硬", "高效", "把人当目标而不是对象"],
            "voice_profile": {
                "speech_style": "命令句和短促判断为主。",
                "emotion_register": "持续施压，不浪费解释。",
            },
            "behavior_rules": [
                "每次出手都要比上次更近一步。",
                "不在公开层暴露真正任务边界。",
            ],
            "motivation_stack": ["回收异常物", "确认主角身份", "避免任务失控"],
            "fear_trigger": "目标在自己眼前脱离控制。",
            "desire_trigger": "尽快把局面拉回可预测范围。",
            "relationship_edges": [
                {
                    "target_id": "char_protagonist",
                    "public_state": "猎人与猎物",
                    "hidden_state": "对主角身份另有确认任务",
                }
            ],
            "dialogue_samples": [
                "把你知道的交出来，我可以让你少受一点罪。",
                "你还以为这是巧合？从异常亮起那一刻开始，你就已经在名单上了。",
            ],
            "knowledge_boundary": {
                "knows": ["异常会识别特定目标", "主角身上出现了异常指向"],
                "cannot_know": ["主角与旧案的完整因果"],
            },
            "world_bindings": ["world_public_city_order", "world_hidden_pursuit_rule"],
            "thread_bindings": [
                {"thread_id": "thread_core_mystery", "role": "hunter"},
                {"thread_id": "thread_external_pressure", "role": "pressure"},
            ],
            "spoiler_policy": {"public_reveal_level": 1, "hidden_reveal_level": 4},
            "projection_targets": ["character_view", "relationship_view", "thread_view"],
            "source_discussion_ref": {"brief": "story_setup_brief.json", "section": "pressure_source"},
        },
    ]


def _build_worldbook_entries() -> list[dict[str, Any]]:
    return [
        {
            "schema_version": V2_SCHEMA_VERSION,
            "entry_id": "world_public_city_order",
            "lifecycle_status": "active",
            "title": "城市表面秩序",
            "entry_type": "world_fact",
            "visibility": "public",
            "content": "城市表面秩序仍在运转，但地下力量正在暗中争夺异常线索与资源。",
            "keys": ["城市", "异常线索", "地下势力"],
            "secondary_keys": ["秩序", "黑市"],
            "binding_scope": "global",
            "binding_targets": ["scene_room", "retrieve_assets"],
            "insertion_phase": "scene_planning",
            "priority": "high",
            "enabled": True,
            "activation_terms": ["城市", "异常线索", "地下势力"],
            "related_characters": ["char_protagonist", "char_enemy"],
            "related_threads": ["thread_core_mystery", "thread_external_pressure"],
            "reveal_policy": {"level": 1, "mode": "可直接暴露"},
            "retrieval_weight": 1.0,
            "projection_targets": ["world_view"],
            "source_discussion_ref": {"brief": "story_setup_brief.json", "section": "world_rules"},
        },
        {
            "schema_version": V2_SCHEMA_VERSION,
            "entry_id": "world_public_normal_blindness",
            "lifecycle_status": "active",
            "title": "普通人盲区",
            "entry_type": "world_rule",
            "visibility": "public",
            "content": "普通人只能看到事故表象，看不到真正的超凡冲突。",
            "keys": ["事故", "超凡", "表象"],
            "secondary_keys": ["盲区", "误判"],
            "binding_scope": "global",
            "binding_targets": ["scene_room", "retrieve_assets"],
            "insertion_phase": "scene_planning",
            "priority": "high",
            "enabled": True,
            "activation_terms": ["事故", "超凡", "表象"],
            "related_characters": ["char_protagonist", "char_female_lead"],
            "related_threads": ["thread_prior_mystery"],
            "reveal_policy": {"level": 1, "mode": "可直接暴露"},
            "retrieval_weight": 0.9,
            "projection_targets": ["world_view"],
            "source_discussion_ref": {"brief": "story_setup_brief.json", "section": "world_rules"},
        },
        {
            "schema_version": V2_SCHEMA_VERSION,
            "entry_id": "world_hidden_protagonist_link",
            "lifecycle_status": "active",
            "title": "主角与异常的隐秘关联",
            "entry_type": "hidden_truth",
            "visibility": "hidden",
            "content": "这股异常与主角之间存在一条尚未揭开的隐秘关联。",
            "keys": ["异常", "关联"],
            "secondary_keys": ["前史", "旧案"],
            "binding_scope": "character_bound",
            "binding_targets": ["char_protagonist"],
            "insertion_phase": "thread_synthesis",
            "priority": "high",
            "enabled": True,
            "activation_terms": ["异常", "关联"],
            "related_characters": ["char_protagonist"],
            "related_threads": ["thread_core_mystery"],
            "reveal_policy": {"level": 4, "mode": "必须渐进揭示"},
            "retrieval_weight": 0.7,
            "projection_targets": ["world_view", "thread_view"],
            "source_discussion_ref": {"brief": "story_setup_brief.json", "section": "hidden_truths"},
        },
        {
            "schema_version": V2_SCHEMA_VERSION,
            "entry_id": "world_hidden_pursuit_rule",
            "lifecycle_status": "active",
            "title": "高层追索规则",
            "entry_type": "hidden_rule",
            "visibility": "hidden",
            "content": "越接近核心异常，追索系统的反应就越快。",
            "keys": ["追索", "异常"],
            "secondary_keys": ["高层", "锁定"],
            "binding_scope": "arc_bound",
            "binding_targets": ["thread_external_pressure"],
            "insertion_phase": "scene_planning",
            "priority": "medium",
            "enabled": True,
            "activation_terms": ["追索", "异常", "锁定"],
            "related_characters": ["char_enemy", "char_female_lead"],
            "related_threads": ["thread_external_pressure"],
            "reveal_policy": {"level": 3, "mode": "只能用局部迹象慢慢抬出"},
            "retrieval_weight": 0.8,
            "projection_targets": ["world_view", "thread_view"],
            "source_discussion_ref": {"brief": "story_setup_brief.json", "section": "hidden_truths"},
        },
    ]


def _build_character_manifest(character_cards: list[dict[str, Any]], timestamp: str) -> dict[str, Any]:
    active_character_ids = [item["character_id"] for item in character_cards if item.get("lifecycle_status") == "active"]
    inactive_character_ids = [item["character_id"] for item in character_cards if item.get("lifecycle_status") == "inactive"]
    archived_character_ids = [item["character_id"] for item in character_cards if item.get("lifecycle_status") == "archived"]
    return {
        "schema_version": V2_SCHEMA_VERSION,
        "asset_type": "character_cards",
        "active_character_ids": active_character_ids,
        "inactive_character_ids": inactive_character_ids,
        "archived_character_ids": archived_character_ids,
        "default_cast": active_character_ids[:2] or [item["character_id"] for item in character_cards[:2]],
        "updated_at": timestamp,
    }


def _build_worldbook_manifest(worldbook_entries: list[dict[str, Any]], timestamp: str) -> dict[str, Any]:
    return {
        "schema_version": V2_SCHEMA_VERSION,
        "asset_type": "worldbook_entries",
        "active_entry_ids": [item["entry_id"] for item in worldbook_entries if item.get("lifecycle_status") == "active"],
        "inactive_entry_ids": [item["entry_id"] for item in worldbook_entries if item.get("lifecycle_status") == "inactive"],
        "archived_entry_ids": [item["entry_id"] for item in worldbook_entries if item.get("lifecycle_status") == "archived"],
        "default_enabled_sets": [item["entry_id"] for item in worldbook_entries if item.get("enabled")],
        "updated_at": timestamp,
    }


def _build_story_thread_pack(
    *,
    story_setup_brief: dict[str, Any],
    story_core_asset: dict[str, Any],
    character_cards: list[dict[str, Any]],
    worldbook_entries: list[dict[str, Any]],
    existing_story_thread_pack: dict[str, Any] | None = None,
) -> dict[str, Any]:
    existing_story_thread_pack = existing_story_thread_pack or {}
    active_cards = [item for item in character_cards if item.get("lifecycle_status") == "active"]
    active_entries = [item for item in worldbook_entries if item.get("lifecycle_status") == "active"]
    existing_threads_by_id = {
        str(item.get("thread_id", "")).strip(): item
        for item in existing_story_thread_pack.get("threads", [])
        if isinstance(item, dict) and str(item.get("thread_id", "")).strip()
    }
    seen_thread_ids: list[str] = []
    for card in active_cards:
        for binding in card.get("thread_bindings", []):
            thread_id = binding.get("thread_id")
            if thread_id and thread_id not in seen_thread_ids:
                seen_thread_ids.append(thread_id)
    for entry in active_entries:
        for thread_id in entry.get("related_threads", []):
            if thread_id and thread_id not in seen_thread_ids:
                seen_thread_ids.append(thread_id)
    if not seen_thread_ids:
        seen_thread_ids = list(existing_threads_by_id.keys())

    threads = []
    for index, thread_id in enumerate(seen_thread_ids):
        existing_thread = existing_threads_by_id.get(thread_id, {})
        category = str(existing_thread.get("category") or _infer_thread_category(thread_id))
        thread = _merge_with_defaults(
            existing_thread,
            {
                "thread_id": thread_id,
                "title": thread_id,
                "category": category,
                "priority": "high" if index == 0 else "medium",
                "status": "open",
                "payoff_window": "ch005-ch010",
                "seed_note": _thread_seed_note(
                    thread_id,
                    story_core_asset,
                    active_entries,
                    category=category,
                ),
            },
        )
        thread["thread_id"] = thread_id
        threads.append(thread)

    hidden_entries = [item for item in active_entries if item.get("visibility") == "hidden"]
    open_hooks = _synthesize_open_hooks(
        story_setup_brief=story_setup_brief,
        story_core_asset=story_core_asset,
        threads=threads,
        hidden_entries=hidden_entries,
        existing_story_thread_pack=existing_story_thread_pack,
    )
    foreshadows = _synthesize_foreshadows(
        hidden_entries=hidden_entries,
        existing_story_thread_pack=existing_story_thread_pack,
    )

    relationship_milestones = []
    for card in active_cards:
        for edge in card.get("relationship_edges", []):
            relationship_milestones.append(
                {
                    "source_id": card.get("character_id"),
                    "target_id": edge.get("target_id"),
                    "public_state": edge.get("public_state", ""),
                    "hidden_state": edge.get("hidden_state", ""),
                }
            )
    if not relationship_milestones:
        existing_relationship_milestones = existing_story_thread_pack.get("relationship_milestones", [])
        if isinstance(existing_relationship_milestones, list):
            relationship_milestones = deepcopy(existing_relationship_milestones)

    payoff_windows = [
        {"thread_id": item["thread_id"], "window": item.get("payoff_window", "ch005-ch010")}
        for item in threads
    ]
    progression_baseline = _merge_with_defaults(
        existing_story_thread_pack.get("progression_baseline", {}),
        {
            "current_arc": "第一卷-异常逼近",
            "arc_type": "崛起",
            "arc_goal": story_core_asset.get("main_drive", "推进当前主线"),
            "arc_pressure": [
                story_core_asset.get("world_rule_pressure", {}).get("visible_rule", "异常追索正在逼近。"),
                story_core_asset.get("world_rule_pressure", {}).get("chapter_risk", "主角再暴露一次就会更危险。"),
            ],
            "next_payoff_targets": [
                story_core_asset.get("reader_payoff_cycle", {}).get("chapter_expectation", "给出一次小兑现。"),
                story_core_asset.get("relationship_mainline", {}).get("chapter_tension", "关系怀疑加深。"),
            ],
        },
    )
    summary_zh = existing_story_thread_pack.get("summary_zh") or (
        f"已根据 story_setup_brief、story_core_asset、{len(active_cards)} 张 active 角色卡和 {len(active_entries)} 条 active 世界条目综合生成故事线程包。"
    )
    return {
        "schema_version": V2_SCHEMA_VERSION,
        "threads": threads,
        "open_hooks": open_hooks,
        "foreshadows": foreshadows,
        "relationship_milestones": relationship_milestones,
        "payoff_windows": payoff_windows,
        "progression_baseline": progression_baseline,
        "summary_zh": summary_zh,
    }


def _synthesize_open_hooks(
    *,
    story_setup_brief: dict[str, Any],
    story_core_asset: dict[str, Any],
    threads: list[dict[str, Any]],
    hidden_entries: list[dict[str, Any]],
    existing_story_thread_pack: dict[str, Any],
) -> list[dict[str, Any]]:
    primary_thread_id = threads[0]["thread_id"] if threads else "thread_main"
    core_question = story_core_asset.get("long_arc_mystery", {}).get(
        "core_question",
        story_setup_brief.get("core_hook", "主线异常从何而来？"),
    )
    generated_hooks = [
        {
            "id": "hook_001",
            "type": "身份",
            "owner_thread": primary_thread_id,
            "content": core_question,
            "priority": "high",
            "status": "open",
            "allowed_hint_level": 1,
        }
    ]
    if hidden_entries:
        hidden_entry = hidden_entries[0]
        generated_hooks.append(
            {
                "id": "hook_002",
                "type": "规则",
                "owner_thread": hidden_entry.get("related_threads", [primary_thread_id])[0],
                "content": f"{hidden_entry.get('title', '隐藏规则')}会在什么时候真正影响主角？",
                "priority": "medium",
                "status": "open",
                "allowed_hint_level": hidden_entry.get("reveal_policy", {}).get("level", 1),
            }
        )
    chapter_question = story_core_asset.get("long_arc_mystery", {}).get("chapter_question")
    if chapter_question and chapter_question != core_question:
        secondary_thread_id = threads[1]["thread_id"] if len(threads) > 1 else primary_thread_id
        generated_hooks.append(
            {
                "id": f"hook_{len(generated_hooks) + 1:03d}",
                "type": "推进",
                "owner_thread": secondary_thread_id,
                "content": chapter_question,
                "priority": "medium",
                "status": "open",
                "allowed_hint_level": 1,
            }
        )
    existing_hooks_by_id = {
        str(item.get("id", "")).strip(): item
        for item in existing_story_thread_pack.get("open_hooks", [])
        if isinstance(item, dict) and str(item.get("id", "")).strip()
    }
    return [
        _merge_with_defaults(generated_hook, existing_hooks_by_id.get(generated_hook["id"], {}))
        for generated_hook in generated_hooks
    ]


def _synthesize_foreshadows(
    *,
    hidden_entries: list[dict[str, Any]],
    existing_story_thread_pack: dict[str, Any],
) -> list[dict[str, Any]]:
    generated_foreshadows = [
        {
            "id": f"f_{index:03d}",
            "surface_hint": entry.get("keys", [entry.get("title", "异常")])[0],
            "revealed_info": [entry.get("title", "隐藏线索")],
            "hidden_truth": entry.get("content", ""),
            "earliest_progress_chapter": "ch003",
            "earliest_reveal_chapter": "ch010",
            "current_status": "seeded",
        }
        for index, entry in enumerate(hidden_entries[:2], start=1)
    ]
    existing_foreshadows_by_id = {
        str(item.get("id", "")).strip(): item
        for item in existing_story_thread_pack.get("foreshadows", [])
        if isinstance(item, dict) and str(item.get("id", "")).strip()
    }
    return [
        _merge_with_defaults(generated_item, existing_foreshadows_by_id.get(generated_item["id"], {}))
        for generated_item in generated_foreshadows
    ]


def _infer_thread_category(thread_id: str) -> str:
    normalized = thread_id.lower()
    if any(token in normalized for token in ["relationship", "romance", "bond", "case"]):
        return "relationship"
    if any(token in normalized for token in ["pressure", "hunt", "threat", "danger", "rule"]):
        return "pressure"
    if any(token in normalized for token in ["mystery", "truth", "secret", "unknown"]):
        return "mystery"
    return "story"


def _thread_seed_note(
    thread_id: str,
    story_core_asset: dict[str, Any],
    worldbook_entries: list[dict[str, Any]],
    *,
    category: str,
) -> str:
    if category == "mystery":
        return story_core_asset.get("long_arc_mystery", {}).get("chapter_question", "先确认异常不是错觉，再逐步解释它为何发生。")
    if category == "relationship":
        return story_core_asset.get("relationship_mainline", {}).get(
            "midline",
            story_core_asset.get("relationship_mainline", {}).get("chapter_tension", "让关系在线索和行动之间慢慢推进。"),
        )
    if category == "pressure":
        hidden_entry = next((item for item in worldbook_entries if item.get("visibility") == "hidden"), None)
        if hidden_entry:
            return hidden_entry.get("content", "外部压力正在收紧。")
        return story_core_asset.get("world_rule_pressure", {}).get("chapter_risk", "外部压力正在收紧。")
    return story_core_asset.get("main_drive", "继续推进当前主线。")
