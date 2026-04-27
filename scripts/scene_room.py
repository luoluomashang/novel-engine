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


SCENE_PLANNING_SCOPES = {"beat-patch", "bundle"}
SCENE_SCOPE_REQUIRED_TARGETS = {
    "bundle": {
        "chapters/{chapter_id}/planning_manifest.json",
        "chapters/{chapter_id}/scene_plan_source.json",
        "chapters/{chapter_id}/scene_beats.json",
        "chapters/{chapter_id}/context_permission_source.json",
        "chapters/{chapter_id}/context_query.json",
    },
    "beat-patch": {
        "chapters/{chapter_id}/planning_manifest.json",
        "chapters/{chapter_id}/scene_plan_source.json",
        "chapters/{chapter_id}/scene_beats.json",
    },
}


def scene_room(
    project_id: str,
    chapter_id: str = "ch001",
    beat_count: int = 5,
    plan_source: str | None = None,
    proposal_scope: str = "bundle",
    discussion_ref: str | None = None,
) -> dict[str, Any]:
    project_root = get_project_root(project_id)
    ensure_chapter_structure(project_root, chapter_id)
    requested_scope = _normalize_scene_proposal_scope(proposal_scope)

    chapter_goal = read_json(project_root / f"chapters/{chapter_id}/chapter_goal.json")
    chapter_outline = read_json(project_root / f"chapters/{chapter_id}/chapter_outline.json")
    chapter_plan_source = _ensure_chapter_plan_source_compat(
        project_root=project_root,
        chapter_id=chapter_id,
        chapter_goal=chapter_goal,
        chapter_outline=chapter_outline,
    )
    effective_root = published_effective_views_root(project_root)
    story_view = read_json(effective_root / "story_view.json")
    authoring_view = load_authoring_view(project_root)
    project_playbook = authoring_section(authoring_view, "project_playbook")
    output_policy = authoring_section(authoring_view, "output_policy")
    failure_mode_policy = authoring_section(authoring_view, "failure_mode_policy")
    story_promise = story_view.get("story_core", {})
    thread_view = read_json(effective_root / "thread_view.json")
    character_view = read_json(effective_root / "character_view.json")
    world_view = read_json(effective_root / "world_view.json")
    open_hooks = {
        "unresolved_hooks": thread_view.get("open_hooks", []),
    }
    foreshadows = {
        "foreshadows": thread_view.get("foreshadows", []),
    }
    characters = {
        "characters": [
            {
                "id": item.get("character_id", item.get("name", "角色")),
                "name": item.get("name", "角色"),
                "role": item.get("role", "角色"),
                "public_goal": item.get("public_profile", {}).get("goal", "当前知道表层目标"),
            }
            for item in character_view.get("characters", [])
            if isinstance(item, dict)
        ]
    }
    hidden_characters = {
        "characters": [
            {
                "id": item.get("character_id", item.get("name", "角色")),
                "hidden_truth": item.get("hidden_profile", {}).get("truth", ""),
            }
            for item in character_view.get("characters", [])
            if isinstance(item, dict)
        ]
    }
    world_public = {
        "world_facts": [
            item.get("content", "")
            for item in world_view.get("entries", [])
            if isinstance(item, dict) and item.get("visibility") == "public"
        ]
    }
    world_hidden = {
        "hidden_facts": [
            item.get("content", "")
            for item in world_view.get("entries", [])
            if isinstance(item, dict) and item.get("visibility") == "hidden"
        ]
    }

    outline_items = chapter_outline.get("outline", [])
    scene_promise_inputs = _story_promise_inputs(story_promise, "scene_room")
    scene_authoring_inputs = _scene_authoring_inputs(project_playbook, output_policy, failure_mode_policy)
    default_thread_permissions = _default_thread_permissions(open_hooks, foreshadows)
    default_character_knowledge_limits = _default_character_knowledge_limits(characters, hidden_characters)
    scene_plan_source = _resolve_scene_plan_source(
        project_root=project_root,
        chapter_id=chapter_id,
        plan_source=plan_source,
        beat_count=beat_count,
        outline_items=outline_items,
        chapter_goal=chapter_goal,
        story_promise=story_promise,
        scene_promise_inputs=scene_promise_inputs,
        default_thread_permissions=default_thread_permissions,
        default_character_knowledge_limits=default_character_knowledge_limits,
        open_hooks=open_hooks,
        characters=characters,
        world_public=world_public,
        world_hidden=world_hidden,
        scene_authoring_inputs=scene_authoring_inputs,
    )
    scene_plan_source = _decorate_scene_plan_source(
        scene_plan_source,
        proposal_scope=requested_scope,
        discussion_ref=discussion_ref,
    )
    target_beat_count = _target_beat_count(scene_plan_source, beat_count, outline_items)
    sources = _build_scene_sources(scene_plan_source, outline_items, target_beat_count)
    beats = []
    for index, source in enumerate(sources):
        beat_id = index + 1
        beat_contract = _build_beat_contract(
            source=source,
            beat_id=beat_id,
            total_beats=len(sources),
            chapter_goal=chapter_goal,
            scene_promise_inputs=scene_promise_inputs,
        )
        active_role = str(source.get("active_role", "")).strip() or _pick_active_role(characters.get("characters", []), beat_id)
        visible_action = _visible_action(source, beat_id)
        promise_alignment = _promise_alignment(scene_promise_inputs)
        writer_view = beat_contract.get("writer_view") or _writer_view(
            beat_type=beat_contract["beat_type"],
            beat_contract=beat_contract,
            visible_action=visible_action,
            promise_alignment=promise_alignment,
        )
        beats.append(
            {
                "beat_id": beat_id,
                "beat_type": beat_contract["beat_type"],
                "beat_goal": beat_contract["beat_goal"],
                "beat_conflict": beat_contract["beat_conflict"],
                "active_role": active_role,
                "visible_action": visible_action,
                "relationship_shift": beat_contract["relationship_shift"],
                "information_drop": beat_contract["information_drop"],
                "emotion_curve": beat_contract["emotion_curve"],
                "micro_hook": beat_contract["micro_hook"],
                "exit_state": beat_contract["exit_state"],
                "goal": beat_contract["beat_goal"],
                "conflict": beat_contract["beat_conflict"],
                "info_release": beat_contract["information_drop"],
                "hold_back": _hold_back(foreshadows.get("foreshadows", [])),
                "emotion_push": beat_contract["micro_hook"],
                "promise_alignment": promise_alignment,
                "writer_view": writer_view,
                "reveal_limit": beat_contract.get("reveal_limit", 1),
            }
        )

    permission_intent = scene_plan_source.get("permission_intent", {}) if isinstance(scene_plan_source.get("permission_intent"), dict) else {}
    query_focus = scene_plan_source.get("query_focus", {}) if isinstance(scene_plan_source.get("query_focus"), dict) else {}
    reveal_budget = scene_plan_source.get("reveal_budget", {}) if isinstance(scene_plan_source.get("reveal_budget"), dict) else {}
    thread_permissions = _resolve_source_list(permission_intent.get("thread_permissions"), default_thread_permissions)
    character_knowledge_limits = _resolve_source_list(
        permission_intent.get("character_knowledge_limits"),
        default_character_knowledge_limits,
    )
    forbidden_topics = _resolve_forbidden_topics(permission_intent, scene_plan_source, world_hidden, scene_authoring_inputs)
    default_character_ids = [item.get("id") for item in characters.get("characters", [])[:3] if item.get("id")]
    default_thread_ids = [item.get("owner_thread") for item in open_hooks.get("unresolved_hooks", []) if item.get("owner_thread")]
    default_keyword_queries = _context_query_keywords(
        chapter_goal=chapter_goal,
        story_promise=story_promise,
        scene_promise_inputs=scene_promise_inputs,
        world_public=world_public,
        scene_plan_source=scene_plan_source,
    )

    context_permission = {
        "chapter_id": chapter_id,
        "max_reveal_level": _positive_int(reveal_budget.get("max_reveal_level"), 1),
        "thread_permissions": thread_permissions,
        "character_knowledge_limits": character_knowledge_limits,
        "forbidden_topics": forbidden_topics,
        "stage_name": "场景规划",
        "planning_source_ref": scene_plan_source.get("plan_id", ""),
        "planning_trace": scene_plan_source.get("planning_trace", {}),
    }
    active_cast_character_ids = _scene_query_character_ids(
        query_focus=query_focus,
        scene_plan_source=scene_plan_source,
        beats=beats,
        default_character_ids=default_character_ids,
    )
    thread_query_ids = _scene_query_thread_ids(
        query_focus=query_focus,
        scene_plan_source=scene_plan_source,
        default_thread_ids=default_thread_ids,
    )
    context_query = {
        "chapter_id": chapter_id,
        "character_ids": active_cast_character_ids,
        "thread_ids": thread_query_ids,
        "keyword_queries": _resolve_string_list(query_focus.get("keyword_queries"), default_keyword_queries),
        "planning_source_ref": scene_plan_source.get("plan_id", ""),
        "planning_trace": scene_plan_source.get("planning_trace", {}),
    }
    coverage_validation = _validate_beat_coverage(beats)
    proposal_id = f"scene_planning:{chapter_id}:{current_timestamp()}"
    scene_plan_source_path = project_root / f"chapters/{chapter_id}/scene_plan_source.json"
    planning_manifest = _build_scene_planning_manifest(
        project_root=project_root,
        chapter_id=chapter_id,
        chapter_plan_source=chapter_plan_source,
        scene_plan_source=scene_plan_source,
        story_view=story_view,
        proposal_id=proposal_id,
    )
    write_json(scene_plan_source_path, scene_plan_source)
    write_json(project_root / f"chapters/{chapter_id}/planning_manifest.json", planning_manifest)
    scene_beats = {
        "chapter_id": chapter_id,
        "beats": beats,
        "climax_beat_id": max(1, len(beats) - 1),
        "coverage_validation": coverage_validation,
        "draft_consumption_map": _draft_consumption_map(beats),
        "story_promise_inputs": scene_promise_inputs,
        "authoring_inputs": scene_authoring_inputs,
        "consumer_source": "published_views",
        "planning_source_ref": scene_plan_source.get("plan_id", ""),
        "planning_trace": scene_plan_source.get("planning_trace", {}),
        "summary": "本章 beats 已升级为场景合同，并附带覆盖校验与 draft 消费映射。",
    }
    target_paths = [
        f"chapters/{chapter_id}/planning_manifest.json",
        f"chapters/{chapter_id}/scene_plan_source.json",
        f"chapters/{chapter_id}/scene_beats.json",
        f"chapters/{chapter_id}/context_permission_source.json",
        f"chapters/{chapter_id}/context_query.json",
    ]
    proposal_summary = (
        f"场景规划提案已生成（scope={requested_scope}）：共 {len(beats)} 个场景合同 beats，"
        "等待确认后再写入正式 scene/context 文件。"
    )
    proposal_path = write_pending_confirmation(
        project_root,
        stage_id="scene_planning",
        chapter_id=chapter_id,
        proposal_id=proposal_id,
        summary=proposal_summary,
        proposal_scope=requested_scope,
        asset_type="scene_planning",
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
                "path": f"chapters/{chapter_id}/scene_plan_source.json",
                "kind": "json",
                "content": scene_plan_source,
            },
            {
                "path": f"chapters/{chapter_id}/scene_beats.json",
                "kind": "json",
                "content": scene_beats,
            },
            {
                "path": f"chapters/{chapter_id}/context_permission_source.json",
                "kind": "json",
                "content": context_permission,
            },
            {
                "path": f"chapters/{chapter_id}/context_query.json",
                "kind": "json",
                "content": context_query,
            },
        ],
        preview={
            "chapter_id": chapter_id,
            "beat_count": len(beats),
            "climax_beat_id": scene_beats.get("climax_beat_id"),
            "proposal_scope": requested_scope,
            "scene_plan_source_ready": True,
            "scene_projector_primary_source": scene_plan_source.get("planning_trace", {}).get("primary_source", "fallback"),
            "scene_template_fallback_used": scene_plan_source.get("planning_trace", {}).get("fallback_used", True),
            "authoring_view_build_id": authoring_view.get("build_id", ""),
        },
    )
    update_workflow_stage(
        project_root,
        stage_id="scene_planning",
        summary=proposal_summary,
        recommended_next=["confirm-stage"],
        status="pending_confirmation",
        pending_user_confirmation=True,
        confirmation_context={
            "stage_id": "scene_planning",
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


def confirm_scene_room(
    project_id: str,
    chapter_id: str = "ch001",
    scope: str = "bundle",
) -> dict[str, Any]:
    project_root = get_project_root(project_id)
    proposal_path = project_root / "workflow" / "pending_confirmations" / f"scene_planning_{chapter_id}.json"
    proposal_payload = read_pending_confirmation(project_root, "scene_planning", chapter_id)
    if not proposal_payload:
        raise FileNotFoundError(f"未找到待确认提案：scene_planning / {chapter_id}")
    requested_scope = _normalize_scene_proposal_scope(scope)
    _validate_scene_planning_confirmation(proposal_payload, chapter_id, requested_scope)

    transaction = FileTransaction()
    try:
        with use_file_transaction(transaction):
            apply_pending_confirmation(
                project_root,
                stage_id="scene_planning",
                chapter_id=chapter_id,
            )
            _mark_scene_planning_confirmed(project_root, chapter_id, proposal_payload)
            validation_result = validate_stage_schemas(
                project_id,
                chapter_id,
                active_stage_id="scene_planning",
            )
            if not validation_result["passed"]:
                raise RuntimeError(f"scene planning confirm 后的 schema 校验失败：{validation_result['report_file']}")
            update_workflow_stage(
                project_root,
                stage_id="context_compile",
                summary="场景规划已确认，下一步建议生成权限包并编译上下文。",
                recommended_next=["build-permission-pack", "compile-context"],
                completed_stage_id="scene_planning",
                confirmation_context={
                    "stage_id": "scene_planning",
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
            stage_id="scene_planning",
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
        "summary": f"场景规划已确认（scope={requested_scope}）：scene_beats、context_permission_source 与 context_query 已正式落盘，可继续进入上下文编译。",
    }


def _ensure_chapter_plan_source_compat(
    project_root: Path,
    chapter_id: str,
    chapter_goal: dict[str, Any],
    chapter_outline: dict[str, Any],
) -> dict[str, Any]:
    path = project_root / f"chapters/{chapter_id}/chapter_plan_source.json"
    if path.exists():
        return read_json(path)
    outline_items = chapter_outline.get("outline", []) if isinstance(chapter_outline.get("outline"), list) else []
    payload = {
        "schema_version": "2.0.0",
        "plan_id": f"chapter_plan:{chapter_id}:compat:{current_timestamp()}",
        "chapter_id": chapter_id,
        "discussion_summary": chapter_goal.get("summary", "") or chapter_outline.get("summary", ""),
        "user_intent_summary": chapter_goal.get("plot_progress", {}).get("chapter_task", "推进当前章节目标"),
        "chapter_role_options": [chapter_goal.get("chapter_role") or chapter_goal.get("chapter_function") or "推进章节主任务"],
        "must_hit_events": chapter_goal.get("must_achieve", []),
        "must_keep_constraints": [chapter_goal.get("plot_progress", {}).get("continuity_rule", "")],
        "forbidden_moves": chapter_goal.get("forbidden", []),
        "relationship_focus": chapter_goal.get("relationship_progress", {}),
        "information_release_budget": chapter_goal.get("information_release", {}),
        "emotion_curve_target": chapter_goal.get("target_reader_effect", []),
        "ending_hook_options": [chapter_goal.get("ending_question", "")],
        "scene_count_target": max(len(outline_items), 1),
        "candidate_scene_axes": [
            {
                "point_id": item.get("scene_id", index + 1),
                "label": item.get("title", f"场景{index + 1}"),
                "scene_title_hint": item.get("title", f"场景{index + 1}"),
                "point_origin": "compat_from_chapter_contract",
                "who": "主角",
                "what": item.get("goal", "推进当前章节目标"),
                "why": item.get("conflict", "需要让压力继续升级"),
                "where": item.get("exit_hook", "当前冲突现场"),
                "when": item.get("turn", "本章推进关键节点"),
                "how": item.get("turn", "通过现场动作和冲突推进"),
            }
            for index, item in enumerate(outline_items)
            if isinstance(item, dict)
        ],
        "alignment_notes": [chapter_outline.get("summary", "")] if chapter_outline.get("summary") else [],
        "revision_notes": [],
        "source_discussion_ref": "compat:chapter_contract",
        "user_confirmed_constraints": chapter_goal.get("must_achieve", [])[:3],
        "planning_trace": {
            "primary_source": "compat_from_chapter_contract",
            "fallback_used": True,
            "fallback_fields": ["discussion_summary", "candidate_scene_axes"],
            "source_path": "",
        },
    }
    write_json(path, payload)
    return payload


def _resolve_scene_plan_source(
    project_root: Path,
    chapter_id: str,
    plan_source: str | None,
    beat_count: int,
    outline_items: list[dict[str, Any]],
    chapter_goal: dict[str, Any],
    story_promise: dict[str, Any],
    scene_promise_inputs: dict[str, Any],
    default_thread_permissions: list[dict[str, Any]],
    default_character_knowledge_limits: list[dict[str, Any]],
    open_hooks: dict[str, Any],
    characters: dict[str, Any],
    world_public: dict[str, Any],
    world_hidden: dict[str, Any],
    scene_authoring_inputs: dict[str, Any],
) -> dict[str, Any]:
    default_path = project_root / f"chapters/{chapter_id}/scene_plan_source.json"
    source_payload: dict[str, Any] = {}
    source_path = ""
    primary_source = "fallback"
    if plan_source:
        source_file = Path(plan_source)
        source_payload = read_json(source_file)
        source_path = str(source_file)
        primary_source = "explicit"
    elif default_path.exists():
        source_payload = read_json(default_path)
        source_path = str(default_path)
        primary_source = "chapter_file"

    fallback_source = _fallback_scene_plan_source(
        chapter_id=chapter_id,
        beat_count=beat_count,
        outline_items=outline_items,
        chapter_goal=chapter_goal,
        story_promise=story_promise,
        scene_promise_inputs=scene_promise_inputs,
        default_thread_permissions=default_thread_permissions,
        default_character_knowledge_limits=default_character_knowledge_limits,
        open_hooks=open_hooks,
        characters=characters,
        world_public=world_public,
        world_hidden=world_hidden,
        scene_authoring_inputs=scene_authoring_inputs,
    )
    merged_source, fallback_fields = _merge_plan_source(source_payload, fallback_source)
    merged_source["schema_version"] = "2.0.0"
    merged_source["plan_id"] = str(merged_source.get("plan_id") or f"scene_plan:{chapter_id}:{current_timestamp()}")
    merged_source["chapter_id"] = chapter_id
    merged_source["authoring_contract"] = scene_authoring_inputs
    merged_source["planning_trace"] = {
        **(merged_source.get("planning_trace", {}) if isinstance(merged_source.get("planning_trace"), dict) else {}),
        "primary_source": primary_source,
        "fallback_used": bool(fallback_fields),
        "fallback_fields": fallback_fields,
        "source_path": source_path,
    }
    return merged_source


def _normalize_scene_proposal_scope(scope: str | None) -> str:
    normalized = str(scope or "bundle").strip() or "bundle"
    if normalized not in SCENE_PLANNING_SCOPES:
        allowed = ", ".join(sorted(SCENE_PLANNING_SCOPES))
        raise ValueError(f"scene_planning 仅支持这些 proposal_scope: {allowed}")
    return normalized


def _decorate_scene_plan_source(
    scene_plan_source: dict[str, Any],
    *,
    proposal_scope: str,
    discussion_ref: str | None,
) -> dict[str, Any]:
    source = dict(scene_plan_source)
    normalized_ref = _clean_revision_note_text(discussion_ref or source.get("source_discussion_ref", ""))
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


def _validate_scene_planning_confirmation(
    payload: dict[str, Any],
    chapter_id: str,
    requested_scope: str,
) -> None:
    proposal_scope = _normalize_scene_proposal_scope(payload.get("proposal_scope", "bundle"))
    if proposal_scope != requested_scope:
        raise ValueError(f"当前待确认 proposal_scope={proposal_scope}，不能按 {requested_scope} 确认。")
    required_targets = {
        item.format(chapter_id=chapter_id) for item in SCENE_SCOPE_REQUIRED_TARGETS[requested_scope]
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
            text = _clean_revision_note_text(item)
            if text and text not in notes:
                notes.append(text)
    elif isinstance(value, str):
        text = _clean_revision_note_text(value)
        if text:
            notes.append(text)
    return notes


def _clean_revision_note_text(value: Any) -> str:
    return str(value or "").strip().strip("，,。！？；： \"")


def _fallback_scene_plan_source(
    chapter_id: str,
    beat_count: int,
    outline_items: list[dict[str, Any]],
    chapter_goal: dict[str, Any],
    story_promise: dict[str, Any],
    scene_promise_inputs: dict[str, Any],
    default_thread_permissions: list[dict[str, Any]],
    default_character_knowledge_limits: list[dict[str, Any]],
    open_hooks: dict[str, Any],
    characters: dict[str, Any],
    world_public: dict[str, Any],
    world_hidden: dict[str, Any],
    scene_authoring_inputs: dict[str, Any],
) -> dict[str, Any]:
    target_beat_count = max(beat_count, len(outline_items)) if outline_items else max(beat_count, 1)
    sources = _build_outline_sources(outline_items, target_beat_count)
    promise_alignment = _promise_alignment(scene_promise_inputs)
    default_keywords = _context_query_keywords(
        chapter_goal=chapter_goal,
        story_promise=story_promise,
        scene_promise_inputs=scene_promise_inputs,
        world_public=world_public,
    )
    character_ids = [item.get("id") for item in characters.get("characters", []) if item.get("id")]
    thread_ids = [item.get("owner_thread") for item in open_hooks.get("unresolved_hooks", []) if item.get("owner_thread")]
    beat_candidates: list[dict[str, Any]] = []
    for index, source in enumerate(sources):
        beat_id = index + 1
        beat_candidates.append(
            {
                "beat_id": beat_id,
                "title": source.get("title", f"场景{beat_id}"),
                "goal": source.get("goal", chapter_goal.get("summary", "推进当前章节目标")),
                "conflict": source.get("conflict", "当前场景必须让压力继续升级。"),
                "turn": source.get("turn", "释放一条可见异常信息。"),
                "exit_hook": source.get("exit_hook", "让读者意识到事情只会更糟。"),
                "beat_type": _beat_type(source, beat_id, len(sources)),
                "active_role": _pick_active_role(characters.get("characters", []), beat_id),
                "visible_action": _visible_action(source, beat_id),
            }
        )
    return {
        "discussion_summary": chapter_goal.get("summary", "把章纲压成可执行 beats"),
        "beat_count_target": len(beat_candidates),
        "beat_strategy": "优先沿用章纲净推进，再补足每拍的可写动作、冲突和收尾压力。",
        "beat_candidates": beat_candidates,
        "reveal_budget": {
            "max_reveal_level": 1,
            "forbidden_reveals": world_hidden.get("hidden_facts", [])[:3],
        },
        "permission_intent": {
            "thread_permissions": default_thread_permissions,
            "character_knowledge_limits": default_character_knowledge_limits,
            "forbidden_topics": world_hidden.get("hidden_facts", [])[:3],
        },
        "query_focus": {
            "character_ids": character_ids[:3],
            "thread_ids": thread_ids,
            "keyword_queries": default_keywords,
        },
        "active_cast_focus": character_ids[:3],
        "thread_focus": thread_ids,
        "world_focus": _world_query_terms(world_public),
        "rhythm_constraints": [
            "每个 beat 必须有净推进，不能只做解释。",
            "最后一拍必须把下一轮压力推到读者眼前。",
            *scene_authoring_inputs.get("draft_blacklist", [])[:4],
        ],
        "forbidden_reveals": _dedupe_list([
            *world_hidden.get("hidden_facts", [])[:3],
            *scene_authoring_inputs.get("meta_leak_forbidden", [])[:5],
        ]),
        "writer_pressure_notes": [value for value in promise_alignment.values() if value],
        "revision_notes": [],
        "source_discussion_ref": chapter_goal.get("planning_source_ref", "chapter_outline"),
        "user_confirmed_constraints": chapter_goal.get("must_achieve", [])[:3],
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


def _target_beat_count(
    scene_plan_source: dict[str, Any],
    beat_count: int,
    outline_items: list[dict[str, Any]],
) -> int:
    source_count = scene_plan_source.get("beat_count_target")
    if isinstance(source_count, int) and source_count > 0:
        return source_count
    beat_candidates = scene_plan_source.get("beat_candidates", [])
    if isinstance(beat_candidates, list) and beat_candidates:
        return len(beat_candidates)
    return max(beat_count, len(outline_items)) if outline_items else max(beat_count, 1)


def _build_scene_sources(
    scene_plan_source: dict[str, Any],
    outline_items: list[dict[str, Any]],
    target_beat_count: int,
) -> list[dict[str, Any]]:
    beat_candidates = scene_plan_source.get("beat_candidates", [])
    if isinstance(beat_candidates, list) and beat_candidates:
        sources = [_normalize_beat_source(item, index + 1) for index, item in enumerate(beat_candidates)]
        sources = [item for item in sources if item]
        if sources:
            return sources[:target_beat_count]
    return _build_outline_sources(outline_items, target_beat_count)


def _normalize_beat_source(item: Any, beat_id: int) -> dict[str, Any]:
    if isinstance(item, str):
        text = str(item).strip()
        return {
            "beat_id": beat_id,
            "title": _outline_fragment(text, f"场景{beat_id}"),
            "goal": _ensure_sentence(text or "推进当前章节目标"),
            "conflict": "当前场景必须让压力继续升级。",
            "turn": "释放一条可见异常信息。",
            "exit_hook": "让读者意识到事情只会更糟。",
        }
    if not isinstance(item, dict):
        return {}
    return {
        "beat_id": item.get("beat_id", beat_id),
        "title": item.get("title") or item.get("scene_title") or f"场景{beat_id}",
        "goal": item.get("goal") or item.get("beat_goal") or "推进当前章节目标。",
        "conflict": item.get("conflict") or item.get("beat_conflict") or "当前场景必须让压力继续升级。",
        "turn": item.get("turn") or item.get("information_drop") or "释放一条可见异常信息。",
        "exit_hook": item.get("exit_hook") or item.get("micro_hook") or "让读者意识到事情只会更糟。",
        "beat_type": item.get("beat_type", ""),
        "active_role": item.get("active_role", ""),
        "visible_action": item.get("visible_action", ""),
        "relationship_shift": item.get("relationship_shift", ""),
        "information_drop": item.get("information_drop", ""),
        "emotion_curve": item.get("emotion_curve", {}),
        "micro_hook": item.get("micro_hook", ""),
        "exit_state": item.get("exit_state", ""),
        "writer_view": item.get("writer_view", {}),
        "reveal_limit": item.get("reveal_limit", 1),
    }


def _default_thread_permissions(
    open_hooks: dict[str, Any],
    foreshadows: dict[str, Any],
) -> list[dict[str, Any]]:
    thread_permissions: list[dict[str, Any]] = []
    for hook in open_hooks.get("unresolved_hooks", []):
        thread_permissions.append(
            {
                "thread_id": hook.get("owner_thread", hook.get("id")),
                "can_write": [hook.get("content", "异常正在发生")],
                "can_hint": [hook.get("content", "异常正在发生").split("？")[0]],
                "cannot_reveal": [
                    item.get("hidden_truth")
                    for item in foreshadows.get("foreshadows", [])
                    if item.get("hidden_truth")
                ][:2],
            }
        )
    return thread_permissions


def _default_character_knowledge_limits(
    characters: dict[str, Any],
    hidden_characters: dict[str, Any],
) -> list[dict[str, Any]]:
    character_knowledge_limits: list[dict[str, Any]] = []
    for character in characters.get("characters", []):
        hidden_truth = next(
            (
                item.get("hidden_truth")
                for item in hidden_characters.get("characters", [])
                if item.get("id") == character.get("id")
            ),
            "",
        )
        character_knowledge_limits.append(
            {
                "character": character.get("name", "角色"),
                "knows": [character.get("public_goal", "当前知道表层目标")],
                "cannot_know": [hidden_truth] if hidden_truth else [],
            }
        )
    return character_knowledge_limits


def _resolve_source_list(value: Any, default: list[Any]) -> list[Any]:
    if isinstance(value, list) and value:
        return value
    return default


def _resolve_string_list(value: Any, default: list[str]) -> list[str]:
    if isinstance(value, list):
        items = _dedupe_strings(str(item).strip() for item in value)
        if items:
            return items
    return default


def _dedupe_strings(values: Any) -> list[str]:
    items: list[str] = []
    for value in values:
        text = str(value or "").strip()
        if text and text not in items:
            items.append(text)
    return items


def _scene_query_character_ids(
    query_focus: dict[str, Any],
    scene_plan_source: dict[str, Any],
    beats: list[dict[str, Any]],
    default_character_ids: list[str],
) -> list[str]:
    character_ids = _resolve_string_list(
        query_focus.get("character_ids"),
        _resolve_string_list(scene_plan_source.get("active_cast_focus"), default_character_ids),
    )
    protagonist_needed = _scene_requires_protagonist_query(scene_plan_source, beats)
    if protagonist_needed and "char_protagonist" not in character_ids:
        return ["char_protagonist", *character_ids]
    return character_ids


def _scene_query_thread_ids(
    query_focus: dict[str, Any],
    scene_plan_source: dict[str, Any],
    default_thread_ids: list[str],
) -> list[str]:
    return _resolve_string_list(
        query_focus.get("thread_ids"),
        _resolve_string_list(scene_plan_source.get("thread_focus"), default_thread_ids),
    )


def _scene_requires_protagonist_query(
    scene_plan_source: dict[str, Any],
    beats: list[dict[str, Any]],
) -> bool:
    for value in scene_plan_source.get("active_cast_focus", []):
        if _is_protagonist_focus_marker(value):
            return True
    beat_candidates = scene_plan_source.get("beat_candidates", [])
    for beat in [*beat_candidates, *beats]:
        if not isinstance(beat, dict):
            continue
        if _is_protagonist_focus_marker(beat.get("pov")):
            return True
    return False


def _is_protagonist_focus_marker(value: Any) -> bool:
    text = str(value or "").strip()
    if not text:
        return False
    normalized = text.lower()
    return (
        normalized == "char_protagonist"
        or "char_protagonist" in normalized
        or "protagonist" in normalized
        or "主角" in text
        or "吴黎" in text
    )


def _resolve_forbidden_topics(
    permission_intent: dict[str, Any],
    scene_plan_source: dict[str, Any],
    world_hidden: dict[str, Any],
    scene_authoring_inputs: dict[str, Any] | None = None,
) -> list[str]:
    authoring_forbidden = []
    if scene_authoring_inputs:
        authoring_forbidden = [
            *scene_authoring_inputs.get("meta_leak_forbidden", []),
            *scene_authoring_inputs.get("draft_blacklist", []),
        ]
    forbidden_topics = _resolve_string_list(permission_intent.get("forbidden_topics"), [])
    if forbidden_topics:
        return _dedupe_list([*forbidden_topics, *authoring_forbidden])
    forbidden_reveals = _resolve_string_list(scene_plan_source.get("forbidden_reveals"), [])
    if forbidden_reveals:
        return _dedupe_list([*forbidden_reveals, *authoring_forbidden])
    return _dedupe_list([
        *[str(item).strip() for item in world_hidden.get("hidden_facts", []) if str(item).strip()][:3],
        *authoring_forbidden,
    ])


def _positive_int(value: Any, default: int) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    return parsed if parsed > 0 else default


def _build_scene_planning_manifest(
    project_root: Path,
    chapter_id: str,
    chapter_plan_source: dict[str, Any],
    scene_plan_source: dict[str, Any],
    story_view: dict[str, Any],
    proposal_id: str,
) -> dict[str, Any]:
    existing_manifest = read_json_if_exists(project_root / f"chapters/{chapter_id}/planning_manifest.json", {})
    return {
        "schema_version": "2.0.0",
        "chapter_id": chapter_id,
        "chapter_plan_source_id": existing_manifest.get("chapter_plan_source_id") or chapter_plan_source.get("plan_id", ""),
        "scene_plan_source_id": scene_plan_source.get("plan_id", ""),
        "latest_chapter_proposal_id": existing_manifest.get("latest_chapter_proposal_id", ""),
        "latest_scene_proposal_id": proposal_id,
        "latest_confirmed_chapter_proposal_id": existing_manifest.get("latest_confirmed_chapter_proposal_id", ""),
        "latest_confirmed_scene_proposal_id": existing_manifest.get("latest_confirmed_scene_proposal_id", ""),
        "upstream_story_view_build_id": story_view.get("build_id", "") or existing_manifest.get("upstream_story_view_build_id", ""),
        "upstream_progression_view_build_id": existing_manifest.get("upstream_progression_view_build_id", ""),
        "status": "scene_planning_pending_confirmation",
        "updated_at": current_timestamp(),
    }


def _mark_scene_planning_confirmed(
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
            "latest_confirmed_scene_proposal_id": proposal_payload.get("proposal_id", ""),
            "status": "scene_planning_confirmed",
            "updated_at": current_timestamp(),
        }
    )
    write_json(manifest_path, manifest)


def _build_beat_contract(
    source: dict[str, Any],
    beat_id: int,
    total_beats: int,
    chapter_goal: dict[str, Any],
    scene_promise_inputs: dict[str, Any],
) -> dict[str, Any]:
    beat_goal = source.get("beat_goal") or source.get("goal") or chapter_goal.get("summary", "推进当前章节目标")
    beat_conflict = source.get("beat_conflict") or source.get("conflict") or "当前场景必须让压力继续升级。"
    information_drop = source.get("information_drop") or source.get("turn") or "释放一条可见异常信息"
    micro_hook = source.get("micro_hook") or source.get("exit_hook") or "让读者意识到事情只会更糟。"
    relationship = scene_promise_inputs.get("relationship_mainline", {})
    relationship_shift = source.get("relationship_shift") or _relationship_shift(beat_goal, beat_conflict, relationship)
    emotion_curve = source.get("emotion_curve") if (isinstance(source.get("emotion_curve"), dict) and source.get("emotion_curve")) else _emotion_curve(beat_id, total_beats)
    exit_state = source.get("exit_state") or _exit_state(beat_goal, micro_hook)
    writer_view = source.get("writer_view") if isinstance(source.get("writer_view"), dict) else None
    return {
        "beat_type": source.get("beat_type") or _beat_type(source, beat_id, total_beats),
        "beat_goal": beat_goal,
        "beat_conflict": beat_conflict,
        "relationship_shift": relationship_shift,
        "information_drop": information_drop,
        "emotion_curve": emotion_curve,
        "micro_hook": micro_hook,
        "exit_state": exit_state,
        "writer_view": writer_view,
        "reveal_limit": _positive_int(source.get("reveal_limit"), 1),
    }


def _pick_active_role(characters: list[dict[str, Any]], beat_id: int) -> str:
    if not characters:
        return "主角"
    index = min((beat_id - 1) % len(characters), len(characters) - 1)
    return characters[index].get("name", "角色")


def _visible_action(source: dict[str, Any], beat_id: int) -> str:
    direct_action = str(source.get("visible_action", "")).strip()
    if direct_action:
        return direct_action
    goal = source.get("goal", "")
    turn = source.get("turn", "")
    conflict = source.get("conflict", "")
    keyword_map = {
        "试探": [
            "迎着试探把话头截断，顺手压低手腕动作",
            "借半步错身挡住对方继续逼问的角度",
            "抬眼卡住对方的节奏，不让问题再往深处扎",
        ],
        "追索": [
            "贴着墙角换向，借掩体甩开追索视线",
            "顺着拐角错开半步，先把自己从出口正面挪开",
            "借人群和门框重新找出一条不那么显眼的退路",
        ],
        "异常": [
            "看见戒面一闪，顺势把手缩回袖口",
            "指节一收，把那一下异动死死按回掌心",
            "借衣袖和转身的角度，把戒面的异样遮下去",
        ],
        "危险": [
            "抢在危险压实前先换位占住出口",
            "借桌角和门框把自己挪到更容易发力的位置",
            "先把脚步立稳，再把视线钉向最可能出事的方向",
        ],
        "怀疑": [
            "借半步错身挡住对方继续追问的角度",
            "顺手压住手腕，把那一点最醒目的破绽先藏住",
            "装作只是换位，实则把最危险的那只手藏到了阴影里",
        ],
    }
    for keyword, actions in keyword_map.items():
        if keyword in goal or keyword in turn or keyword in conflict:
            return actions[(beat_id - 1) % len(actions)]
    actions = [
        "在逼近的动静里强行压住呼吸",
        "借着人群掩护观察异常来源",
        "被一句试探逼得不得不回话",
        "在更大的危险来临前先动手抢一步",
        "看见反光一闪，立刻改道贴近楼梯口",
        "听见脚步停在门外，反手扣住门锁",
        "借雨声遮住呼吸，把目光钉在出口方向",
    ]
    return actions[(beat_id - 1) % len(actions)]


def _hold_back(foreshadows: list[dict[str, Any]]) -> str:
    for item in foreshadows:
        if item.get("hidden_truth"):
            return item["hidden_truth"]
    return "隐藏真相仍然不说破"


def _build_outline_sources(outline_items: list[dict[str, Any]], beat_count: int) -> list[dict[str, Any]]:
    if not outline_items:
        outline_items = [{}]
    sources = [dict(item) for item in outline_items[:beat_count]]
    while len(sources) < beat_count:
        seed_index = (len(sources) - len(outline_items)) % len(outline_items)
        seed = outline_items[seed_index]
        next_seed = outline_items[(seed_index + 1) % len(outline_items)] if outline_items else {}
        sources.append(_expand_outline_source(seed, next_seed, len(sources) + 1))
    return sources


def _expand_outline_source(
    source: dict[str, Any],
    next_source: dict[str, Any],
    scene_id: int,
) -> dict[str, str]:
    base_title = _outline_fragment(source.get("title") or source.get("goal"), "场景推进")
    base_conflict = _ensure_sentence(source.get("conflict") or "压力还在继续升级")
    base_turn = _ensure_sentence(source.get("turn") or source.get("exit_hook") or "新的变化已经顶到眼前")
    base_hook = _ensure_sentence(source.get("exit_hook") or next_source.get("goal") or "下一步危险更近了")
    next_target = _outline_fragment(
        next_source.get("goal") or next_source.get("title") or base_hook,
        "下一拍推进",
    )
    return {
        "scene_id": scene_id,
        "title": f"{base_title}余波",
        "goal": _ensure_sentence(f"把{_outline_fragment(base_turn, '眼前变化')}继续压进现场动作里"),
        "conflict": _ensure_sentence(f"{base_conflict.rstrip('。')}，{next_target}也顺着这一拍往前逼近"),
        "turn": _ensure_sentence(f"{base_hook.rstrip('。')}之后，{next_target}已经不再停在远处"),
        "exit_hook": _ensure_sentence(f"刚稳住这一拍，{next_target}就得立刻接上"),
    }


def _outline_fragment(text: str, fallback: str) -> str:
    cleaned = str(text or "").strip()
    cleaned = cleaned.strip("，,。！？；： “\"")
    if not cleaned:
        return fallback
    first_clause = cleaned.split("，", 1)[0].strip()
    if first_clause:
        return first_clause[:16]
    return cleaned[:16]


def _ensure_sentence(text: str) -> str:
    cleaned = str(text or "").strip()
    if not cleaned:
        return ""
    return cleaned if cleaned.endswith(("。", "！", "？")) else cleaned + "。"


def _beat_type(source: dict[str, Any], beat_id: int, total_beats: int) -> str:
    text = " ".join(
        [
            str(source.get("title", "")),
            str(source.get("goal", "")),
            str(source.get("conflict", "")),
            str(source.get("turn", "")),
            str(source.get("exit_hook", "")),
        ]
    )
    if beat_id == 1 or "压迫" in text:
        return "opening_pressure"
    if "试探" in text or "怀疑" in text:
        return "relationship_probe"
    if "异常" in text or "发热" in text:
        return "anomaly_escalation"
    if "信息" in text or "确认" in text or "看见" in text:
        return "information_reveal"
    if beat_id == total_beats - 1 or "收束" in text:
        return "crisis_lockdown"
    if beat_id == total_beats or "钩" in text:
        return "reverse_hook"
    return "anomaly_escalation"


def _relationship_shift(
    beat_goal: str,
    beat_conflict: str,
    relationship: dict[str, Any],
) -> str:
    primary_pair = relationship.get("primary_pair", "主角-关键配角")
    baseline = relationship.get("baseline", "陌生")
    chapter_tension = _writer_pressure_hint(relationship.get("chapter_tension", "警惕加深")) or "警惕加深"
    if "试探" in beat_goal or "试探" in beat_conflict or "怀疑" in beat_conflict:
        return f"{primary_pair}之间那点表面平静，已经从{baseline}被压到了{chapter_tension}。"
    return f"{primary_pair}谁都还不敢把话说满，防备只会继续收紧。"


def _emotion_curve(beat_id: int, total_beats: int) -> dict[str, str]:
    if beat_id == 1:
        return {"start": "先压住呼吸", "peak": "压迫贴脸", "end": "局势没有松开"}
    if beat_id == total_beats:
        return {"start": "勉强站稳", "peak": "危机贴脸", "end": "再拖就要出事"}
    return {"start": "试着稳住", "peak": "压力又抬一层", "end": "疑心更重了一层"}


def _exit_state(beat_goal: str, micro_hook: str) -> str:
    cleaned = str(micro_hook or beat_goal or "危险还没有过去").strip()
    return cleaned if cleaned.endswith(("。", "！", "？")) else cleaned + "。"


def _writer_view(
    beat_type: str,
    beat_contract: dict[str, Any],
    visible_action: str,
    promise_alignment: dict[str, str],
) -> dict[str, str]:
    return {
        "objective": _writer_objective(beat_type),
        "visible_action": visible_action,
        "conflict_pressure": _writer_hint(beat_contract.get("beat_conflict", "")),
        "relationship_note": _writer_relationship_note(beat_type),
        "information_event": _writer_hint(beat_contract.get("information_drop", "")),
        "closing_hook": _writer_hint(beat_contract.get("micro_hook", "")),
        "world_pressure_hint": _writer_pressure_hint(promise_alignment.get("world_rule_pressure", "")),
        "power_note": _writer_pressure_hint(promise_alignment.get("power_growth_track", "")),
        "relationship_constraint": _writer_pressure_hint(promise_alignment.get("relationship_mainline", "")),
    }


def _writer_objective(beat_type: str) -> str:
    objective_map = {
        "opening_pressure": "先在眼前压力里稳住自己",
        "relationship_probe": "先把对方的试探挡回去",
        "anomaly_escalation": "先压住异常暴露出来的破绽",
        "information_reveal": "先确认那一下异动不是错觉",
        "crisis_lockdown": "先守住退路，别让局面彻底失控",
        "reverse_hook": "先在更大的危险落地前做出选择",
    }
    return objective_map.get(beat_type, "先把眼前局势稳住")


def _writer_relationship_note(beat_type: str) -> str:
    relationship_map = {
        "opening_pressure": "眼前的人还在互相观察，没人敢先放松警惕",
        "relationship_probe": "两人之间的试探已经坐实，谁都不肯先退一步",
        "anomaly_escalation": "异常一冒头，彼此之间那点警惕立刻更实了",
        "information_reveal": "知道得越多，彼此越不敢把话说满",
        "crisis_lockdown": "局面一收口，谁都只能先把警惕留在脸上",
        "reverse_hook": "眼前这点默契还托不住更大的危险",
    }
    return relationship_map.get(beat_type, "彼此都还带着警惕，不敢把话说满")


def _writer_hint(text: str) -> str:
    cleaned = str(text or "").strip()
    cleaned = re.sub(r'完成[“"].+?[”"]后[，,、:： ]*场面停在：?', "", cleaned)
    cleaned = cleaned.replace("本章", "")
    cleaned = cleaned.replace("按章节合同", "")
    cleaned = cleaned.replace("下一章必须立刻应对", "更近的危险已经贴到眼前")
    cleaned = cleaned.replace("下一章继续", "危险还没结束")
    cleaned = re.sub(r"下一章必须", "眼前已经不得不", cleaned)
    cleaned = re.sub(r"下一章", "下一刻", cleaned)
    cleaned = cleaned.strip("，,。！？；： “\"")
    return cleaned


def _writer_pressure_hint(text: str) -> str:
    cleaned = _writer_hint(text)
    replacements = {
        "必须让主角感到": "",
        "不让主角突然变强，只让他更会看见危险和代价": "他不会突然变强，只会更早看见危险和代价",
        "先把怀疑坐实，不做真正和解": "怀疑先被坐实，和解还远",
    }
    for old, new in replacements.items():
        cleaned = cleaned.replace(old, new)
    return cleaned.strip("，,。！？；： “\"")


def _validate_beat_coverage(beats: list[dict[str, Any]]) -> dict[str, Any]:
    issues: list[str] = []
    for beat in beats:
        missing_fields = [
            key
            for key in [
                "beat_goal",
                "beat_conflict",
                "visible_action",
                "relationship_shift",
                "information_drop",
                "emotion_curve",
                "micro_hook",
                "exit_state",
                "writer_view",
            ]
            if not beat.get(key)
        ]
        if missing_fields:
            issues.append(f"beat {beat.get('beat_id', '?')} 缺少 {', '.join(missing_fields)}，未形成完整场景合同。")
        if beat.get("beat_goal") == beat.get("exit_state"):
            issues.append(f"beat {beat.get('beat_id', '?')} 缺少净推进，出口状态不应与目标描述完全重合。")
        writer_view = beat.get("writer_view", {})
        if not writer_view.get("objective") or not writer_view.get("closing_hook"):
            issues.append(f"beat {beat.get('beat_id', '?')} 缺少 writer_view 里的写作落点，正文消费层会失去可用锚点。")
    return {
        "passed": not issues,
        "issues": issues,
        "net_progress_beats": len(beats) - len(issues),
    }


def _draft_consumption_map(beats: list[dict[str, Any]]) -> list[dict[str, Any]]:
    mapping: list[dict[str, Any]] = []
    for beat in beats:
        mapping.append(
            {
                "beat_id": beat.get("beat_id"),
                "beat_type": beat.get("beat_type"),
                "opening_paragraph": ["writer_view.objective", "writer_view.conflict_pressure", "visible_action"],
                "response_paragraph": ["writer_view.relationship_note", "writer_view.information_event"],
                "closing_paragraph": ["emotion_curve", "writer_view.closing_hook", "writer_view.world_pressure_hint"],
            }
        )
    return mapping


def _story_promise_inputs(story_promise: dict[str, Any], consumer: str) -> dict[str, Any]:
    keys = story_promise.get("consumer_routes", {}).get(consumer, [])
    return {key: story_promise.get(key, {}) for key in keys}


def _scene_authoring_inputs(
    project_playbook: dict[str, Any],
    output_policy: dict[str, Any],
    failure_mode_policy: dict[str, Any],
) -> dict[str, Any]:
    return {
        "tone_baseline": project_playbook.get("tone_baseline", []),
        "dialogue_density_target": project_playbook.get("dialogue_density_target", ""),
        "must_avoid": project_playbook.get("must_avoid", []),
        "meta_leak_forbidden": output_policy.get("meta_leak_forbidden", []),
        "writer_visible_only_blocks": output_policy.get("writer_visible_only_blocks", []),
        "draft_blacklist": failure_mode_policy.get("draft_blacklist", []),
    }


def _dedupe_list(values: list[Any]) -> list[str]:
    result: list[str] = []
    for item in values:
        text = str(item or "").strip()
        if text and text not in result:
            result.append(text)
    return result


def _promise_alignment(scene_promise_inputs: dict[str, Any]) -> dict[str, str]:
    return {
        "power_growth_track": scene_promise_inputs.get("power_growth_track", {}).get("chapter_pressure", ""),
        "relationship_mainline": scene_promise_inputs.get("relationship_mainline", {}).get("chapter_tension", ""),
        "world_rule_pressure": scene_promise_inputs.get("world_rule_pressure", {}).get("chapter_risk", ""),
    }


def _scene_keywords(scene_promise_inputs: dict[str, Any]) -> list[str]:
    values = [
        scene_promise_inputs.get("power_growth_track", {}).get("current_phase", ""),
        scene_promise_inputs.get("relationship_mainline", {}).get("baseline", ""),
        scene_promise_inputs.get("world_rule_pressure", {}).get("chapter_risk", ""),
    ]
    return [value for value in values if value]


def _story_query_terms(story_promise: dict[str, Any]) -> list[str]:
    values = [
        story_promise.get("one_line_hook", ""),
        story_promise.get("long_arc_mystery", {}).get("chapter_question", ""),
    ]
    return [value for value in values if value]


def _context_query_keywords(
    chapter_goal: dict[str, Any],
    story_promise: dict[str, Any],
    scene_promise_inputs: dict[str, Any],
    world_public: dict[str, Any],
    scene_plan_source: dict[str, Any] | None = None,
) -> list[str]:
    values = [
        chapter_goal.get("chapter_role", ""),
        *_story_query_terms(story_promise),
        "试探",
        "追索",
        *_scene_keywords(scene_promise_inputs),
        *_world_query_terms(world_public),
    ]
    if scene_plan_source:
        values.extend(scene_plan_source.get("writer_pressure_notes", []))
        values.extend(scene_plan_source.get("rhythm_constraints", []))
        values.extend(scene_plan_source.get("active_cast_focus", []))
    keywords: list[str] = []
    for value in values:
        text = str(value or "").strip()
        if text and text not in keywords:
            keywords.append(text)
    return keywords


def _world_query_terms(world_public: dict[str, Any]) -> list[str]:
    terms: list[str] = []
    for item in world_public.get("world_facts", []):
        text = str(item or "").strip()
        if not text:
            continue
        terms.append(text)
        if len(terms) >= 2:
            break
    return terms
