from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from scripts.authoring_view import authoring_section, load_authoring_view
from scripts.common import (
    apply_pending_confirmation,
    clear_failed_confirmation,
    current_timestamp,
    ensure_chapter_structure,
    get_project_root,
    published_effective_views_root,
    read_json,
    read_json_if_exists,
    read_pending_confirmation,
    record_failed_confirmation,
    update_workflow_stage,
    write_pending_confirmation,
    write_json,
)
from scripts.transactions import FileTransaction, use_file_transaction
from scripts.validate_stage_schemas import validate_stage_schemas


CHAPTER_PLANNING_SCOPES = {"alignment", "bundle", "outline-patch"}
CHAPTER_SCOPE_REQUIRED_TARGETS = {
    "alignment": {
        "chapters/{chapter_id}/planning_manifest.json",
        "chapters/{chapter_id}/chapter_plan_source.json",
        "chapters/{chapter_id}/chapter_alignment_card.json",
    },
    "bundle": {
        "chapters/{chapter_id}/planning_manifest.json",
        "chapters/{chapter_id}/chapter_plan_source.json",
        "chapters/{chapter_id}/chapter_alignment_card.json",
        "chapters/{chapter_id}/chapter_goal.json",
        "chapters/{chapter_id}/chapter_outline.json",
    },
    "outline-patch": {
        "chapters/{chapter_id}/planning_manifest.json",
        "chapters/{chapter_id}/chapter_plan_source.json",
        "chapters/{chapter_id}/chapter_goal.json",
        "chapters/{chapter_id}/chapter_outline.json",
    },
}


def chapter_room(
    project_id: str,
    chapter_id: str = "ch001",
    brief: str = "",
    plan_source: str | None = None,
    proposal_scope: str = "bundle",
    discussion_ref: str | None = None,
) -> dict[str, Any]:
    project_root = get_project_root(project_id)
    ensure_chapter_structure(project_root, chapter_id)
    requested_scope = _normalize_chapter_proposal_scope(proposal_scope)

    effective_root = published_effective_views_root(project_root)
    story_view = read_json(effective_root / "story_view.json")
    progression_view = read_json(effective_root / "progression_view.json")
    authoring_view = load_authoring_view(project_root)
    project_playbook = authoring_section(authoring_view, "project_playbook")
    failure_mode_policy = authoring_section(authoring_view, "failure_mode_policy")
    story_promise = story_view.get("story_core", {})
    arc_state = progression_view.get("progression", {})
    recent_summary = _recent_summary(project_root, chapter_id)
    chapter_number = int("".join(ch for ch in chapter_id if ch.isdigit()) or "1")
    chapter_promise_inputs = _story_promise_inputs(story_promise, "chapter_room")
    chapter_plan_source = _resolve_chapter_plan_source(
        project_root=project_root,
        chapter_id=chapter_id,
        plan_source=plan_source,
        brief=brief,
        story_promise=story_promise,
        arc_state=arc_state,
        recent_summary=recent_summary,
        chapter_number=chapter_number,
        chapter_promise_inputs=chapter_promise_inputs,
        project_playbook=project_playbook,
        failure_mode_policy=failure_mode_policy,
    )
    chapter_plan_source = _decorate_chapter_plan_source(
        chapter_plan_source,
        proposal_scope=requested_scope,
        discussion_ref=discussion_ref,
    )
    chapter_function = _chapter_function_from_source(chapter_plan_source, chapter_number)
    plot_progress = _plot_progress(story_promise, arc_state, chapter_number, brief, chapter_plan_source)
    relationship_progress = _relationship_progress(chapter_promise_inputs, chapter_plan_source)
    information_release = _information_release(story_promise, chapter_number, brief, chapter_plan_source)
    reader_hook_target = _reader_hook_target(story_promise, chapter_number, chapter_plan_source)
    ending_question = _ending_question(story_promise, chapter_number, chapter_plan_source)

    role = chapter_function
    must_achieve = _must_achieve(chapter_plan_source, chapter_promise_inputs, brief, project_playbook)
    forbidden = _forbidden(chapter_plan_source, story_promise, project_playbook, failure_mode_policy)
    target_reader_effect = _target_reader_effect(chapter_plan_source, story_promise, project_playbook)
    proposal_id = f"chapter_planning:{chapter_id}:{current_timestamp()}"
    chapter_plan_source_path = project_root / f"chapters/{chapter_id}/chapter_plan_source.json"
    planning_manifest = _build_planning_manifest(
        project_root=project_root,
        chapter_id=chapter_id,
        chapter_plan_source=chapter_plan_source,
        story_view=story_view,
        progression_view=progression_view,
        authoring_view=authoring_view,
        proposal_id=proposal_id,
    )
    write_json(chapter_plan_source_path, chapter_plan_source)
    write_json(project_root / f"chapters/{chapter_id}/planning_manifest.json", planning_manifest)
    chapter_goal = {
        "chapter_id": chapter_id,
        "chapter_role": role,
        "chapter_function": chapter_function,
        "plot_progress": plot_progress,
        "relationship_progress": relationship_progress,
        "information_release": information_release,
        "reader_hook_target": reader_hook_target,
        "ending_question": ending_question,
        "must_achieve": must_achieve,
        "forbidden": forbidden,
        "target_reader_effect": target_reader_effect,
        "story_promise_inputs": chapter_promise_inputs,
        "authoring_inputs": _chapter_authoring_inputs(project_playbook, failure_mode_policy),
        "progression_inputs": {
            "current_arc": arc_state.get("current_arc", ""),
            "arc_goal": arc_state.get("arc_goal", ""),
            "progression_baseline": arc_state.get("progression_baseline", {}),
            "payoff_windows": progression_view.get("payoff_windows", []),
        },
        "stage_name": "章节规划",
        "summary": (
            f"本章围绕 {_clean_brief_text(chapter_plan_source.get('user_intent_summary', '')) or story_promise.get('one_line_hook', '异常钩子')} 推进，"
            f"并遵守 {chapter_promise_inputs.get('platform_promise', {}).get('chapter_baseline', '当前平台节奏承诺')}。"
        ),
        "planning_source_ref": chapter_plan_source.get("plan_id", ""),
        "planning_trace": chapter_plan_source.get("planning_trace", {}),
    }
    alignment_points = _chapter_alignment_points_from_source(chapter_plan_source, chapter_number)

    alignment_card = _build_alignment_card(
        chapter_id=chapter_id,
        story_promise=story_promise,
        recent_summary=recent_summary,
        alignment_points=alignment_points,
        arc_state=arc_state,
        chapter_promise_inputs=chapter_promise_inputs,
    )
    alignment_card["planning_source_ref"] = chapter_plan_source.get("plan_id", "")
    alignment_card["planning_trace"] = chapter_plan_source.get("planning_trace", {})
    write_json(project_root / f"chapters/{chapter_id}/chapter_alignment_card.json", alignment_card)
    confirmed_alignment = _confirm_alignment_card(alignment_card)
    chapter_outline = {
        "chapter_id": chapter_id,
        "stage_name": "章节规划",
        "outline": _outline_from_alignment(
            confirmed_alignment,
            chapter_goal=chapter_goal,
            story_promise=story_promise,
            arc_state=arc_state,
        ),
        "contract_validation": {},
        "summary": (
            f"本章承接“{recent_summary}”，当前核心任务是 {plot_progress.get('chapter_task', '继续推进当前危机')}。"
        ),
        "arc_reference": arc_state.get("current_arc", ""),
        "payoff_windows": progression_view.get("payoff_windows", []),
        "planning_source_ref": chapter_plan_source.get("plan_id", ""),
        "planning_trace": chapter_plan_source.get("planning_trace", {}),
    }
    chapter_outline["contract_validation"] = _validate_chapter_contract(
        chapter_goal=chapter_goal,
        chapter_outline=chapter_outline,
        arc_state=arc_state,
    )
    target_paths = [
        f"chapters/{chapter_id}/planning_manifest.json",
        f"chapters/{chapter_id}/chapter_plan_source.json",
        f"chapters/{chapter_id}/chapter_alignment_card.json",
        f"chapters/{chapter_id}/chapter_goal.json",
        f"chapters/{chapter_id}/chapter_outline.json",
    ]
    proposal_summary = (
        f"章节规划提案已生成（scope={requested_scope}），章节对齐卡待确认；"
        "确认后才会正式落 chapter_goal 与 chapter_outline。"
    )
    proposal_path = write_pending_confirmation(
        project_root,
        stage_id="chapter_planning",
        chapter_id=chapter_id,
        proposal_id=proposal_id,
        summary=proposal_summary,
        proposal_scope=requested_scope,
        asset_type="chapter_planning",
        asset_ids=[chapter_id],
        target_paths=target_paths,
        requires_schema_validation=True,
        requires_workflow_update=True,
        proposed_files=[
            {
                "path": f"chapters/{chapter_id}/planning_manifest.json",
                "kind": "json",
                "content": planning_manifest,
            },
            {
                "path": f"chapters/{chapter_id}/chapter_plan_source.json",
                "kind": "json",
                "content": chapter_plan_source,
            },
            {
                "path": f"chapters/{chapter_id}/chapter_alignment_card.json",
                "kind": "json",
                "content": confirmed_alignment,
            },
            {
                "path": f"chapters/{chapter_id}/chapter_goal.json",
                "kind": "json",
                "content": chapter_goal,
            },
            {
                "path": f"chapters/{chapter_id}/chapter_outline.json",
                "kind": "json",
                "content": chapter_outline,
            },
        ],
        preview={
            "chapter_id": chapter_id,
            "proposal_scope": requested_scope,
            "alignment_points": [item.get("label", "未命名剧情点") for item in alignment_card.get("micro_plot_points", [])],
            "chapter_plan_source_ready": True,
            "chapter_projector_primary_source": chapter_plan_source.get("planning_trace", {}).get("primary_source", "fallback"),
            "chapter_template_fallback_used": chapter_plan_source.get("planning_trace", {}).get("fallback_used", True),
            "authoring_view_build_id": authoring_view.get("build_id", ""),
        },
    )
    update_workflow_stage(
        project_root,
        stage_id="chapter_planning",
        summary=proposal_summary,
        recommended_next=["confirm-stage"],
        status="pending_confirmation",
        pending_user_confirmation=True,
        confirmation_context={
            "stage_id": "chapter_planning",
            "chapter_id": chapter_id,
            "proposal_file": str(proposal_path.relative_to(project_root)),
            "proposal_id": proposal_id,
            "proposal_scope": requested_scope,
            "asset_ids": [chapter_id],
            "target_paths": target_paths,
        },
    )
    return {
        "project_id": project_id,
        "chapter_id": chapter_id,
        "pending_confirmation": True,
        "summary": proposal_summary,
    }


def confirm_chapter_room(
    project_id: str,
    chapter_id: str = "ch001",
    scope: str = "bundle",
) -> dict[str, Any]:
    project_root = get_project_root(project_id)
    proposal_path = project_root / "workflow" / "pending_confirmations" / f"chapter_planning_{chapter_id}.json"
    proposal_payload = read_pending_confirmation(project_root, "chapter_planning", chapter_id)
    if not proposal_payload:
        raise FileNotFoundError(f"未找到待确认提案：chapter_planning / {chapter_id}")
    requested_scope = _normalize_chapter_proposal_scope(scope)
    _validate_chapter_planning_confirmation(proposal_payload, chapter_id, requested_scope)

    transaction = FileTransaction()
    try:
        with use_file_transaction(transaction):
            apply_pending_confirmation(
                project_root,
                stage_id="chapter_planning",
                chapter_id=chapter_id,
            )
            _mark_chapter_planning_confirmed(project_root, chapter_id, proposal_payload)
            validation_result = validate_stage_schemas(
                project_id,
                chapter_id,
                active_stage_id="chapter_planning",
            )
            if not validation_result["passed"]:
                raise RuntimeError(f"chapter planning confirm 后的 schema 校验失败：{validation_result['report_file']}")
            update_workflow_stage(
                project_root,
                stage_id="scene_planning",
                summary="章节规划已确认，下一步建议进入“场景规划”。",
                recommended_next=["scene-room"],
                completed_stage_id="chapter_planning",
                confirmation_context={
                    "stage_id": "chapter_planning",
                    "chapter_id": chapter_id,
                    "proposal_id": proposal_payload.get("proposal_id", ""),
                    "proposal_scope": requested_scope,
                    "asset_ids": [chapter_id],
                    "proposal_file": str(proposal_path.relative_to(project_root)),
                },
            )
    except Exception as exc:
        transaction.rollback()
        record_failed_confirmation(
            project_root,
            stage_id="chapter_planning",
            chapter_id=chapter_id,
            error=str(exc),
            proposal_payload=proposal_payload,
        )
        raise
    transaction.commit()
    clear_failed_confirmation(project_root)
    return {
        "project_id": project_id,
        "chapter_id": chapter_id,
        "summary": f"章节规划已确认（scope={requested_scope}）：正式 chapter_goal 与 chapter_outline 已落盘，可继续进入场景规划。",
    }


def _resolve_chapter_plan_source(
    project_root: Path,
    chapter_id: str,
    plan_source: str | None,
    brief: str,
    story_promise: dict[str, Any],
    arc_state: dict[str, Any],
    recent_summary: str,
    chapter_number: int,
    chapter_promise_inputs: dict[str, Any],
    project_playbook: dict[str, Any],
    failure_mode_policy: dict[str, Any],
) -> dict[str, Any]:
    default_path = project_root / f"chapters/{chapter_id}/chapter_plan_source.json"
    source_path = ""
    primary_source = "fallback"
    source_payload: dict[str, Any] = {}
    if plan_source:
        source_file = Path(plan_source)
        source_payload = read_json(source_file)
        source_path = str(source_file)
        primary_source = "explicit"
    elif default_path.exists():
        source_payload = read_json(default_path)
        source_path = str(default_path)
        primary_source = "chapter_file"

    fallback_source = _fallback_chapter_plan_source(
        chapter_id=chapter_id,
        brief=brief,
        story_promise=story_promise,
        arc_state=arc_state,
        recent_summary=recent_summary,
        chapter_number=chapter_number,
        chapter_promise_inputs=chapter_promise_inputs,
        project_playbook=project_playbook,
        failure_mode_policy=failure_mode_policy,
    )
    merged_source, fallback_fields = _merge_plan_source(source_payload, fallback_source)
    merged_source["schema_version"] = "2.0.0"
    merged_source["plan_id"] = str(merged_source.get("plan_id") or f"chapter_plan:{chapter_id}:{current_timestamp()}")
    merged_source["chapter_id"] = chapter_id
    merged_source["authoring_contract"] = _chapter_authoring_inputs(project_playbook, failure_mode_policy)
    merged_source["planning_trace"] = {
        **(merged_source.get("planning_trace", {}) if isinstance(merged_source.get("planning_trace"), dict) else {}),
        "primary_source": primary_source,
        "fallback_used": bool(fallback_fields),
        "fallback_fields": fallback_fields,
        "source_path": source_path,
    }
    return merged_source


def _normalize_chapter_proposal_scope(scope: str | None) -> str:
    normalized = str(scope or "bundle").strip() or "bundle"
    if normalized not in CHAPTER_PLANNING_SCOPES:
        allowed = ", ".join(sorted(CHAPTER_PLANNING_SCOPES))
        raise ValueError(f"chapter_planning 仅支持这些 proposal_scope: {allowed}")
    return normalized


def _decorate_chapter_plan_source(
    chapter_plan_source: dict[str, Any],
    *,
    proposal_scope: str,
    discussion_ref: str | None,
) -> dict[str, Any]:
    source = dict(chapter_plan_source)
    normalized_ref = _clean_brief_text(discussion_ref or source.get("source_discussion_ref", ""))
    revision_notes = _normalized_revision_notes(source.get("revision_notes"))
    if proposal_scope != "bundle":
        scope_note = f"proposal_scope:{proposal_scope}"
        if scope_note not in revision_notes:
            revision_notes.append(scope_note)
    if normalized_ref:
        ref_note = f"discussion_ref:{normalized_ref}"
        if ref_note not in revision_notes:
            revision_notes.append(ref_note)
    source["revision_notes"] = revision_notes
    source["source_discussion_ref"] = normalized_ref or source.get("source_discussion_ref", "")
    source["planning_trace"] = {
        **(source.get("planning_trace", {}) if isinstance(source.get("planning_trace"), dict) else {}),
        "proposal_scope": proposal_scope,
        "discussion_ref": source.get("source_discussion_ref", ""),
    }
    return source


def _validate_chapter_planning_confirmation(
    payload: dict[str, Any],
    chapter_id: str,
    requested_scope: str,
) -> None:
    proposal_scope = _normalize_chapter_proposal_scope(payload.get("proposal_scope", "bundle"))
    if proposal_scope != requested_scope:
        raise ValueError(f"当前待确认 proposal_scope={proposal_scope}，不能按 {requested_scope} 确认。")
    required_targets = {
        item.format(chapter_id=chapter_id) for item in CHAPTER_SCOPE_REQUIRED_TARGETS[requested_scope]
    }
    payload_targets = {
        str(item).strip()
        for item in payload.get("target_paths", [])
        if str(item).strip()
    }
    missing_targets = sorted(required_targets - payload_targets)
    if missing_targets:
        raise ValueError(f"待确认 proposal 缺少这些 target_paths：{missing_targets}")


def _normalized_revision_notes(value: Any) -> list[str]:
    notes: list[str] = []
    if isinstance(value, list):
        for item in value:
            text = _clean_brief_text(item)
            if text and text not in notes:
                notes.append(text)
    elif isinstance(value, str):
        text = _clean_brief_text(value)
        if text:
            notes.append(text)
    return notes


def _fallback_chapter_plan_source(
    chapter_id: str,
    brief: str,
    story_promise: dict[str, Any],
    arc_state: dict[str, Any],
    recent_summary: str,
    chapter_number: int,
    chapter_promise_inputs: dict[str, Any],
    project_playbook: dict[str, Any],
    failure_mode_policy: dict[str, Any],
) -> dict[str, Any]:
    alignment_points = _chapter_alignment_points(chapter_number)
    if brief:
        brief_point = _build_brief_alignment_point(brief, story_promise)
        brief_point["point_id"] = len(alignment_points) + 1
        alignment_points.append(brief_point)
    plot_progress = _plot_progress(story_promise, arc_state, chapter_number, brief)
    relationship_focus = _relationship_progress(chapter_promise_inputs)
    information_release = _information_release(story_promise, chapter_number, brief)
    ending_question = _ending_question(story_promise, chapter_number)
    return {
        "discussion_summary": _clean_brief_text(brief) or recent_summary,
        "user_intent_summary": _clean_brief_text(brief) or plot_progress.get("chapter_task", "推进当前章节目标"),
        "chapter_role_options": [_chapter_function(chapter_number)],
        "must_hit_events": [_render_plan_event(point) for point in alignment_points],
        "must_keep_constraints": _dedupe_list([
            plot_progress.get("continuity_rule", ""),
            *project_playbook.get("must_have", [])[:3],
            *project_playbook.get("pruning_rules", [])[:2],
        ]),
        "forbidden_moves": _dedupe_list([
            *story_promise.get("forbidden_drift", [])[:3],
            *project_playbook.get("must_avoid", [])[:3],
            *failure_mode_policy.get("planning_blacklist", [])[:4],
        ]),
        "relationship_focus": relationship_focus,
        "information_release_budget": information_release,
        "emotion_curve_target": _dedupe_list([
            *story_promise.get("reader_emotion_target", [])[:3],
            *project_playbook.get("core_payoff_loop", [])[:2],
        ]),
        "ending_hook_options": [ending_question],
        "scene_count_target": len(alignment_points),
        "candidate_scene_axes": alignment_points,
        "alignment_notes": [recent_summary] if recent_summary else [],
        "revision_notes": [],
        "source_discussion_ref": brief and f"brief:{chapter_id}" or "template_fallback",
        "user_confirmed_constraints": [brief] if _clean_brief_text(brief) else [],
    }


def _merge_plan_source(source_payload: dict[str, Any], fallback_source: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    merged = dict(fallback_source)
    fallback_fields: list[str] = []
    payload = source_payload if isinstance(source_payload, dict) else {}
    for key, fallback_value in fallback_source.items():
        source_value = payload.get(key)
        if isinstance(source_value, dict) and isinstance(fallback_value, dict):
            merged[key] = {**fallback_value, **source_value}
            if not _has_value(source_value):
                fallback_fields.append(key)
            continue
        if _has_value(source_value):
            merged[key] = source_value
        else:
            fallback_fields.append(key)
    for key, value in payload.items():
        if key not in merged and _has_value(value):
            merged[key] = value
    return merged, fallback_fields


def _has_value(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, tuple, set, dict)):
        return bool(value)
    return True


def _render_plan_event(point: dict[str, Any]) -> str:
    label = _clean_contract_fragment(point.get("label", ""), keep_punctuation=False)
    what = _clean_contract_fragment(point.get("what", ""))
    if label and what:
        return f"{label}：{what}"
    return what or label or "推进当前章节目标。"


def _build_planning_manifest(
    project_root: Path,
    chapter_id: str,
    chapter_plan_source: dict[str, Any],
    story_view: dict[str, Any],
    progression_view: dict[str, Any],
    authoring_view: dict[str, Any],
    proposal_id: str,
) -> dict[str, Any]:
    existing_manifest = read_json_if_exists(project_root / f"chapters/{chapter_id}/planning_manifest.json", {})
    return {
        "schema_version": "2.0.0",
        "chapter_id": chapter_id,
        "chapter_plan_source_id": chapter_plan_source.get("plan_id", ""),
        "scene_plan_source_id": existing_manifest.get("scene_plan_source_id", ""),
        "latest_chapter_proposal_id": proposal_id,
        "latest_scene_proposal_id": existing_manifest.get("latest_scene_proposal_id", ""),
        "latest_confirmed_chapter_proposal_id": existing_manifest.get("latest_confirmed_chapter_proposal_id", ""),
        "latest_confirmed_scene_proposal_id": existing_manifest.get("latest_confirmed_scene_proposal_id", ""),
        "upstream_story_view_build_id": story_view.get("build_id", ""),
        "upstream_progression_view_build_id": progression_view.get("build_id", ""),
        "upstream_authoring_view_build_id": authoring_view.get("build_id", ""),
        "status": "chapter_planning_pending_confirmation",
        "updated_at": current_timestamp(),
    }


def _mark_chapter_planning_confirmed(
    project_root: Path,
    chapter_id: str,
    proposal_payload: dict[str, Any],
) -> None:
    manifest_path = project_root / f"chapters/{chapter_id}/planning_manifest.json"
    manifest = read_json_if_exists(manifest_path, {})
    manifest.update(
        {
            "schema_version": "2.0.0",
            "chapter_id": chapter_id,
            "latest_confirmed_chapter_proposal_id": proposal_payload.get("proposal_id", ""),
            "status": "chapter_planning_confirmed",
            "updated_at": current_timestamp(),
        }
    )
    write_json(manifest_path, manifest)


def _chapter_function_from_source(
    chapter_plan_source: dict[str, Any],
    chapter_number: int,
) -> str:
    options = chapter_plan_source.get("chapter_role_options", [])
    if isinstance(options, list):
        for item in options:
            text = _clean_brief_text(item)
            if text:
                return text
    return _chapter_function(chapter_number)


def _must_achieve(
    chapter_plan_source: dict[str, Any],
    chapter_promise_inputs: dict[str, Any],
    brief: str,
    project_playbook: dict[str, Any] | None = None,
) -> list[str]:
    values: list[str] = []
    for item in chapter_plan_source.get("must_hit_events", []):
        text = _clean_brief_text(item if isinstance(item, str) else _render_plan_event(item))
        if text and text not in values:
            values.append(text)
    for item in chapter_plan_source.get("user_confirmed_constraints", []):
        text = _clean_brief_text(item)
        if text and text not in values:
            values.append(text)
    if not values:
        values = [
            "让主角在现实压力下被迫行动。",
            "抛出核心异常的可见信号。",
            "让关键人物对主角产生明确怀疑或警觉。",
            chapter_promise_inputs.get("reader_payoff_cycle", {}).get("chapter_expectation", "本章需要兑现一个清晰的短线回报节点。"),
            chapter_promise_inputs.get("long_arc_mystery", {}).get("chapter_question", "本章只推进长线谜题半步。"),
        ]
    if brief:
        cleaned_brief = _clean_brief_text(brief)
        if cleaned_brief and cleaned_brief not in values:
            values.append(cleaned_brief)
    for item in (project_playbook or {}).get("must_have", []):
        text = _clean_brief_text(item)
        if text and text not in values:
            values.append(text)
    return values[:8]


def _forbidden(
    chapter_plan_source: dict[str, Any],
    story_promise: dict[str, Any],
    project_playbook: dict[str, Any] | None = None,
    failure_mode_policy: dict[str, Any] | None = None,
) -> list[str]:
    policy_values = _dedupe_list([
        *(project_playbook or {}).get("must_avoid", []),
        *(failure_mode_policy or {}).get("planning_blacklist", []),
    ])
    forbidden_moves = chapter_plan_source.get("forbidden_moves", [])
    if isinstance(forbidden_moves, list):
        values = _dedupe_list([*forbidden_moves, *policy_values])
        if values:
            return values[:8]
    return _dedupe_list([*story_promise.get("forbidden_drift", [])[:2], *policy_values]) or [
        "不要回头做解释性复盘，要把危险继续往前推。"
    ]


def _target_reader_effect(
    chapter_plan_source: dict[str, Any],
    story_promise: dict[str, Any],
    project_playbook: dict[str, Any] | None = None,
) -> list[str]:
    playbook_effects = (project_playbook or {}).get("core_payoff_loop", [])
    emotion_targets = chapter_plan_source.get("emotion_curve_target", [])
    if isinstance(emotion_targets, list):
        values = _dedupe_list([*emotion_targets, *playbook_effects])
        if values:
            return values[:4]
    return _dedupe_list([*story_promise.get("reader_emotion_target", [])[:2], *playbook_effects[:2]]) or [
        "追更欲",
        "压迫感",
    ]


def _chapter_authoring_inputs(
    project_playbook: dict[str, Any],
    failure_mode_policy: dict[str, Any],
) -> dict[str, Any]:
    return {
        "core_payoff_loop": project_playbook.get("core_payoff_loop", []),
        "must_have": project_playbook.get("must_have", []),
        "must_avoid": project_playbook.get("must_avoid", []),
        "pruning_rules": project_playbook.get("pruning_rules", []),
        "branch_mode_preferences": project_playbook.get("branch_mode_preferences", {}),
        "planning_blacklist": failure_mode_policy.get("planning_blacklist", []),
        "rewrite_not_rephrase_rules": failure_mode_policy.get("rewrite_not_rephrase_rules", []),
    }


def _dedupe_list(values: list[Any]) -> list[str]:
    result: list[str] = []
    for item in values:
        text = str(item or "").strip()
        if text and text not in result:
            result.append(text)
    return result


def _chapter_alignment_points_from_source(
    chapter_plan_source: dict[str, Any],
    chapter_number: int,
) -> list[dict[str, Any]]:
    raw_points = chapter_plan_source.get("candidate_scene_axes", [])
    if not raw_points:
        raw_points = chapter_plan_source.get("must_hit_events", [])
    if not isinstance(raw_points, list) or not raw_points:
        return _chapter_alignment_points(chapter_number)
    normalized_points = [_normalize_alignment_point(item, index + 1) for index, item in enumerate(raw_points)]
    normalized_points = [item for item in normalized_points if item]
    if not normalized_points:
        return _chapter_alignment_points(chapter_number)
    target_count = chapter_plan_source.get("scene_count_target")
    if isinstance(target_count, int) and target_count > 0:
        normalized_points = normalized_points[:target_count]
    return normalized_points[:8]


def _normalize_alignment_point(
    item: Any,
    point_id: int,
) -> dict[str, Any]:
    if isinstance(item, str):
        text = _clean_brief_text(item)
        return {
            "point_id": point_id,
            "label": _brief_scene_label(text),
            "scene_title_hint": _brief_scene_label(text),
            "point_origin": "plan_source",
            "who": "主角",
            "what": text or "推进当前章节目标。",
            "why": "这是本章必须命中的推进点。",
            "where": "当前最适合承接冲突与动作的现场位置。",
            "when": "在本章推进最关键的一拍。",
            "how": "直接把这一推进点落成现场动作和冲突。",
        }
    if not isinstance(item, dict):
        return {}
    label = _clean_contract_fragment(item.get("label", ""), keep_punctuation=False) or _brief_scene_label(item.get("what", "场景推进"))
    scene_title_hint = _clean_contract_fragment(item.get("scene_title_hint", ""), keep_punctuation=False) or label
    return {
        "point_id": point_id,
        "label": label,
        "scene_title_hint": scene_title_hint,
        "point_origin": item.get("point_origin", "plan_source"),
        "who": _clean_contract_fragment(item.get("who", "主角")),
        "what": _clean_contract_fragment(item.get("what", "推进当前章节目标")),
        "why": _clean_contract_fragment(item.get("why", "这是本章必须命中的推进点。")),
        "where": _clean_contract_fragment(item.get("where", "当前最适合承接冲突与动作的现场位置。")),
        "when": _clean_contract_fragment(item.get("when", "在本章推进最关键的一拍。")),
        "how": _clean_contract_fragment(item.get("how", "直接把这一推进点落成现场动作和冲突。")),
    }


def _chapter_function(chapter_number: int) -> str:
    if chapter_number == 1:
        return "开篇立钩/立规则/立关系/给反压"
    if chapter_number == 2:
        return "主动试探/加压关系/拉近追索/放大代价"
    if chapter_number == 3:
        return "兑现阶段实锤/付出代价/局部推进/扩大悬念"
    return "推进主线/推进关系/释放信息/留危机钩"


def _plot_progress(
    story_promise: dict[str, Any],
    arc_state: dict[str, Any],
    chapter_number: int,
    brief: str,
    chapter_plan_source: dict[str, Any] | None = None,
) -> dict[str, str]:
    chapter_task_map = {
        1: "把核心异常从可疑征兆推进为不可回避的现实压力。",
        2: "让主角第一次主动应对危险，并把追索推进到更近一层。",
        3: "给出阶段性实锤与代价，让主角完成一次不彻底但真实的推进。",
    }
    source_intent = _clean_brief_text((chapter_plan_source or {}).get("user_intent_summary", ""))
    chapter_task = source_intent or (_clean_brief_text(brief) if brief else chapter_task_map.get(chapter_number, "继续把当前危机往更深处推进。"))
    continuity_rule = ""
    if chapter_plan_source:
        constraints = chapter_plan_source.get("must_keep_constraints", [])
        if isinstance(constraints, list):
            continuity_rule = _ensure_sentence(_clean_brief_text(next((item for item in constraints if _clean_brief_text(item)), "")))
    return {
        "chapter_task": chapter_task,
        "arc_task": arc_state.get("arc_goal", "推进当前卷主线"),
        "continuity_rule": continuity_rule or f"本章推进必须继续服务 {story_promise.get('main_drive', '主线驱动')}。",
    }


def _relationship_progress(
    chapter_promise_inputs: dict[str, Any],
    chapter_plan_source: dict[str, Any] | None = None,
) -> dict[str, str]:
    relationship_focus = (chapter_plan_source or {}).get("relationship_focus", {})
    if isinstance(relationship_focus, dict) and relationship_focus:
        return {
            "pair": str(relationship_focus.get("pair") or "主角-关键配角"),
            "from": str(relationship_focus.get("from") or "陌生"),
            "to": str(relationship_focus.get("to") or "怀疑加深"),
            "progress_mode": str(relationship_focus.get("progress_mode") or "通过试探和回避推进关系，不用解释性和解推进关系。"),
        }
    relationship = chapter_promise_inputs.get("relationship_mainline", {})
    return {
        "pair": relationship.get("primary_pair", "主角-关键配角"),
        "from": relationship.get("baseline", "陌生"),
        "to": relationship.get("chapter_tension", "怀疑加深"),
        "progress_mode": "通过试探和回避推进关系，不用解释性和解推进关系。",
    }


def _information_release(
    story_promise: dict[str, Any],
    chapter_number: int,
    brief: str,
    chapter_plan_source: dict[str, Any] | None = None,
) -> dict[str, Any]:
    source_budget = (chapter_plan_source or {}).get("information_release_budget", {})
    if isinstance(source_budget, dict) and source_budget:
        return {
            "surface_truths": source_budget.get("surface_truths", []) or ["当前危机确实还在升级。"],
            "withheld_truths": source_budget.get("withheld_truths", []) or [story_promise.get("long_arc_mystery", {}).get("core_question", "异常真正来源")],
            "release_rule": str(source_budget.get("release_rule") or "本章只交付表象、代价和下一步风险，不交付终极原因。"),
        }
    mystery = story_promise.get("long_arc_mystery", {})
    surface_truths_map = {
        1: [
            "核心异常真实存在。",
            "异常暴露会引来更高层追索。",
        ],
        2: [
            "主角第一次主动对危险做出反应。",
            "追索范围已经被推进到更近一层。",
        ],
        3: [
            "主角拿到一次阶段性实锤。",
            "这次推进已经带出真实代价。",
        ],
    }
    return {
        "surface_truths": surface_truths_map.get(chapter_number, ["当前危机确实还在升级。"]),
        "withheld_truths": [
            _clean_brief_text(brief) if chapter_number >= 3 and brief else mystery.get("core_question", "异常真正来源")
        ],
        "release_rule": "本章只交付表象、代价和下一步风险，不交付终极原因。",
    }


def _reader_hook_target(
    story_promise: dict[str, Any],
    chapter_number: int,
    chapter_plan_source: dict[str, Any] | None = None,
) -> dict[str, str]:
    emotion_target = _target_reader_effect(chapter_plan_source or {}, story_promise) or ["追更欲"]
    delivery_map = {
        1: "用更具体的追索逼近或关系裂口收尾。",
        2: "用主动应对后的反噬和更近的追索收尾。",
        3: "用阶段性实锤后的更大代价或更深悬念收尾。",
    }
    ending_options = (chapter_plan_source or {}).get("ending_hook_options", [])
    delivery = next((str(item).strip() for item in ending_options if str(item).strip()), "")
    return {
        "hook_type": "危机悬念",
        "target_emotion": emotion_target[-1] if emotion_target else "追更欲",
        "delivery": _ensure_sentence(delivery) or delivery_map.get(chapter_number, "用更具体的危险逼近收尾。"),
    }


def _ending_question(
    story_promise: dict[str, Any],
    chapter_number: int,
    chapter_plan_source: dict[str, Any] | None = None,
) -> str:
    ending_options = (chapter_plan_source or {}).get("ending_hook_options", [])
    source_question = next((str(item).strip() for item in ending_options if str(item).strip()), "")
    if source_question:
        return source_question if source_question.endswith(("。", "！", "？")) else source_question + "？"
    question_map = {
        1: "异常既然已经坐实，主角还能不能在追索贴脸前把自己藏住？",
        2: "主角既然已经主动迎险，他要怎么扛住随之而来的反噬和逼问？",
        3: "阶段性实锤既然已经落下，更大的真相和代价会先砸向谁？",
    }
    question = question_map.get(chapter_number) or story_promise.get("long_arc_mystery", {}).get("chapter_question", "当前危机还能否稳住？")
    return question


def _chapter_alignment_points(chapter_number: int) -> list[dict[str, Any]]:
    chapter_points_map = {
        1: [
            {
                "point_id": 1,
                "label": "压力落地",
                "who": "主角",
                "what": "在现实压力已经贴身的时刻被迫先动起来。",
                "why": "先让读者看见普通人被卷入异常之前的失衡感。",
                "where": "主角当前仍以日常身份活动的逼仄场域。",
                "when": "本章开篇，危险第一次从背景变成眼前问题时。",
                "how": "先用压迫起手，再把异常以可见细节嵌进动作里。",
            },
            {
                "point_id": 2,
                "label": "异常坐实",
                "who": "主角",
                "what": "确认核心异常不是错觉，而是会持续升级的异常。",
                "why": "给整章主线一个不可退回的实证节点。",
                "where": "主角试图压住异动却无法彻底遮掩的半公开空间。",
                "when": "主角刚想掩饰异常、局势还没彻底爆开时。",
                "how": "让异常对危险作出反应，并留下旁人可察觉的痕迹。",
            },
            {
                "point_id": 3,
                "label": "关系试压",
                "who": "主角与关键配角",
                "what": "通过试探性交锋让彼此警惕显形。",
                "why": "把情节推进和关系推进绑到同一场冲突里。",
                "where": "双方都不能直接摊牌、但视线已经锁死的近距离场景。",
                "when": "异常被感知后，关键配角开始试探主角的当下。",
                "how": "用短对白逼近核心问题，同时让主角只能回避不敢解释。",
            },
            {
                "point_id": 4,
                "label": "追更钩死",
                "who": "主角与暗处追索者",
                "what": "把更大危险从暗处推到主角下一章必须应对的门口。",
                "why": "锁定本章结尾的追更钩子，避免收尾泄力。",
                "where": "主角刚准备脱身却再次被危险锁定的出口位置。",
                "when": "章末，读者已经知道局势正在继续升级时。",
                "how": "让高层追索迹象直接落到主角行动路径上，以危机收尾。",
            },
        ],
        2: [
            {
                "point_id": 1,
                "label": "主动抢步",
                "who": "主角",
                "what": "让主角第一次主动试探危险，不再只被动躲闪。",
                "why": "如果还只会被动闪躲，追索会一直占先手。",
                "where": "追索已经逼近、却还没彻底锁死的半公开空间。",
                "when": "上一章留下的高压刚转成可执行风险之后。",
                "how": "让主角先做一个小而危险的主动动作，逼出异常回应。",
            },
            {
                "point_id": 2,
                "label": "代价显形",
                "who": "主角与周围环境",
                "what": "让这次主动试探立刻带出可见代价和更清晰的异常痕迹。",
                "why": "主动应对不能只有姿态，必须让局势真的更险。",
                "where": "旁人能看见结果、却还没完全读懂真相的场域。",
                "when": "主角刚以为自己抢到半拍优势的时候。",
                "how": "把代价写成动作受阻、环境异样或旁人反应。",
            },
            {
                "point_id": 3,
                "label": "关系反压",
                "who": "主角与关键配角",
                "what": "让关键配角不再只观察，而是把怀疑和逼问推近一层。",
                "why": "关系推进必须和危险升级同步，不然第二章会停在重复试探。",
                "where": "双方都还在控场，却已经能闻到对方破绽的近距离位置。",
                "when": "异常痕迹已经足够明显、再不回应就会更可疑的时候。",
                "how": "让对白更短更狠，逼主角用动作而不是解释应对。",
            },
            {
                "point_id": 4,
                "label": "追索贴脸",
                "who": "主角与暗处追索者",
                "what": "把追索从远处迹象推进到近距锁定，让脱身成本陡增。",
                "why": "第二章结尾必须比第一章更近，不能只重复“危险还在”。",
                "where": "主角以为还能转身，却发现出口已经不再安全的位置。",
                "when": "章末，主动试探造成的后果全部回卷过来时。",
                "how": "让新的锁定证据或人影直接压到主角行动路径上。",
            },
        ],
        3: [
            {
                "point_id": 1,
                "label": "实锤落地",
                "who": "主角",
                "what": "给出一次阶段性实锤，让异常和追索再也无法被解释成错觉。",
                "why": "第三章必须让读者拿到真正可确认的阶段回报。",
                "where": "证据会被看到、却还不足以说明全部真相的危险场域。",
                "when": "主角已经没有继续试探空间、只能把手伸进去的时候。",
                "how": "让异常或追索用更硬的方式显形，并留下无法否认的结果。",
            },
            {
                "point_id": 2,
                "label": "代价砸实",
                "who": "主角或其身边人",
                "what": "让这次推进带出真实代价，逼主角接受局势已经升级。",
                "why": "阶段性推进不能只给信息，不给代价。",
                "where": "代价能立刻被感知和承受的位置。",
                "when": "实锤刚落地、局势还没来得及重新稳住的瞬间。",
                "how": "把代价写成受伤、失守、暴露或保护成本。",
            },
            {
                "point_id": 3,
                "label": "不彻底推进",
                "who": "主角",
                "what": "让主角完成一次有效但不彻底的反推或探查。",
                "why": "第三章要给推进感，但不能把长线谜底提前说穿。",
                "where": "主角已经被逼到必须反手试一次的位置。",
                "when": "付出代价之后，主角不得不把判断往前推半步时。",
                "how": "让主角抓到一块真相碎片，同时立刻意识到它还远远不够。",
            },
            {
                "point_id": 4,
                "label": "悬念换挡",
                "who": "主角与更大暗线",
                "what": "在阶段性推进后掀开更大问题的一角，不把真相说穿。",
                "why": "第三章结尾要从“被追”升级成“知道自己卷进了什么”。",
                "where": "主角刚以为抓到线头，却发现自己只碰到更大网面的位置。",
                "when": "章末，读者以为能暂时喘口气之前。",
                "how": "让新的问题、名字或规则露出一角，再用更大的危险压住。",
            },
        ],
    }
    return chapter_points_map.get(chapter_number, chapter_points_map[1])


def _build_brief_alignment_point(
    brief: str,
    story_promise: dict[str, Any],
) -> dict[str, Any]:
    cleaned_brief = _clean_brief_text(brief)
    chapter_baseline = story_promise.get("platform_promise", {}).get(
        "chapter_baseline",
        "把追加 brief 直接落成可执行场景，不停在摘要层。",
    )
    return {
        "point_id": 0,
        "label": _brief_scene_label(cleaned_brief),
        "scene_title_hint": _brief_scene_label(cleaned_brief),
        "point_origin": "brief",
        "who": "主角",
        "what": cleaned_brief or "把本章追加要求直接落成可见事件。",
        "why": _ensure_sentence(chapter_baseline),
        "where": _extract_brief_location(cleaned_brief) or "本章最先承接异常与动作的现场位置。",
        "when": "在本章最需要把追加要求落成可见事件的那一拍。",
        "how": "直接把 brief 中最具体的动作、异常和后果写成现场，不额外开解释性旁支。",
    }


def _validate_chapter_contract(
    chapter_goal: dict[str, Any],
    chapter_outline: dict[str, Any],
    arc_state: dict[str, Any],
) -> dict[str, Any]:
    issues: list[str] = []
    chapter_task_ready = bool(chapter_goal.get("chapter_function") and chapter_goal.get("plot_progress", {}).get("chapter_task"))
    arc_task_ready = bool(chapter_outline.get("arc_reference") and chapter_goal.get("plot_progress", {}).get("arc_task") and arc_state.get("arc_goal"))
    if not chapter_task_ready or not arc_task_ready:
        issues.append("单章任务与卷内任务必须同时存在，不能只剩单章事件或只剩卷目标。")

    outline_issues = _outline_completeness_issues(chapter_outline.get("outline", []))
    issues.extend(outline_issues)
    return {
        "passed": not issues,
        "chapter_and_arc_task_parallel": chapter_task_ready and arc_task_ready,
        "outline_complete": not outline_issues,
        "issues": issues,
    }


def _outline_completeness_issues(outline: list[dict[str, Any]]) -> list[str]:
    issues: list[str] = []
    if not outline:
        return ["章纲为空，无法支撑后续场景规划。"]
    for item in outline:
        missing_fields = [
            key
            for key in ["title", "goal", "conflict", "turn", "exit_hook"]
            if not str(item.get(key, "")).strip()
        ]
        if missing_fields:
            issues.append(
                f"scene {item.get('scene_id', '?')} 缺少 {', '.join(missing_fields)}，章纲存在只有事件没有职责的风险。"
            )
    return issues


def _build_alignment_card(
    chapter_id: str,
    story_promise: dict[str, Any],
    recent_summary: str,
    alignment_points: list[dict[str, Any]],
    arc_state: dict[str, Any],
    chapter_promise_inputs: dict[str, Any],
) -> dict[str, Any]:
    return {
        "chapter_id": chapter_id,
        "stage_name": "章节对齐",
        "goal": "先确认本章推进骨架，再把确认结果投影为正式章纲。",
        "source_summary": recent_summary,
        "promise_anchor": story_promise.get("one_line_hook", "异常钩子"),
        "arc_reference": arc_state.get("current_arc", ""),
        "story_promise_inputs": chapter_promise_inputs,
        "micro_plot_points": alignment_points[:8],
        "confirmation": {
            "status": "pending",
            "required_before_outline": True,
            "confirmed_points": [],
        },
    }


def _confirm_alignment_card(alignment_card: dict[str, Any]) -> dict[str, Any]:
    micro_plot_points = alignment_card.get("micro_plot_points", [])
    confirmed_labels = [item.get("label", "未命名剧情点") for item in micro_plot_points]
    return {
        **alignment_card,
        "confirmation": {
            "status": "confirmed",
            "required_before_outline": True,
            "confirmed_by": "chapter_room",
            "confirmation_summary": "已先完成章节对齐卡确认，再生成正式 chapter_outline.json。",
            "confirmed_points": confirmed_labels,
        },
    }


def _outline_from_alignment(
    alignment_card: dict[str, Any],
    chapter_goal: dict[str, Any],
    story_promise: dict[str, Any],
    arc_state: dict[str, Any],
) -> list[dict[str, Any]]:
    micro_plot_points = alignment_card.get("micro_plot_points", [])
    confirmed_outline: list[dict[str, Any]] = []
    for index, point in enumerate(micro_plot_points, start=1):
        next_point = micro_plot_points[index] if index < len(micro_plot_points) else None
        scene_contract = _scene_contract_from_point(
            point,
            next_point=next_point,
            chapter_goal=chapter_goal,
            story_promise=story_promise,
            arc_state=arc_state,
        )
        confirmed_outline.append(
            {
                "scene_id": index,
                **scene_contract,
                "source_point_label": point.get("label", "未命名剧情点"),
                "point_origin": point.get("point_origin", "alignment"),
            }
        )
    return confirmed_outline


def _scene_contract_from_point(
    point: dict[str, Any],
    next_point: dict[str, Any] | None,
    chapter_goal: dict[str, Any],
    story_promise: dict[str, Any],
    arc_state: dict[str, Any],
) -> dict[str, str]:
    return {
        "title": _scene_title_from_point(point, story_promise),
        "goal": _scene_goal_from_point(point, chapter_goal),
        "conflict": _scene_conflict_from_point(point, chapter_goal),
        "turn": _scene_turn_from_point(point, next_point, chapter_goal),
        "exit_hook": _scene_exit_hook_from_point(point, next_point, chapter_goal, arc_state),
        "where": _clean_contract_fragment(point.get("where", "")),
        "when": _clean_contract_fragment(point.get("when", "")),
        "how": _clean_contract_fragment(point.get("how", "")),
    }


def _scene_title_from_point(
    point: dict[str, Any],
    story_promise: dict[str, Any],
) -> str:
    hint = _clean_contract_fragment(point.get("scene_title_hint", ""), keep_punctuation=False)
    if hint:
        return hint
    label = _clean_contract_fragment(point.get("label", ""), keep_punctuation=False)
    if label and label != "额外要求落点":
        return label
    hook = _clean_contract_fragment(story_promise.get("one_line_hook", ""), keep_punctuation=False)
    if hook:
        return _brief_scene_label(hook)
    return _brief_scene_label(point.get("what", "场景推进"))


def _scene_goal_from_point(
    point: dict[str, Any],
    chapter_goal: dict[str, Any],
) -> str:
    point_goal = _clean_contract_fragment(point.get("what", ""))
    if point_goal:
        return _ensure_sentence(point_goal)
    chapter_task = _clean_contract_fragment(chapter_goal.get("plot_progress", {}).get("chapter_task", "推进当前章节目标"))
    return _ensure_sentence(chapter_task)


def _scene_conflict_from_point(
    point: dict[str, Any],
    chapter_goal: dict[str, Any],
) -> str:
    why_text = _scene_reason_phrase(point.get("why", ""))
    how_text = _scene_method_phrase(point.get("how", ""), point.get("what", ""))
    what_text = _scene_focus_phrase(point.get("what", ""))
    chapter_task = _scene_focus_phrase(chapter_goal.get("plot_progress", {}).get("chapter_task", "当前危机继续推进"))
    if why_text and how_text:
        return _ensure_sentence(f"{why_text}，{how_text}")
    if why_text and what_text:
        return _ensure_sentence(f"{what_text}一旦压不住，{why_text}")
    if how_text:
        return _ensure_sentence(how_text)
    if what_text:
        return _ensure_sentence(f"{what_text}已经没有继续往后拖的空间")
    return _ensure_sentence(f"{chapter_task}已经没有继续停在试探层的余地")


def _scene_turn_from_point(
    point: dict[str, Any],
    next_point: dict[str, Any] | None,
    chapter_goal: dict[str, Any],
) -> str:
    outcome_text = _scene_outcome_phrase(point)
    if next_point:
        target = _scene_progress_target(next_point)
        if outcome_text:
            return _ensure_sentence(f"{outcome_text}，真正压过来的已经是{target}")
    surface_truths = chapter_goal.get("information_release", {}).get("surface_truths", [])
    if outcome_text:
        return _ensure_sentence(outcome_text)
    if surface_truths:
        return _ensure_sentence(_scene_focus_phrase(surface_truths[0]))
    return "这一拍落下后，局势只会继续往前逼近。"


def _scene_exit_hook_from_point(
    point: dict[str, Any],
    next_point: dict[str, Any] | None,
    chapter_goal: dict[str, Any],
    arc_state: dict[str, Any],
) -> str:
    if next_point:
        target = _scene_progress_target(next_point)
        return _ensure_sentence(f"眼前这一拍刚压下去，{target}就已经顺着裂口追了上来")
    ending_question = str(chapter_goal.get("ending_question", "")).strip()
    if ending_question:
        return ending_question if ending_question.endswith(("。", "！", "？")) else ending_question + "？"
    delivery = _clean_contract_fragment(chapter_goal.get("reader_hook_target", {}).get("delivery", ""))
    if delivery:
        return _ensure_sentence(delivery)
    arc_goal = _clean_contract_fragment(arc_state.get("arc_goal", "当前卷主线继续推进"))
    return _ensure_sentence(f"更大的问题已经顺着{arc_goal}继续压过来了")


def _scene_progress_target(point: dict[str, Any]) -> str:
    if point.get("point_origin") == "brief":
        return _scene_focus_phrase(point.get("scene_title_hint", point.get("label", "下一拍推进")))
    return _scene_focus_phrase(point.get("label") or point.get("what") or "下一拍推进")


def _scene_focus_phrase(text: str) -> str:
    cleaned = _clean_contract_fragment(text)
    cleaned = re.sub(r"^(在现实压力已经贴身的时刻|确认|通过|把|让|先把|先让)", "", cleaned)
    cleaned = cleaned.replace("本章", "")
    cleaned = cleaned.replace("下一章必须应对", "眼前已经不得不应对")
    cleaned = cleaned.strip("，,。！？；： “\"")
    return cleaned or "更近的危险"


def _scene_reason_phrase(text: str) -> str:
    cleaned = _clean_contract_fragment(text)
    replacements = {
        "让局势显出普通人被卷入异常之前的失衡感": "普通人的体面已经快压不住那一下失衡",
        "让局势出现不可退回的实证节点": "再往后退，破绽只会比现在更明显",
        "把情节推进和关系推进绑到同一场冲突里": "危险和关系一旦撞在一起，谁都不可能继续装作没事",
        "让结尾留下追更钩子，让局势继续顶住": "他一旦以为能脱身，更大的危险就会立刻贴上来",
        "把追加要求直接落到本章现场": "眼前这一下必须真的落到现场，不能只停在说明里",
    }
    for old, new in replacements.items():
        cleaned = cleaned.replace(old, new)
    cleaned = cleaned.strip("，,。！？；： “\"")
    return cleaned


def _scene_method_phrase(how_text: str, what_text: str) -> str:
    cleaned = _clean_contract_fragment(how_text)
    replacements = {
        "先用压迫起手，再把异常以可见细节嵌进动作里": "压力会先贴着动作压下来，连最细小的异样都会跟着露头",
        "让异常对危险作出反应，并留下旁人可察觉的痕迹": "异常会先一步对危险起反应，还会留下旁人看得见的痕迹",
        "用短对白逼近核心问题，同时让主角只能回避不敢解释": "短对白会把最不该碰的问题直接挑到眼前，他只能先回避",
        "让高层追索迹象直接落到主角行动路径上，以危机收尾": "更高一层的追索会直接压到行动路径上，逼他当场选边",
        "直接把 brief 中最具体的动作、异常和后果写成现场，不额外开解释性旁支": "最具体的动作、异常和后果会在现场一起砸下来，不给人解释性绕路的余地",
    }
    for old, new in replacements.items():
        cleaned = cleaned.replace(old, new)
    cleaned = cleaned.strip("，,。！？；： “\"")
    if cleaned:
        return cleaned
    focus = _scene_focus_phrase(what_text)
    return f"{focus}会直接在现场落成真正的麻烦"


def _scene_outcome_phrase(point: dict[str, Any]) -> str:
    when_text = _clean_contract_fragment(point.get("when", ""))
    what_text = _scene_focus_phrase(point.get("what", ""))
    outcome_map = {
        "本章开篇，危险第一次从背景变成眼前问题时": f"最先压下来的不是解释，而是{what_text}",
        "主角刚想掩饰异常、局势还没彻底爆开时": f"他刚想把异样按回去，{what_text}就已经先一步露了头",
        "异常被感知后，关键配角开始试探主角的当下": f"对方刚把试探压近，{what_text}就已经顶到了回避不掉的位置",
        "章末，读者已经知道局势正在继续升级时": f"他刚以为能把这口气缓下来，{what_text}就已经顺着出口逼近了",
        "在本章最需要把追加要求落成可见事件的那一拍": f"眼前这一拍刚落下，{what_text}就已经变成谁都躲不开的现实",
    }
    normalized = when_text.strip("。")
    for old, new in outcome_map.items():
        if normalized == old:
            return new
    if what_text:
        return f"眼前这一拍刚落下，{what_text}就已经不再只是猜测"
    return "眼前这一拍刚落下，真正的危险就已经顺着裂口逼近了"


def _point_location_clause(text: str) -> str:
    cleaned = _clean_contract_fragment(text)
    if cleaned.startswith("在"):
        cleaned = cleaned[1:].strip()
    return cleaned


def _progression_phrase(text: str) -> str:
    cleaned = _clean_contract_fragment(text)
    cleaned = re.sub(r"^(先把|先让|继续把|继续让|把|让|通过|确认|用|在)", "", cleaned)
    cleaned = cleaned.strip("，,。！？；： “\"")
    return cleaned or "更近的危险"


def _brief_scene_label(text: str) -> str:
    cleaned = _clean_contract_fragment(text, keep_punctuation=False)
    if not cleaned:
        return "追加场景"
    first_clause = re.split(r"[。！？；;]", cleaned)[0].strip()
    if first_clause:
        return first_clause[:12]
    return cleaned[:12]


def _extract_brief_location(text: str) -> str:
    cleaned = _clean_contract_fragment(text)
    match = re.search(r"在([^，。；！？]{2,20}?)(?:时|里|中|被|发生)", cleaned)
    if match:
        return f"{match.group(1)}这样的日常现场"
    return ""


def _clean_contract_fragment(text: str, keep_punctuation: bool = True) -> str:
    cleaned = str(text or "").strip()
    cleaned = re.sub(r"^第[0-9一二三四五六七八九十百]+章[:：]", "", cleaned)
    replacements = {
        "让读者看见": "让局势显出",
        "给整章主线一个": "让局势出现",
        "锁定本章结尾的": "让结尾留下",
        "避免收尾泄力": "让局势继续顶住",
        "把本轮追加 brief 明确落到可核对的小剧情点里": "把追加要求直接落到本章现场",
        "以不破坏本章主线推进的相关场景为准": "用最能承接本章主线推进的现场位置承接",
    }
    for old, new in replacements.items():
        cleaned = cleaned.replace(old, new)
    if not keep_punctuation:
        cleaned = cleaned.strip("，,。！？；： “\"")
    return cleaned


def _clean_brief_text(brief: str) -> str:
    cleaned = re.sub(r"^第[0-9一二三四五六七八九十百]+章要", "", str(brief or "").strip())
    cleaned = re.sub(r"^第[0-9一二三四五六七八九十百]+章[:：]", "", cleaned)
    cleaned = cleaned.strip("。；;，, ")
    if not cleaned:
        return "继续把当前危机往前推进。"
    return cleaned + "。"


def _ensure_sentence(text: str) -> str:
    cleaned = str(text or "").strip()
    if not cleaned:
        return ""
    if cleaned.endswith(("。", "！", "？")):
        return cleaned
    return cleaned + "。"


def _story_promise_inputs(story_promise: dict[str, Any], consumer: str) -> dict[str, Any]:
    keys = story_promise.get("consumer_routes", {}).get(consumer, [])
    return {key: story_promise.get(key, {}) for key in keys}


def _recent_summary(project_root, chapter_id: str) -> str:
    chapters_root = project_root / "chapters"
    summaries: list[str] = []
    if chapters_root.exists():
        for final_path in sorted(chapters_root.glob("ch*/final.md")):
            if final_path.parent.name == chapter_id:
                continue
            text = final_path.read_text(encoding="utf-8").strip()
            if text:
                summaries.append(text)
    if not summaries:
        return "当前暂无已定稿历史章节。"
    return "\n\n".join(summaries[-2:])[:600]
