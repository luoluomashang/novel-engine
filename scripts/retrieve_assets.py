from __future__ import annotations

import json
import re
from typing import Any

from scripts.bridge.compiled_pack import compiled_pack_paths, register_compiled_artifact
from scripts.common import (
    V2_SCHEMA_VERSION,
    excerpt,
    get_project_root,
    published_effective_views_root,
    read_json,
    read_json_if_exists,
    read_text,
    update_workflow_stage,
    write_json,
)

MAX_RELEVANT_CHARACTERS = 3
MAX_RELEVANT_WORLD_INFO = 2
MAX_RELEVANT_HOOKS = 2
MAX_RECENT_ARCHIVES = 2
TEXT_CUE_PATTERN = re.compile(r"[\u4e00-\u9fff]{2,8}|[a-zA-Z0-9_]+")
GENERIC_CHARACTER_TOKENS = {
    "basic_info",
    "appearance",
    "personality",
    "public_personality",
    "psychology_state_pre_chapter",
    "daily_life",
    "speaking_style",
    "basic_info_for_reference_only",
    "relationship_with_linxiao",
    "relationship_with_protagonist",
    "name",
    "age",
    "status",
    "economy_level",
    "personality_traits",
    "core_trait",
    "role",
    "bt",
    "high",
    "medium",
    "low",
    "briefing",
}


def retrieve_assets(
    project_id: str,
    chapter_id: str = "ch001",
) -> dict[str, Any]:
    project_root = get_project_root(project_id)
    retrieval_path = compiled_pack_paths(project_root, chapter_id)["retrieval_bundle"]
    legacy_retrieval_path = project_root / f"assets/retrieval_index/{chapter_id}_retrieval.json"
    raw_context_query = read_json_if_exists(
        project_root / f"chapters/{chapter_id}/context_query.json",
        {"character_ids": [], "thread_ids": [], "keyword_queries": []},
    )
    character_public, world_public, open_hooks = _load_bridge_inputs(project_root)
    contract_issues = _canonical_contract_issues(
        raw_context_query,
        character_public,
        world_public,
        open_hooks,
    )
    recent_chapters = _recent_archives(project_root)
    if contract_issues:
        query_contract = _drift_query_contract(raw_context_query)
        payload = {
            "schema_version": V2_SCHEMA_VERSION,
            "chapter_id": chapter_id,
            "status": "schema_drift",
            "relevant_characters": [],
            "relevant_world_info": [],
            "relevant_hooks": [],
            "recent_archives": recent_chapters,
            "query_contract": query_contract,
            "source_notes": {
                "relevant_characters": [],
                "relevant_world_info": [],
                "relevant_hooks": [],
                "recent_archives": [
                    {
                        "chapter_id": item.get("chapter_id", ""),
                        "source": "assets/chapter_archive",
                        "reason": "仅保留最近两章摘要，作为最小历史相关集。",
                        "priority": 4,
                    }
                    for item in recent_chapters
                ],
            },
            "retrieval_health": {
                "passed": False,
                "status": "schema_drift",
                "issues": contract_issues,
                "requested_scopes": query_contract.get("requested_scopes", {}),
                "hit_counts": {"characters": 0, "world_info": 0, "hooks": 0},
            },
            "retrieval_boundary": {
                "minimal_relevant_set": {
                    "character_limit": MAX_RELEVANT_CHARACTERS,
                    "world_info_limit": MAX_RELEVANT_WORLD_INFO,
                    "hook_limit": MAX_RELEVANT_HOOKS,
                    "recent_archive_limit": MAX_RECENT_ARCHIVES,
                },
                "stop_boundary": "发现非 canonical schema drift 时立即停止召回，等待 producer / stage schema 修复。",
            },
            "summary_zh": f"检索契约失败：发现 {len(contract_issues)} 项 schema drift，当前未生成相关集。",
        }
        write_json(retrieval_path, payload)
        write_json(legacy_retrieval_path, payload)
        register_compiled_artifact(
            project_root,
            chapter_id,
            "retrieval_bundle",
            retrieval_path,
            summary_zh=payload["summary_zh"],
            extra={"health_status": "schema_drift"},
        )
        update_workflow_stage(
            project_root,
            stage_id="context_compile",
            summary="章节相关资产检索失败：输入产物偏离 canonical contract，需先修 producer 或 stage schema。",
            recommended_next=["validate-stage-schemas"],
        )
        return {
            "project_id": project_id,
            "chapter_id": chapter_id,
            "summary": payload["summary_zh"],
        }

    context_query = _normalize_context_query(raw_context_query)
    canonical_characters = _normalize_characters(character_public)
    canonical_world_info = _normalize_world_info(world_public)
    canonical_hooks = _normalize_hooks(open_hooks)

    character_selection = _filter_characters(
        canonical_characters,
        context_query.get("character_queries", []),
    )
    world_selection = _filter_items(
        canonical_world_info,
        context_query.get("world_queries", []),
    )
    hook_selection = _filter_hooks(
        canonical_hooks,
        context_query.get("hook_queries", []),
        context_query.get("thread_ids", []),
    )
    relevant_characters = [_clean_output_item(item) for item in character_selection["items"]]
    relevant_world_info = [_clean_output_item(item) for item in world_selection["items"]]
    relevant_hooks = [_clean_output_item(item) for item in hook_selection["items"]]
    retrieval_health = _build_retrieval_health(
        context_query,
        character_selection,
        world_selection,
        hook_selection,
        contract_issues,
    )
    source_notes = {
        "relevant_characters": _character_source_notes(character_selection),
        "relevant_world_info": _world_info_source_notes(world_selection),
        "relevant_hooks": _hook_source_notes(hook_selection),
        "recent_archives": [
            {
                "chapter_id": item.get("chapter_id", ""),
                "source": "assets/chapter_archive",
                "reason": "仅保留最近两章摘要，作为最小历史相关集。",
                "priority": 4,
            }
            for item in recent_chapters
        ],
    }
    summary = _retrieval_summary(relevant_characters, relevant_world_info, relevant_hooks, retrieval_health)
    payload = {
        "schema_version": V2_SCHEMA_VERSION,
        "chapter_id": chapter_id,
        "status": "ready" if retrieval_health.get("passed", False) else "degraded",
        "relevant_characters": relevant_characters,
        "relevant_world_info": relevant_world_info,
        "relevant_hooks": relevant_hooks,
        "recent_archives": recent_chapters,
        "query_contract": context_query,
        "source_notes": source_notes,
        "retrieval_health": retrieval_health,
        "retrieval_boundary": {
            "minimal_relevant_set": {
                "character_limit": MAX_RELEVANT_CHARACTERS,
                "world_info_limit": MAX_RELEVANT_WORLD_INFO,
                "hook_limit": MAX_RELEVANT_HOOKS,
                "recent_archive_limit": MAX_RECENT_ARCHIVES,
            },
            "stop_boundary": "命中角色最多 3 个、世界信息最多 2 条、开放钩子最多 2 条、最近章节最多 2 章后停止扩读。",
        },
        "summary_zh": summary,
    }
    write_json(retrieval_path, payload)
    write_json(legacy_retrieval_path, payload)
    register_compiled_artifact(
        project_root,
        chapter_id,
        "retrieval_bundle",
        retrieval_path,
        summary_zh=summary,
        extra={"health_status": payload["status"]},
    )
    update_workflow_stage(
        project_root,
        stage_id="context_compile",
        summary=(
            "章节相关资产已召回，但存在 retrieval 告警，编译上下文前应先检查 retrieval_health。"
            if not retrieval_health.get("passed", False)
            else "章节相关资产已召回，可继续编译上下文。"
        ),
        recommended_next=["compile-context", "validate-stage-schemas"] if not retrieval_health.get("passed", False) else ["compile-context"],
    )
    return {
        "project_id": project_id,
        "chapter_id": chapter_id,
        "summary": summary,
    }


def _load_bridge_inputs(project_root) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    effective_root = published_effective_views_root(project_root)
    character_view = read_json(effective_root / "character_view.json")
    world_view = read_json(effective_root / "world_view.json")
    thread_view = read_json(effective_root / "thread_view.json")
    return (
        _bridge_character_public(character_view),
        _bridge_world_public(world_view),
        _bridge_open_hooks(thread_view),
    )


def _bridge_character_public(character_view: dict[str, Any]) -> dict[str, Any]:
    return {
        "characters": [
            {
                "id": item.get("character_id", item.get("name", "角色")),
                "character_id": item.get("character_id", item.get("name", "角色")),
                "name": item.get("name", "角色"),
                "role": item.get("role", "角色"),
                "appearance": item.get("story_function", ""),
                "current_situation": item.get("public_profile", {}).get("state", ""),
                "known_ability": item.get("public_profile", {}).get("goal", ""),
                "reader_expectation": item.get("reader_expectation", ""),
            }
            for item in character_view.get("characters", [])
            if isinstance(item, dict)
        ]
    }


def _bridge_world_public(world_view: dict[str, Any]) -> dict[str, Any]:
    return {
        "world_facts": [
            {
                "id": item.get("entry_id", "world_entry"),
                "title": item.get("title", "世界信息"),
                "entry_type": item.get("entry_type", "world_fact"),
                "content": item.get("content", ""),
                "activation_terms": item.get("activation_terms", []),
                "related_threads": item.get("related_threads", []),
            }
            for item in world_view.get("entries", [])
            if isinstance(item, dict) and item.get("visibility") == "public"
        ]
    }


def _bridge_open_hooks(thread_view: dict[str, Any]) -> dict[str, Any]:
    return {
        "unresolved_hooks": [
            {
                "id": item.get("id", item.get("owner_thread", "hook")),
                "owner_thread": item.get("owner_thread", ""),
                "description": item.get("content", ""),
                "priority": item.get("priority", "medium"),
                "status": item.get("status", "open"),
            }
            for item in thread_view.get("open_hooks", [])
            if isinstance(item, dict)
        ]
    }


def _normalize_context_query(context_query: dict[str, Any]) -> dict[str, Any]:
    character_queries: list[dict[str, Any]] = []
    for requested_id in context_query.get("character_ids", []):
        character_queries.append(
            {
                "requested_id": str(requested_id),
                "source": "context_query.character_ids",
                "aliases": _dedupe_strings([str(requested_id)]),
                "priority": "normal",
            }
        )

    world_queries: list[dict[str, Any]] = []
    for keyword in context_query.get("keyword_queries", []):
        world_queries.append(
            {
                "term": str(keyword),
                "source": "context_query.keyword_queries",
            }
        )

    return {
        "chapter_id": context_query.get("chapter_id", ""),
        "character_queries": character_queries,
        "world_queries": world_queries,
        "hook_queries": [],
        "thread_ids": [str(item) for item in context_query.get("thread_ids", []) if str(item).strip()],
        "requested_scopes": {
            "characters": len(character_queries),
            "world_info": len(world_queries),
            "hooks": len(context_query.get("thread_ids", [])),
        },
        "raw_sources": {
            "notes_for_context_compiler": context_query.get("notes_for_context_compiler", []),
        },
    }


def _ordered_required_context_cues(required_context: list[dict[str, Any]], kind: str) -> list[list[str]]:
    cues: list[list[str]] = []
    for item in required_context:
        element = str(item.get("element", "")).strip()
        if kind == "character" and not any(token in element for token in ["bio", "character", "protagonist"]):
            continue
        if kind == "world" and not any(token in element for token in ["setting", "world", "atmosphere", "economy", "college"]):
            continue
        cues.append(
            _dedupe_strings(
                [
                    element,
                    _strip_known_suffixes(element),
                    *([] if kind == "character" else item.get("fields", [])),
                    *_textual_cues(item.get("reason"), item.get("note")),
                ]
            )
        )
    return cues


def _normalize_characters(character_public: dict[str, Any]) -> list[dict[str, Any]]:
    characters = character_public.get("characters")
    if isinstance(characters, list) and characters:
        return [_decorate_character(item, item.get("name", item.get("id", "角色")), "characters") for item in characters if isinstance(item, dict)]
    return []


def _decorate_character(payload: dict[str, Any], default_name: str, source_group: str) -> dict[str, Any]:
    record = dict(payload)
    record.setdefault("name", default_name)
    record.setdefault("id", payload.get("id") or payload.get("character_id") or record.get("name") or source_group)
    aliases = _dedupe_strings(
        [
            str(record.get("id", "")),
            str(record.get("character_id", "")),
            str(record.get("name", "")),
            str(record.get("role", "")),
            source_group,
            *_textual_cues(record.get("role"), record.get("appearance"), record.get("known_ability"), record.get("current_situation")),
        ]
    )
    record["_aliases"] = aliases
    record["_search_blob"] = json.dumps(record, ensure_ascii=False).lower()
    record["_source_group"] = source_group
    return record


def _normalize_world_info(world_public: dict[str, Any]) -> list[dict[str, Any] | Any]:
    items = world_public.get("world_facts")
    if isinstance(items, list) and items:
        normalized = []
        for index, item in enumerate(items, start=1):
            normalized.append(_decorate_world_item(item, f"world_fact_{index}", "world_facts"))
        return normalized
    return []


def _decorate_world_item(item: Any, item_id: str, source_group: str) -> dict[str, Any]:
    record = {
        "id": item_id,
        "source_group": source_group,
        "content": item,
    }
    record["_search_blob"] = json.dumps(record, ensure_ascii=False).lower()
    return record


def _normalize_hooks(open_hooks: dict[str, Any]) -> list[dict[str, Any]]:
    hooks = open_hooks.get("unresolved_hooks", [])
    normalized = []
    for item in hooks:
        if not isinstance(item, dict):
            continue
        record = dict(item)
        record.setdefault("id", item.get("id") or item.get("owner_thread") or item.get("description", "hook"))
        record["_search_blob"] = json.dumps(record, ensure_ascii=False).lower()
        normalized.append(record)
    return normalized


def _canonical_contract_issues(
    context_query: dict[str, Any],
    character_public: dict[str, Any],
    world_public: dict[str, Any],
    open_hooks: dict[str, Any],
) -> list[str]:
    issues: list[str] = []
    drift_query_fields = [
        field
        for field in ["required_context_elements", "character_invocations", "world_invocations", "hook_references"]
        if context_query.get(field)
    ]
    if drift_query_fields:
        issues.append(f"context_query 含有非 canonical 字段：{', '.join(drift_query_fields)}。")
    for field in ["character_ids", "thread_ids", "keyword_queries"]:
        if field in context_query and not isinstance(context_query.get(field), list):
            issues.append(f"context_query.{field} 必须是 list。")

    characters = character_public.get("characters")
    if not isinstance(characters, list):
        issues.append("character_public 缺少 canonical characters 列表。")
    if any(character_public.get(key) for key in ["protagonist", "major_supporting_characters", "antagonists_early"]):
        issues.append("character_public 出现 richer 分组字段；当前 retrieval 主链路不接受。")
    if not isinstance(world_public.get("world_facts"), list):
        issues.append("world_public 缺少 canonical world_facts 列表。")
    if any(world_public.get(key) for key in ["surface_reality", "visible_organizations", "known_phenomena"]):
        issues.append("world_public 出现 richer 分组字段；当前 retrieval 主链路不接受。")

    unresolved_hooks = open_hooks.get("unresolved_hooks")
    if not isinstance(unresolved_hooks, list):
        issues.append("open_hooks.unresolved_hooks 必须是 list。")
    else:
        for index, item in enumerate(unresolved_hooks):
            if not isinstance(item, dict):
                issues.append(f"open_hooks.unresolved_hooks[{index}] 必须是 dict。")
                continue
            if not item.get("id"):
                if item.get("hook_id"):
                    issues.append(f"open_hooks.unresolved_hooks[{index}] 使用 hook_id 而非 canonical id。")
                else:
                    issues.append(f"open_hooks.unresolved_hooks[{index}] 缺少 canonical id。")
    return issues


def _drift_query_contract(context_query: dict[str, Any]) -> dict[str, Any]:
    thread_ids = context_query.get("thread_ids", []) if isinstance(context_query.get("thread_ids", []), list) else []
    character_ids = context_query.get("character_ids", []) if isinstance(context_query.get("character_ids", []), list) else []
    keyword_queries = context_query.get("keyword_queries", []) if isinstance(context_query.get("keyword_queries", []), list) else []
    return {
        "chapter_id": context_query.get("chapter_id", ""),
        "character_queries": [],
        "world_queries": [],
        "hook_queries": [],
        "thread_ids": [str(item) for item in thread_ids if str(item).strip()],
        "requested_scopes": {
            "characters": len(character_ids),
            "world_info": len(keyword_queries),
            "hooks": len(thread_ids),
        },
        "raw_sources": {
            "schema_drift_fields": [
                key
                for key in ["required_context_elements", "character_invocations", "world_invocations", "hook_references", "foreshadow_references"]
                if context_query.get(key)
            ],
            "notes_for_context_compiler": context_query.get("notes_for_context_compiler", []),
        },
    }


def _filter_characters(characters: list[dict[str, Any]], wanted_queries: list[dict[str, Any]]) -> dict[str, Any]:
    return _select_items(
        items=characters,
        queries=wanted_queries,
        limit=MAX_RELEVANT_CHARACTERS,
        matcher=_character_query_matches,
        fallback_source="character_public fallback",
    )


def _filter_items(items: list[Any], queries: list[dict[str, Any]]) -> dict[str, Any]:
    return _select_items(
        items=items,
        queries=queries,
        limit=MAX_RELEVANT_WORLD_INFO,
        matcher=_world_query_matches,
        fallback_source="world_public fallback",
    )


def _filter_hooks(
    hooks: list[dict[str, Any]],
    hook_queries: list[dict[str, Any]],
    thread_ids: list[str],
) -> dict[str, Any]:
    augmented_queries = list(hook_queries)
    for thread_id in thread_ids:
        augmented_queries.append({"requested_id": thread_id, "source": "context_query.thread_ids"})
    return _select_items(
        items=hooks,
        queries=augmented_queries,
        limit=MAX_RELEVANT_HOOKS,
        matcher=_hook_query_matches,
        fallback_source="open_hooks fallback",
    )


def _select_items(
    items: list[Any],
    queries: list[dict[str, Any]],
    limit: int,
    matcher,
    fallback_source: str,
) -> dict[str, Any]:
    selected: list[dict[str, Any]] = []
    matched_indexes: set[int] = set()
    selection_notes: list[dict[str, Any]] = []

    if queries:
        scored: list[tuple[int, int, Any, list[dict[str, Any]]]] = []
        for index, item in enumerate(items):
            matched_queries = [query for query in queries if matcher(item, query)]
            if matched_queries:
                scored.append((len(matched_queries), -index, item, matched_queries))
        scored.sort(reverse=True)
        for _, _, item, matched_queries in scored[:limit]:
            selected.append(item)
            matched_indexes.add(id(item))
            selection_notes.append(
                {
                    "item": item,
                    "matched_queries": matched_queries,
                    "source": ", ".join(sorted({query.get("source", fallback_source) for query in matched_queries})),
                    "fallback": False,
                }
            )

    if len(selected) < limit:
        for item in items:
            if id(item) in matched_indexes:
                continue
            selected.append(item)
            selection_notes.append(
                {
                    "item": item,
                    "matched_queries": [],
                    "source": fallback_source,
                    "fallback": True,
                }
            )
            if len(selected) >= limit:
                break

    match_count = sum(1 for note in selection_notes if not note.get("fallback"))
    return {
        "items": selected[:limit],
        "notes": selection_notes[:limit],
        "requested": bool(queries),
        "matched_count": match_count,
        "fallback_used": bool(queries) and match_count == 0 and bool(selected),
    }


def _character_query_matches(item: dict[str, Any], query: dict[str, Any]) -> bool:
    aliases = item.get("_aliases", [])
    return any(_text_matches(alias, aliases, item.get("_search_blob", "")) for alias in query.get("aliases", []))


def _world_query_matches(item: Any, query: dict[str, Any]) -> bool:
    return _text_matches(query.get("term", ""), [], item.get("_search_blob", ""))


def _hook_query_matches(item: dict[str, Any], query: dict[str, Any]) -> bool:
    requested_id = str(query.get("requested_id", "")).strip()
    if not requested_id:
        return False
    candidates = {
        str(item.get("id", "")).strip(),
        str(item.get("hook_id", "")).strip(),
        str(item.get("owner_thread", "")).strip(),
        str(item.get("thread_id", "")).strip(),
    }
    requested_key = _normalize_token(requested_id)
    return any(_normalize_token(candidate) == requested_key for candidate in candidates if candidate)


def _recent_archives(project_root) -> list[dict[str, str]]:
    archive_dir = project_root / "assets/chapter_archive"
    files = sorted(archive_dir.glob("ch*.md"))[-MAX_RECENT_ARCHIVES:]
    return [
        {"chapter_id": file.stem, "excerpt": excerpt(read_text(file), 120)}
        for file in files
    ]


def _character_source_notes(selection: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {
            "id": note["item"].get("id") or note["item"].get("name", ""),
            "source": note["source"],
            "reason": (
                "当前章节明确需要的人物相关集。"
                if not note.get("fallback")
                else "显式人物 query 未命中公开层别名，已按最小相关集回退。"
            ),
            "priority": 2,
            "matched_requests": [query.get("requested_id", "") for query in note.get("matched_queries", []) if query.get("requested_id")],
        }
        for note in selection.get("notes", [])
    ]


def _world_info_source_notes(selection: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {
            "source": note["source"],
            "reason": (
                "仅保留与当前章关键词命中的世界信息。"
                if not note.get("fallback")
                else "显式 world query 未命中公开层条目，已按最小相关集回退。"
            ),
            "priority": 3,
            "excerpt": excerpt(json.dumps(_clean_output_item(note["item"]), ensure_ascii=False), 80),
            "matched_terms": [query.get("term", "") for query in note.get("matched_queries", []) if query.get("term")],
        }
        for note in selection.get("notes", [])
    ]


def _hook_source_notes(selection: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {
            "id": note["item"].get("id") or note["item"].get("hook_id", ""),
            "source": note["source"],
            "reason": (
                "仅保留与本章 thread / hook 直接相关的开放钩子。"
                if not note.get("fallback")
                else "显式 hook/thread query 未命中开放钩子条目，已按最小相关集回退。"
            ),
            "priority": 2,
            "matched_requests": [query.get("requested_id", "") for query in note.get("matched_queries", []) if query.get("requested_id")],
        }
        for note in selection.get("notes", [])
    ]


def _build_retrieval_health(
    query_contract: dict[str, Any],
    character_selection: dict[str, Any],
    world_selection: dict[str, Any],
    hook_selection: dict[str, Any],
    contract_issues: list[str],
) -> dict[str, Any]:
    issues: list[str] = list(contract_issues)
    if character_selection.get("requested") and character_selection.get("matched_count", 0) == 0:
        issues.append("character query 非空，但未命中公开层人物别名；当前结果依赖 fallback。")
    if world_selection.get("requested") and world_selection.get("matched_count", 0) == 0:
        issues.append("world query 非空，但未命中公开层世界信息；当前结果依赖 fallback。")
    if hook_selection.get("requested") and hook_selection.get("matched_count", 0) == 0:
        issues.append("hook/thread query 非空，但未命中开放钩子条目；当前结果依赖 fallback。")
    if query_contract.get("requested_scopes", {}).get("characters", 0) > 0 and not character_selection.get("items"):
        issues.append("character query 非空，但 relevant_characters 为空。")
    if query_contract.get("requested_scopes", {}).get("world_info", 0) > 0 and not world_selection.get("items"):
        issues.append("world query 非空，但 relevant_world_info 为空。")
    if query_contract.get("requested_scopes", {}).get("hooks", 0) > 0 and not hook_selection.get("items"):
        issues.append("hook/thread query 非空，但 relevant_hooks 为空。")
    return {
        "passed": not issues,
        "status": "ready" if not issues else ("schema_drift" if contract_issues else "degraded"),
        "issues": issues,
        "requested_scopes": query_contract.get("requested_scopes", {}),
        "hit_counts": {
            "characters": len(character_selection.get("items", [])),
            "world_info": len(world_selection.get("items", [])),
            "hooks": len(hook_selection.get("items", [])),
        },
    }


def _retrieval_summary(
    relevant_characters: list[dict[str, Any]],
    relevant_world_info: list[Any],
    relevant_hooks: list[dict[str, Any]],
    retrieval_health: dict[str, Any],
) -> str:
    summary = (
        f"已召回角色 {len(relevant_characters)} 个、世界信息 {len(relevant_world_info)} 条、开放钩子 {len(relevant_hooks)} 条。"
    )
    if retrieval_health.get("issues"):
        return f"{summary} 但存在 {len(retrieval_health['issues'])} 项 retrieval 告警。"
    return summary


def _clean_output_item(item: Any) -> Any:
    if not isinstance(item, dict):
        return item
    return {
        key: value
        for key, value in item.items()
        if not str(key).startswith("_")
    }


def _strip_known_suffixes(value: str) -> str:
    cleaned = str(value or "").strip()
    for suffix in ["_bio", "_profile", "_setting", "_detail", "_details", "_reference", "_references"]:
        if cleaned.endswith(suffix):
            return cleaned[: -len(suffix)]
    return cleaned


def _textual_cues(*values: Any) -> list[str]:
    cues: list[str] = []
    for value in values:
        if isinstance(value, list):
            cues.extend(_textual_cues(*value))
            continue
        text = str(value or "").strip()
        if not text:
            continue
        for match in TEXT_CUE_PATTERN.findall(text):
            normalized = match.strip("_ ")
            if normalized:
                cues.append(normalized)
    return _dedupe_strings(cues)


def _dedupe_strings(values: list[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for value in values:
        candidate = str(value or "").strip()
        if not candidate:
            continue
        marker = candidate.casefold()
        if marker in seen:
            continue
        seen.add(marker)
        ordered.append(candidate)
    return ordered


def _distinctive_character_cues(values: list[str]) -> list[str]:
    filtered: list[str] = []
    for value in _dedupe_strings(values):
        normalized = _normalize_token(value)
        if not normalized:
            continue
        if normalized in GENERIC_CHARACTER_TOKENS:
            continue
        if normalized.isdigit():
            continue
        filtered.append(value)
    return filtered


def _text_matches(query_text: str, aliases: list[str], search_blob: str) -> bool:
    normalized_query = _normalize_token(query_text)
    if not normalized_query:
        return False
    normalized_aliases = {_normalize_token(alias) for alias in aliases if _normalize_token(alias)}
    if normalized_query in normalized_aliases:
        return True
    if any(normalized_query in alias or alias in normalized_query for alias in normalized_aliases if len(alias) >= 2 and len(normalized_query) >= 2):
        return True
    return normalized_query in _normalize_token(search_blob)


def _normalize_token(value: str) -> str:
    return "".join(char.lower() for char in str(value or "") if char.isalnum() or "\u4e00" <= char <= "\u9fff")
