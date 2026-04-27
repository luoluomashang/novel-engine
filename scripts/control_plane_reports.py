from __future__ import annotations

from pathlib import Path
from typing import Any

from scripts.common import (
    V2_SCHEMA_VERSION,
    current_timestamp,
    published_build_reports_root,
    published_root,
    read_json_if_exists,
    runtime_apply_reports_root,
    runtime_chapter_deltas_root,
    runtime_view_change_evidence_root,
    workflow_evidence_completeness_report_path,
    workflow_freshness_report_path,
    workflow_runtime_conflict_report_path,
    write_json,
)


def refresh_control_plane_reports(project_root: Path, chapter_id: str = "ch001") -> dict[str, Any]:
    freshness_report = build_freshness_report(project_root)
    evidence_report = build_evidence_completeness_report(project_root, chapter_id)
    runtime_conflict_report = build_runtime_conflict_report(project_root, chapter_id)
    write_json(workflow_freshness_report_path(project_root), freshness_report)
    write_json(workflow_evidence_completeness_report_path(project_root), evidence_report)
    write_json(workflow_runtime_conflict_report_path(project_root), runtime_conflict_report)
    return {
        "freshness": freshness_report,
        "evidence_completeness": evidence_report,
        "runtime_conflict": runtime_conflict_report,
    }


def build_freshness_report(project_root: Path) -> dict[str, Any]:
    freshness = read_json_if_exists(
        published_root(project_root) / "view_freshness.json",
        {"base_views": {}, "effective_views": {}, "compiled_packs": {}},
    )
    blocking_items: list[dict[str, str]] = []
    expected_missing_items: list[dict[str, str]] = []
    overall_status = "ready"
    for section in ("base_views", "effective_views", "compiled_packs"):
        for item_id, payload in freshness.get(section, {}).items():
            status = str(payload.get("status", "missing"))
            required = payload.get("required_for_current_stage", True)
            if status == "expected_missing" or required is False:
                expected_missing_items.append(
                    {
                        "section": section,
                        "item_id": item_id,
                        "status": status,
                        "blocking_reason": str(payload.get("blocking_reason", "")),
                    }
                )
                continue
            if status != "ready":
                overall_status = status if overall_status == "ready" else overall_status
                blocking_items.append(
                    {
                        "section": section,
                        "item_id": item_id,
                        "status": status,
                        "blocking_reason": str(payload.get("blocking_reason", "")),
                    }
                )
    if not freshness.get("base_views") and not freshness.get("effective_views"):
        overall_status = "missing"
    return {
        "schema_version": V2_SCHEMA_VERSION,
        "generated_at": current_timestamp(),
        "overall_status": overall_status,
        "blocking_items": blocking_items,
        "expected_missing_items": expected_missing_items,
        "base_views": freshness.get("base_views", {}),
        "effective_views": freshness.get("effective_views", {}),
        "compiled_packs": freshness.get("compiled_packs", {}),
        "summary_zh": (
            "发布视图 freshness 已刷新，当前阶段必需项已就绪。"
            if not blocking_items
            else "发布视图 freshness 已刷新，当前阶段仍存在阻塞项。"
        ),
    }


def build_evidence_completeness_report(project_root: Path, chapter_id: str) -> dict[str, Any]:
    delta = read_json_if_exists(runtime_chapter_deltas_root(project_root) / f"{chapter_id}.json", {})
    evidence = read_json_if_exists(runtime_view_change_evidence_root(project_root) / f"{chapter_id}.json", {})
    apply_report = read_json_if_exists(runtime_apply_reports_root(project_root) / f"{chapter_id}.json", {})

    facts = delta.get("facts", []) if isinstance(delta, dict) else []
    evidence_entries = evidence.get("evidence", []) if isinstance(evidence, dict) else []
    expected_supporting_changes = (
        len(delta.get("field_changes", []))
        + len(delta.get("new_hooks", []))
        + len(delta.get("world_rule_updates", []))
    ) if isinstance(delta, dict) else 0
    warnings: list[str] = []
    if facts and not evidence_entries:
        warnings.append("存在 runtime facts，但未发现 view change evidence 条目。")
    if expected_supporting_changes and len(evidence_entries) < expected_supporting_changes:
        warnings.append("evidence 条目数量少于当前 delta 中的显式视图变更项。")
    evidence_ratio = 1.0
    if expected_supporting_changes:
        evidence_ratio = round(len(evidence_entries) / expected_supporting_changes, 2)

    status = "missing"
    if facts or evidence_entries:
        status = "ready" if not warnings else "partial"

    return {
        "schema_version": V2_SCHEMA_VERSION,
        "generated_at": current_timestamp(),
        "chapter_id": chapter_id,
        "status": status,
        "checks": {
            "delta_present": bool(delta),
            "evidence_present": bool(evidence),
            "apply_report_present": bool(apply_report),
            "delta_fact_count": len(facts),
            "evidence_entry_count": len(evidence_entries),
            "supporting_change_count": expected_supporting_changes,
            "evidence_ratio": evidence_ratio,
        },
        "warnings": warnings,
        "summary_zh": "runtime facts 与 evidence 完整度已刷新。",
    }


def build_runtime_conflict_report(project_root: Path, chapter_id: str) -> dict[str, Any]:
    from scripts.bridge.merge_runtime_facts import analyze_runtime_fact_conflicts

    delta = read_json_if_exists(runtime_chapter_deltas_root(project_root) / f"{chapter_id}.json", {})
    evidence = read_json_if_exists(runtime_view_change_evidence_root(project_root) / f"{chapter_id}.json", {})
    apply_report = read_json_if_exists(runtime_apply_reports_root(project_root) / f"{chapter_id}.json", {})
    build_report = read_json_if_exists(
        published_build_reports_root(project_root) / "latest_view_build_report.json",
        {},
    )

    conflicts: list[dict[str, Any]] = []
    apply_conflicts = apply_report.get("conflicted", []) if isinstance(apply_report, dict) else []
    if apply_conflicts:
        conflicts.append({"type": "apply_conflicts", "items": apply_conflicts})
    build_conflicts = build_report.get("conflicts", []) if isinstance(build_report, dict) else []
    if build_conflicts:
        conflicts.append({"type": "view_build_conflicts", "items": build_conflicts})

    runtime_analysis = analyze_runtime_fact_conflicts(project_root)
    hard_conflicts = runtime_analysis.get("hard_conflicts", [])
    if hard_conflicts:
        conflicts.append({"type": "runtime_fact_conflicts", "items": hard_conflicts})

    duplicate_fact_ids = _duplicates(
        [fact.get("fact_id", "") for fact in delta.get("facts", []) if isinstance(fact, dict)]
    ) if isinstance(delta, dict) else []
    if duplicate_fact_ids:
        conflicts.append({"type": "duplicate_fact_ids", "items": duplicate_fact_ids})

    duplicate_evidence_ids = _duplicates(
        [item.get("evidence_id", "") for item in evidence.get("evidence", []) if isinstance(item, dict)]
    ) if isinstance(evidence, dict) else []
    if duplicate_evidence_ids:
        conflicts.append({"type": "duplicate_evidence_ids", "items": duplicate_evidence_ids})

    status = "clear" if not conflicts else "conflicted"
    conflicted_fact_ids = [
        *[str(item) for item in apply_conflicts],
        *runtime_analysis.get("conflicted_fact_ids", []),
    ]
    return {
        "schema_version": V2_SCHEMA_VERSION,
        "generated_at": current_timestamp(),
        "chapter_id": chapter_id,
        "status": status,
        "conflicted_fact_ids": conflicted_fact_ids,
        "conflicts": conflicts,
        "summary_zh": "runtime conflict 检查已刷新。",
    }


def _duplicates(items: list[str]) -> list[str]:
    seen: set[str] = set()
    duplicates: list[str] = []
    for item in items:
        if not item:
            continue
        if item in seen and item not in duplicates:
            duplicates.append(item)
        seen.add(item)
    return duplicates
