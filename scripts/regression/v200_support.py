from __future__ import annotations

import os
import shutil
import stat
import time
from pathlib import Path
from typing import Any, Callable

from scripts.analyze_reference import analyze_reference
from scripts.audit_claude_code_setup import audit_claude_code_setup
from scripts.authoring_room import authoring_room, confirm_authoring_setup
from scripts.bootstrap_project import bootstrap_project
from scripts.build_dna import build_dna
from scripts.build_permission_pack import build_permission_pack
from scripts.build_rewrite_plan import build_rewrite_plan
from scripts.chapter_room import chapter_room, confirm_chapter_room
from scripts.common import (
    ENGINE_ROOT,
    authoring_setup_root,
    canonical_stage_id,
    count_cjk_characters,
    dna_assets_root,
    get_project_root,
    next_chapter_id,
    next_chapter_skeleton_ready,
    published_base_views_root,
    published_compiled_chapter_root,
    published_effective_views_root,
    read_json_if_exists,
    read_text,
    reference_analysis_root,
    runtime_apply_reports_root,
    runtime_chapter_deltas_root,
    runtime_fact_log_root,
    runtime_view_change_evidence_root,
    story_setup_root,
    workflow_evidence_completeness_report_path,
    workflow_freshness_report_path,
    workflow_runtime_conflict_report_path,
    write_json,
    write_text,
)
from scripts.compile_context import compile_context
from scripts.draft_chapter import draft_chapter
from scripts.ensure_prereq import ensure_prerequisites
from scripts.export_prompt_pack import export_prompt_pack
from scripts.finalize_chapter import finalize_chapter
from scripts.retrieve_assets import retrieve_assets
from scripts.review_chapter import review_chapter
from scripts.rewrite_chunk import rewrite_chunk
from scripts.scene_room import confirm_scene_room, scene_room
from scripts.story_room import confirm_story_room, story_room
from scripts.update_canon import update_canon
from scripts.validate_stage_schemas import validate_stage_schemas
from scripts.transactions import grant_windows_full_control


WORKSPACE_ROOT = ENGINE_ROOT.parent
TEST_ROOT = WORKSPACE_ROOT / "test" / "v2.0.0-test"
REFERENCE_FILE = WORKSPACE_ROOT / "天启预报.txt"
FIXTURE_PROJECT_ID = "v200_clean_fixture"
PRIMARY_V200_COMMANDS = [
    "run-v200-focused-regressions",
    "run-v200-acceptance-test",
]
LEGACY_RUNNER_FILES = [
    "scripts/run_acceptance.py",
    "scripts/run_real_chain_test.py",
    "scripts/run_v112_prompt_trace_test.py",
    "scripts/run_v114_focused_regressions.py",
    "scripts/run_v114_acceptance_test.py",
    "scripts/run_v115_focused_regressions.py",
    "scripts/run_v115_prompt_trace_test.py",
    "scripts/run_v116_focused_regressions.py",
]
LEGACY_TEST_DIRS = [
    "test/v1.1.1-test",
    "test/v1.1.2-test",
    "test/v1.1.4-test",
    "test/v1.1.5-test",
    "test/v1.1.6-test",
]
LEGACY_PROJECT_DIRS = [
    "projects/acceptance_novel",
    "projects/thefirstNovel",
    "projects/v116_confirmation_probe",
    "projects/v2_batch_probe",
    "projects/v2_chain_probe",
]

StepFunc = Callable[[], dict[str, Any]]


def reset_output_root(root: Path) -> None:
    if root.exists():
        try:
            _rmtree(root)
        except PermissionError:
            root.rename(_stale_output_root(root))
    root.mkdir(parents=True, exist_ok=True)


def prepare_output_root(preferred_root: Path) -> Path:
    try:
        reset_output_root(preferred_root)
        return preferred_root
    except PermissionError:
        fallback_root = _fallback_output_root(preferred_root)
        reset_output_root(fallback_root)
        return fallback_root


def _make_writable_and_retry(function: Callable[[str], None], path: str, excinfo: BaseException) -> None:
    try:
        os.chmod(path, stat.S_IWRITE)
        grant_windows_full_control(Path(path))
        function(path)
    except Exception:
        raise excinfo


def _stale_output_root(root: Path) -> Path:
    suffix = time.strftime("%Y%m%d%H%M%S")
    stale_root = root.with_name(f"{root.name}.stale-{suffix}")
    counter = 1
    while stale_root.exists():
        counter += 1
        stale_root = root.with_name(f"{root.name}.stale-{suffix}-{counter}")
    return stale_root


def _fallback_output_root(root: Path) -> Path:
    suffix = time.strftime("%Y%m%d%H%M%S")
    fallback_root = root.with_name(f"{root.name}.run-{suffix}")
    counter = 1
    while fallback_root.exists():
        counter += 1
        fallback_root = root.with_name(f"{root.name}.run-{suffix}-{counter}")
    return fallback_root


def prepare_regression_project_id(preferred_id: str) -> str:
    try:
        _remove_project_if_exists(preferred_id, strict=True)
        return preferred_id
    except PermissionError:
        suffix = time.strftime("%Y%m%d%H%M%S")
        fallback_id = f"{preferred_id}_run_{suffix}"
        counter = 1
        while get_project_root(fallback_id).exists():
            counter += 1
            fallback_id = f"{preferred_id}_run_{suffix}_{counter}"
        return fallback_id


def run_v200_chain(
    output_root: Path,
    project_id: str = FIXTURE_PROJECT_ID,
) -> dict[str, Any]:
    output_root.mkdir(parents=True, exist_ok=True)
    step_results: list[dict[str, Any]] = []
    issues: list[dict[str, Any]] = []

    _remove_project_if_exists(project_id)
    bootstrap_step = _run_step(
        "bootstrap",
        lambda: bootstrap_project(
            project_id=project_id,
            title="Novel Engine v2.0.0 clean fixture",
            genre="都市异常冒险",
            platform_target="番茄男频",
            one_line_hook="异常戒指第一次在普通人的日常里发热。",
        ),
        step_results,
        issues,
    )
    if bootstrap_step["status"] == "failed":
        _write_runtime_reports(output_root, step_results, issues, {})
        return {
            "passed": False,
            "project_id": project_id,
            "project_root": str(get_project_root(project_id)),
            "step_results": step_results,
            "issues": issues,
            "schema_validation": {},
            "claude_audit": {},
            "v2_contract_report": {},
            "next_chapter_prereq": {},
            "snapshot_dir": "",
            "reference_info": {},
            "artifacts": [],
            "review_recovered_by_rewrite": False,
        }

    project_root = get_project_root(project_id)
    _seed_reference(project_root)
    reference_info = _write_reference_info(project_root, output_root)

    chain_blocked = False
    review_recovered_by_rewrite = False

    pre_review_steps: list[tuple[str, StepFunc]] = [
        ("prereq_reference_analysis", lambda: ensure_prerequisites(project_id, "reference_analysis")),
        ("analyze_reference", lambda: analyze_reference(project_id)),
        ("prereq_dna_build", lambda: ensure_prerequisites(project_id, "dna_build")),
        ("build_dna", lambda: build_dna(project_id)),
        ("prereq_story_setup", lambda: ensure_prerequisites(project_id, "story_setup")),
        (
            "story_room",
            lambda: story_room(
                project_id,
                title="灰境回声",
                genre="都市异常冒险",
                platform_target="番茄男频",
                one_line_hook="一枚戒指让主角第一次听见异常世界在现实里开口。",
                main_drive="主角被迫踏入现境之外的危险秩序，在求生中逼近更大的灾厄真相。",
            ),
        ),
        ("confirm_story_setup", lambda: confirm_story_room(project_id)),
        ("authoring_room", lambda: authoring_room(project_id, scope="bundle")),
        ("confirm_authoring_setup", lambda: confirm_authoring_setup(project_id, scope="bundle")),
        ("prereq_chapter_planning", lambda: ensure_prerequisites(project_id, "chapter_planning")),
        (
            "chapter_room",
            lambda: chapter_room(
                project_id,
                "ch001",
                brief="第一章要立住危险门缝、普通人被卷入的压迫感，以及段尾追更钩子。",
            ),
        ),
        ("confirm_chapter_planning", lambda: confirm_chapter_room(project_id, "ch001")),
        ("prereq_scene_planning", lambda: ensure_prerequisites(project_id, "scene_planning", "ch001")),
        ("scene_room", lambda: scene_room(project_id, "ch001", beat_count=6)),
        ("confirm_scene_planning", lambda: confirm_scene_room(project_id, "ch001")),
        ("prereq_context_compile", lambda: ensure_prerequisites(project_id, "context_compile", "ch001")),
        ("build_permission_pack", lambda: build_permission_pack(project_id, "ch001")),
        ("retrieve_assets", lambda: retrieve_assets(project_id, "ch001")),
        ("compile_context", lambda: compile_context(project_id, "ch001")),
        ("prereq_trial_draft", lambda: ensure_prerequisites(project_id, "trial_draft", "ch001")),
        ("export_prompt_pack_trial", lambda: export_prompt_pack(project_id, "ch001", "trial")),
        ("draft_trial", lambda: draft_chapter(project_id, "ch001", "trial")),
        ("prereq_full_draft", lambda: ensure_prerequisites(project_id, "full_draft", "ch001")),
        ("draft_full", lambda: draft_chapter(project_id, "ch001", "full")),
    ]

    for step_name, func in pre_review_steps:
        step_result = _run_step(step_name, func, step_results, issues)
        if _should_stop_for_step(step_name, step_result, issues):
            chain_blocked = True
            break

    review_before_rewrite: dict[str, Any] = {}
    review_after_rewrite: dict[str, Any] = {}
    final_review: dict[str, Any] = {}
    if not chain_blocked:
        review_before_rewrite = _run_step(
            "review_before_rewrite",
            lambda: review_chapter(project_id, "ch001"),
            step_results,
            issues,
        )
        if review_before_rewrite["status"] == "failed":
            chain_blocked = True
        elif not review_before_rewrite.get("passed", False):
            rewrite_steps: list[tuple[str, StepFunc]] = [
                ("build_rewrite_plan", lambda: build_rewrite_plan(project_id, "ch001", mode="auto")),
                ("rewrite_chunk", lambda: rewrite_chunk(project_id, "ch001")),
                ("review_after_rewrite", lambda: review_chapter(project_id, "ch001")),
            ]
            for step_name, func in rewrite_steps:
                step_result = _run_step(step_name, func, step_results, issues)
                if step_name == "review_after_rewrite":
                    review_after_rewrite = step_result
                if step_result["status"] == "failed":
                    chain_blocked = True
                    break
            final_review = review_after_rewrite or review_before_rewrite
            review_recovered_by_rewrite = bool(final_review.get("passed", False))
            if not final_review.get("passed", False):
                issues.append(
                    {
                        "type": "review_gate_failed",
                        "stage": "review_after_rewrite",
                        "severity": "high",
                        "message": final_review.get("summary", "章节审阅在 rewrite 后仍未通过。"),
                        "details": final_review.get("issues", []),
                    }
                )
                chain_blocked = True
        else:
            final_review = review_before_rewrite

    post_review_steps: list[tuple[str, StepFunc]] = []
    if not chain_blocked:
        post_review_steps = [
            ("finalize_chapter", lambda: finalize_chapter(project_id, "ch001")),
            ("export_prompt_pack_full", lambda: export_prompt_pack(project_id, "ch001", "full")),
            ("prereq_canon_update", lambda: ensure_prerequisites(project_id, "canon_update", "ch001")),
            ("update_canon", lambda: update_canon(project_id, "ch001")),
        ]
        for step_name, func in post_review_steps:
            step_result = _run_step(step_name, func, step_results, issues)
            if _should_stop_for_step(step_name, step_result, issues):
                chain_blocked = True
                break

    schema_output = output_root / "schema_validation.json"
    schema_validation_step = _run_step(
        "validate_stage_schemas",
        lambda: validate_stage_schemas(project_id, "ch001", str(schema_output)),
        step_results,
        issues,
    )
    schema_validation = _clean_step_payload(schema_validation_step)

    next_chapter_prereq_step = _run_step(
        "prereq_scene_planning_ch002",
        lambda: ensure_prerequisites(project_id, "scene_planning", "ch002"),
        step_results,
        issues,
    )
    next_chapter_prereq = _clean_step_payload(next_chapter_prereq_step)
    if next_chapter_prereq_step.get("missing_requirements"):
        issues.append(
            {
                "type": "next_chapter_prereq_incomplete",
                "stage": "prereq_scene_planning_ch002",
                "severity": "high",
                "message": "ch002 的 scene_planning 前置仍不完整。",
                "details": next_chapter_prereq_step.get("missing_requirements", []),
            }
        )

    claude_audit_step = _run_step(
        "audit_claude_code_setup",
        lambda: audit_claude_code_setup(output_root / "claude_code_audit.json"),
        step_results,
        issues,
    )
    claude_audit = _clean_step_payload(claude_audit_step)
    write_text(output_root / "claude_code_audit.md", _render_claude_code_audit(claude_audit))
    issues.extend(_collect_claude_code_issues(claude_audit))

    v2_contract_report = build_v2_contract_report(project_root, "ch001")
    if not v2_contract_report["passed"]:
        issues.append(
            {
                "type": "v2_contract_report",
                "stage": "post_run_contract_check",
                "severity": "high",
                "message": "v2 目录契约闭环检查未通过。",
                "details": v2_contract_report.get("issues", []),
            }
        )

    snapshot_dir = output_root / "clean_fixture_snapshot"
    if snapshot_dir.exists():
        _rmtree(snapshot_dir)
    shutil.copytree(project_root, snapshot_dir)

    artifacts = [
        str(output_root / "reference_info.json"),
        str(output_root / "execution_log.md"),
        str(output_root / "runtime_issues.md"),
        str(output_root / "claude_code_audit.json"),
        str(output_root / "claude_code_audit.md"),
        str(output_root / "schema_validation.json"),
        str(output_root / "schema_validation.md"),
        str(output_root / "schema_validation_contracts.md"),
        str(snapshot_dir),
    ]

    payload = {
        "passed": False,
        "project_id": project_id,
        "project_root": str(project_root),
        "reference_info": reference_info,
        "step_results": step_results,
        "issues": issues,
        "schema_validation": schema_validation,
        "claude_audit": claude_audit,
        "v2_contract_report": v2_contract_report,
        "next_chapter_prereq": next_chapter_prereq,
        "snapshot_dir": str(snapshot_dir),
        "artifacts": artifacts,
        "review_recovered_by_rewrite": review_recovered_by_rewrite,
        "review_report": final_review or review_before_rewrite,
        "chain_blocked": chain_blocked,
    }
    payload["passed"] = (
        not chain_blocked
        and schema_validation_step["status"] == "passed"
        and schema_validation.get("passed", False)
        and next_chapter_prereq_step["status"] == "passed"
        and not next_chapter_prereq.get("missing_requirements")
        and claude_audit_step["status"] == "passed"
        and claude_audit.get("passed", False)
        and v2_contract_report.get("passed", False)
    )
    _write_runtime_reports(output_root, step_results, issues, payload)
    return payload


def build_v2_contract_report(
    project_root: Path,
    chapter_id: str = "ch001",
    next_chapter: str | None = None,
) -> dict[str, Any]:
    next_chapter = next_chapter or next_chapter_id(chapter_id)
    source_paths = {
        "reference_raw": project_root / "references/raw/天启预报.txt",
        "reference_manifest": reference_analysis_root(project_root) / "reference_manifest.json",
        "reference_summary": reference_analysis_root(project_root) / "reference_summary.json",
        "style_dna": dna_assets_root(project_root) / "style_dna.json",
        "scene_formulas": dna_assets_root(project_root) / "scene_formulas.json",
        "reader_hook_map": dna_assets_root(project_root) / "reader_hook_map.json",
        "banned_patterns": dna_assets_root(project_root) / "banned_patterns.json",
        "prose_constraints": dna_assets_root(project_root) / "prose_constraints.json",
        "story_setup_brief": story_setup_root(project_root) / "story_setup_brief.json",
        "story_core_asset": story_setup_root(project_root) / "story_core_asset.json",
        "character_cards_manifest": story_setup_root(project_root) / "character_cards" / "manifest.json",
        "story_thread_pack": story_setup_root(project_root) / "story_thread_pack.json",
        "worldbook_entries_manifest": story_setup_root(project_root) / "worldbook_entries" / "manifest.json",
        "story_setup_manifest": story_setup_root(project_root) / "story_setup_manifest.json",
        "project_playbook_asset": authoring_setup_root(project_root) / "project_playbook_asset.json",
        "input_interpretation_policy": authoring_setup_root(project_root) / "input_interpretation_policy.json",
        "output_sidecar_contract": authoring_setup_root(project_root) / "output_sidecar_contract.json",
        "failure_mode_policy": authoring_setup_root(project_root) / "failure_mode_policy.json",
        "planning_branch_registry": authoring_setup_root(project_root) / "planning_branch_registry.json",
        "authoring_setup_manifest": authoring_setup_root(project_root) / "authoring_setup_manifest.json",
    }
    base_view_root = published_base_views_root(project_root)
    effective_view_root = published_effective_views_root(project_root)
    compiled_root = published_compiled_chapter_root(project_root, chapter_id)
    runtime_root = project_root / "runtime_facts"
    workflow_root = project_root / "workflow"

    published_paths = {
        "view_freshness": project_root / "published/view_freshness.json",
        "view_build_report": project_root / "published/build_reports/latest_view_build_report.json",
        "base_view_manifest": base_view_root / "base_view_manifest.json",
        "effective_view_manifest": effective_view_root / "effective_view_manifest.json",
    }
    for view_id in ["story_view", "character_view", "world_view", "relationship_view", "thread_view", "progression_view", "authoring_view"]:
        published_paths[f"base_{view_id}"] = base_view_root / f"{view_id}.json"
        published_paths[f"effective_{view_id}"] = effective_view_root / f"{view_id}.json"

    compiled_paths = {
        "compiled_pack_manifest": compiled_root / "compiled_pack_manifest.json",
        "retrieval_bundle": compiled_root / "retrieval_bundle.json",
        "permission_pack": compiled_root / "permission_pack.json",
        "context_pack": compiled_root / "context_pack.json",
        "context_audit_pack": compiled_root / "context_audit_pack.json",
        "prompt_pack": compiled_root / "prompt_pack.json",
        "prompt_pack_trial": compiled_root / "prompt_pack_trial.md",
        "prompt_pack_full": compiled_root / "prompt_pack_full.md",
    }
    runtime_paths = {
        "chapter_delta": runtime_chapter_deltas_root(project_root) / f"{chapter_id}.json",
        "view_change_evidence": runtime_view_change_evidence_root(project_root) / f"{chapter_id}.json",
        "runtime_fact_log": runtime_fact_log_root(project_root) / f"{chapter_id}.json",
        "runtime_fact_manifest": runtime_root / "runtime_fact_manifest.json",
        "apply_report": runtime_apply_reports_root(project_root) / f"{chapter_id}.json",
    }
    workflow_paths = {
        "progress": workflow_root / "progress.json",
        "current_stage": workflow_root / "current_stage.json",
        "capability_status": workflow_root / "capability_status.json",
        "view_readiness_report": workflow_root / "view_readiness_report.json",
        "freshness_report": workflow_freshness_report_path(project_root),
        "evidence_completeness_report": workflow_evidence_completeness_report_path(project_root),
        "runtime_conflict_report": workflow_runtime_conflict_report_path(project_root),
    }

    issues: list[str] = []
    source_missing = _missing_paths(source_paths)
    published_missing = _missing_paths(published_paths)
    compiled_missing = _missing_paths(compiled_paths)
    runtime_missing = _missing_paths(runtime_paths)
    workflow_missing = _missing_paths(workflow_paths)
    for label, missing in [
        ("source_assets", source_missing),
        ("published", published_missing),
        ("compiled", compiled_missing),
        ("runtime_facts", runtime_missing),
        ("workflow", workflow_missing),
    ]:
        if missing:
            issues.append(f"{label} 缺少 {len(missing)} 个关键产物：{missing}")

    freshness_report = read_json_if_exists(workflow_paths["freshness_report"], {})
    evidence_report = read_json_if_exists(workflow_paths["evidence_completeness_report"], {})
    runtime_conflict_report = read_json_if_exists(workflow_paths["runtime_conflict_report"], {})
    apply_report = read_json_if_exists(runtime_paths["apply_report"], {})
    runtime_manifest = read_json_if_exists(runtime_paths["runtime_fact_manifest"], {})
    current_stage = read_json_if_exists(workflow_paths["current_stage"], {})
    progress = read_json_if_exists(workflow_paths["progress"], {})
    story_setup_manifest = read_json_if_exists(source_paths["story_setup_manifest"], {})
    character_manifest = read_json_if_exists(source_paths["character_cards_manifest"], {})
    worldbook_manifest = read_json_if_exists(source_paths["worldbook_entries_manifest"], {})
    view_freshness = read_json_if_exists(published_paths["view_freshness"], {})
    view_build_report = read_json_if_exists(published_paths["view_build_report"], {})
    view_readiness_report = read_json_if_exists(workflow_paths["view_readiness_report"], {})
    capability_status = read_json_if_exists(workflow_paths["capability_status"], {})
    effective_story_view = read_json_if_exists(effective_view_root / "story_view.json", {})
    effective_progression_view = read_json_if_exists(effective_view_root / "progression_view.json", {})
    effective_authoring_view = read_json_if_exists(effective_view_root / "authoring_view.json", {})
    character_card_paths = [
        story_setup_root(project_root) / "character_cards" / f"{asset_id}.json"
        for asset_id in character_manifest.get("active_character_ids", [])
    ]
    worldbook_entry_paths = [
        story_setup_root(project_root) / "worldbook_entries" / f"{asset_id}.json"
        for asset_id in worldbook_manifest.get("active_entry_ids", [])
    ]

    base_views_ready = _all_status_ready(freshness_report.get("base_views", {}))
    effective_views_ready = _all_status_ready(freshness_report.get("effective_views", {}))
    evidence_ready = runtime_paths["view_change_evidence"].exists()
    runtime_conflict_clear = runtime_conflict_report.get("status") == "clear"
    apply_ready = apply_report.get("status") == "ready"
    manifest_ready = runtime_manifest.get("status") == "ready"
    story_setup_assets_ready = (
        all(source_paths[key].exists() for key in [
            "story_setup_brief",
            "story_core_asset",
            "character_cards_manifest",
            "worldbook_entries_manifest",
            "story_thread_pack",
            "story_setup_manifest",
        ])
        and all(path.exists() for path in character_card_paths)
        and all(path.exists() for path in worldbook_entry_paths)
        and story_setup_manifest.get("status") == "ready"
    )
    authoring_setup_assets_ready = (
        all(source_paths[key].exists() for key in [
            "project_playbook_asset",
            "input_interpretation_policy",
            "output_sidecar_contract",
            "failure_mode_policy",
            "planning_branch_registry",
            "authoring_setup_manifest",
        ])
        and read_json_if_exists(source_paths["authoring_setup_manifest"], {}).get("status") == "ready"
    )
    story_setup_bridge_ready = (
        view_build_report.get("status") == "ready"
        and not view_build_report.get("errors")
        and _all_status_ready(view_freshness.get("base_views", {}))
        and _all_status_ready(view_freshness.get("effective_views", {}))
    )
    story_setup_readiness_ready = (
        view_readiness_report.get("overall_status") == "ready"
        and capability_status.get("stages", {}).get("story_setup", {}).get("ready") is True
        and capability_status.get("stages", {}).get("chapter_planning", {}).get("ready") is True
    )
    story_setup_consumers_ready = (
        effective_story_view.get("consumer_ready") is True
        and effective_progression_view.get("consumer_ready") is True
        and effective_authoring_view.get("consumer_ready") is True
        and view_readiness_report.get("effective_views", {}).get("story_view", {}).get("status") == "ready"
        and view_readiness_report.get("effective_views", {}).get("progression_view", {}).get("status") == "ready"
        and view_readiness_report.get("effective_views", {}).get("authoring_view", {}).get("status") == "ready"
    )
    next_chapter_ready = next_chapter_skeleton_ready(project_root / f"chapters/{next_chapter}")
    current_stage_ready = (
        canonical_stage_id(str(current_stage.get("stage_id", ""))) == "chapter_planning"
        and str(current_stage.get("status", "")) == "ready"
        and str(progress.get("last_completed_chapter", "")) == chapter_id
    )
    story_setup_workflow_advanced = current_stage_ready and not bool(current_stage.get("pending_user_confirmation"))

    if not base_views_ready:
        issues.append("workflow/freshness_report.json 中 base_views 仍未全部 ready。")
    if not effective_views_ready:
        issues.append("workflow/freshness_report.json 中 effective_views 仍未全部 ready。")
    if not story_setup_assets_ready:
        issues.append("story setup source assets 或 manifest 尚未进入 ready。")
    if not authoring_setup_assets_ready:
        issues.append("authoring setup source assets 或 manifest 尚未进入 ready。")
    if not story_setup_bridge_ready:
        issues.append("story setup bridge build report 或 published/view_freshness 尚未 ready。")
    if not story_setup_readiness_ready:
        issues.append("story setup view_readiness/capability_status 尚未 ready。")
    if not story_setup_consumers_ready:
        issues.append("story setup effective story/progression view 尚未进入 consumer-ready。")
    if not runtime_conflict_clear:
        issues.append(f"workflow/runtime_conflict_report.json.status={runtime_conflict_report.get('status')}")
    if not apply_ready:
        issues.append(f"runtime_facts/apply_reports/{chapter_id}.json.status={apply_report.get('status')}")
    if not manifest_ready:
        issues.append(f"runtime_facts/runtime_fact_manifest.json.status={runtime_manifest.get('status')}")
    if not next_chapter_ready:
        issues.append(f"{next_chapter} 自动骨架不完整。")
    if not current_stage_ready:
        issues.append(
            f"workflow/current_stage.json 未指向 {next_chapter} / chapter_planning。"
        )

    checks = {
        "source_assets_ready": not source_missing,
        "story_setup_assets_ready": story_setup_assets_ready,
        "authoring_setup_assets_ready": authoring_setup_assets_ready,
        "story_setup_bridge_ready": story_setup_bridge_ready,
        "story_setup_readiness_ready": story_setup_readiness_ready,
        "story_setup_consumers_ready": story_setup_consumers_ready,
        "story_setup_workflow_advanced": story_setup_workflow_advanced,
        "published_views_ready": not published_missing,
        "compiled_pack_ready": not compiled_missing,
        "runtime_fact_chain_ready": not runtime_missing and apply_ready and manifest_ready,
        "workflow_reports_ready": not workflow_missing,
        "base_views_ready": base_views_ready,
        "effective_views_ready": effective_views_ready,
        "evidence_ready": evidence_ready,
        "runtime_conflict_clear": runtime_conflict_clear,
        "next_chapter_ready": next_chapter_ready,
        "current_stage_ready": current_stage_ready,
    }
    return {
        "passed": not issues,
        "checks": checks,
        "statuses": {
            "story_setup_manifest_status": story_setup_manifest.get("status", "missing"),
            "view_build_report_status": view_build_report.get("status", "missing"),
            "view_readiness_status": view_readiness_report.get("overall_status", "missing"),
            "capability_story_setup_ready": capability_status.get("stages", {}).get("story_setup", {}).get("ready", False),
            "capability_chapter_planning_ready": capability_status.get("stages", {}).get("chapter_planning", {}).get("ready", False),
            "effective_story_view_consumer_ready": effective_story_view.get("consumer_ready", False),
            "effective_progression_view_consumer_ready": effective_progression_view.get("consumer_ready", False),
            "effective_authoring_view_consumer_ready": effective_authoring_view.get("consumer_ready", False),
            "freshness_overall_status": freshness_report.get("overall_status", "missing"),
            "evidence_status": evidence_report.get("status", "missing"),
            "evidence_report_chapter_id": evidence_report.get("chapter_id", ""),
            "runtime_conflict_status": runtime_conflict_report.get("status", "missing"),
            "apply_report_status": apply_report.get("status", "missing"),
            "runtime_manifest_status": runtime_manifest.get("status", "missing"),
            "current_stage_id": current_stage.get("stage_id", ""),
            "current_stage_pending_confirmation": current_stage.get("pending_user_confirmation", False),
            "last_completed_chapter": progress.get("last_completed_chapter", ""),
            "next_chapter_id": next_chapter,
        },
        "issues": issues,
        "summary_zh": "v2 clean fixture 契约闭环已检查。" if not issues else "v2 clean fixture 契约闭环存在缺口。",
    }


def write_legacy_mainflow_archive(output_root: Path) -> Path:
    path = output_root / "legacy_mainflow_archive.md"
    lines = [
        "# Legacy Mainflow Archive",
        "",
        "## Current v2 primary path",
    ]
    for command in PRIMARY_V200_COMMANDS:
        lines.append(f"- {command}")
    lines.extend(["", "## Legacy runners"]) 
    for item in LEGACY_RUNNER_FILES:
        lines.append(f"- {item}")
    lines.extend(["", "## Legacy test outputs"]) 
    for item in LEGACY_TEST_DIRS:
        lines.append(f"- {item}")
    lines.extend(["", "## Historical probe projects"]) 
    for item in LEGACY_PROJECT_DIRS:
        lines.append(f"- {item}")
    lines.extend(
        [
            "",
            "## Active clean fixture",
            f"- projects/{FIXTURE_PROJECT_ID}",
            "- test/v2.0.0-test",
        ]
    )
    write_text(path, "\n".join(lines) + "\n")
    return path


def _run_step(
    step_name: str,
    func: StepFunc,
    step_results: list[dict[str, Any]],
    issues: list[dict[str, Any]],
) -> dict[str, Any]:
    started = time.perf_counter()
    try:
        result = func()
        duration_ms = round((time.perf_counter() - started) * 1000, 2)
        payload = {"step": step_name, "status": "passed", "duration_ms": duration_ms, **result}
        step_results.append(payload)
        return payload
    except Exception as exc:
        duration_ms = round((time.perf_counter() - started) * 1000, 2)
        payload = {
            "step": step_name,
            "status": "failed",
            "duration_ms": duration_ms,
            "error": str(exc),
        }
        step_results.append(payload)
        issues.append(
            {
                "type": "runtime_exception",
                "stage": step_name,
                "severity": "high",
                "message": str(exc),
            }
        )
        return payload


def _should_stop_for_step(
    step_name: str,
    step_result: dict[str, Any],
    issues: list[dict[str, Any]],
) -> bool:
    if step_result["status"] == "failed":
        return True
    missing_requirements = step_result.get("missing_requirements", [])
    if step_name.startswith("prereq_") and missing_requirements:
        issues.append(
            {
                "type": "stage_prerequisite_missing",
                "stage": step_name,
                "severity": "high",
                "message": step_result.get("summary", "阶段前置检查未通过。"),
                "details": missing_requirements,
            }
        )
        return True
    return False


def _clean_step_payload(step_payload: dict[str, Any]) -> dict[str, Any]:
    return {
        key: value
        for key, value in step_payload.items()
        if key not in {"step", "status", "duration_ms"}
    }


def _seed_reference(project_root: Path) -> None:
    target = project_root / "references/raw/天启预报.txt"
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(REFERENCE_FILE, target)


def _write_reference_info(project_root: Path, output_root: Path) -> dict[str, Any]:
    text = read_text(REFERENCE_FILE)
    payload = {
        "source_path": str(REFERENCE_FILE),
        "file_name": REFERENCE_FILE.name,
        "size_bytes": REFERENCE_FILE.stat().st_size,
        "char_count": count_cjk_characters(text),
        "head_excerpt": text[:180],
    }
    write_json(output_root / "reference_info.json", payload)
    write_json(project_root / "logs/reference_info.json", payload)
    return payload


def _collect_claude_code_issues(claude_audit: dict[str, Any]) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    if claude_audit.get("passed", False):
        return issues
    for item in claude_audit.get("issues", []):
        issues.append(
            {
                "type": item.get("type", "claude_code_audit"),
                "stage": "claude_code_setup",
                "severity": item.get("severity", "medium"),
                "message": item.get("message", "Claude Code 配置审计未通过。"),
                "details": item.get("details"),
            }
        )
    return issues


def _write_runtime_reports(
    output_root: Path,
    step_results: list[dict[str, Any]],
    issues: list[dict[str, Any]],
    payload: dict[str, Any],
) -> None:
    write_text(output_root / "execution_log.md", _render_execution_log(step_results))
    write_text(output_root / "runtime_issues.md", _render_issues(issues))
    if payload:
        write_json(output_root / "chain_results.json", payload)


def _render_execution_log(step_results: list[dict[str, Any]]) -> str:
    lines = ["# Execution Log", ""]
    for item in step_results:
        line = f"- {item['step']}: {item['status']} ({item.get('duration_ms', 0)} ms)"
        if item.get("summary"):
            line += f" | {item['summary']}"
        if item.get("error"):
            line += f" | error: {item['error']}"
        lines.append(line)
    lines.append("")
    return "\n".join(lines)


def _render_issues(issues: list[dict[str, Any]]) -> str:
    lines = ["# Runtime Issues", ""]
    if not issues:
        lines.append("- No runtime issues detected.")
        lines.append("")
        return "\n".join(lines)
    for issue in issues:
        line = f"- [{issue.get('severity', 'medium')}] {issue.get('stage', 'unknown')}: {issue.get('message', '')}"
        lines.append(line)
        if issue.get("details"):
            lines.append(f"  details: {issue['details']}")
    lines.append("")
    return "\n".join(lines)


def _render_claude_code_audit(claude_audit: dict[str, Any]) -> str:
    lines = ["# Claude Code Audit", ""]
    lines.append(f"- Result: {'passed' if claude_audit.get('passed') else 'failed'}")
    lines.append(f"- Summary: {claude_audit.get('summary', 'n/a')}")
    lines.append("")
    lines.append("## Checks")
    for item in claude_audit.get("checks", []):
        lines.append(f"- [{'x' if item.get('passed') else ' '}] {item.get('id')}: {item.get('description')}")
    lines.append("")
    lines.append("## Issues")
    if claude_audit.get("issues"):
        for issue in claude_audit["issues"]:
            lines.append(f"- [{issue.get('severity', 'medium')}] {issue.get('message', 'unnamed issue')}")
    else:
        lines.append("- No issues.")
    lines.append("")
    return "\n".join(lines)


def _remove_project_if_exists(project_id: str, *, strict: bool = True) -> bool:
    project_root = get_project_root(project_id)
    if project_root.exists():
        try:
            _rmtree(project_root)
        except PermissionError:
            try:
                project_root.rename(_stale_output_root(project_root))
            except PermissionError:
                if strict:
                    raise
                return False
    return True


def _rmtree(root: Path) -> None:
    try:
        shutil.rmtree(root, onexc=_make_writable_and_retry)
    except TypeError:
        shutil.rmtree(root, onerror=_make_writable_and_retry_legacy)


def _make_writable_and_retry_legacy(function: Callable[[str], None], path: str, excinfo: Any) -> None:
    exc = excinfo[1] if isinstance(excinfo, tuple) and len(excinfo) > 1 else excinfo
    _make_writable_and_retry(function, path, exc)


def _missing_paths(paths: dict[str, Path]) -> list[str]:
    return [name for name, path in paths.items() if not path.exists()]


def _all_status_ready(entries: dict[str, Any]) -> bool:
    if not entries:
        return False
    for payload in entries.values():
        if not isinstance(payload, dict):
            return False
        if str(payload.get("status", "missing")) != "ready":
            return False
    return True
