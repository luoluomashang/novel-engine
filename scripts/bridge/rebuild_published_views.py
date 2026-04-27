from __future__ import annotations

from pathlib import Path
from typing import Any

from scripts.bridge.merge_runtime_facts import build_effective_views
from scripts.bridge.published_view_registry import view_ids, write_published_view_registry
from scripts.bridge.authoring_setup_compiler import compile_authoring_setup
from scripts.bridge.story_setup_compiler import compile_story_setup
from scripts.bridge.view_freshness import initialize_view_freshness, mark_compiled_pack_status, mark_views_ready, write_view_freshness
from scripts.bridge.view_report import build_view_build_report, build_view_readiness_report
from scripts.common import V2_SCHEMA_VERSION, current_timestamp, get_project_root, published_base_views_root, published_build_reports_root, published_compiled_chapter_root, read_json_if_exists, workflow_root, write_json


def rebuild_published_views(project_id: str) -> dict[str, Any]:
    project_root = get_project_root(project_id)
    chapter_ids = _chapter_ids(project_root)
    timestamp = current_timestamp()
    build_id = f"view-build:{timestamp}"

    write_published_view_registry(project_root, chapter_ids)
    story_base_result = compile_story_setup(project_root=project_root, build_id=build_id)
    authoring_base_result = compile_authoring_setup(project_root=project_root, build_id=build_id)
    base_result = _combined_base_result(project_root, build_id, story_base_result, authoring_base_result)
    effective_result = build_effective_views(project_root=project_root, base_build_id=build_id, build_id=build_id)

    freshness = initialize_view_freshness(project_root, build_id, chapter_ids)
    mark_views_ready(freshness, "base_views", base_result["view_ids"], build_id, build_id)
    mark_views_ready(freshness, "effective_views", view_ids(), build_id, build_id)
    compiled_pack_statuses: dict[str, str] = {}
    for chapter_id in chapter_ids:
        status, reason, required = _compiled_pack_freshness(project_root, chapter_id)
        compiled_pack_statuses[chapter_id] = status
        mark_compiled_pack_status(
            freshness,
            chapter_id,
            status,
            build_id,
            reason,
            required_for_current_stage=required,
        )
    write_view_freshness(project_root, freshness)

    report = build_view_build_report(
        build_id=build_id,
        base_result=base_result,
        effective_result=effective_result,
        chapter_ids=chapter_ids,
        compiled_pack_statuses=compiled_pack_statuses,
    )
    write_json(published_build_reports_root(project_root) / "latest_view_build_report.json", report)

    readiness_report = build_view_readiness_report(freshness)
    write_json(workflow_root(project_root) / "view_readiness_report.json", readiness_report)
    _update_capability_status(project_root, readiness_report)
    return {
        "build_id": build_id,
        "view_ids": view_ids(),
        "summary": "published base/effective views 已完成重建。",
    }


def _combined_base_result(
    project_root: Path,
    build_id: str,
    *results: dict[str, Any],
) -> dict[str, Any]:
    combined_source_refs: list[str] = []
    for result in results:
        for item in result.get("source_asset_refs", []):
            if item not in combined_source_refs:
                combined_source_refs.append(item)
    manifest = {
        "schema_version": V2_SCHEMA_VERSION,
        "view_ids": view_ids(),
        "source_asset_refs": combined_source_refs,
        "schema_refs": [f"published_views/{view_id}.schema.json" for view_id in view_ids()],
        "generated_at": current_timestamp(),
        "build_id": build_id,
    }
    write_json(published_base_views_root(project_root) / "base_view_manifest.json", manifest)
    return {
        "build_id": build_id,
        "view_ids": view_ids(),
        "source_asset_refs": combined_source_refs,
    }


def _chapter_ids(project_root: Path) -> list[str]:
    chapters_root = project_root / "chapters"
    if not chapters_root.exists():
        return ["ch001"]
    chapter_ids = sorted(
        item.name
        for item in chapters_root.iterdir()
        if item.is_dir() and item.name.startswith("ch")
    )
    return chapter_ids or ["ch001"]


def _compiled_pack_freshness(project_root: Path, chapter_id: str) -> tuple[str, str, bool]:
    manifest = read_json_if_exists(
        published_compiled_chapter_root(project_root, chapter_id) / "compiled_pack_manifest.json",
        {},
    )
    if manifest.get("consumer_ready") is True and manifest.get("status") == "ready":
        return "ready", "章节 compiled pack 已准备就绪。", True
    if _chapter_is_seed_only(project_root, chapter_id):
        return "expected_missing", "下一章 seed skeleton 已生成，compiled pack 会在正式场景规划后再生成。", False
    return "missing", "当前章节尚未生成可消费 compiled pack。", True


def _chapter_is_seed_only(project_root: Path, chapter_id: str) -> bool:
    chapter_dir = project_root / "chapters" / chapter_id
    goal = read_json_if_exists(chapter_dir / "chapter_goal.json", {})
    outline = read_json_if_exists(chapter_dir / "chapter_outline.json", {})
    beats = read_json_if_exists(chapter_dir / "scene_beats.json", {})
    if goal.get("seed_only") or outline.get("seed_only") or beats.get("seed_only"):
        return True
    return _is_empty_chapter_seed(goal, outline, beats)


def _is_empty_chapter_seed(goal: dict[str, Any], outline: dict[str, Any], beats: dict[str, Any]) -> bool:
    if not goal and not outline and not beats:
        return False
    goal_empty = (
        not str(goal.get("chapter_role") or goal.get("chapter_function") or "").strip()
        and not goal.get("must_achieve")
        and not goal.get("target_reader_effect")
    )
    outline_empty = not outline.get("outline")
    beats_empty = not beats.get("beats")
    return goal_empty and outline_empty and beats_empty


def _update_capability_status(project_root: Path, readiness_report: dict[str, Any]) -> None:
    capability_status = read_json_if_exists(
        workflow_root(project_root) / "capability_status.json",
        {"stages": {}},
    )
    stages = capability_status.setdefault("stages", {})
    stages["story_setup"] = {"ready": True, "blocking_reasons": []}
    stages["authoring_setup"] = {"ready": True, "blocking_reasons": []}
    stages["chapter_planning"] = {
        "ready": readiness_report.get("effective_views", {}).get("story_view", {}).get("status") == "ready"
        and readiness_report.get("effective_views", {}).get("progression_view", {}).get("status") == "ready"
        and readiness_report.get("effective_views", {}).get("authoring_view", {}).get("status") == "ready",
        "blocking_reasons": [],
    }
    capability_status["generated_at"] = current_timestamp()
    write_json(workflow_root(project_root) / "capability_status.json", capability_status)
