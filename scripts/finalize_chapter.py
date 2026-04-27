from __future__ import annotations

import re
from typing import Any

from scripts.authoring_view import authoring_section, load_authoring_view
from scripts.common import (
    MIN_FULL_CHAPTER_CJK,
    V2_SCHEMA_VERSION,
    count_cjk_characters,
    ensure_regression_content_allowed,
    get_project_root,
    published_effective_views_root,
    read_json,
    read_text,
    split_paragraphs,
    update_workflow_stage,
    write_json,
    write_text,
)
from scripts.result_consumers.runtime_fact_writer import write_runtime_fact_bundle
from scripts.result_consumers.view_change_evidence import build_view_change_evidence
from scripts.validate_ai_style import META_RISK_PATTERNS


def finalize_chapter(
    project_id: str,
    chapter_id: str = "ch001",
) -> dict[str, Any]:
    ensure_regression_content_allowed(project_id, "finalize-chapter")
    project_root = get_project_root(project_id)
    failure_mode_policy = authoring_section(load_authoring_view(project_root), "failure_mode_policy")
    review_report = read_json(project_root / f"chapters/{chapter_id}/review_report.json")
    if not review_report.get("passed", False):
        raise ValueError("当前章节审阅未通过，不能直接定稿。")
    if review_report.get("blocking_issue_count", 0) > 0:
        raise ValueError("当前章节仍存在阻塞性审阅问题，不能直接定稿。")

    draft_text = read_text(project_root / f"chapters/{chapter_id}/draft.md").strip()
    if not draft_text:
        raise ValueError("draft.md 为空，无法定稿。")
    if count_cjk_characters(draft_text) < MIN_FULL_CHAPTER_CJK:
        raise ValueError(f"draft.md 正文不足 {MIN_FULL_CHAPTER_CJK} 字，不能直接定稿。")
    draft_meta_issues = _meta_leak_issues(draft_text)
    draft_meta_issues.extend(_failure_policy_issues(draft_text, failure_mode_policy))
    if draft_meta_issues:
        raise ValueError(f"draft.md 仍含规划层/合同层泄漏，不能直接定稿：{'; '.join(draft_meta_issues)}")

    scene_beats = read_json(project_root / f"chapters/{chapter_id}/scene_beats.json").get("beats", [])
    effective_root = published_effective_views_root(project_root)
    thread_view = read_json(effective_root / "thread_view.json")
    character_view = read_json(effective_root / "character_view.json")
    relationship_view = read_json(effective_root / "relationship_view.json")
    open_hooks = thread_view.get("open_hooks", [])
    characters = character_view.get("characters", [])
    relations = _normalize_relationships(relationship_view, character_view)

    diagnostics = review_report.get("reports", {}).get("diagnostics", {})
    final_text = _polish_final_text(draft_text, scene_beats, diagnostics)
    final_meta_issues = _meta_leak_issues(final_text)
    final_meta_issues.extend(_failure_policy_issues(final_text, failure_mode_policy))
    if final_meta_issues:
        raise ValueError(f"finalize 后正文仍含规划层/合同层泄漏，不能归档：{'; '.join(final_meta_issues)}")
    write_text(project_root / f"chapters/{chapter_id}/final.md", final_text + "\n")

    delta = _build_chapter_delta(
        chapter_id=chapter_id,
        scene_beats=scene_beats,
        relations=relations,
        characters=characters,
        open_hooks=open_hooks,
        final_text=final_text,
        diagnostics=diagnostics,
    )
    evidence = build_view_change_evidence(
        chapter_id=chapter_id,
        final_text=final_text,
        delta=delta,
    )
    runtime_outputs = write_runtime_fact_bundle(
        project_root=project_root,
        chapter_id=chapter_id,
        delta=delta,
        evidence=evidence,
    )
    finalize_report = {
        "schema_version": V2_SCHEMA_VERSION,
        "chapter_id": chapter_id,
        "passed": True,
        "issues": [],
        "failure_mode_review": {
            "hard_banned_patterns": failure_mode_policy.get("hard_banned_patterns", []),
            "rewrite_not_rephrase_rules": failure_mode_policy.get("rewrite_not_rephrase_rules", []),
            "passed": True,
        },
        "runtime_fact_outputs": {
            key: str(path.relative_to(project_root).as_posix())
            for key, path in runtime_outputs.items()
        },
        "summary_zh": "章节定稿完成，runtime facts 与 view change evidence 已生成。",
    }
    write_json(project_root / f"chapters/{chapter_id}/finalize_report.json", finalize_report)

    update_workflow_stage(
        project_root,
        stage_id="canon_update",
        summary=f"{chapter_id} 已完成定稿，下一步建议进入 canon update。",
        recommended_next=["update-canon"],
        completed_stage_id="chapter_finalize",
    )
    return {
        "project_id": project_id,
        "chapter_id": chapter_id,
        "summary": "已完成章节定稿：final.md、runtime facts 与 view change evidence 已生成。",
    }


def _polish_final_text(text: str, scene_beats: list[dict[str, Any]], diagnostics: dict[str, Any]) -> str:
    paragraphs = split_paragraphs(text)
    polished = []
    seen: set[str] = set()
    for paragraph in paragraphs:
        signature = _normalize_for_compare(paragraph)
        if signature in seen:
            continue
        seen.add(signature)
        polished.append(_tighten_paragraph(paragraph))
    if not polished:
        polished = paragraphs
    if polished and scene_beats:
        polished[-1] = _upgrade_ending(polished[-1], scene_beats[-1], diagnostics)
        polished = _apply_echo(polished, scene_beats)
    return "\n\n".join(polished)


def _tighten_paragraph(text: str) -> str:
    tightened = re.sub(r"\s+", "", text)
    tightened = tightened.replace("下一章必须立刻应对。", "")
    return tightened.strip()


def _upgrade_ending(text: str, beat: dict[str, Any], diagnostics: dict[str, Any]) -> str:
    info_release = _public_signal_from_beat(beat, "information_event", "information_drop", "info_release", fallback="更近的追索已经逼到眼前")
    emotion = _public_signal_from_beat(beat, "closing_hook", "micro_hook", "emotion_push", fallback="他知道自己已经没有退路")
    world_pressure = _public_signal_from_beat(beat, "world_pressure_hint", fallback="危险已经顺着痕迹压到眼前")
    hook_label = diagnostics.get("ending_hook_strength", {}).get("label", "weak")
    if hook_label == "weak":
        closing = f"直到这时，{info_release}才真正长出獠牙。{emotion}。{world_pressure}。"
    else:
        closing = f"直到这时，{info_release}才真正长出獠牙。{emotion}。"
    base = text.strip()
    if base.endswith(("。", "！", "？")):
        return base + closing
    return base + "。" + closing


def _apply_echo(paragraphs: list[str], scene_beats: list[dict[str, Any]]) -> list[str]:
    if len(paragraphs) < 2 or not scene_beats:
        return paragraphs
    first_focus = _public_signal_from_beat(scene_beats[0], "information_event", "information_drop", "info_release", fallback="那一下最早露面的异样")
    if first_focus and first_focus not in paragraphs[-1]:
        paragraphs[-1] += f"回头看时，最先露头的那一下{first_focus}，其实从一开始就在往这里收口。"
    return paragraphs


def _build_chapter_delta(
    chapter_id: str,
    scene_beats: list[dict[str, Any]],
    relations: list[dict[str, Any]],
    characters: list[dict[str, Any]],
    open_hooks: list[dict[str, Any]],
    final_text: str,
    diagnostics: dict[str, Any],
) -> dict[str, Any]:
    new_world_info = _public_world_info(scene_beats)
    relationship_changes = _relationship_changes(relations, scene_beats)
    world_rule_updates = _world_rule_updates(scene_beats)
    character_state_updates = _character_state_updates(characters, scene_beats, final_text)
    resolved_hooks = _resolved_hooks(open_hooks, final_text)
    new_hooks = _new_hooks(chapter_id, scene_beats, open_hooks)
    summary_for_next_chapter = _summary_for_next(scene_beats, diagnostics, final_text)
    facts = _build_runtime_facts(
        chapter_id=chapter_id,
        new_world_info=new_world_info,
        relationship_changes=relationship_changes,
        world_rule_updates=world_rule_updates,
        character_state_updates=character_state_updates,
        resolved_hooks=resolved_hooks,
        new_hooks=new_hooks,
    )
    return {
        "schema_version": V2_SCHEMA_VERSION,
        "chapter_id": chapter_id,
        "facts": facts,
        "field_changes": _field_changes(relationship_changes, character_state_updates),
        "new_world_info": new_world_info,
        "relation_changes": relationship_changes,
        "relationship_changes": relationship_changes,
        "resolved_hooks": resolved_hooks,
        "new_hooks": new_hooks,
        "world_rule_updates": world_rule_updates,
        "character_state_updates": character_state_updates,
        "summary_for_next_chapter": summary_for_next_chapter,
        "summary_zh": "本章事实级 delta 已生成，可供 runtime facts 应用。",
        "status": "ready",
    }


def _relationship_changes(relations: list[dict[str, Any]], scene_beats: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not relations:
        return _relationship_changes_from_beats(scene_beats)
    primary = relations[0]
    return [
        {
            "source_id": primary.get("source_id", "char_protagonist"),
            "target_id": primary.get("target_id", "char_female_lead"),
            "pair": primary.get("pair", "主角-关键配角"),
            "before": primary.get("public_state", "试探"),
            "after": _relationship_after(scene_beats) or "表面缓和，实际更警惕",
            "reason": "本章交锋后公开关系基调发生变化。",
        }
    ]


def _relationship_changes_from_beats(scene_beats: list[dict[str, Any]]) -> list[dict[str, Any]]:
    shifts = [_relationship_after([beat]) for beat in scene_beats if _relationship_after([beat])]
    if not shifts:
        return []
    return [
        {
            "source_id": "char_protagonist",
            "target_id": "char_female_lead",
            "pair": "主角-关键配角",
            "before": "试探",
            "after": str(shifts[-1]),
            "reason": "本章 scene beats 中已明确关系推进。",
        }
    ]


def _relationship_after(scene_beats: list[dict[str, Any]]) -> str:
    for beat in reversed(scene_beats):
        shift = _public_signal_from_beat(beat, "relationship_note", "relationship_shift", fallback="")
        if shift:
            return shift
    return ""


def _world_rule_updates(scene_beats: list[dict[str, Any]]) -> list[dict[str, Any]]:
    updates = []
    seen_rules: set[str] = set()
    for beat in scene_beats[:2]:
        evidence = _public_signal_from_beat(beat, "world_pressure_hint", "information_event", "information_drop", "info_release", fallback="")
        if not evidence:
            continue
        if evidence in seen_rules:
            continue
        seen_rules.add(evidence)
        updates.append(
            {
                "rule": evidence,
                "visibility": "public",
                "impact": "本章已在正文中公开体现，下一章可继续引用。",
            }
        )
    return updates


def _character_state_updates(characters: list[dict[str, Any]], scene_beats: list[dict[str, Any]], final_text: str) -> list[dict[str, Any]]:
    updates = []
    public_state = _public_state_summary(final_text, scene_beats)
    for character in characters[:2]:
        current_state = character.get("public_profile", {}).get("state", character.get("public_state", ""))
        updates.append(
            {
                "character_id": character.get("character_id", character.get("id", "")),
                "name": character.get("name", ""),
                "before": current_state,
                "public_state": public_state or "本章结束时仍处在高压与警惕状态。",
                "updated_in": "chapter_delta",
            }
        )
    return updates


def _resolved_hooks(open_hooks: list[dict[str, Any]], final_text: str) -> list[str]:
    resolved: list[str] = []
    for hook in open_hooks:
        content = str(hook.get("content", ""))
        if content and content[:8] in final_text and "为什么" not in content and "为何" not in content:
            resolved.append(str(hook.get("id", "")))
    return [item for item in resolved if item]


def _new_hooks(chapter_id: str, scene_beats: list[dict[str, Any]], open_hooks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    hook_content = "更高层的追索已经锁定主角所在区域。"
    if scene_beats:
        tail = _public_signal_from_beat(scene_beats[-1], "closing_hook", "micro_hook", "emotion_push", fallback="")
        if tail:
            hook_content = tail
    owner_thread = str(open_hooks[0].get("owner_thread", "thread_main")) if open_hooks else "thread_main"
    return [
        {
            "id": f"hook_{int(''.join(ch for ch in chapter_id if ch.isdigit()) or '1') + 2:03d}",
            "type": "阴谋",
            "owner_thread": owner_thread,
            "content": hook_content,
            "priority": "high",
            "status": "open",
            "allowed_hint_level": 1,
        }
    ]


def _summary_for_next(scene_beats: list[dict[str, Any]], diagnostics: dict[str, Any], final_text: str) -> str:
    if scene_beats:
        tail = _public_state_summary(final_text, scene_beats)
        if tail:
            return tail
    hook_label = diagnostics.get("ending_hook_strength", {}).get("label", "weak")
    if hook_label == "weak":
        return "下一章需要马上接住更具体的危险。"
    return "下一章需要接住新的危险。"


def _public_world_info(scene_beats: list[dict[str, Any]]) -> list[str]:
    items: list[str] = []
    for beat in scene_beats[:2]:
        value = _public_signal_from_beat(beat, "information_event", "information_drop", "info_release", fallback="")
        if value and value not in items:
            items.append(value)
    return items


def _public_state_summary(final_text: str, scene_beats: list[dict[str, Any]]) -> str:
    tail = _public_signal_from_beat(
        scene_beats[-1] if scene_beats else {},
        "closing_hook",
        "world_pressure_hint",
        "micro_hook",
        "emotion_push",
        fallback="",
    )
    if tail:
        return tail
    paragraphs = split_paragraphs(final_text)
    if not paragraphs:
        return ""
    return _sanitize_public_phrase(paragraphs[-1])


def _public_signal_from_beat(beat: dict[str, Any], *keys: str, fallback: str = "") -> str:
    writer_view = beat.get("writer_view", {}) if isinstance(beat.get("writer_view"), dict) else {}
    for key in keys:
        if writer_view.get(key):
            return _sanitize_public_phrase(writer_view[key])
        if beat.get(key):
            return _sanitize_public_phrase(beat[key])
    return _sanitize_public_phrase(fallback)


def _sanitize_public_phrase(text: Any) -> str:
    cleaned = str(text or "").strip()
    for pattern, _issue_type, _message in META_RISK_PATTERNS:
        cleaned = pattern.sub("", cleaned)
    replacements = {
        "场面停在": "",
        "下一章必须立刻应对": "真正的危险已经逼到眼前",
        "本章": "",
        "根据上下文": "",
        "根据以上设定": "",
        "按照要求": "",
        "立钩": "",
        "立规则": "",
        "给反压": "",
    }
    for old, new in replacements.items():
        cleaned = cleaned.replace(old, new)
    cleaned = cleaned.replace("‘", "").replace("’", "").replace("“", "").replace("”", "")
    cleaned = re.sub(r"\s+", "", cleaned)
    cleaned = re.sub(r"^[，,。！？；：]+", "", cleaned)
    cleaned = re.sub(r"[，,。！？；：]+$", "", cleaned)
    return cleaned.strip()


def _meta_leak_issues(text: str) -> list[str]:
    issues = []
    for pattern, _issue_type, message in META_RISK_PATTERNS:
        if pattern.search(text):
            issues.append(message)
    if "场面停在" in text:
        issues.append("检测到场景合同出口句式泄漏。")
    return list(dict.fromkeys(issues))


def _failure_policy_issues(text: str, failure_mode_policy: dict[str, Any]) -> list[str]:
    issues: list[str] = []
    for pattern in failure_mode_policy.get("hard_banned_patterns", []):
        needle = str(pattern or "").strip()
        if needle and needle in text:
            issues.append(f"命中 failure_mode_policy hard banned pattern：{needle}")
    return issues


def _normalize_for_compare(text: str) -> str:
    return re.sub(r"[\s，。！？、；：“”‘’\-]", "", text)


def _normalize_relationships(relationship_view: dict[str, Any], character_view: dict[str, Any]) -> list[dict[str, Any]]:
    name_map = {
        item.get("character_id", ""): item.get("name", item.get("character_id", "角色"))
        for item in character_view.get("characters", [])
        if isinstance(item, dict)
    }
    normalized: list[dict[str, Any]] = []
    for item in relationship_view.get("relationships", []):
        if not isinstance(item, dict):
            continue
        source_id = item.get("source_id", "")
        target_id = item.get("target_id", "")
        normalized.append(
            {
                "source_id": source_id,
                "target_id": target_id,
                "pair": f"{name_map.get(source_id, source_id)}-{name_map.get(target_id, target_id)}",
                "public_state": item.get("public_state", ""),
            }
        )
    return normalized


def _build_runtime_facts(
    *,
    chapter_id: str,
    new_world_info: list[str],
    relationship_changes: list[dict[str, Any]],
    world_rule_updates: list[dict[str, Any]],
    character_state_updates: list[dict[str, Any]],
    resolved_hooks: list[str],
    new_hooks: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    facts: list[dict[str, Any]] = []
    for index, item in enumerate(new_world_info, start=1):
        facts.append(
            {
                "fact_id": f"{chapter_id}:world-info:{index:03d}",
                "fact_type": "world_info",
                "visibility": "public",
                "merge_policy": "append",
                "payload": {"content": item, "title": item[:12] or "运行态世界信息"},
            }
        )
    for index, item in enumerate(world_rule_updates, start=1):
        facts.append(
            {
                "fact_id": f"{chapter_id}:world-rule:{index:03d}",
                "fact_type": "world_rule_update",
                "visibility": item.get("visibility", "public"),
                "merge_policy": "append",
                "payload": item,
            }
        )
    for index, item in enumerate(relationship_changes, start=1):
        facts.append(
            {
                "fact_id": f"{chapter_id}:relationship:{index:03d}",
                "fact_type": "relationship_change",
                "visibility": "public",
                "merge_policy": "replace",
                "payload": item,
            }
        )
    for index, item in enumerate(character_state_updates, start=1):
        facts.append(
            {
                "fact_id": f"{chapter_id}:character:{index:03d}",
                "fact_type": "character_state_update",
                "visibility": "public",
                "merge_policy": "replace",
                "payload": item,
            }
        )
    for hook_id in resolved_hooks:
        facts.append(
            {
                "fact_id": f"{chapter_id}:hook-resolved:{hook_id}",
                "fact_type": "hook_resolved",
                "visibility": "public",
                "merge_policy": "append",
                "payload": {"hook_id": hook_id},
            }
        )
    for index, item in enumerate(new_hooks, start=1):
        facts.append(
            {
                "fact_id": f"{chapter_id}:hook-added:{index:03d}",
                "fact_type": "hook_added",
                "visibility": "public",
                "merge_policy": "reject_on_conflict",
                "payload": item,
            }
        )
    return facts


def _field_changes(
    relationship_changes: list[dict[str, Any]],
    character_state_updates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    changes: list[dict[str, Any]] = []
    for item in relationship_changes:
        changes.append(
            {
                "field": f"relationship:{item.get('pair', 'unknown')}",
                "before": item.get("before", ""),
                "after": item.get("after", ""),
            }
        )
    for item in character_state_updates:
        changes.append(
            {
                "field": f"character:{item.get('character_id', 'unknown')}:public_state",
                "before": item.get("before", ""),
                "after": item.get("public_state", ""),
            }
        )
    return changes
