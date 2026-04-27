from __future__ import annotations

from typing import Any

from scripts.bridge.published_view_registry import view_ids
from scripts.common import V2_SCHEMA_VERSION, current_timestamp


def build_view_build_report(
    *,
    build_id: str,
    base_result: dict[str, Any],
    effective_result: dict[str, Any],
    chapter_ids: list[str],
    compiled_pack_statuses: dict[str, str] | None = None,
) -> dict[str, Any]:
    conflicts = effective_result.get("conflicts", [])
    errors = [
        f"runtime fact conflict: {item.get('incoming_fact_id', '')}"
        for item in conflicts
    ]
    return {
        "schema_version": V2_SCHEMA_VERSION,
        "build_id": build_id,
        "generated_at": current_timestamp(),
        "status": "ready" if not conflicts else "conflicted",
        "source_asset_inputs": base_result.get("source_asset_refs", []),
        "base_views": {view_id: "ready" for view_id in base_result.get("view_ids", [])},
        "effective_views": {view_id: "ready" for view_id in view_ids()},
        "compiled_packs": compiled_pack_statuses or {chapter_id: "missing" for chapter_id in chapter_ids},
        "applied_runtime_facts": effective_result.get("applied_fact_ids", []),
        "rejected_runtime_facts": effective_result.get("rejected_fact_ids", []),
        "conflicted_runtime_facts": effective_result.get("conflicted_fact_ids", []),
        "conflicts": conflicts,
        "errors": errors,
        "summary_zh": (
            "base views 与 effective views 已按 v2 bridge contract 完成重建。"
            if not conflicts
            else "published views 已重建，但 runtime facts 存在冲突，需先处理后再继续消费。"
        ),
    }


def build_view_readiness_report(freshness: dict[str, Any]) -> dict[str, Any]:
    overall_status = "ready"
    blocking_items: list[dict[str, str]] = []
    expected_missing_items: list[dict[str, str]] = []
    for section in ("base_views", "effective_views"):
        for item_id, payload in freshness.get(section, {}).items():
            status = str(payload.get("status", "missing"))
            if status != "ready":
                blocking_items.append(
                    {
                        "section": section,
                        "item_id": item_id,
                        "status": status,
                        "blocking_reason": str(payload.get("blocking_reason", "")),
                    }
                )
                overall_status = status
                break
        if overall_status != "ready":
            break
    for item_id, payload in freshness.get("compiled_packs", {}).items():
        status = str(payload.get("status", "missing"))
        required = payload.get("required_for_current_stage", True)
        item = {
            "section": "compiled_packs",
            "item_id": item_id,
            "status": status,
            "blocking_reason": str(payload.get("blocking_reason", "")),
        }
        if status == "expected_missing" or required is False:
            expected_missing_items.append(item)
        elif status != "ready":
            blocking_items.append(item)
            if overall_status == "ready":
                overall_status = status
    return {
        "schema_version": V2_SCHEMA_VERSION,
        "generated_at": current_timestamp(),
        "overall_status": overall_status,
        "blocking_items": blocking_items,
        "expected_missing_items": expected_missing_items,
        "base_views": freshness.get("base_views", {}),
        "effective_views": freshness.get("effective_views", {}),
        "compiled_packs": freshness.get("compiled_packs", {}),
    }
