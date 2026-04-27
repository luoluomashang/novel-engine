from __future__ import annotations

from typing import Any

from scripts.common import (
    V2_SCHEMA_VERSION,
    current_timestamp,
    runtime_chapter_deltas_root,
    runtime_fact_log_root,
    runtime_facts_root,
    runtime_view_change_evidence_root,
    write_json,
)


def write_runtime_fact_bundle(
    *,
    project_root,
    chapter_id: str,
    delta: dict[str, Any],
    evidence: dict[str, Any],
) -> dict[str, Any]:
    delta_path = runtime_chapter_deltas_root(project_root) / f"{chapter_id}.json"
    evidence_path = runtime_view_change_evidence_root(project_root) / f"{chapter_id}.json"
    event_log_path = runtime_fact_log_root(project_root) / f"{chapter_id}.json"

    write_json(delta_path, delta)
    write_json(evidence_path, evidence)

    events = [
        {
            "event_id": fact.get("fact_id", f"{chapter_id}:fact:{index:03d}"),
            "fact_type": fact.get("fact_type", "unknown"),
            "status": "recorded",
            "chapter_id": chapter_id,
            "recorded_at": current_timestamp(),
        }
        for index, fact in enumerate(delta.get("facts", []), start=1)
    ]
    event_log = {
        "schema_version": V2_SCHEMA_VERSION,
        "chapter_id": chapter_id,
        "events": events,
        "status": "ready" if events else "empty",
    }
    write_json(event_log_path, event_log)

    manifest_path = runtime_facts_root(project_root) / "runtime_fact_manifest.json"
    manifest = {
        "schema_version": V2_SCHEMA_VERSION,
        "generated_at": current_timestamp(),
        "covered_chapters": sorted(_covered_chapters(project_root, chapter_id)),
        "fact_event_count": sum(len(events) for events in _all_event_lists(project_root, chapter_id, event_log)),
        "status": "ready",
    }
    write_json(manifest_path, manifest)
    return {
        "delta_path": delta_path,
        "evidence_path": evidence_path,
        "event_log_path": event_log_path,
        "manifest_path": manifest_path,
    }


def _covered_chapters(project_root, chapter_id: str) -> set[str]:
    chapter_ids = {
        path.stem
        for path in runtime_chapter_deltas_root(project_root).glob("ch*.json")
    }
    chapter_ids.add(chapter_id)
    return chapter_ids


def _all_event_lists(project_root, chapter_id: str, current_log: dict[str, Any]) -> list[list[dict[str, Any]]]:
    event_lists: list[list[dict[str, Any]]] = []
    for path in runtime_fact_log_root(project_root).glob("ch*.json"):
        if path.stem == chapter_id:
            continue
        try:
            import json

            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        events = payload.get("events", [])
        if isinstance(events, list):
            event_lists.append(events)
    event_lists.append(current_log.get("events", []))
    return event_lists