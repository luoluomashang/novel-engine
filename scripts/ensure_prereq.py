from __future__ import annotations

from pathlib import Path
from typing import Callable

from scripts.common import (
    canonical_stage_id,
    directory_has_files,
    get_project_root,
    is_non_empty_text,
    json_has_keys,
    json_has_values,
    read_json,
    stage_is_after,
    stage_name,
    workflow_pending_confirmation,
)
from scripts.control_plane_reports import refresh_control_plane_reports

Check = Callable[[Path, str], bool]


def ensure_prerequisites(
    project_id: str,
    stage_id: str,
    chapter_id: str = "ch001",
) -> dict[str, object]:
    project_root = get_project_root(project_id)
    if not project_root.exists():
        raise FileNotFoundError(f"项目不存在: {project_root}")

    canonical_stage = canonical_stage_id(stage_id)
    stage_rules = _stage_rules(chapter_id)
    if canonical_stage not in stage_rules:
        available = ", ".join(sorted(stage_rules))
        raise ValueError(f"未知 stage_id: {stage_id}。可用值: {available}")

    missing_requirements: list[str] = []
    control_plane_reports = refresh_control_plane_reports(project_root, chapter_id)
    pending_confirmation = workflow_pending_confirmation(project_root)
    if (
        pending_confirmation["pending"]
        and pending_confirmation["stage_id"]
        and canonical_stage != pending_confirmation["stage_id"]
        and stage_is_after(canonical_stage, pending_confirmation["stage_id"])
    ):
        missing_requirements.append(
            f"workflow/current_stage.json - 阶段“{pending_confirmation['stage_name']}”结果尚待用户确认。"
        )
    for relative_path, check, description in stage_rules[canonical_stage]:
        target_path = project_root / relative_path
        if not check(target_path, chapter_id):
            missing_requirements.append(f"{relative_path} - {description}")

    summary = (
        f"阶段“{stage_name(canonical_stage)}”前置检查通过。"
        if not missing_requirements
        else f"阶段“{stage_name(canonical_stage)}”前置不完整，还缺 {len(missing_requirements)} 项。"
    )
    if canonical_stage == "full_draft" and any("trial_report.json" in item for item in missing_requirements):
        summary = "阶段“生成正文”前置不完整：trial 报告未通过，当前应先回到“规划回修”。"

    return {
        "project_id": project_id,
        "stage_id": canonical_stage,
        "requested_stage_id": stage_id,
        "stage_name": stage_name(canonical_stage),
        "chapter_id": chapter_id,
        "missing_requirements": missing_requirements,
        "control_plane_reports": {
            "freshness_status": control_plane_reports["freshness"]["overall_status"],
            "evidence_status": control_plane_reports["evidence_completeness"]["status"],
            "runtime_conflict_status": control_plane_reports["runtime_conflict"]["status"],
        },
        "summary": summary,
    }


def _stage_rules(chapter_id: str) -> dict[str, list[tuple[str, Check, str]]]:
    chapter_dir = f"chapters/{chapter_id}"
    return {
        "reference_analysis": [
            (
                "references/raw",
                _directory_has_reference_files,
                "需要先导入至少一部参考作品。",
            ),
        ],
        "dna_build": [
            (
                "source_assets/reference_analysis/reference_manifest.json",
                _reference_manifest_ready,
                "需要先完成 reference manifest 落盘。",
            ),
            (
                "source_assets/reference_analysis/reference_summary.json",
                _reference_summary_ready,
                "需要先完成 reference summary 落盘。",
            ),
        ],
        "story_setup": [],
        "authoring_setup": [
            (
                "source_assets/authoring_setup/authoring_setup_manifest.json",
                _json_exists,
                "需要先存在 authoring_setup_manifest.json。",
            ),
        ],
        "chapter_planning": [
            (
                "published/effective_views/story_view.json",
                _effective_story_view_ready,
                "需要先生成 effective story_view.json。",
            ),
            (
                "published/effective_views/progression_view.json",
                _effective_progression_view_ready,
                "需要先生成 effective progression_view.json。",
            ),
            (
                "published/effective_views/authoring_view.json",
                _effective_authoring_view_ready,
                "需要先生成 effective authoring_view.json。",
            ),
        ],
        "scene_planning": [
            (
                "published/effective_views/story_view.json",
                _effective_story_view_ready,
                "需要先生成 effective story_view.json。",
            ),
            (
                "published/effective_views/thread_view.json",
                _effective_thread_view_ready,
                "需要先生成 effective thread_view.json。",
            ),
            (
                "published/effective_views/character_view.json",
                _effective_character_view_ready,
                "需要先生成 effective character_view.json。",
            ),
            (
                "published/effective_views/world_view.json",
                _effective_world_view_ready,
                "需要先生成 effective world_view.json。",
            ),
            (
                "published/effective_views/authoring_view.json",
                _effective_authoring_view_ready,
                "需要先生成 effective authoring_view.json。",
            ),
            (
                f"{chapter_dir}/chapter_goal.json",
                _chapter_goal_ready,
                "需要先生成 chapter_goal.json。",
            ),
            (
                f"{chapter_dir}/chapter_outline.json",
                _chapter_outline_ready,
                "需要先生成 chapter_outline.json。",
            ),
        ],
        "context_compile": [
            (
                f"{chapter_dir}/scene_beats.json",
                _scene_beats_ready,
                "需要先生成 scene_beats.json。",
            ),
            (
                f"{chapter_dir}/context_permission_source.json",
                _context_permission_ready,
                "需要先生成 context_permission_source.json。",
            ),
        ],
        "trial_draft": [
            (
                f"published/compiled/chapters/{chapter_id}/context_pack.json",
                _compiled_context_ready,
                "需要先生成 context_pack.json。",
            ),
            (
                f"published/compiled/chapters/{chapter_id}/permission_pack.json",
                _compiled_permission_ready,
                "需要先生成 permission_pack.json。",
            ),
        ],
        "full_draft": [
            (
                f"{chapter_dir}/trial.md",
                _non_empty_text,
                "需要先完成试写并落盘。",
            ),
            (
                f"{chapter_dir}/trial_report.json",
                _trial_report_passed,
                "需要先通过 trial_report.json 的 gate；未通过时应先回到 plan revise。",
            ),
        ],
        "chapter_review": [
            (
                f"{chapter_dir}/draft.md",
                _non_empty_text,
                "需要先生成整章 draft.md。",
            ),
        ],
        "chunk_rewrite": [
            (
                f"{chapter_dir}/review_annotations.json",
                _review_annotations_ready,
                "需要先生成 review_annotations.json。",
            ),
            (
                f"{chapter_dir}/rewrite_plan.json",
                _rewrite_plan_ready,
                "需要先生成 rewrite_plan.json。",
            ),
        ],
        "chapter_finalize": [
            (
                f"{chapter_dir}/draft.md",
                _non_empty_text,
                "需要先有可定稿的 draft.md。",
            ),
        ],
        "canon_update": [
            (
                f"{chapter_dir}/final.md",
                _non_empty_text,
                "需要先生成 final.md。",
            ),
            (
                f"runtime_facts/chapter_deltas/{chapter_id}.json",
                _chapter_delta_ready,
                "需要先生成 runtime_facts/chapter_deltas/<chapter_id>.json。",
            ),
            (
                f"runtime_facts/view_change_evidence/{chapter_id}.json",
                _view_change_evidence_ready,
                "需要先生成 runtime_facts/view_change_evidence/<chapter_id>.json。",
            ),
        ],
    }


def _directory_has_reference_files(path: Path, _: str) -> bool:
    return directory_has_files(path)


def _non_empty_text(path: Path, _: str) -> bool:
    return is_non_empty_text(path)


def _json_exists(path: Path, _: str) -> bool:
    return path.exists()


def _has_style_dna(path: Path, _: str) -> bool:
    return json_has_values(path, ["summary_zh", "prompt_constraint_bundle"])


def _reference_manifest_ready(path: Path, _: str) -> bool:
    return json_has_values(path, ["asset_bundle_id", "generated_at", "producer_stage", "status"])


def _reference_summary_ready(path: Path, _: str) -> bool:
    return json_has_keys(path, ["reference_count", "generated_at", "references", "structured_field_coverage"])


def _dna_manifest_ready(path: Path, _: str) -> bool:
    return json_has_values(path, ["asset_bundle_id", "generated_at", "producer_stage", "status"])


def _story_ready(path: Path, _: str) -> bool:
    return json_has_values(
        path,
        [
            "title_working",
            "genre",
            "one_line_hook",
            "main_drive",
            "platform_promise",
            "reader_payoff_cycle",
            "long_arc_mystery",
            "power_growth_track",
            "relationship_mainline",
            "world_rule_pressure",
            "consumer_routes",
        ],
    )


def _arc_ready(path: Path, _: str) -> bool:
    return json_has_values(path, ["current_arc", "arc_goal"])


def _effective_story_view_ready(path: Path, _: str) -> bool:
    if not path.exists():
        return False
    payload = read_json(path)
    story_core = payload.get("story_core", {}) if isinstance(payload.get("story_core"), dict) else {}
    required_keys = [
        "one_line_hook",
        "main_drive",
        "platform_promise",
        "reader_payoff_cycle",
        "long_arc_mystery",
        "relationship_mainline",
        "forbidden_drift",
        "reader_emotion_target",
        "consumer_routes",
    ]
    return bool(
        payload.get("view_id")
        and payload.get("layer")
        and all(key in story_core for key in required_keys)
    )


def _effective_progression_view_ready(path: Path, _: str) -> bool:
    if not path.exists():
        return False
    payload = read_json(path)
    progression = payload.get("progression", {}) if isinstance(payload.get("progression"), dict) else {}
    return bool(
        payload.get("view_id")
        and payload.get("layer")
        and progression.get("current_arc")
        and progression.get("arc_goal")
        and "progression_baseline" in progression
        and isinstance(payload.get("payoff_windows"), list)
    )


def _effective_thread_view_ready(path: Path, _: str) -> bool:
    return json_has_values(path, ["view_id", "layer", "threads", "open_hooks", "foreshadows", "payoff_windows"])


def _effective_character_view_ready(path: Path, _: str) -> bool:
    return json_has_values(path, ["view_id", "layer", "characters"])


def _effective_world_view_ready(path: Path, _: str) -> bool:
    return json_has_values(path, ["view_id", "layer", "entries"])


def _effective_authoring_view_ready(path: Path, _: str) -> bool:
    return json_has_keys(
        path,
        [
            "view_id",
            "layer",
            "project_playbook",
            "input_policy",
            "output_policy",
            "failure_mode_policy",
            "planning_branch_modes",
        ],
    )


def _view_change_evidence_ready(path: Path, _: str) -> bool:
    return json_has_keys(path, ["chapter_id", "evidence", "status"])


def _chapter_goal_ready(path: Path, _: str) -> bool:
    return json_has_values(
        path,
        [
            "chapter_id",
            "chapter_role",
            "chapter_function",
            "plot_progress",
            "relationship_progress",
            "information_release",
            "reader_hook_target",
            "ending_question",
            "must_achieve",
            "forbidden",
            "target_reader_effect",
            "story_promise_inputs",
            "summary",
        ],
    )


def _chapter_outline_ready(path: Path, _: str) -> bool:
    return json_has_values(path, ["chapter_id", "outline", "contract_validation", "summary"])


def _scene_beats_ready(path: Path, _: str) -> bool:
    return json_has_values(
        path,
        [
            "chapter_id",
            "beats",
            "coverage_validation",
            "draft_consumption_map",
            "story_promise_inputs",
            "summary",
        ],
    )


def _context_permission_ready(path: Path, _: str) -> bool:
    return json_has_keys(
        path,
        [
            "chapter_id",
            "max_reveal_level",
            "thread_permissions",
            "character_knowledge_limits",
            "forbidden_topics",
        ],
    )


def _compiled_context_ready(path: Path, _: str) -> bool:
    if not json_has_keys(path, ["status", "summary", "chapter_id"]):
        return False
    return True


def _compiled_permission_ready(path: Path, _: str) -> bool:
    return json_has_keys(path, ["chapter_id", "thread_permissions", "status"])


def _review_annotations_ready(path: Path, _: str) -> bool:
    return json_has_keys(path, ["chapter_id", "chunks"])


def _rewrite_plan_ready(path: Path, _: str) -> bool:
    return json_has_values(path, ["chapter_id", "tasks"])


def _chapter_delta_ready(path: Path, _: str) -> bool:
    return json_has_values(path, ["chapter_id", "summary_for_next_chapter"])


def _trial_report_passed(path: Path, _: str) -> bool:
    if not path.exists():
        return False
    data = read_json(path)
    return bool(data.get("passed"))

