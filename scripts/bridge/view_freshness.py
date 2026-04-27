from __future__ import annotations

from pathlib import Path
from typing import Any

from scripts.bridge.published_view_registry import view_ids
from scripts.common import V2_SCHEMA_VERSION, current_timestamp, published_root, read_json_if_exists, write_json


def initialize_view_freshness(project_root: Path, build_id: str, chapter_ids: list[str]) -> dict[str, Any]:
    return {
        "schema_version": V2_SCHEMA_VERSION,
        "generated_at": current_timestamp(),
        "base_views": {
            view_id: _entry("missing", build_id, "尚未完成 base view build。", required_for_current_stage=True)
            for view_id in view_ids()
        },
        "effective_views": {
            view_id: _entry("missing", build_id, "尚未完成 effective view build。", required_for_current_stage=True)
            for view_id in view_ids()
        },
        "compiled_packs": {
            chapter_id: _entry("expected_missing", build_id, "当前阶段尚未要求生成该章节 compiled pack。", required_for_current_stage=False)
            for chapter_id in chapter_ids
        },
    }


def load_view_freshness(project_root: Path) -> dict[str, Any]:
    return read_json_if_exists(
        published_root(project_root) / "view_freshness.json",
        {
            "schema_version": V2_SCHEMA_VERSION,
            "generated_at": current_timestamp(),
            "base_views": {},
            "effective_views": {},
            "compiled_packs": {},
        },
    )


def mark_views_ready(payload: dict[str, Any], section: str, ids: list[str], build_id: str, input_hash: str) -> None:
    for view_id in ids:
        payload[section][view_id] = {
            "status": "ready",
            "last_build_id": build_id,
            "last_success_at": current_timestamp(),
            "input_hash": input_hash,
            "blocking_reason": "",
            "availability_scope": "current_stage_required",
            "required_for_current_stage": True,
        }


def mark_compiled_pack_status(
    payload: dict[str, Any],
    chapter_id: str,
    status: str,
    build_id: str,
    reason: str,
    *,
    required_for_current_stage: bool | None = None,
) -> None:
    required = status != "expected_missing" if required_for_current_stage is None else required_for_current_stage
    payload.setdefault("compiled_packs", {})[chapter_id] = _entry(
        status,
        build_id,
        reason,
        required_for_current_stage=required,
    )


def write_view_freshness(project_root: Path, payload: dict[str, Any]) -> None:
    write_json(published_root(project_root) / "view_freshness.json", payload)


def _entry(status: str, build_id: str, reason: str, *, required_for_current_stage: bool) -> dict[str, Any]:
    return {
        "status": status,
        "last_build_id": build_id,
        "last_success_at": current_timestamp() if status == "ready" else None,
        "input_hash": build_id,
        "blocking_reason": reason,
        "availability_scope": "current_stage_required" if required_for_current_stage else "future_stage_expected_missing",
        "required_for_current_stage": required_for_current_stage,
    }
