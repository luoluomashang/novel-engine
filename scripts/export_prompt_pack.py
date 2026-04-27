from __future__ import annotations

import json
from typing import Any

from scripts.bridge.compiled_pack import compiled_pack_paths, register_compiled_artifact
from scripts.common import MIN_FULL_CHAPTER_CJK, MIN_TRIAL_CHAPTER_CJK, V2_SCHEMA_VERSION, get_project_root, read_json, write_json, write_text


def export_prompt_pack(
    project_id: str,
    chapter_id: str = "ch001",
    mode: str = "full",
) -> dict[str, Any]:
    project_root = get_project_root(project_id)
    compiled_paths = compiled_pack_paths(project_root, chapter_id)
    context_pack = read_json(compiled_paths["context_pack"])
    permission_pack = read_json(compiled_paths["permission_pack"])
    chapter_goal = read_json(project_root / f"chapters/{chapter_id}/chapter_goal.json")
    dna_summary = {
        "summary_zh": context_pack.get("voice_constraints", {}).get("summary_zh", ""),
        "language_register": context_pack.get("voice_constraints", {}).get("language_register", ""),
        "sentence_style": context_pack.get("voice_constraints", {}).get("sentence_style", []),
        "dialogue_density": context_pack.get("voice_constraints", {}).get("dialogue_density", ""),
        "narrative_distance": context_pack.get("voice_constraints", {}).get("narrative_distance", ""),
        "show_not_tell": context_pack.get("voice_constraints", {}).get("show_not_tell", []),
        "ending_hook_rule": context_pack.get("voice_constraints", {}).get("ending_hook_rule", ""),
        "banned_patterns": context_pack.get("banned_patterns", {}).get("patterns", []),
    }
    source_priority = context_pack.get("context_source_priority", [])
    source_notes = context_pack.get("source_notes", {})
    authoring_contract = context_pack.get("authoring_contract", {})
    failure_mode_policy = authoring_contract.get("failure_mode_policy", {}) if isinstance(authoring_contract, dict) else {}
    output_path = compiled_paths["root"] / f"prompt_pack_{mode}.md"
    legacy_output_path = project_root / f"compiled/prompt_pack_{chapter_id}_{mode}.md"
    forbidden_meta_talk = [
        "不要出现“本章/本段/下一段/beat/scene/章纲/规划/合同/输出要求”等元话术。",
        "不要直接复述 chapter_goal.json、scene_beats.json 或 prompt pack 的键名。",
        "不要写“根据以上设定/根据上下文/按照要求”这类说明句。",
    ]
    if mode == "trial":
        min_cjk = MIN_TRIAL_CHAPTER_CJK
        mode_objective = "只聚焦前 2-3 个关键场景落点，优先验证结构、节奏和风险暴露。"
        mode_requirements = [
            f"不少于 {min_cjk} 个中文字符。",
            "至少输出 3 段，且每段都要出现新的动作或新的信息变化。",
            "结尾必须停在明确悬念上，不要提前做总结。",
        ]
        acceptance = [
            "必须看得出场景骨架是否成立，而不是只写气氛。",
            "必须暴露潜在的节奏问题或场景断点，便于回修。",
            "允许只覆盖前 2-3 个场景落点，但每个落点都要形成动作结果。",
        ]
        failure_examples = [
            "失败示例：先解释世界观三段，再让人物动一下。",
            "失败示例：句子里直接出现“本章/本段/接下来/beat”。",
            "失败示例：结尾把风险讲圆，只留“下一章继续”。",
        ]
        focus_beats = _writer_scene_cards(context_pack.get("scene_beats", [])[:3])
    else:
        min_cjk = MIN_FULL_CHAPTER_CJK
        mode_objective = "覆盖这一章全部场景落点，完成完整交付、段尾钩子和场景闭环。"
        mode_requirements = [
            f"不少于 {min_cjk} 个中文字符。",
            "至少输出 6 段，覆盖全部场景落点，不能把多个落点写成同一句话的轻微改写。",
            "同一句对白、同一段开头动作、同一类结尾钩子都不得重复使用超过 2 次。",
            "最后一段必须把危险具体化，而不是只写“下一章继续”。",
        ]
        acceptance = [
            "每个场景落点都必须在正文里能找到对应动作、关系或信息推进。",
            "整章结尾必须形成明确追更钩子，不能只做余味式收束。",
            "各场景之间要能看出闭环，不允许把多个落点压扁成摘要。",
        ]
        failure_examples = [
            "失败示例：多个场景落点都用同一句对白或同类起手动作推进。",
            "失败示例：通篇只剩解释、总结和背景补充。",
            "失败示例：章末没有新危险，只重复前文已有压力。",
        ]
        focus_beats = _writer_scene_cards(context_pack.get("scene_beats", []))
    content = (
        "# Prompt Pack\n\n"
        f"- 章节：{chapter_id}\n"
        f"- 模式：{mode}\n"
        "- 目标：只根据上下文包、权限包和 writer scene cards 生成正文，不得触碰 hidden canon。\n"
        f"- 模式目标：{mode_objective}\n"
        f"- 最低字数：{min_cjk} 中文字符\n\n"
        "## Writer Brief\n"
        + _render_writer_brief(chapter_goal)
        + "\n\n"
        "## Story Core\n"
        + _render_story_core(context_pack.get("story_core", {}))
        + "\n\n"
        "## Writer DNA Summary\n"
        f"{json.dumps(dna_summary, ensure_ascii=False, indent=2)}\n\n"
        "## Writer Scene Cards\n"
        f"{json.dumps(focus_beats, ensure_ascii=False, indent=2)}\n\n"
        "## Authoring Contract\n"
        f"{json.dumps(authoring_contract, ensure_ascii=False, indent=2)}\n\n"
        "## Permission Pack\n"
        f"{json.dumps(permission_pack, ensure_ascii=False, indent=2)}\n\n"
        "## Context Boundary\n"
        f"{json.dumps(context_pack.get('payload_boundary', {}), ensure_ascii=False, indent=2)}\n\n"
        "## Mode Acceptance\n"
        + "\n".join(f"- {item}" for item in acceptance)
        + "\n\n"
        "## Forbidden Meta Talk\n"
        + "\n".join(f"- {item}" for item in _dedupe_list([
            *forbidden_meta_talk,
            *failure_mode_policy.get("hard_banned_patterns", []),
            *failure_mode_policy.get("draft_blacklist", []),
        ]))
        + "\n\n"
        "## Rewrite Not Rephrase\n"
        + "\n".join(f"- {item}" for item in failure_mode_policy.get("rewrite_not_rephrase_rules", []))
        + "\n\n"
        "## Failure Examples\n"
        + "\n".join(f"- {item}" for item in failure_examples)
        + "\n\n"
        "## Output Contract\n"
        + "\n".join(f"- {item}" for item in mode_requirements)
        + "\n"
    )
    write_text(output_path, content)
    write_text(legacy_output_path, content)
    prompt_pack_payload = {
        "schema_version": V2_SCHEMA_VERSION,
        "chapter_id": chapter_id,
        "status": "ready",
        "generated_mode": mode,
        "markdown_paths": {
            mode: str(output_path.relative_to(project_root).as_posix()),
        },
        "source_priority": source_priority,
        "source_notes": source_notes,
        "summary_zh": f"已导出 {chapter_id} 的 {mode} prompt pack。",
    }
    write_json(compiled_paths["prompt_pack"], prompt_pack_payload)
    register_compiled_artifact(
        project_root,
        chapter_id,
        "prompt_pack",
        compiled_paths["prompt_pack"],
        summary_zh=prompt_pack_payload["summary_zh"],
        extra={"generated_mode": mode},
    )
    return {
        "project_id": project_id,
        "chapter_id": chapter_id,
        "summary": f"已导出 prompt pack：{output_path.name}。",
    }


def _writer_scene_cards(beats: list[dict[str, Any]]) -> list[dict[str, Any]]:
    cards: list[dict[str, Any]] = []
    for beat in beats:
        writer_view = beat.get("writer_view", {})
        cards.append(
            {
                "beat_id": beat.get("beat_id"),
                "beat_type": beat.get("beat_type"),
                "scene_focus": writer_view.get("objective") or beat.get("visible_action", "先把眼前局势稳住"),
                "visible_action": writer_view.get("visible_action") or beat.get("visible_action", ""),
                "conflict_pressure": writer_view.get("conflict_pressure") or beat.get("beat_conflict", ""),
                "relationship_note": writer_view.get("relationship_note") or beat.get("relationship_shift", ""),
                "information_event": writer_view.get("information_event") or beat.get("information_drop", ""),
                "closing_hook": writer_view.get("closing_hook") or beat.get("micro_hook", ""),
                "constraints": {
                    "world_pressure_hint": writer_view.get("world_pressure_hint", ""),
                    "power_note": writer_view.get("power_note", ""),
                    "relationship_constraint": writer_view.get("relationship_constraint", ""),
                },
            }
        )
    return cards


def _dedupe_list(values: list[Any]) -> list[str]:
    result: list[str] = []
    for item in values:
        text = str(item or "").strip()
        if text and text not in result:
            result.append(text)
    return result


def _render_writer_brief(chapter_goal: dict[str, Any]) -> str:
    plot_progress = chapter_goal.get("plot_progress", {})
    relationship = chapter_goal.get("relationship_progress", {})
    info_release = chapter_goal.get("information_release", {})
    reader_hook = chapter_goal.get("reader_hook_target", {})
    lines = [
        f"- 当前任务：{_writer_sentence(plot_progress.get('chapter_task', '把眼前异常压成真正的现实压力。'))}",
        f"- 关系推进：{_writer_sentence(relationship.get('progress_mode', '通过试探和回避推进关系。'))}",
        f"- 这次能交付的信息：{'; '.join(_writer_sentence(item) for item in info_release.get('surface_truths', [])) or '只交付表象、代价和下一步风险。'}",
        f"- 这次先压住不说的部分：{'; '.join(_writer_sentence(item) for item in info_release.get('withheld_truths', [])) or '终极原因暂不说破。'}",
        f"- 结尾钩子方向：{_writer_sentence(reader_hook.get('delivery', '用更具体的危险逼近收尾。'))}",
    ]
    return "\n".join(lines)


def _render_story_core(story_core: dict[str, Any]) -> str:
    lines = [
        f"- 题材：{story_core.get('genre', '都市异常冒险')}",
        f"- 核心钩子：{_writer_sentence(story_core.get('one_line_hook', '异常正在逼近主角。'))}",
        f"- 主线驱动：{_writer_sentence(story_core.get('main_drive', '主角必须在危险里逼近真相。'))}",
    ]
    reader_targets = story_core.get("reader_emotion_target", [])
    if reader_targets:
        lines.append(f"- 读者情绪目标：{' / '.join(reader_targets)}")
    return "\n".join(lines)


def _writer_sentence(text: str) -> str:
    cleaned = str(text or "").strip()
    cleaned = cleaned.replace("本章", "这一章")
    cleaned = cleaned.replace("本次", "这次")
    return cleaned.strip()
