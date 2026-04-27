from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
from typing import Any

from scripts.bridge.published_view_registry import view_ids
from scripts.common import V2_SCHEMA_VERSION, current_timestamp, get_project_root, published_base_views_root, published_effective_views_root, read_json, runtime_chapter_deltas_root, write_json


REPLACE_FACT_TYPES = {"relationship_change", "character_state_update"}
APPEND_FACT_TYPES = {"world_info", "world_rule_update", "hook_resolved"}
REJECT_ON_CONFLICT_TYPES = {"hook_added"}


def build_effective_views(
    *,
    project_id: str | None = None,
    project_root: Path | None = None,
    base_build_id: str,
    build_id: str,
) -> dict[str, Any]:
    root = project_root or get_project_root(project_id or "")
    timestamp = current_timestamp()
    base_root = published_base_views_root(root)
    effective_root = published_effective_views_root(root)
    base_payloads = {
        view_id: read_json(base_root / f"{view_id}.json")
        for view_id in view_ids()
    }
    effective_payloads = {
        view_id: deepcopy(payload)
        for view_id, payload in base_payloads.items()
    }
    runtime_analysis = analyze_runtime_fact_conflicts(root)
    applied_fact_ids = runtime_analysis["applied_fact_ids"]

    for record in runtime_analysis["accepted_facts"]:
        _apply_fact(effective_payloads, record["fact"])

    for view_id in view_ids():
        effective_payload = effective_payloads[view_id]
        effective_payload.update(
            {
                "layer": "effective",
                "build_id": build_id,
                "base_build_id": base_build_id,
                "generated_at": timestamp,
                "applied_fact_ids": applied_fact_ids,
                "rejected_fact_ids": runtime_analysis["rejected_fact_ids"],
                "conflicted_fact_ids": runtime_analysis["conflicted_fact_ids"],
                "runtime_conflicts": runtime_analysis["hard_conflicts"],
            }
        )
        write_json(effective_root / f"{view_id}.json", effective_payload)

    conflict_count = len(runtime_analysis["hard_conflicts"])
    manifest = {
        "schema_version": V2_SCHEMA_VERSION,
        "base_build_id": base_build_id,
        "applied_fact_ids": applied_fact_ids,
        "rejected_fact_ids": runtime_analysis["rejected_fact_ids"],
        "conflicted_fact_ids": runtime_analysis["conflicted_fact_ids"],
        "conflicts": runtime_analysis["hard_conflicts"],
        "conflict_count": conflict_count,
        "generated_at": timestamp,
        "consumer_ready": conflict_count == 0,
    }
    write_json(effective_root / "effective_view_manifest.json", manifest)
    return {
        "build_id": build_id,
        "applied_fact_ids": applied_fact_ids,
        "rejected_fact_ids": runtime_analysis["rejected_fact_ids"],
        "conflicted_fact_ids": runtime_analysis["conflicted_fact_ids"],
        "conflicts": runtime_analysis["hard_conflicts"],
        "conflict_count": conflict_count,
    }


def analyze_runtime_fact_conflicts(project_root: Path) -> dict[str, Any]:
    accepted_facts: list[dict[str, Any]] = []
    rejected_facts: list[dict[str, Any]] = []
    hard_conflicts: list[dict[str, Any]] = []
    superseded_fact_ids: list[str] = []
    latest_by_key: dict[str, dict[str, Any]] = {}

    for record in _runtime_fact_records(project_root):
        key = record["conflict_key"]
        previous = latest_by_key.get(key) if key else None
        if not key or not previous:
            accepted_facts.append(record)
            if key:
                latest_by_key[key] = record
            continue

        if record["payload_signature"] == previous["payload_signature"]:
            accepted_facts.append(record)
            latest_by_key[key] = record
            continue

        if _can_supersede(record, previous):
            accepted_facts.append(record)
            superseded_fact_ids.append(previous["fact_id"])
            latest_by_key[key] = record
            continue

        conflict = _runtime_conflict(record, previous)
        hard_conflicts.append(conflict)
        rejected_facts.append(record)

    return {
        "accepted_facts": accepted_facts,
        "rejected_facts": rejected_facts,
        "hard_conflicts": hard_conflicts,
        "applied_fact_ids": [record["fact_id"] for record in accepted_facts],
        "rejected_fact_ids": [record["fact_id"] for record in rejected_facts],
        "conflicted_fact_ids": [record["fact_id"] for record in rejected_facts],
        "superseded_fact_ids": superseded_fact_ids,
    }


def _runtime_fact_records(project_root: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for delta_path in sorted(runtime_chapter_deltas_root(project_root).glob("ch*.json")):
        delta = read_json(delta_path)
        if delta.get("status") in {"empty", "missing"}:
            continue
        chapter_id = str(delta.get("chapter_id") or delta_path.stem)
        for index, fact in enumerate(delta.get("facts", []), start=1):
            if not isinstance(fact, dict):
                continue
            fact_id = str(fact.get("fact_id") or f"{chapter_id}:fact:{index:03d}")
            fact_type = str(fact.get("fact_type") or "unknown")
            payload = fact.get("payload", {}) if isinstance(fact.get("payload"), dict) else {}
            records.append(
                {
                    "chapter_id": chapter_id,
                    "fact_id": fact_id,
                    "fact_type": fact_type,
                    "fact": fact,
                    "payload": payload,
                    "conflict_key": _fact_conflict_key(fact_type, payload, fact_id),
                    "payload_signature": _payload_signature(payload),
                    "merge_policy": str(fact.get("merge_policy") or _default_merge_policy(fact_type)),
                    "supersedes": [str(item) for item in fact.get("supersedes", []) if str(item).strip()],
                }
            )
    return records


def _fact_conflict_key(fact_type: str, payload: dict[str, Any], fact_id: str) -> str:
    if fact_type == "relationship_change":
        return f"relationship:{payload.get('source_id', '')}->{payload.get('target_id', '')}"
    if fact_type == "character_state_update":
        return f"character:{payload.get('character_id', '')}:public_state"
    if fact_type == "world_rule_update":
        return f"world_rule:{payload.get('entry_id') or _normalize_key(payload.get('rule', ''))}"
    if fact_type == "world_info":
        entry_id = str(payload.get("entry_id", "")).strip()
        return f"world_info:{entry_id}" if entry_id else ""
    if fact_type == "hook_added":
        return f"hook:{payload.get('id', '')}"
    if fact_type == "hook_resolved":
        return f"hook_resolved:{payload.get('hook_id', '')}"
    return f"{fact_type}:{fact_id}"


def _default_merge_policy(fact_type: str) -> str:
    if fact_type in REPLACE_FACT_TYPES:
        return "replace"
    if fact_type in APPEND_FACT_TYPES:
        return "append"
    if fact_type in REJECT_ON_CONFLICT_TYPES:
        return "reject_on_conflict"
    return "reject_on_conflict"


def _can_supersede(record: dict[str, Any], previous: dict[str, Any]) -> bool:
    policy = record.get("merge_policy", "reject_on_conflict")
    if policy in {"replace", "supersede"}:
        return True
    return previous["fact_id"] in set(record.get("supersedes", []))


def _runtime_conflict(record: dict[str, Any], previous: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "runtime_fact_conflict",
        "severity": "high",
        "conflict_key": record["conflict_key"],
        "fact_type": record["fact_type"],
        "chapter_ids": [previous["chapter_id"], record["chapter_id"]],
        "previous_fact_id": previous["fact_id"],
        "incoming_fact_id": record["fact_id"],
        "merge_policy": record.get("merge_policy", "reject_on_conflict"),
        "message": "同一 runtime fact key 出现不兼容变更，且缺少 replace/supersede 策略或明确 supersedes 依据。",
    }


def _payload_signature(payload: dict[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _normalize_key(value: Any) -> str:
    return "".join(char.lower() for char in str(value or "") if char.isalnum() or "\u4e00" <= char <= "\u9fff")


def _apply_fact(effective_payloads: dict[str, dict[str, Any]], fact: dict[str, Any]) -> None:
    fact_type = fact.get("fact_type")
    payload = fact.get("payload", {}) if isinstance(fact.get("payload"), dict) else {}
    if fact_type == "relationship_change":
        _apply_relationship_change(effective_payloads["relationship_view"], payload)
    elif fact_type == "character_state_update":
        _apply_character_state(effective_payloads["character_view"], payload)
    elif fact_type == "world_rule_update":
        _apply_world_entry(effective_payloads["world_view"], payload, entry_type="world_rule")
    elif fact_type == "world_info":
        _apply_world_entry(effective_payloads["world_view"], payload, entry_type="world_fact")
    elif fact_type == "hook_resolved":
        _resolve_hook(effective_payloads["thread_view"], payload)
    elif fact_type == "hook_added":
        _add_hook(effective_payloads["thread_view"], payload)


def _apply_relationship_change(view: dict[str, Any], payload: dict[str, Any]) -> None:
    relationships = view.setdefault("relationships", [])
    source_id = payload.get("source_id")
    target_id = payload.get("target_id")
    for item in relationships:
        if item.get("source_id") == source_id and item.get("target_id") == target_id:
            item["public_state"] = payload.get("after", item.get("public_state", ""))
            return
    relationships.append(
        {
            "source_id": source_id,
            "target_id": target_id,
            "public_state": payload.get("after", ""),
            "hidden_state": "",
        }
    )


def _apply_character_state(view: dict[str, Any], payload: dict[str, Any]) -> None:
    for item in view.setdefault("characters", []):
        if item.get("character_id") == payload.get("character_id"):
            public_profile = item.setdefault("public_profile", {})
            public_profile["state"] = payload.get("public_state", public_profile.get("state", ""))
            return


def _apply_world_entry(view: dict[str, Any], payload: dict[str, Any], *, entry_type: str) -> None:
    content = payload.get("content") or payload.get("rule", "")
    if not content:
        return
    entries = view.setdefault("entries", [])
    activation_terms = payload.get("activation_terms", [])
    if any(item.get("content") == content for item in entries if isinstance(item, dict)):
        return
    entry_id = payload.get("entry_id") or f"runtime_{entry_type}_{len(entries) + 1:03d}"
    entries.append(
        {
            "entry_id": entry_id,
            "title": payload.get("title", content[:12] or "运行态条目"),
            "visibility": "public",
            "entry_type": entry_type,
            "content": content,
            "keys": activation_terms,
            "secondary_keys": payload.get("secondary_keys", []),
            "binding_scope": payload.get("binding_scope", "global"),
            "binding_targets": payload.get("binding_targets", ["scene_room", "retrieve_assets"]),
            "enabled": payload.get("enabled", True),
            "activation_terms": activation_terms,
            "related_characters": payload.get("related_characters", []),
            "related_threads": payload.get("related_threads", []),
            "projection_targets": ["world_view"],
            "reveal_policy": {"level": 1, "mode": "可直接暴露"},
        }
    )


def _resolve_hook(view: dict[str, Any], payload: dict[str, Any]) -> None:
    hook_id = payload.get("hook_id")
    if not hook_id:
        return
    view["open_hooks"] = [
        item
        for item in view.get("open_hooks", [])
        if item.get("id") != hook_id
    ]


def _add_hook(view: dict[str, Any], payload: dict[str, Any]) -> None:
    hook_id = payload.get("id")
    if not hook_id:
        return
    hooks = view.setdefault("open_hooks", [])
    if any(item.get("id") == hook_id for item in hooks):
        return
    hooks.append(
        {
            "id": hook_id,
            "type": payload.get("type", "悬念"),
            "owner_thread": payload.get("owner_thread", "runtime_thread"),
            "content": payload.get("content", ""),
            "priority": payload.get("priority", "medium"),
            "status": payload.get("status", "open"),
            "allowed_hint_level": payload.get("allowed_hint_level", 1),
        }
    )
