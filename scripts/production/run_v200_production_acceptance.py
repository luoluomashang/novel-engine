from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

from scripts.analyze_reference import analyze_reference
from scripts.audit_claude_code_setup import audit_claude_code_setup
from scripts.build_dna import build_dna
from scripts.build_permission_pack import build_permission_pack
from scripts.build_rewrite_plan import build_rewrite_plan
from scripts.bootstrap_project import bootstrap_project
from scripts.chapter_room import chapter_room, confirm_chapter_room
from scripts.common import ENGINE_ROOT, current_timestamp, ensure_directory, get_project_root, next_chapter_id, read_json_if_exists, write_json, write_text
from scripts.compile_context import compile_context
from scripts.draft_chapter import draft_chapter
from scripts.ensure_prereq import ensure_prerequisites
from scripts.export_prompt_pack import export_prompt_pack
from scripts.finalize_chapter import finalize_chapter
from scripts.fix_local_continuity import fix_local_continuity
from scripts.prompt_trace import PromptTraceRecorder
from scripts.regression.v200_support import (
    REFERENCE_FILE,
    _clean_step_payload,
    _collect_claude_code_issues,
    _remove_project_if_exists,
    _render_claude_code_audit,
    _run_step,
    _seed_reference,
    _should_stop_for_step,
    _write_reference_info,
    build_v2_contract_report,
)
from scripts.retrieve_assets import retrieve_assets
from scripts.review_chapter import review_chapter
from scripts.rewrite_chunk import rewrite_chunk
from scripts.scene_room import confirm_scene_room, scene_room
from scripts.story_room import confirm_story_room, story_room
from scripts.update_canon import update_canon
from scripts.validate_ai_style import validate_ai_style
from scripts.validate_consistency import validate_consistency
from scripts.validate_spoiler import validate_spoiler
from scripts.validate_stage_schemas import validate_stage_schemas

PYTHON_COMMAND = (ENGINE_ROOT.parent / ".venv" / "Scripts" / "python.exe").as_posix()
DEFAULT_PROJECT_ID = "v200_prod_first_acceptance"
DEFAULT_CHAPTER_COUNT = 3
DEFAULT_TITLE = "灰境回声"
DEFAULT_GENRE = "都市异常冒险"
DEFAULT_PLATFORM_TARGET = "番茄男频"
DEFAULT_HOOK = "一枚戒指让主角第一次听见异常世界在现实里开口。"
DEFAULT_MAIN_DRIVE = "主角被迫踏入现境之外的危险秩序，在求生中逼近更大的灾厄真相。"
StepFunc = Callable[[], dict[str, Any]]


def run_v200_production_acceptance(
    project_id: str = DEFAULT_PROJECT_ID,
    chapter_count: int = DEFAULT_CHAPTER_COUNT,
    reset_project: bool = True,
) -> dict[str, Any]:
    if chapter_count < 1:
        raise ValueError("chapter_count 至少为 1。")

    if reset_project:
        _remove_project_if_exists(project_id)

    setup_step_results: list[dict[str, Any]] = []
    setup_issues: list[dict[str, Any]] = []
    setup_inputs = {
        "project_id": project_id,
        "title": DEFAULT_TITLE,
        "genre": DEFAULT_GENRE,
        "platform_target": DEFAULT_PLATFORM_TARGET,
        "one_line_hook": DEFAULT_HOOK,
    }
    bootstrap_step = _run_step(
        "bootstrap",
        lambda: bootstrap_project(
            project_id=project_id,
            title=DEFAULT_TITLE,
            genre=DEFAULT_GENRE,
            platform_target=DEFAULT_PLATFORM_TARGET,
            one_line_hook=DEFAULT_HOOK,
        ),
        setup_step_results,
        setup_issues,
    )
    bootstrap_step["command"] = _cli_command(
        [
            "bootstrap",
            project_id,
            "--title",
            DEFAULT_TITLE,
            "--genre",
            DEFAULT_GENRE,
            "--platform-target",
            DEFAULT_PLATFORM_TARGET,
            "--hook",
            DEFAULT_HOOK,
        ]
    )
    if bootstrap_step["status"] == "failed":
        return {
            "passed": False,
            "summary": "生产验收启动失败，bootstrap 未通过。",
            "report_file": "",
        }

    project_root = get_project_root(project_id)
    output_root = project_root / "logs" / "production_acceptance"
    ensure_directory(output_root)

    setup_recorder = PromptTraceRecorder(
        project_id,
        project_root,
        output_root / "setup",
        REFERENCE_FILE,
    )
    setup_required_steps: list[str] = []
    setup_recorder.record("bootstrap", setup_inputs, bootstrap_step)
    setup_required_steps.append("bootstrap")

    reference_step = _record_step(
        "import_reference",
        (
            f"Copy-Item {json.dumps(str(REFERENCE_FILE), ensure_ascii=False)} "
            f"{json.dumps(str(project_root / f'references/raw/{REFERENCE_FILE.name}'), ensure_ascii=False)}"
        ),
        lambda: _import_reference(project_root, output_root),
        setup_step_results,
        setup_issues,
        setup_recorder,
        setup_required_steps,
        {
            "reference_file": str(REFERENCE_FILE),
            "target_path": f"projects/{project_id}/references/raw/{REFERENCE_FILE.name}",
        },
    )
    if reference_step["status"] == "failed":
        setup_manifest = setup_recorder.finalize(setup_required_steps)
        payload = _failed_bootstrap_payload(project_id, project_root, output_root, setup_step_results, setup_issues, setup_manifest)
        _write_reports(output_root, payload)
        return _result_summary(payload)

    setup_steps: list[tuple[str, list[str], StepFunc, dict[str, Any]]] = [
        (
            "prereq_reference_analysis",
            ["ensure-prereq", project_id, "reference_analysis"],
            lambda: ensure_prerequisites(project_id, "reference_analysis"),
            {"stage_id": "reference_analysis", "chapter_id": "ch001"},
        ),
        (
            "analyze_reference",
            ["analyze-reference", project_id],
            lambda: analyze_reference(project_id),
            {},
        ),
        (
            "prereq_dna_build",
            ["ensure-prereq", project_id, "dna_build"],
            lambda: ensure_prerequisites(project_id, "dna_build"),
            {"stage_id": "dna_build", "chapter_id": "ch001"},
        ),
        (
            "build_dna",
            ["build-dna", project_id],
            lambda: build_dna(project_id),
            {},
        ),
        (
            "prereq_story_setup",
            ["ensure-prereq", project_id, "story_setup"],
            lambda: ensure_prerequisites(project_id, "story_setup"),
            {"stage_id": "story_setup", "chapter_id": "ch001"},
        ),
        (
            "story_room",
            [
                "story-room",
                project_id,
                "--title",
                DEFAULT_TITLE,
                "--genre",
                DEFAULT_GENRE,
                "--platform-target",
                DEFAULT_PLATFORM_TARGET,
                "--hook",
                DEFAULT_HOOK,
                "--main-drive",
                DEFAULT_MAIN_DRIVE,
            ],
            lambda: story_room(
                project_id,
                title=DEFAULT_TITLE,
                genre=DEFAULT_GENRE,
                platform_target=DEFAULT_PLATFORM_TARGET,
                one_line_hook=DEFAULT_HOOK,
                main_drive=DEFAULT_MAIN_DRIVE,
            ),
            {
                "title": DEFAULT_TITLE,
                "genre": DEFAULT_GENRE,
                "platform_target": DEFAULT_PLATFORM_TARGET,
                "one_line_hook": DEFAULT_HOOK,
                "main_drive": DEFAULT_MAIN_DRIVE,
            },
        ),
        (
            "confirm_story_setup",
            ["confirm-stage", project_id, "story_setup"],
            lambda: confirm_story_room(project_id),
            {"stage_id": "story_setup"},
        ),
    ]

    setup_blocked = False
    for step_name, cli_args, func, runtime_inputs in setup_steps:
        step_result = _record_step(
            step_name,
            cli_args,
            func,
            setup_step_results,
            setup_issues,
            setup_recorder,
            setup_required_steps,
            runtime_inputs,
        )
        if step_name == "confirm_story_setup" and step_result["status"] == "passed":
            _record_observation(
                "story_setup_bridge_rebuild",
                setup_recorder,
                setup_required_steps,
                _story_setup_bridge_runtime_inputs(project_root),
                _story_setup_bridge_rebuild_state(project_root),
            )
            _record_observation(
                "story_setup_readiness",
                setup_recorder,
                setup_required_steps,
                _story_setup_readiness_runtime_inputs(project_root),
                _story_setup_readiness_state(project_root),
            )
        if _should_stop_for_step(step_name, step_result, setup_issues):
            setup_blocked = True
            break

    setup_manifest = setup_recorder.finalize(setup_required_steps)
    if setup_blocked:
        payload = _failed_bootstrap_payload(project_id, project_root, output_root, setup_step_results, setup_issues, setup_manifest)
        _write_reports(output_root, payload)
        return _result_summary(payload)

    chapter_ids = [f"ch{index:03d}" for index in range(1, chapter_count + 1)]
    chapter_results: list[dict[str, Any]] = []
    all_issues = list(setup_issues)
    chain_blocked = False

    for chapter_id in chapter_ids:
        chapter_result = _run_chapter(project_id, project_root, output_root / "chapters" / chapter_id, chapter_id)
        chapter_results.append(chapter_result)
        all_issues.extend(chapter_result.get("issues", []))
        if not chapter_result.get("passed", False):
            chain_blocked = True
            break

    final_checks_results: list[dict[str, Any]] = []
    final_checks_issues: list[dict[str, Any]] = []
    final_manifest: dict[str, Any] = {}
    claude_audit: dict[str, Any] = {}
    final_next_chapter_prereq: dict[str, Any] = {}
    if chapter_results:
        final_chapter_id = chapter_results[-1]["chapter_id"]
        next_chapter = next_chapter_id(final_chapter_id)
        final_recorder = PromptTraceRecorder(
            project_id,
            project_root,
            output_root / "final_checks",
            REFERENCE_FILE,
            chapter_id=next_chapter,
        )
        final_required_steps: list[str] = []
        next_prereq_step = _record_step(
            "prereq_scene_planning_next",
            ["ensure-prereq", project_id, "scene_planning", "--chapter-id", next_chapter],
            lambda: ensure_prerequisites(project_id, "scene_planning", next_chapter),
            final_checks_results,
            final_checks_issues,
            final_recorder,
            final_required_steps,
            {"stage_id": "scene_planning", "chapter_id": next_chapter},
        )
        final_next_chapter_prereq = _clean_step_payload(next_prereq_step)
        if next_prereq_step.get("missing_requirements"):
            final_checks_issues.append(
                {
                    "type": "next_chapter_prereq_incomplete",
                    "stage": f"{final_chapter_id}:prereq_scene_planning_next",
                    "severity": "high",
                    "message": f"{next_chapter} 的 scene_planning 前置仍不完整。",
                    "details": next_prereq_step.get("missing_requirements", []),
                }
            )

        audit_output = output_root / "claude_code_audit.json"
        audit_step = _record_step(
            "audit_claude_code_setup",
            ["audit-claude-code-setup", "--output-file", str(audit_output)],
            lambda: audit_claude_code_setup(audit_output),
            final_checks_results,
            final_checks_issues,
            final_recorder,
            final_required_steps,
            {},
        )
        claude_audit = _clean_step_payload(audit_step)
        write_text(output_root / "claude_code_audit.md", _render_claude_code_audit(claude_audit))
        final_checks_issues.extend(_collect_claude_code_issues(claude_audit))
        final_manifest = final_recorder.finalize(final_required_steps)
        all_issues.extend(final_checks_issues)

    passed = (
        not chain_blocked
        and all(item.get("passed", False) for item in chapter_results)
        and bool(chapter_results)
        and claude_audit.get("passed", False)
        and not final_next_chapter_prereq.get("missing_requirements")
    )
    payload = {
        "passed": passed,
        "project_id": project_id,
        "project_root": str(project_root),
        "benchmark_file": str(REFERENCE_FILE),
        "chapter_count": chapter_count,
        "generated_at": current_timestamp(),
        "output_root": str(output_root),
        "setup": {
            "passed": not setup_blocked,
            "step_results": setup_step_results,
            "issues": setup_issues,
            "prompt_trace": setup_manifest,
        },
        "chapters": chapter_results,
        "final_checks": {
            "step_results": final_checks_results,
            "issues": final_checks_issues,
            "prompt_trace": final_manifest,
        },
        "claude_audit": claude_audit,
        "next_chapter_prereq": final_next_chapter_prereq,
        "issues": all_issues,
        "artifacts": _artifact_list(output_root, chapter_results),
    }
    _write_reports(output_root, payload)
    return _result_summary(payload)


def _run_chapter(
    project_id: str,
    project_root: Path,
    output_root: Path,
    chapter_id: str,
) -> dict[str, Any]:
    ensure_directory(output_root)
    recorder = PromptTraceRecorder(project_id, project_root, output_root, REFERENCE_FILE, chapter_id=chapter_id)
    required_steps: list[str] = []
    step_results: list[dict[str, Any]] = []
    issues: list[dict[str, Any]] = []
    brief = _chapter_brief(chapter_id)
    beat_count = _beat_count(chapter_id)

    setup_steps: list[tuple[str, list[str], StepFunc, dict[str, Any]]] = [
        (
            "prereq_chapter_planning",
            ["ensure-prereq", project_id, "chapter_planning", "--chapter-id", chapter_id],
            lambda: ensure_prerequisites(project_id, "chapter_planning", chapter_id),
            {"stage_id": "chapter_planning", "chapter_id": chapter_id},
        ),
        (
            "chapter_room",
            ["chapter-room", project_id, "--chapter-id", chapter_id, "--brief", brief],
            lambda: chapter_room(project_id, chapter_id, brief=brief),
            {"chapter_id": chapter_id, "brief": brief},
        ),
        (
            "confirm_chapter_planning",
            ["confirm-stage", project_id, "chapter_planning", "--chapter-id", chapter_id],
            lambda: confirm_chapter_room(project_id, chapter_id),
            {"stage_id": "chapter_planning", "chapter_id": chapter_id},
        ),
        (
            "prereq_scene_planning",
            ["ensure-prereq", project_id, "scene_planning", "--chapter-id", chapter_id],
            lambda: ensure_prerequisites(project_id, "scene_planning", chapter_id),
            {"stage_id": "scene_planning", "chapter_id": chapter_id},
        ),
        (
            "scene_room",
            ["scene-room", project_id, "--chapter-id", chapter_id, "--beat-count", str(beat_count)],
            lambda: scene_room(project_id, chapter_id, beat_count=beat_count),
            {"chapter_id": chapter_id, "beat_count": beat_count},
        ),
        (
            "confirm_scene_planning",
            ["confirm-stage", project_id, "scene_planning", "--chapter-id", chapter_id],
            lambda: confirm_scene_room(project_id, chapter_id),
            {"stage_id": "scene_planning", "chapter_id": chapter_id},
        ),
        (
            "prereq_context_compile",
            ["ensure-prereq", project_id, "context_compile", "--chapter-id", chapter_id],
            lambda: ensure_prerequisites(project_id, "context_compile", chapter_id),
            {"stage_id": "context_compile", "chapter_id": chapter_id},
        ),
        (
            "build_permission_pack",
            ["build-permission-pack", project_id, "--chapter-id", chapter_id],
            lambda: build_permission_pack(project_id, chapter_id),
            {"chapter_id": chapter_id},
        ),
        (
            "retrieve_assets",
            ["retrieve-assets", project_id, "--chapter-id", chapter_id],
            lambda: retrieve_assets(project_id, chapter_id),
            {"chapter_id": chapter_id},
        ),
        (
            "compile_context",
            ["compile-context", project_id, "--chapter-id", chapter_id],
            lambda: compile_context(project_id, chapter_id),
            {"chapter_id": chapter_id},
        ),
        (
            "prereq_trial_draft",
            ["ensure-prereq", project_id, "trial_draft", "--chapter-id", chapter_id],
            lambda: ensure_prerequisites(project_id, "trial_draft", chapter_id),
            {"stage_id": "trial_draft", "chapter_id": chapter_id},
        ),
        (
            "export_prompt_pack_trial",
            ["export-prompt-pack", project_id, "--chapter-id", chapter_id, "--mode", "trial"],
            lambda: export_prompt_pack(project_id, chapter_id, "trial"),
            {"chapter_id": chapter_id, "mode": "trial"},
        ),
        (
            "draft_trial",
            ["draft-chapter", project_id, "--chapter-id", chapter_id, "--mode", "trial"],
            lambda: draft_chapter(project_id, chapter_id, "trial"),
            {"chapter_id": chapter_id, "mode": "trial"},
        ),
        (
            "prereq_full_draft",
            ["ensure-prereq", project_id, "full_draft", "--chapter-id", chapter_id],
            lambda: ensure_prerequisites(project_id, "full_draft", chapter_id),
            {"stage_id": "full_draft", "chapter_id": chapter_id},
        ),
        (
            "export_prompt_pack_full",
            ["export-prompt-pack", project_id, "--chapter-id", chapter_id, "--mode", "full"],
            lambda: export_prompt_pack(project_id, chapter_id, "full"),
            {"chapter_id": chapter_id, "mode": "full"},
        ),
        (
            "draft_full",
            ["draft-chapter", project_id, "--chapter-id", chapter_id, "--mode", "full"],
            lambda: draft_chapter(project_id, chapter_id, "full"),
            {"chapter_id": chapter_id, "mode": "full"},
        ),
        (
            "prereq_chapter_review",
            ["ensure-prereq", project_id, "chapter_review", "--chapter-id", chapter_id],
            lambda: ensure_prerequisites(project_id, "chapter_review", chapter_id),
            {"stage_id": "chapter_review", "chapter_id": chapter_id},
        ),
    ]

    chapter_blocked = False
    for step_name, cli_args, func, runtime_inputs in setup_steps:
        step_result = _record_step(
            step_name,
            cli_args,
            func,
            step_results,
            issues,
            recorder,
            required_steps,
            runtime_inputs,
        )
        if _should_stop_for_step(step_name, step_result, issues):
            chapter_blocked = True
            break

    validator_results: dict[str, dict[str, Any]] = {}
    final_review: dict[str, Any] = {}
    review_recovered_by_rewrite = False
    if not chapter_blocked:
        validator_results = _run_actual_validators(
            project_id,
            chapter_id,
            step_results,
            issues,
            recorder,
            required_steps,
        )
        review_before_rewrite = _record_step(
            "review_before_rewrite",
            ["review-chapter", project_id, "--chapter-id", chapter_id],
            lambda: review_chapter(project_id, chapter_id),
            step_results,
            issues,
            recorder,
            required_steps,
            {"chapter_id": chapter_id},
        )
        if review_before_rewrite["status"] == "failed":
            chapter_blocked = True
        elif not review_before_rewrite.get("passed", False):
            issues.append(
                {
                    "type": "review_required_rewrite",
                    "stage": f"{chapter_id}:review_before_rewrite",
                    "severity": "medium",
                    "message": f"{chapter_id} 初稿审阅未通过，已转入定向重写。",
                    "details": review_before_rewrite.get("issues", []),
                }
            )
            rewrite_steps: list[tuple[str, list[str], StepFunc, dict[str, Any]]] = [
                (
                    "build_rewrite_plan",
                    ["build-rewrite-plan", project_id, "--chapter-id", chapter_id, "--mode", "auto"],
                    lambda: build_rewrite_plan(project_id, chapter_id, mode="auto"),
                    {"chapter_id": chapter_id, "mode": "auto"},
                ),
                (
                    "rewrite_chunk",
                    ["rewrite-chunk", project_id, "--chapter-id", chapter_id],
                    lambda: rewrite_chunk(project_id, chapter_id),
                    {"chapter_id": chapter_id},
                ),
                (
                    "fix_local_continuity",
                    ["fix-local-continuity", project_id, "--chapter-id", chapter_id],
                    lambda: fix_local_continuity(project_id, chapter_id),
                    {"chapter_id": chapter_id},
                ),
            ]
            for step_name, cli_args, func, runtime_inputs in rewrite_steps:
                step_result = _record_step(
                    step_name,
                    cli_args,
                    func,
                    step_results,
                    issues,
                    recorder,
                    required_steps,
                    runtime_inputs,
                )
                if step_result["status"] == "failed":
                    chapter_blocked = True
                    break
            if not chapter_blocked:
                validator_results = _run_actual_validators(
                    project_id,
                    chapter_id,
                    step_results,
                    issues,
                    recorder,
                    required_steps,
                    suffix="after_rewrite",
                )
                final_review = _record_step(
                    "review_after_rewrite",
                    ["review-chapter", project_id, "--chapter-id", chapter_id],
                    lambda: review_chapter(project_id, chapter_id),
                    step_results,
                    issues,
                    recorder,
                    required_steps,
                    {"chapter_id": chapter_id},
                )
                review_recovered_by_rewrite = bool(final_review.get("passed", False))
                if not final_review.get("passed", False):
                    issues.append(
                        {
                            "type": "review_gate_failed",
                            "stage": f"{chapter_id}:review_after_rewrite",
                            "severity": "high",
                            "message": f"{chapter_id} 在重写后仍未通过审阅。",
                            "details": final_review.get("issues", []),
                        }
                    )
                    chapter_blocked = True
            else:
                final_review = review_before_rewrite
        else:
            final_review = review_before_rewrite

    finalize_steps: list[tuple[str, list[str], StepFunc, dict[str, Any]]] = []
    if not chapter_blocked:
        finalize_steps = [
            (
                "prereq_chapter_finalize",
                ["ensure-prereq", project_id, "chapter_finalize", "--chapter-id", chapter_id],
                lambda: ensure_prerequisites(project_id, "chapter_finalize", chapter_id),
                {"stage_id": "chapter_finalize", "chapter_id": chapter_id},
            ),
            (
                "finalize_chapter",
                ["finalize-chapter", project_id, "--chapter-id", chapter_id],
                lambda: finalize_chapter(project_id, chapter_id),
                {"chapter_id": chapter_id},
            ),
            (
                "prereq_canon_update",
                ["ensure-prereq", project_id, "canon_update", "--chapter-id", chapter_id],
                lambda: ensure_prerequisites(project_id, "canon_update", chapter_id),
                {"stage_id": "canon_update", "chapter_id": chapter_id},
            ),
            (
                "update_canon",
                ["update-canon", project_id, "--chapter-id", chapter_id],
                lambda: update_canon(project_id, chapter_id),
                {"chapter_id": chapter_id},
            ),
        ]
        for step_name, cli_args, func, runtime_inputs in finalize_steps:
            step_result = _record_step(
                step_name,
                cli_args,
                func,
                step_results,
                issues,
                recorder,
                required_steps,
                runtime_inputs,
            )
            if _should_stop_for_step(step_name, step_result, issues):
                chapter_blocked = True
                break

    schema_output = output_root / "schema_validation.json"
    schema_step = _record_step(
        "validate_stage_schemas",
        ["validate-stage-schemas", project_id, "--chapter-id", chapter_id, "--output-file", str(schema_output)],
        lambda: validate_stage_schemas(project_id, chapter_id, str(schema_output)),
        step_results,
        issues,
        recorder,
        required_steps,
        {"chapter_id": chapter_id},
    )
    schema_validation = _clean_step_payload(schema_step)

    next_chapter = next_chapter_id(chapter_id)
    next_prereq_step = _record_step(
        "prereq_scene_planning_next",
        ["ensure-prereq", project_id, "scene_planning", "--chapter-id", next_chapter],
        lambda: ensure_prerequisites(project_id, "scene_planning", next_chapter),
        step_results,
        issues,
        recorder,
        required_steps,
        {"stage_id": "scene_planning", "chapter_id": next_chapter},
    )
    next_chapter_prereq = _clean_step_payload(next_prereq_step)
    if next_prereq_step.get("missing_requirements"):
        issues.append(
            {
                "type": "next_chapter_prereq_incomplete",
                "stage": f"{chapter_id}:prereq_scene_planning_next",
                "severity": "high",
                "message": f"{next_chapter} 的 scene_planning 前置仍不完整。",
                "details": next_prereq_step.get("missing_requirements", []),
            }
        )

    prompt_trace = recorder.finalize(required_steps)
    contract_report = build_v2_contract_report(project_root, chapter_id, next_chapter)
    if not contract_report.get("passed", False):
        issues.append(
            {
                "type": "v2_contract_report",
                "stage": f"{chapter_id}:post_run_contract_check",
                "severity": "high",
                "message": f"{chapter_id} 的 v2 契约闭环检查未通过。",
                "details": contract_report.get("issues", []),
            }
        )

    validators_passed = all(item.get("passed", False) for item in validator_results.values()) if validator_results else False
    passed = (
        not chapter_blocked
        and bool(final_review.get("passed", False))
        and validators_passed
        and schema_step["status"] == "passed"
        and schema_validation.get("passed", False)
        and next_prereq_step["status"] == "passed"
        and not next_chapter_prereq.get("missing_requirements")
        and contract_report.get("passed", False)
    )

    return {
        "chapter_id": chapter_id,
        "passed": passed,
        "step_results": step_results,
        "issues": issues,
        "validator_results": validator_results,
        "review_report": final_review,
        "review_recovered_by_rewrite": review_recovered_by_rewrite,
        "schema_validation": schema_validation,
        "next_chapter_prereq": next_chapter_prereq,
        "v2_contract_report": contract_report,
        "prompt_trace": prompt_trace,
        "artifacts": [
            str(output_root / "prompt_trace_manifest.json"),
            str(output_root / "prompt_trace_index.md"),
            str(output_root / "prompt_trace_all.md"),
            str(output_root / "schema_validation.json"),
            str(project_root / f"published/compiled/chapters/{chapter_id}/prompt_pack_trial.md"),
            str(project_root / f"published/compiled/chapters/{chapter_id}/prompt_pack_full.md"),
            str(project_root / f"chapters/{chapter_id}/final.md"),
            str(project_root / f"runtime_facts/chapter_deltas/{chapter_id}.json"),
            str(project_root / f"runtime_facts/view_change_evidence/{chapter_id}.json"),
            str(project_root / f"runtime_facts/apply_reports/{chapter_id}.json"),
        ],
    }


def _run_actual_validators(
    project_id: str,
    chapter_id: str,
    step_results: list[dict[str, Any]],
    issues: list[dict[str, Any]],
    recorder: PromptTraceRecorder,
    required_steps: list[str],
    suffix: str = "actual",
) -> dict[str, dict[str, Any]]:
    validators = [
        (
            f"validate_consistency_{suffix}",
            ["validate-consistency", project_id, "--chapter-id", chapter_id],
            lambda: validate_consistency(project_id, chapter_id),
        ),
        (
            f"validate_spoiler_{suffix}",
            ["validate-spoiler", project_id, "--chapter-id", chapter_id],
            lambda: validate_spoiler(project_id, chapter_id),
        ),
        (
            f"validate_ai_style_{suffix}",
            ["validate-ai-style", project_id, "--chapter-id", chapter_id],
            lambda: validate_ai_style(project_id, chapter_id),
        ),
    ]
    results: dict[str, dict[str, Any]] = {}
    for step_name, cli_args, func in validators:
        step_result = _record_step(
            step_name,
            cli_args,
            func,
            step_results,
            issues,
            recorder,
            required_steps,
            {"chapter_id": chapter_id},
        )
        results[step_name] = _clean_step_payload(step_result)
        if not step_result.get("passed", False):
            issues.append(
                {
                    "type": step_name,
                    "stage": f"{chapter_id}:{step_name}",
                    "severity": "high",
                    "message": step_result.get("summary", f"{chapter_id} 校验未通过。"),
                    "details": step_result.get("issues", []),
                }
            )
    return results


def _import_reference(project_root: Path, output_root: Path) -> dict[str, Any]:
    _seed_reference(project_root)
    reference_info = _write_reference_info(project_root, output_root)
    return {
        "summary": f"已导入真实参考文本：{REFERENCE_FILE.name}。",
        "reference_info": reference_info,
        "target_path": str(project_root / f"references/raw/{REFERENCE_FILE.name}"),
    }


def _record_step(
    step_name: str,
    cli_args: str | list[str],
    func: StepFunc,
    step_results: list[dict[str, Any]],
    issues: list[dict[str, Any]],
    recorder: PromptTraceRecorder,
    required_steps: list[str],
    runtime_inputs: dict[str, Any],
) -> dict[str, Any]:
    step_result = _run_step(step_name, func, step_results, issues)
    step_result["command"] = cli_args if isinstance(cli_args, str) else _cli_command(cli_args)
    recorder.record(step_name, runtime_inputs, step_result)
    required_steps.append(step_name)
    return step_result


def _record_observation(
    step_name: str,
    recorder: PromptTraceRecorder,
    required_steps: list[str],
    runtime_inputs: dict[str, Any],
    result: dict[str, Any],
) -> None:
    recorder.record(step_name, runtime_inputs, result)
    required_steps.append(step_name)


def _story_setup_bridge_runtime_inputs(project_root: Path) -> dict[str, Any]:
    build_report = read_json_if_exists(project_root / "published/build_reports/latest_view_build_report.json", {})
    freshness = read_json_if_exists(project_root / "published/view_freshness.json", {})
    return {
        "build_status": build_report.get("status", "missing"),
        "base_story_view_status": freshness.get("base_views", {}).get("story_view", {}).get("status", "missing"),
        "effective_story_view_status": freshness.get("effective_views", {}).get("story_view", {}).get("status", "missing"),
        "effective_progression_view_status": freshness.get("effective_views", {}).get("progression_view", {}).get("status", "missing"),
    }


def _story_setup_bridge_rebuild_state(project_root: Path) -> dict[str, Any]:
    build_report = read_json_if_exists(project_root / "published/build_reports/latest_view_build_report.json", {})
    freshness = read_json_if_exists(project_root / "published/view_freshness.json", {})
    build_status = build_report.get("status", "missing")
    base_story_status = freshness.get("base_views", {}).get("story_view", {}).get("status", "missing")
    effective_story_status = freshness.get("effective_views", {}).get("story_view", {}).get("status", "missing")
    effective_progression_status = freshness.get("effective_views", {}).get("progression_view", {}).get("status", "missing")
    return {
        "summary": (
            f"story setup bridge 已重建：build={build_status}，"
            f"base/story_view={base_story_status}，effective/story_view={effective_story_status}，"
            f"effective/progression_view={effective_progression_status}。"
        ),
        "build_status": build_status,
        "base_story_view_status": base_story_status,
        "effective_story_view_status": effective_story_status,
        "effective_progression_view_status": effective_progression_status,
    }


def _story_setup_readiness_runtime_inputs(project_root: Path) -> dict[str, Any]:
    readiness = read_json_if_exists(project_root / "workflow/view_readiness_report.json", {})
    capability = read_json_if_exists(project_root / "workflow/capability_status.json", {})
    current_stage = read_json_if_exists(project_root / "workflow/current_stage.json", {})
    return {
        "readiness_status": readiness.get("overall_status", "missing"),
        "story_setup_ready": capability.get("stages", {}).get("story_setup", {}).get("ready", False),
        "chapter_planning_ready": capability.get("stages", {}).get("chapter_planning", {}).get("ready", False),
        "current_stage_id": current_stage.get("stage_id", ""),
    }


def _story_setup_readiness_state(project_root: Path) -> dict[str, Any]:
    readiness = read_json_if_exists(project_root / "workflow/view_readiness_report.json", {})
    capability = read_json_if_exists(project_root / "workflow/capability_status.json", {})
    current_stage = read_json_if_exists(project_root / "workflow/current_stage.json", {})
    schema_validation = read_json_if_exists(project_root / "logs/schema_validation_ch001.json", {})
    readiness_status = readiness.get("overall_status", "missing")
    story_setup_ready = capability.get("stages", {}).get("story_setup", {}).get("ready", False)
    chapter_planning_ready = capability.get("stages", {}).get("chapter_planning", {}).get("ready", False)
    current_stage_id = current_stage.get("stage_id", "")
    schema_passed = schema_validation.get("passed", False)
    return {
        "summary": (
            f"story setup readiness 已校验：readiness={readiness_status}，"
            f"story_setup_ready={story_setup_ready}，chapter_planning_ready={chapter_planning_ready}，"
            f"current_stage={current_stage_id}，schema_passed={schema_passed}。"
        ),
        "readiness_status": readiness_status,
        "story_setup_ready": story_setup_ready,
        "chapter_planning_ready": chapter_planning_ready,
        "current_stage_id": current_stage_id,
        "schema_passed": schema_passed,
    }


def _chapter_brief(chapter_id: str) -> str:
    chapter_number = int("".join(char for char in chapter_id if char.isdigit()) or "1")
    if chapter_number == 1:
        return "第一章要立住危险门缝、普通人被卷入的压迫感，以及段尾追更钩子。"
    if chapter_number == 2:
        return "第二章要让主角第一次主动应对危险，关系继续加压，段尾必须把追索推进到更近一层。"
    return "第三章要给出阶段性实锤与代价，让主角完成一次不彻底但真实的推进，同时保留更大的悬念。"


def _beat_count(chapter_id: str) -> int:
    chapter_number = int("".join(char for char in chapter_id if char.isdigit()) or "1")
    return 6 if chapter_number < 3 else 7


def _cli_command(args: list[str]) -> str:
    return " ".join([PYTHON_COMMAND, "app.py", *[_quote_arg(item) for item in args]])


def _quote_arg(value: str) -> str:
    text = str(value)
    if not text or any(char.isspace() for char in text):
        return json.dumps(text, ensure_ascii=False)
    return text


def _failed_bootstrap_payload(
    project_id: str,
    project_root: Path,
    output_root: Path,
    setup_step_results: list[dict[str, Any]],
    setup_issues: list[dict[str, Any]],
    setup_manifest: dict[str, Any],
) -> dict[str, Any]:
    return {
        "passed": False,
        "project_id": project_id,
        "project_root": str(project_root),
        "benchmark_file": str(REFERENCE_FILE),
        "chapter_count": 0,
        "generated_at": current_timestamp(),
        "output_root": str(output_root),
        "setup": {
            "passed": False,
            "step_results": setup_step_results,
            "issues": setup_issues,
            "prompt_trace": setup_manifest,
        },
        "chapters": [],
        "final_checks": {"step_results": [], "issues": [], "prompt_trace": {}},
        "claude_audit": {},
        "next_chapter_prereq": {},
        "issues": setup_issues,
        "artifacts": [str(output_root / "setup" / "prompt_trace_manifest.json")],
    }


def _write_reports(output_root: Path, payload: dict[str, Any]) -> None:
    ensure_directory(output_root)
    write_json(output_root / "production_acceptance_results.json", payload)
    write_text(output_root / "production_acceptance_report.md", _render_report(payload))
    write_text(output_root / "execution_log.md", _render_execution_log(payload))
    write_text(output_root / "runtime_issues.md", _render_issues(payload.get("issues", [])))


def _artifact_list(output_root: Path, chapter_results: list[dict[str, Any]]) -> list[str]:
    artifacts = [
        str(output_root / "production_acceptance_results.json"),
        str(output_root / "production_acceptance_report.md"),
        str(output_root / "execution_log.md"),
        str(output_root / "runtime_issues.md"),
        str(output_root / "reference_info.json"),
        str(output_root / "claude_code_audit.json"),
        str(output_root / "claude_code_audit.md"),
        str(output_root / "setup" / "prompt_trace_manifest.json"),
    ]
    for chapter in chapter_results:
        artifacts.extend(chapter.get("artifacts", []))
    return artifacts


def _render_report(payload: dict[str, Any]) -> str:
    setup_contract = _setup_contract_summary(payload)
    lines = [
        "# Novel Engine v2.0 生产验收报告",
        "",
        f"- 结论：{'通过' if payload.get('passed') else '未通过'}",
        f"- 项目：{payload.get('project_id', '')}",
        f"- 项目路径：{payload.get('project_root', '')}",
        f"- 对标文本：{payload.get('benchmark_file', '')}",
        f"- 验收输出目录：{payload.get('output_root', '')}",
        f"- 章节数：{payload.get('chapter_count', 0)}",
        "",
        "## Setup",
        f"- 结论：{'通过' if payload.get('setup', {}).get('passed') else '未通过'}",
        f"- Prompt Trace：{payload.get('setup', {}).get('prompt_trace', {}).get('prompt_root', '')}",
        "",
        "## Story Setup Contract",
        f"- Publish Scope：{setup_contract.get('publish_scope', '')}",
        f"- Active 角色卡：{setup_contract.get('active_character_count', 0)}",
        f"- Active 世界条目：{setup_contract.get('active_world_entry_count', 0)}",
        f"- Thread Pack 派生：{setup_contract.get('thread_pack_synthesis', '')}",
        f"- Bridge / Readiness：{setup_contract.get('bridge_summary', '')}",
        f"- 下一正式阶段：{setup_contract.get('workflow_summary', '')}",
        f"- Discussion Contract：{setup_contract.get('discussion_contract_summary', '')}",
        "",
        "## Chapters",
    ]
    for chapter in payload.get("chapters", []):
        lines.extend(
            [
                f"### {chapter.get('chapter_id', '')}",
                f"- 结论：{'通过' if chapter.get('passed') else '未通过'}",
                f"- Prompt Trace：{chapter.get('prompt_trace', {}).get('prompt_root', '')}",
                f"- Rewrite 恢复：{'是' if chapter.get('review_recovered_by_rewrite') else '否'}",
                f"- Schema：{chapter.get('schema_validation', {}).get('summary', '')}",
                f"- Next Chapter Gate：{chapter.get('next_chapter_prereq', {}).get('summary', '')}",
            ]
        )
        validator_results = chapter.get("validator_results", {})
        if validator_results:
            lines.append("- 校验器：")
            for name, result in validator_results.items():
                lines.append(f"  - {name}: {result.get('summary', '')}")
        lines.append("")
    lines.extend(
        [
            "## Final Checks",
            f"- Claude Code 审计：{payload.get('claude_audit', {}).get('summary', '')}",
            f"- 下一章前置：{payload.get('next_chapter_prereq', {}).get('summary', '')}",
            "",
            "## Issues",
        ]
    )
    issues = payload.get("issues", [])
    if issues:
        for issue in issues:
            lines.append(f"- [{issue.get('severity', 'medium')}] {issue.get('stage', 'unknown')}: {issue.get('message', '')}")
    else:
        lines.append("- 本轮未记录到额外问题。")
    lines.extend(["", "## Artifacts"])
    for artifact in payload.get("artifacts", []):
        lines.append(f"- {artifact}")
    lines.append("")
    return "\n".join(lines)


def _setup_contract_summary(payload: dict[str, Any]) -> dict[str, Any]:
    project_root_text = payload.get("project_root", "")
    if not project_root_text:
        return {
            "publish_scope": "unknown",
            "active_character_count": 0,
            "active_world_entry_count": 0,
            "thread_pack_synthesis": "未找到 project_root。",
            "bridge_summary": "未找到 project_root。",
            "workflow_summary": "未找到 project_root。",
            "discussion_contract_summary": "未找到 project_root。",
        }

    project_root = Path(project_root_text)
    character_manifest = read_json_if_exists(project_root / "source_assets/story_setup/character_cards/manifest.json", {})
    worldbook_manifest = read_json_if_exists(project_root / "source_assets/story_setup/worldbook_entries/manifest.json", {})
    story_setup_manifest = read_json_if_exists(project_root / "source_assets/story_setup/story_setup_manifest.json", {})
    current_stage = read_json_if_exists(project_root / "workflow/current_stage.json", {})
    readiness = read_json_if_exists(project_root / "workflow/view_readiness_report.json", {})

    compile_hints = story_setup_manifest.get("compile_hints", {})
    last_publish = compile_hints.get("last_publish", {})
    bridge_ready = readiness.get("overall_status", "unknown")
    stage_name = current_stage.get("stage_name", "")
    stage_status = current_stage.get("status", "unknown")

    audit_checks = {
        item.get("id"): item.get("passed")
        for item in payload.get("claude_audit", {}).get("checks", [])
    }
    discussion_ready = all(
        audit_checks.get(check_id)
        for check_id in [
            "skills.required_set",
            "agents.required_set",
            "claude_md.v2_contract",
            "skill.story-room.routing",
            "skill.character-room.routing",
            "skill.worldbook-room.routing",
            "agent.orchestrator.routing",
        ]
    )

    return {
        "publish_scope": last_publish.get("scope") or current_stage.get("confirmation_context", {}).get("proposal_scope", "bundle"),
        "active_character_count": len(character_manifest.get("active_character_ids", [])),
        "active_world_entry_count": len(worldbook_manifest.get("active_entry_ids", [])),
        "thread_pack_synthesis": compile_hints.get("asset_layout", {}).get("story_thread_pack", "unknown"),
        "bridge_summary": f"view_readiness={bridge_ready}",
        "workflow_summary": f"{stage_name} / {stage_status}" if stage_name else stage_status,
        "discussion_contract_summary": "Claude discussion agents / scoped proposal skills 已通过审计。" if discussion_ready else "Claude discussion agents / scoped proposal skills 仍有缺口。",
    }


def _render_execution_log(payload: dict[str, Any]) -> str:
    lines = ["# 生产验收执行日志", ""]
    _append_step_section(lines, "Setup", payload.get("setup", {}).get("step_results", []))
    for chapter in payload.get("chapters", []):
        _append_step_section(lines, chapter.get("chapter_id", "chapter"), chapter.get("step_results", []))
    _append_step_section(lines, "Final Checks", payload.get("final_checks", {}).get("step_results", []))
    lines.append("")
    return "\n".join(lines)


def _append_step_section(lines: list[str], title: str, step_results: list[dict[str, Any]]) -> None:
    lines.append(f"## {title}")
    if not step_results:
        lines.append("- 无执行记录。")
        lines.append("")
        return
    for item in step_results:
        line = f"- {item.get('step', 'unknown')}: {item.get('status', 'unknown')} | {item.get('duration_ms', 0)} ms"
        if item.get("command"):
            line += f" | command: {item['command']}"
        if item.get("summary"):
            line += f" | summary: {item['summary']}"
        if item.get("error"):
            line += f" | error: {item['error']}"
        lines.append(line)
    lines.append("")


def _render_issues(issues: list[dict[str, Any]]) -> str:
    lines = ["# 生产验收问题记录", ""]
    if not issues:
        lines.append("- 本轮未记录到额外问题。")
        lines.append("")
        return "\n".join(lines)
    for issue in issues:
        lines.append(f"- [{issue.get('severity', 'medium')}] {issue.get('stage', 'unknown')}: {issue.get('message', '')}")
        if issue.get("details"):
            lines.append(f"  details: {issue['details']}")
    lines.append("")
    return "\n".join(lines)


def _result_summary(payload: dict[str, Any]) -> dict[str, Any]:
    report_file = str(Path(payload.get("output_root", "")) / "production_acceptance_report.md") if payload.get("output_root") else ""
    return {
        "passed": payload.get("passed", False),
        "summary": (
            "已完成 v2.0 生产验收，三章主链与提示词留痕已落到项目内日志目录。"
            if payload.get("passed", False)
            else "v2.0 生产验收已执行，但存在未通过项，请查看项目内 production_acceptance_report.md。"
        ),
        "report_file": report_file,
    }