from __future__ import annotations

from copy import deepcopy
from typing import Any

from scripts.common import V2_SCHEMA_VERSION, current_timestamp


def build_authoring_setup_assets(
    *,
    project_id: str,
    story_setup_brief: dict[str, Any] | None = None,
    story_core_asset: dict[str, Any] | None = None,
    existing_project_playbook: dict[str, Any] | None = None,
    existing_input_policy: dict[str, Any] | None = None,
    existing_output_policy: dict[str, Any] | None = None,
    existing_failure_mode_policy: dict[str, Any] | None = None,
    existing_branch_registry: dict[str, Any] | None = None,
) -> dict[str, Any]:
    story_setup_brief = story_setup_brief or {}
    story_core_asset = story_core_asset or {}
    timestamp = current_timestamp()

    platform_target = (
        story_core_asset.get("platform_target")
        or story_setup_brief.get("target_platform")
        or "未定平台"
    )
    genre = story_core_asset.get("genre") or story_setup_brief.get("genre") or "未定类型"
    hook = story_core_asset.get("one_line_hook") or story_setup_brief.get("core_hook") or ""
    payoff_cycle = story_core_asset.get("reader_payoff_cycle", {})
    tone_preferences = story_setup_brief.get("tone_preferences") or []
    must_have = story_setup_brief.get("must_have_elements") or [
        "每章至少保留一个清晰推进点。",
        "关键压力必须通过动作、选择或关系变化落地。",
    ]
    must_avoid = story_setup_brief.get("must_avoid_elements") or [
        "不要用旁白解释本章功能。",
        "不要把规划术语写进正文。",
    ]

    project_playbook = _merge_with_defaults(
        existing_project_playbook,
        {
            "schema_version": V2_SCHEMA_VERSION,
            "project_id": project_id,
            "platform_target": platform_target,
            "target_reader_profile": {
                "primary": story_setup_brief.get("target_reader_fantasy") or "追求清晰推进、持续压力和阶段兑现的类型文读者。",
                "reading_contract": "先给情境压力，再给行动选择和局势变化，不用说明腔替代戏剧推进。",
            },
            "genre_stack": [genre],
            "core_payoff_loop": [
                payoff_cycle.get("short_cycle", "短周期给出局势变化或小兑现。"),
                payoff_cycle.get("chapter_expectation", hook or "章内必须有可感知的推进与追更钩子。"),
            ],
            "protagonist_bias_policy": {
                "default": "允许主角保持主动判断，但不写无代价全知或无阻力兑现。",
                "agency_floor": "关键选择必须让角色承担信息不足、关系压力或规则代价。",
            },
            "pov_default": "贴近当前行动视角，少做全知解释。",
            "tone_baseline": tone_preferences or ["动作前压", "关系带压", "少解释多落点"],
            "dialogue_density_target": "中等偏高；用对话制造试探、遮掩和压力，不用对话讲设定课。",
            "must_have": must_have,
            "must_avoid": must_avoid,
            "pruning_rules": [
                "不能推进局势、关系、信息或压力的段落优先删减。",
                "重复解释同一动机或设定时，只保留最有戏剧压力的一次。",
                "规划语、功能说明和结果总结不得进入正文。",
            ],
            "branch_mode_preferences": {
                "booming": "仅在常规规划缺少强转折或压力引爆时使用。",
                "same_goal_amplifier": "章末目标不变但过程偏平时优先使用。",
            },
            "spoiler_boundary": story_setup_brief.get("spoiler_boundaries") or {
                "public_layer": "只写当前角色可感知的信息。",
                "hidden_layer": "隐藏真相只能通过迹象和代价逐步露出。",
            },
            "consumer_routes": {
                "chapter_room": [
                    "core_payoff_loop",
                    "must_have",
                    "must_avoid",
                    "pruning_rules",
                    "branch_mode_preferences",
                ],
                "scene_room": [
                    "tone_baseline",
                    "dialogue_density_target",
                    "must_avoid",
                ],
                "compile_context": [
                    "input_policy",
                    "output_policy",
                    "failure_mode_policy",
                ],
                "export_prompt_pack": [
                    "project_playbook",
                    "input_policy",
                    "output_policy",
                    "failure_mode_policy",
                ],
            },
            "source_discussion_ref": {
                "document": "Novel_Engine_v2.0.1_高分交互预设与工作流技能落地方案.md",
                "section": "5.2/project_playbook_asset",
            },
            "summary_zh": "项目级写法基线、取舍规则与 consumer routes 已进入 authoring setup。",
        },
    )

    input_policy = _merge_with_defaults(
        existing_input_policy,
        {
            "schema_version": V2_SCHEMA_VERSION,
            "user_agency_mode": "用户输入先解释为世界内动作尝试、对话意图或决策边界，不直接替用户完成不可逆行动。",
            "dialogue_integration_mode": "用户给出的台词可改写为角色语气，但不得扩写成用户未授权的立场承诺。",
            "action_attempt_translation": {
                "default": "把命令式输入转换为角色试图采取的可失败动作。",
                "requires_world_response": True,
            },
            "decision_boundary": [
                "生死、背叛、告白、阵营转换等强后果选择必须等待明确确认。",
                "可自动补齐动作前后的合理微反应，但不能替用户做战略级决定。",
            ],
            "auto_action_forbidden_types": [
                "不可逆牺牲",
                "永久关系定性",
                "重大阵营转换",
                "提前揭示隐藏真相",
            ],
            "implicit_expansion_rules": [
                "可补环境反应、动作阻力和对方试探。",
                "可补角色犹豫和代价感，但不能补出新世界事实。",
            ],
            "ooc_filter_rules": [
                "括号说明、系统指令和作者意图不得原样进入正文。",
                "现代平台词、AI 词和规划术语必须转为世界内可感知表达或丢弃。",
            ],
            "retry_when_ambiguous": [
                "用户输入同时可能代表动作和设定改写时，优先生成 proposal 或追问。",
                "输入会改变已确认终点时，不直接写入正式规划。",
            ],
            "projection_targets": ["authoring_view.input_policy"],
            "source_discussion_ref": {
                "document": "Novel_Engine_v2.0.1_高分交互预设与工作流技能落地方案.md",
                "section": "5.2/input_interpretation_policy",
            },
            "summary_zh": "输入解释层已从 prompt 经验升级为正式 authoring policy。",
        },
    )

    output_policy = _merge_with_defaults(
        existing_output_policy,
        {
            "schema_version": V2_SCHEMA_VERSION,
            "summary_policy": {
                "allowed": True,
                "placement": "sidecar_only",
                "forbidden_in_prose": True,
            },
            "state_delta_policy": {
                "allowed": True,
                "placement": "sidecar_only",
                "fact_layer_write_requires_finalize": True,
            },
            "option_policy": {
                "allowed": True,
                "max_options": 4,
                "must_be_world_actionable": True,
            },
            "display_block_policy": {
                "allowed_blocks": ["summary", "state_delta", "options", "warnings"],
                "display_only_not_fact": ["summary", "options", "warnings"],
            },
            "trigger_rules": [
                "用户需要选择时允许 options sidecar。",
                "章节或场景结束时允许 summary 和 state_delta sidecar。",
                "正文内部不得插入作者解释块。",
            ],
            "meta_leak_forbidden": [
                "本章功能",
                "读者会看到",
                "作为AI",
                "创作意图是",
                "下面将",
            ],
            "writer_visible_only_blocks": [
                "beat_contract",
                "failure_mode_checklist",
                "planning_notes",
            ],
            "chapter_end_policy": {
                "requires_hook": True,
                "sidecar_after_prose_only": True,
                "no_author_summary_inside_final_paragraph": True,
            },
            "projection_targets": ["authoring_view.output_policy"],
            "source_discussion_ref": {
                "document": "Novel_Engine_v2.0.1_高分交互预设与工作流技能落地方案.md",
                "section": "5.2/output_sidecar_contract",
            },
            "summary_zh": "sidecar、展示层与正文边界已形成正式输出 contract。",
        },
    )

    failure_mode_policy = _merge_with_defaults(
        existing_failure_mode_policy,
        {
            "schema_version": V2_SCHEMA_VERSION,
            "planning_blacklist": [
                "summaryese",
                "functional_commentary",
                "empty_transition",
                "result_first",
            ],
            "draft_blacklist": [
                "meta_commentary",
                "explanation_tone",
                "user_input_restatement",
                "cliche_templates",
                "modern_register_leak",
            ],
            "final_review_blacklist": [
                "summaryese",
                "functional_commentary",
                "translationese_or_abstract_modifier_stack",
                "meta_commentary",
                "cliche_templates",
            ],
            "hard_banned_patterns": [
                "作为AI",
                "本章主要讲述",
                "为了推动剧情",
                "读者可以看到",
                "接下来他将",
            ],
            "rewrite_not_rephrase_rules": [
                "如果问题是结构性空转，重排行动链，不只替换词语。",
                "如果问题是解释腔，改成角色动作、对话或可见后果。",
                "如果问题是结果先行，先写压力触发，再写角色反应和结果。",
            ],
            "allowlist_exceptions": [
                "承担推进功能的直给解释。",
                "角色化口语中的短促判断。",
                "必要术语首次出现时的最小定义。",
                "有效压力句和章末钩子。",
            ],
            "stage_bindings": {
                "chapter_planning": ["planning_blacklist", "rewrite_not_rephrase_rules"],
                "scene_planning": ["planning_blacklist"],
                "draft": ["draft_blacklist"],
                "review": ["final_review_blacklist", "allowlist_exceptions"],
                "finalize": ["hard_banned_patterns", "rewrite_not_rephrase_rules"],
            },
            "severity_levels": {
                "hard": ["meta_commentary", "user_input_restatement"],
                "medium": ["summaryese", "functional_commentary", "result_first"],
                "soft": ["translationese_or_abstract_modifier_stack", "cliche_templates"],
            },
            "review_routes": {
                "hard": "block_and_rewrite",
                "medium": "targeted_rewrite",
                "soft": "local_edit_if_not_structural",
            },
            "source_discussion_ref": {
                "document": "Novel_Engine_v2.0.1_高分交互预设与工作流技能落地方案.md",
                "section": "5.2/failure_mode_policy",
            },
            "summary_zh": "AI 味与失败模式治理已绑定规划、写作、审阅和定稿阶段。",
        },
    )

    planning_branch_registry = _merge_with_defaults(
        existing_branch_registry,
        {
            "schema_version": V2_SCHEMA_VERSION,
            "modes": [
                {
                    "mode_id": "booming",
                    "mode_name": "高烈度改局",
                    "stage_scope": ["chapter_planning"],
                    "target_effect": "在不破坏已确认核心承诺的前提下，引入强转折、强压迫或局势引爆方案。",
                    "can_change_end_goal": True,
                    "requires_user_confirm": True,
                    "forbidden_changes": [
                        "直接写正式 source assets",
                        "绕过 chapter planning proposal",
                        "删除已确认核心设定",
                    ],
                    "output_contract": {
                        "type": "planning_branch_proposal",
                        "must_include": ["branch_goal", "pressure_source", "changed_chain", "risk_notes"],
                    },
                    "source_discussion_ref": {
                        "document": "Novel_Engine_v2.0.1_高分交互预设与工作流技能落地方案.md",
                        "section": "5.2/planning_branch_registry",
                    },
                },
                {
                    "mode_id": "same_goal_amplifier",
                    "mode_name": "同终点加戏",
                    "stage_scope": ["chapter_planning", "scene_planning"],
                    "target_effect": "保持章末目标不变，强化过程中的阻力、误判、关系拉扯和信息落点。",
                    "can_change_end_goal": False,
                    "requires_user_confirm": True,
                    "forbidden_changes": [
                        "改变章末目标",
                        "新增未确认世界真相",
                        "直接写正式 chapter_goal 或 scene_beats",
                    ],
                    "output_contract": {
                        "type": "planning_branch_proposal",
                        "must_include": ["same_end_goal", "amplified_steps", "pressure_curve", "merge_notes"],
                    },
                    "source_discussion_ref": {
                        "document": "Novel_Engine_v2.0.1_高分交互预设与工作流技能落地方案.md",
                        "section": "5.2/planning_branch_registry",
                    },
                },
            ],
            "summary_zh": "planning branch mode 只定义分支能力边界，不直接写正式规划产物。",
        },
    )

    return {
        "project_playbook": project_playbook,
        "input_policy": input_policy,
        "output_policy": output_policy,
        "failure_mode_policy": failure_mode_policy,
        "planning_branch_registry": planning_branch_registry,
        "generated_at": timestamp,
    }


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
