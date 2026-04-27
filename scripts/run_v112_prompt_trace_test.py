from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any, Callable

from scripts.analyze_reference import analyze_reference
from scripts.audit_claude_code_setup import audit_claude_code_setup
from scripts.authoring_room import authoring_room, confirm_authoring_setup
from scripts.build_permission_pack import build_permission_pack
from scripts.build_rewrite_plan import build_rewrite_plan
from scripts.build_dna import build_dna
from scripts.bootstrap_project import bootstrap_project
from scripts.chapter_room import chapter_room
from scripts.common import (
    ENGINE_ROOT,
    MIN_FULL_CHAPTER_CJK,
    count_cjk_characters,
    context_pack_contract_report,
    excerpt,
    get_project_root,
    next_chapter_skeleton_ready,
    read_json,
    read_text,
    workflow_contract_report,
    write_json,
    write_text,
)
from scripts.compile_context import compile_context
from scripts.draft_chapter import draft_chapter
from scripts.ensure_prereq import ensure_prerequisites
from scripts.export_prompt_pack import export_prompt_pack
from scripts.finalize_chapter import finalize_chapter
from scripts.prompt_trace import PromptTraceRecorder
from scripts.retrieve_assets import retrieve_assets
from scripts.review_chapter import review_chapter
from scripts.rewrite_chunk import rewrite_chunk
from scripts.run_real_chain_test import (
    _collect_claude_code_issues,
    _collect_runtime_issues,
    _render_claude_code_audit,
    _render_execution_log,
    _render_issues,
    _run_step,
)
from scripts.scene_room import scene_room
from scripts.scene_room import confirm_scene_room
from scripts.story_room import confirm_story_room, story_room
from scripts.chapter_room import confirm_chapter_room
from scripts.update_canon import update_canon
from scripts.validate_ai_style import META_RISK_PATTERNS, validate_ai_style
from scripts.validate_consistency import validate_consistency
from scripts.validate_spoiler import validate_spoiler

WORKSPACE_ROOT = ENGINE_ROOT.parent
DEFAULT_TEST_ROOT = WORKSPACE_ROOT / "test" / "v1.1.2-test"
DEFAULT_PROJECT_ID = "v112_prompt_trace_test"
DEFAULT_VERSION_LABEL = "v1.1.2"
REFERENCE_FILE = WORKSPACE_ROOT / "天启预报.txt"
CONTENT_QUALITY_CHECK_IDS = {13, 14, 15, 25, 26, 30}
META_LEAK_TEXT_FILES = [
    "chapters/ch001/trial.md",
    "chapters/ch001/draft.md",
    "chapters/ch001/final.md",
]


def run_prompt_trace_test(
    test_root: Path | None = None,
    project_id: str = DEFAULT_PROJECT_ID,
    version_label: str = DEFAULT_VERSION_LABEL,
    bootstrap_title: str | None = None,
) -> dict[str, Any]:
    root = test_root or DEFAULT_TEST_ROOT
    title = bootstrap_title or f"{version_label} 提示词追踪测试项目"

    _remove_project_if_exists(project_id)
    _reset_test_outputs(root)

    issues: list[dict[str, Any]] = []
    step_results: list[dict[str, Any]] = []

    if not REFERENCE_FILE.exists():
        raise FileNotFoundError(f"未找到真实参考文本：{REFERENCE_FILE}")

    bootstrap_inputs = {
        "project_id": project_id,
        "title": title,
        "genre": "都市异常冒险",
        "platform_target": "番茄男频",
        "one_line_hook": "日常之后的异常世界忽然向普通人开口",
    }
    bootstrap_result = _run_step(
        "bootstrap",
        lambda: bootstrap_project(**bootstrap_inputs),
        step_results,
        issues,
    )
    project_root = get_project_root(project_id)
    recorder = PromptTraceRecorder(project_id, project_root, root, REFERENCE_FILE)
    recorder.record("bootstrap", bootstrap_inputs, bootstrap_result)

    import_reference_result = _run_step(
        "import_reference",
        lambda: _import_reference(project_root, root),
        step_results,
        issues,
    )
    recorder.record(
        "import_reference",
        {"reference_file": str(REFERENCE_FILE), "test_dir_name": root.name},
        import_reference_result,
    )

    story_inputs = {
        "title": "灰境回声",
        "genre": "都市异常冒险",
        "platform_target": "番茄男频",
        "one_line_hook": "在日常之后的异常世界里，主角第一次听见深渊向自己说话",
        "main_drive": "主角被迫踏入现境之外的危险秩序，在求生中接近更大的灾厄真相",
    }
    chapter_inputs = {
        "chapter_id": "ch001",
        "brief": "第一章要立住危险世界的门缝感、普通人被卷入的压迫感，以及段尾追更钩子。",
    }
    scene_inputs = {"chapter_id": "ch001", "beat_count": 6}
    full_draft_gate_blocked = False

    prechecks: list[tuple[str, Callable[[], dict[str, Any]], dict[str, Any]]] = [
        (
            "prereq_reference_analysis",
            lambda: ensure_prerequisites(project_id, "reference_analysis"),
            {"stage_id": "reference_analysis", "chapter_id": "ch001"},
        ),
        ("analyze_reference", lambda: analyze_reference(project_id), {}),
        (
            "prereq_dna_build",
            lambda: ensure_prerequisites(project_id, "dna_build"),
            {"stage_id": "dna_build", "chapter_id": "ch001"},
        ),
        ("build_dna", lambda: build_dna(project_id), {}),
        (
            "prereq_story_setup",
            lambda: ensure_prerequisites(project_id, "story_setup"),
            {"stage_id": "story_setup", "chapter_id": "ch001"},
        ),
        (
            "story_room",
            lambda: story_room(project_id, **story_inputs),
            story_inputs,
        ),
        (
            "confirm_story_setup",
            lambda: confirm_story_room(project_id),
            {"stage_id": "story_setup"},
        ),
        (
            "authoring_room",
            lambda: authoring_room(project_id, scope="bundle"),
            {"stage_id": "authoring_setup", "scope": "bundle"},
        ),
        (
            "confirm_authoring_setup",
            lambda: confirm_authoring_setup(project_id, scope="bundle"),
            {"stage_id": "authoring_setup", "scope": "bundle"},
        ),
        (
            "prereq_chapter_planning",
            lambda: ensure_prerequisites(project_id, "chapter_planning"),
            {"stage_id": "chapter_planning", "chapter_id": "ch001"},
        ),
        (
            "chapter_room",
            lambda: chapter_room(project_id, chapter_inputs["chapter_id"], brief=chapter_inputs["brief"]),
            chapter_inputs,
        ),
        (
            "confirm_chapter_planning",
            lambda: confirm_chapter_room(project_id, chapter_inputs["chapter_id"]),
            {"stage_id": "chapter_planning", "chapter_id": "ch001"},
        ),
        (
            "prereq_scene_planning",
            lambda: ensure_prerequisites(project_id, "scene_planning"),
            {"stage_id": "scene_planning", "chapter_id": "ch001"},
        ),
        (
            "scene_room",
            lambda: scene_room(project_id, scene_inputs["chapter_id"], beat_count=scene_inputs["beat_count"]),
            scene_inputs,
        ),
        (
            "confirm_scene_planning",
            lambda: confirm_scene_room(project_id, scene_inputs["chapter_id"]),
            {"stage_id": "scene_planning", "chapter_id": "ch001"},
        ),
        (
            "prereq_context_compile",
            lambda: ensure_prerequisites(project_id, "context_compile"),
            {"stage_id": "context_compile", "chapter_id": "ch001"},
        ),
        ("build_permission_pack", lambda: build_permission_pack(project_id, "ch001"), {"chapter_id": "ch001"}),
        ("retrieve_assets", lambda: retrieve_assets(project_id, "ch001"), {"chapter_id": "ch001"}),
        ("compile_context", lambda: compile_context(project_id, "ch001"), {"chapter_id": "ch001"}),
        (
            "prereq_trial_draft",
            lambda: ensure_prerequisites(project_id, "trial_draft"),
            {"stage_id": "trial_draft", "chapter_id": "ch001"},
        ),
        (
            "export_prompt_pack_trial",
            lambda: export_prompt_pack(project_id, "ch001", "trial"),
            {"chapter_id": "ch001", "mode": "trial"},
        ),
        ("draft_trial", lambda: draft_chapter(project_id, "ch001", "trial"), {"chapter_id": "ch001", "mode": "trial"}),
        (
            "prereq_full_draft",
            lambda: ensure_prerequisites(project_id, "full_draft"),
            {"stage_id": "full_draft", "chapter_id": "ch001"},
        ),
        (
            "export_prompt_pack_full",
            lambda: export_prompt_pack(project_id, "ch001", "full"),
            {"chapter_id": "ch001", "mode": "full"},
        ),
        ("draft_full", lambda: draft_chapter(project_id, "ch001", "full"), {"chapter_id": "ch001", "mode": "full"}),
        ("review_before_rewrite", lambda: review_chapter(project_id, "ch001"), {"chapter_id": "ch001"}),
        (
            "build_rewrite_plan",
            lambda: build_rewrite_plan(project_id, "ch001", mode="auto"),
            {"chapter_id": "ch001", "mode": "auto"},
        ),
        ("rewrite_chunk", lambda: rewrite_chunk(project_id, "ch001"), {"chapter_id": "ch001"}),
        ("review_after_rewrite", lambda: review_chapter(project_id, "ch001"), {"chapter_id": "ch001"}),
        ("finalize_chapter", lambda: finalize_chapter(project_id, "ch001"), {"chapter_id": "ch001"}),
        (
            "prereq_canon_update",
            lambda: ensure_prerequisites(project_id, "canon_update"),
            {"stage_id": "canon_update", "chapter_id": "ch001"},
        ),
        ("update_canon", lambda: update_canon(project_id, "ch001"), {"chapter_id": "ch001"}),
    ]

    required_prompt_steps = ["bootstrap", "import_reference"]
    for step_name, func, runtime_inputs in prechecks:
        step_result = _run_step(step_name, func, step_results, issues)
        recorder.record(step_name, runtime_inputs, step_result)
        required_prompt_steps.append(step_name)
        if _is_full_draft_gate_blocked(step_name, step_result):
            full_draft_gate_blocked = True
            issues.append(
                {
                    "type": "full_draft_gate_blocked",
                    "stage": step_name,
                    "severity": "high",
                    "message": "trial gate 未通过，真实链路已在 full draft 前阻断后续正文生成。",
                    "details": step_result.get("missing_requirements", []),
                }
            )
            break

    validation_results = _run_validations(project_id, root, run_actual=not full_draft_gate_blocked)
    validation_step_names = [
        "validate_consistency_actual",
        "validate_spoiler_actual",
        "validate_ai_style_actual",
        "validate_consistency_fail_case",
        "validate_spoiler_fail_case",
        "validate_ai_style_fail_case",
    ]
    for step_name in validation_step_names:
        recorder.record(step_name, {"chapter_id": "ch001"}, validation_results[step_name])
    required_prompt_steps.extend(validation_step_names)

    claude_audit_step = _run_step(
        "audit_claude_code_setup",
        lambda: audit_claude_code_setup(root / "claude_code_audit.json"),
        step_results,
        issues,
    )
    recorder.record("audit_claude_code_setup", {}, claude_audit_step)
    required_prompt_steps.append("audit_claude_code_setup")
    claude_audit = {
        key: value
        for key, value in claude_audit_step.items()
        if key not in {"step", "status", "duration_ms"}
    }

    prompt_trace = recorder.finalize(required_prompt_steps)
    issues.extend(_collect_runtime_issues(project_root, validation_results))
    issues.extend(_collect_claude_code_issues(claude_audit))
    issues.extend(_collect_prompt_trace_issues(prompt_trace))

    snapshot_dir = root / "project_snapshot"
    shutil.copytree(project_root, snapshot_dir)
    write_text(root / "claude_code_audit.md", _render_claude_code_audit(claude_audit))
    gate_violated = _gate_was_violated(step_results)
    confirmation_gate_violated = _confirmation_gate_was_violated(step_results)
    meta_leak_count = _meta_leak_count(snapshot_dir)
    next_skeleton_ready = next_chapter_skeleton_ready(snapshot_dir / "chapters/ch002")
    workflow_contract = workflow_contract_report(snapshot_dir)
    prereq_contract_passed = _prereq_contract_passed(step_results)
    context_contract = context_pack_contract_report(snapshot_dir, "ch001")
    issues.extend(_collect_workflow_contract_issues(workflow_contract))
    issues.extend(_collect_context_pack_contract_issues(context_contract))

    validation_checks = _build_validation_checks(
        snapshot_dir,
        validation_results,
        claude_audit,
        prompt_trace,
        root,
        step_results=step_results,
        gate_violated=gate_violated,
        confirmation_gate_violated=confirmation_gate_violated,
        prereq_contract_passed=prereq_contract_passed,
        meta_leak_count=meta_leak_count,
        next_skeleton_ready=next_skeleton_ready,
        workflow_contract=workflow_contract,
        context_contract=context_contract,
    )
    chain_passed = _chain_execution_passed(validation_checks)
    content_quality_passed = _content_quality_passed(validation_checks)
    schema_contract_passed = _checks_passed(validation_checks, {31, 33, 34})
    confirmation_gate_passed = _checks_passed(validation_checks, {32})
    context_completeness_passed = _checks_passed(validation_checks, {34})
    passed = chain_passed and content_quality_passed

    results_payload = {
        "passed": passed,
        "chain_passed": chain_passed,
        "content_quality_passed": content_quality_passed,
        "schema_contract_passed": schema_contract_passed,
        "confirmation_gate_passed": confirmation_gate_passed,
        "context_completeness_passed": context_completeness_passed,
        "project_id": project_id,
        "reference_file": str(REFERENCE_FILE),
        "step_results": step_results,
        "issues": issues,
        "validation_results": validation_results,
        "claude_code_audit": claude_audit,
        "prompt_trace": prompt_trace,
        "gate_status": {
            "blocked": full_draft_gate_blocked,
            "violated": gate_violated,
        },
        "confirmation_gate_status": {
            "violated": confirmation_gate_violated,
        },
        "content_quality": {
            "meta_leak_count": meta_leak_count,
        },
        "next_chapter_skeleton_ready": next_skeleton_ready,
        "prereq_contract_passed": prereq_contract_passed,
        "workflow_contract": workflow_contract,
        "context_contract": context_contract,
        "validation_checks": validation_checks,
    }
    write_json(root / "results.json", results_payload)
    write_text(root / "execution_log.md", _render_execution_log(step_results))
    write_text(root / "issues.md", _render_issues(issues))
    write_text(root / "validation_report.md", _render_validation_report(results_payload, snapshot_dir, root, version_label))

    _remove_project_if_exists(project_id)
    return {
        "passed": passed,
        "summary": (
            f"已完成 {version_label} 真实链路提示词追踪测试，所有产物已输出到 test/{root.name}/。"
            if passed
            else (
                f"{version_label} 真实链路提示词追踪测试已完成，链路通过但内容质量未通过，请查看 test/{root.name}/validation_report.md。"
                if chain_passed and not content_quality_passed
                else f"{version_label} 真实链路提示词追踪测试已完成，但有未通过项，请查看 test/{root.name}/validation_report.md。"
            )
        ),
    }


def run_v112_prompt_trace_test() -> dict[str, Any]:
    return run_prompt_trace_test()


def _import_reference(project_root: Path, test_root: Path) -> dict[str, Any]:
    target = project_root / f"references/raw/{REFERENCE_FILE.name}"
    shutil.copy2(REFERENCE_FILE, target)
    _write_reference_info(project_root, test_root)
    return {
        "target_path": str(target),
        "summary": f"已导入真实参考文本：{REFERENCE_FILE.name}，并生成 reference_info.json。",
    }


def _write_reference_info(project_root: Path, test_root: Path) -> None:
    text = read_text(REFERENCE_FILE)
    payload = {
        "source_path": str(REFERENCE_FILE),
        "file_name": REFERENCE_FILE.name,
        "size_bytes": REFERENCE_FILE.stat().st_size,
        "char_count": count_cjk_characters(text),
        "head_excerpt": excerpt(text[:800], 180),
    }
    write_json(test_root / "reference_info.json", payload)
    write_json(project_root / "logs/reference_info.json", payload)
def _run_validations(project_id: str, test_root: Path, run_actual: bool = True) -> dict[str, Any]:
    failure_dir = test_root / "validator_failures"
    failure_dir.mkdir(parents=True, exist_ok=True)

    consistency_path = failure_dir / "consistency_fail.md"
    spoiler_path = failure_dir / "spoiler_fail.md"
    ai_path = failure_dir / "ai_style_fail.md"

    write_text(
        consistency_path,
        "第1天，主角还在追查异常。第3天，他却又说这一切都发生在同一天。主角完全信任关键配角，把后背交给对方。\n",
    )
    write_text(
        spoiler_path,
        "她知道黑戒指与主角血脉有关，也知道主角被它主动识别，这些真相她一眼就看穿了。\n",
    )
    write_text(
        ai_path,
        "总之，这一切都意味着事情走到了无法回避的地步。可以说，他此刻的选择已经不再重要，也就是说所有悬念都只是在说明一个结论。\n\n"
        "某种意义上，这段经历告诉我们主角必须成长，而这意味着他接下来会继续面对困难，与此同时读者也能理解故事的主题。\n",
    )

    if run_actual:
        consistency_actual = validate_consistency(project_id, "ch001")
        spoiler_actual = validate_spoiler(project_id, "ch001")
        ai_style_actual = validate_ai_style(project_id, "ch001")
    else:
        consistency_actual = _skipped_actual_validation("一致性检查未执行：trial gate 未通过，未进入 full draft。")
        spoiler_actual = _skipped_actual_validation("剧透检查未执行：trial gate 未通过，未进入 full draft。")
        ai_style_actual = _skipped_actual_validation("AI 风格检查未执行：trial gate 未通过，未进入 full draft。")
    consistency_fail_case = validate_consistency(project_id, "ch001", str(consistency_path))
    spoiler_fail_case = validate_spoiler(project_id, "ch001", str(spoiler_path))
    ai_style_fail_case = validate_ai_style(project_id, "ch001", str(ai_path))

    return {
        "consistency_actual": consistency_actual,
        "spoiler_actual": spoiler_actual,
        "ai_style_actual": ai_style_actual,
        "validate_consistency_actual": consistency_actual,
        "validate_spoiler_actual": spoiler_actual,
        "validate_ai_style_actual": ai_style_actual,
        "validate_consistency_fail_case": consistency_fail_case,
        "validate_spoiler_fail_case": spoiler_fail_case,
        "validate_ai_style_fail_case": ai_style_fail_case,
    }


def _collect_prompt_trace_issues(prompt_trace: dict[str, Any]) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    if prompt_trace.get("complete", False):
        return issues
    if prompt_trace.get("missing_steps"):
        issues.append(
            {
                "type": "prompt_trace_missing_steps",
                "stage": "prompt_trace",
                "severity": "high",
                "message": "提示词追踪未覆盖所有必需步骤。",
                "details": prompt_trace["missing_steps"],
            }
        )
    if prompt_trace.get("broken_files"):
        issues.append(
            {
                "type": "prompt_trace_broken_files",
                "stage": "prompt_trace",
                "severity": "high",
                "message": "提示词追踪存在未成功落盘的文件。",
                "details": prompt_trace["broken_files"],
            }
        )
    return issues


def _build_validation_checks(
    snapshot_dir: Path,
    validation_results: dict[str, Any],
    claude_audit: dict[str, Any],
    prompt_trace: dict[str, Any],
    test_root: Path,
    step_results: list[dict[str, Any]],
    gate_violated: bool,
    confirmation_gate_violated: bool,
    prereq_contract_passed: bool,
    meta_leak_count: int,
    next_skeleton_ready: bool,
    workflow_contract: dict[str, Any],
    context_contract: dict[str, Any],
) -> list[dict[str, Any]]:
    checks = [
        (1, "真实参考文本已导入并落盘", (snapshot_dir / f"references/raw/{REFERENCE_FILE.name}").exists()),
        (2, "参考拆解结果已生成", (snapshot_dir / "analysis/references/天启预报.json").exists()),
        (3, "DNA 资产已生成", (snapshot_dir / "analysis/style_dna.json").exists()),
        (4, "故事立项 canon 已生成", (snapshot_dir / "canon/story_promise.json").exists()),
        (5, "章节规划与场景规划已完成", (snapshot_dir / "chapters/ch001/scene_beats.json").exists()),
        (6, "权限包与上下文包已生成", (snapshot_dir / "compiled/current_context_pack.json").exists() and (snapshot_dir / "compiled/current_permission_pack.json").exists()),
        (7, "试写与整章正文都已生成", _step_passed(step_results, "draft_trial") and _step_passed(step_results, "draft_full") and _has_nonempty_text(snapshot_dir / "chapters/ch001/trial.md") and _has_nonempty_text(snapshot_dir / "chapters/ch001/draft.md")),
        (8, "审阅与 chunk 标注已完成", _step_passed(step_results, "review_before_rewrite") and _annotations_exist(snapshot_dir / "chapters/ch001/review_annotations.json")),
        (9, "rewrite plan 与局部重写日志已生成", _step_passed(step_results, "build_rewrite_plan") and _step_passed(step_results, "rewrite_chunk") and _rewrite_tasks_exist(snapshot_dir / "chapters/ch001/rewrite_plan.json") and (snapshot_dir / "logs/rewrite_ch001.json").exists()),
        (10, "final.md 与 chapter_delta.json 已生成", _step_passed(step_results, "finalize_chapter") and _has_nonempty_text(snapshot_dir / "chapters/ch001/final.md") and _chapter_delta_schema_is_rich(snapshot_dir)),
        (11, "canon 已回写并存档章节", _step_passed(step_results, "update_canon") and (snapshot_dir / "assets/chapter_archive/ch001.md").exists()),
        (12, "下一章骨架完整度达标", next_skeleton_ready),
        (13, "真实正文一致性校验通过", validation_results["validate_consistency_actual"]["passed"]),
        (14, "真实正文剧透校验通过", validation_results["validate_spoiler_actual"]["passed"]),
        (15, "真实正文 AI 风格校验通过", validation_results["validate_ai_style_actual"]["passed"]),
        (16, "失败样例的一致性问题能被拦截", not validation_results["validate_consistency_fail_case"]["passed"]),
        (17, "失败样例的剧透问题能被拦截", not validation_results["validate_spoiler_fail_case"]["passed"]),
        (18, "失败样例的 AI 风格问题能被拦截", not validation_results["validate_ai_style_fail_case"]["passed"]),
        (19, "Claude Code skills 与默认 orchestrator 配置已通过审计", claude_audit.get("passed", False)),
        (20, "Claude Code 配置审计结果已输出到 test 目录", (test_root / "claude_code_audit.json").exists() and (test_root / "claude_code_audit.md").exists()),
        (21, "每个执行环节都生成了提示词记录", prompt_trace.get("complete", False)),
        (22, "提示词索引、清单和汇总文件已生成", (test_root / "prompt_trace_manifest.json").exists() and (test_root / "prompt_trace_index.md").exists() and (test_root / "prompt_trace_all.md").exists()),
        (23, "提示词记录目录已生成足够的环节文件", prompt_trace.get("prompt_count", 0) >= prompt_trace.get("required_step_count", 0)),
        (24, "对标分析结果已清除尾部站点脏数据与纯数字关键词", _reference_analysis_is_clean(snapshot_dir)),
        (25, f"整章 draft 已达到 {MIN_FULL_CHAPTER_CJK} 中文字", _draft_length_is_valid(snapshot_dir)),
        (26, "final.md 不再与 draft.md 完全一致", _draft_and_final_differ(snapshot_dir)),
        (27, "chapter_delta 已生成富语义字段", _step_passed(step_results, "finalize_chapter") and _chapter_delta_schema_is_rich(snapshot_dir)),
        (28, "update_canon 已按 chapter_delta 回写公开状态", _step_passed(step_results, "update_canon") and _delta_driven_canon_updates_applied(snapshot_dir)),
        (29, "trial gate 真阻断", not gate_violated),
        (30, "正文元话术泄漏计数为 0", meta_leak_count == 0),
        (31, "workflow stage contract 一致", workflow_contract.get("passed", False)),
        (32, "pending confirmation gate 不会误放行", not confirmation_gate_violated),
        (33, "前置检查不会对已存在产物误报", prereq_contract_passed),
        (34, "canonical retrieval health 为 ready，且 writer pack 保持摘要层", context_contract.get("passed", False)),
    ]
    return [{"id": item_id, "description": description, "passed": passed} for item_id, description, passed in checks]


def _is_full_draft_gate_blocked(step_name: str, step_result: dict[str, Any]) -> bool:
    return step_name == "prereq_full_draft" and bool(step_result.get("missing_requirements"))


def _gate_was_violated(step_results: list[dict[str, Any]]) -> bool:
    for index, item in enumerate(step_results):
        if _is_full_draft_gate_blocked(item.get("step", ""), item):
            return any(
                step.get("step") in {"export_prompt_pack_full", "draft_full", "review_before_rewrite", "build_rewrite_plan", "rewrite_chunk", "review_after_rewrite", "finalize_chapter", "prereq_canon_update", "update_canon"}
                for step in step_results[index + 1 :]
            )
    return False


def _confirmation_gate_was_violated(step_results: list[dict[str, Any]]) -> bool:
    required_order = [
        ("story_room", "confirm_story_setup", {"prereq_chapter_planning", "chapter_room", "prereq_scene_planning", "scene_room", "prereq_context_compile", "build_permission_pack", "retrieve_assets", "compile_context"}),
        ("chapter_room", "confirm_chapter_planning", {"prereq_scene_planning", "scene_room", "prereq_context_compile", "build_permission_pack", "retrieve_assets", "compile_context"}),
        ("scene_room", "confirm_scene_planning", {"prereq_context_compile", "build_permission_pack", "retrieve_assets", "compile_context", "prereq_trial_draft", "export_prompt_pack_trial", "draft_trial"}),
    ]
    positions = {
        item.get("step"): index
        for index, item in enumerate(step_results)
        if item.get("step")
    }
    for proposal_step, confirm_step, blocked_steps in required_order:
        proposal_index = positions.get(proposal_step)
        if proposal_index is None:
            continue
        confirm_index = positions.get(confirm_step)
        if confirm_index is None:
            return True
        for blocked_step in blocked_steps:
            blocked_index = positions.get(blocked_step)
            if blocked_index is not None and proposal_index < blocked_index < confirm_index:
                return True
    return False


def _collect_workflow_contract_issues(workflow_contract: dict[str, Any]) -> list[dict[str, Any]]:
    if workflow_contract.get("passed", False):
        return []
    return [
        {
            "type": "workflow_contract_gap",
            "stage": "workflow_contract",
            "severity": "high",
            "message": issue,
        }
        for issue in workflow_contract.get("issues", [])
    ]


def _collect_context_pack_contract_issues(context_contract: dict[str, Any]) -> list[dict[str, Any]]:
    if context_contract.get("passed", False):
        return []
    return [
        {
            "type": "context_pack_contract_gap",
            "stage": "context_compile",
            "severity": "high",
            "message": issue,
        }
        for issue in context_contract.get("issues", [])
    ]


def _skipped_actual_validation(summary: str) -> dict[str, Any]:
    return {"passed": False, "summary": summary, "issues": [], "skipped": True}


def _reference_analysis_is_clean(snapshot_dir: Path) -> bool:
    reference_report = read_json(snapshot_dir / "analysis/references/天启预报.json")
    keywords = reference_report.get("keywords", [])
    excerpts = reference_report.get("source_excerpt", [])
    polluted_text = [item for item in excerpts if "txt80.com" in item or "用户上传" in item]
    numeric_keywords = [item for item in keywords if str(item).isdigit()]
    return not polluted_text and not numeric_keywords


def _draft_length_is_valid(snapshot_dir: Path) -> bool:
    draft_text = read_text(snapshot_dir / "chapters/ch001/draft.md")
    return count_cjk_characters(draft_text) >= MIN_FULL_CHAPTER_CJK


def _draft_and_final_differ(snapshot_dir: Path) -> bool:
    draft_text = read_text(snapshot_dir / "chapters/ch001/draft.md").strip()
    final_text = read_text(snapshot_dir / "chapters/ch001/final.md").strip()
    return bool(draft_text and final_text and draft_text != final_text)


def _has_nonempty_text(path: Path) -> bool:
    return path.exists() and bool(read_text(path).strip())


def _annotations_exist(path: Path) -> bool:
    if not path.exists():
        return False
    annotations = read_json(path)
    return bool(annotations.get("chunks"))


def _rewrite_tasks_exist(path: Path) -> bool:
    if not path.exists():
        return False
    rewrite_plan = read_json(path)
    return bool(rewrite_plan.get("tasks"))


def _step_passed(step_results: list[dict[str, Any]], step_name: str) -> bool:
    return any(step.get("step") == step_name and step.get("status") == "passed" for step in step_results)


def _checks_passed(validation_checks: list[dict[str, Any]], check_ids: set[int]) -> bool:
    return all(item["passed"] for item in validation_checks if item["id"] in check_ids)


def _prereq_contract_passed(step_results: list[dict[str, Any]]) -> bool:
    required_steps = {
        "prereq_story_setup",
        "prereq_chapter_planning",
        "prereq_scene_planning",
        "prereq_context_compile",
    }
    indexed = {step.get("step"): step for step in step_results if step.get("step")}
    return all(step_name in indexed and not indexed[step_name].get("missing_requirements") for step_name in required_steps)


def _chapter_delta_schema_is_rich(snapshot_dir: Path) -> bool:
    delta = read_json(snapshot_dir / "chapters/ch001/chapter_delta.json")
    required_fields = [
        "new_world_info",
        "relationship_changes",
        "resolved_hooks",
        "new_hooks",
        "world_rule_updates",
        "character_state_updates",
        "summary_for_next_chapter",
    ]
    return all(field in delta for field in required_fields)


def _delta_driven_canon_updates_applied(snapshot_dir: Path) -> bool:
    delta = read_json(snapshot_dir / "chapters/ch001/chapter_delta.json")
    world_facts = read_json(snapshot_dir / "canon/world_public.json").get("world_facts", [])
    relations = read_json(snapshot_dir / "canon/relationship_public.json").get("relations", [])
    characters = read_json(snapshot_dir / "canon/character_public.json").get("characters", [])
    open_hooks = read_json(snapshot_dir / "canon/open_hooks.json").get("unresolved_hooks", [])
    recent_summary = read_text(snapshot_dir / "canon/recent_summary.md").strip()

    relation_pairs = {item.get("pair") for item in relations if isinstance(item, dict)}
    character_map = {
        item.get("id"): item
        for item in characters
        if isinstance(item, dict) and item.get("id")
    }
    open_hook_ids = {item.get("id") for item in open_hooks if isinstance(item, dict)}

    world_ok = all(_world_rule_text(item) in world_facts for item in delta.get("world_rule_updates", []))
    relation_ok = all(item.get("pair") in relation_pairs for item in delta.get("relationship_changes", []))
    character_ok = all(
        character_map.get(update.get("character_id"), {}).get("public_state") == update.get("public_state")
        for update in delta.get("character_state_updates", [])
    )
    hook_ok = all(item.get("id") in open_hook_ids for item in delta.get("new_hooks", []) if item.get("id"))
    summary = str(delta.get("summary_for_next_chapter", "")).strip()
    summary_ok = not summary or recent_summary == summary
    return world_ok and relation_ok and character_ok and hook_ok and summary_ok


def _world_rule_text(item: dict[str, Any] | str) -> str:
    if isinstance(item, str):
        return item
    rule = str(item.get("rule", "")).strip()
    impact = str(item.get("impact", "")).strip()
    if impact:
        return f"{rule}（{impact}）"
    return rule


def _meta_leak_count(snapshot_dir: Path) -> int:
    count = 0
    for relative_path in META_LEAK_TEXT_FILES:
        file_path = snapshot_dir / relative_path
        if not file_path.exists():
            continue
        text = read_text(file_path)
        count += _count_meta_leaks_in_text(text)
    return count


def _count_meta_leaks_in_text(text: str) -> int:
    count = 0
    for pattern, _issue_type, _message in META_RISK_PATTERNS:
        count += len(pattern.findall(text))
    count += text.count("场面停在")
    return count


def _content_quality_passed(validation_checks: list[dict[str, Any]]) -> bool:
    return all(item["passed"] for item in validation_checks if item["id"] in CONTENT_QUALITY_CHECK_IDS)


def _chain_execution_passed(validation_checks: list[dict[str, Any]]) -> bool:
    return all(item["passed"] for item in validation_checks if item["id"] not in CONTENT_QUALITY_CHECK_IDS)


def _render_validation_report(
    results_payload: dict[str, Any],
    snapshot_dir: Path,
    test_root: Path,
    version_label: str,
) -> str:
    lines = [
        f"# {version_label} 真实链路提示词追踪测试验证报告",
        "",
        f"- 总体结论：{'通过' if results_payload['passed'] else '未通过'}",
        f"- 链路结论：{'通过' if results_payload.get('chain_passed', False) else '未通过'}",
        f"- schema 契约结论：{'通过' if results_payload.get('schema_contract_passed', False) else '未通过'}",
        f"- 用户确认 gate 结论：{'通过' if results_payload.get('confirmation_gate_passed', False) else '未通过'}",
        f"- 内容质量结论：{'通过' if results_payload.get('content_quality_passed', False) else '未通过'}",
        f"- 内容上下文完整度结论：{'通过' if results_payload.get('context_completeness_passed', False) else '未通过'}",
        f"- 测试项目：{results_payload['project_id']}",
        f"- 真实参考文本：{REFERENCE_FILE.name}",
        f"- 输出目录：{test_root}",
        f"- 项目快照：{snapshot_dir}",
        f"- trial gate 真阻断：{'通过' if not results_payload.get('gate_status', {}).get('violated', False) else '未通过'}",
        f"- 前置检查误报：{'未发现' if results_payload.get('prereq_contract_passed', False) else '发现'}",
        f"- confirmation gate 误放行：{'未发现' if not results_payload.get('confirmation_gate_status', {}).get('violated', False) else '发现'}",
        f"- 正文元话术泄漏计数：{results_payload.get('content_quality', {}).get('meta_leak_count', 0)}",
        f"- 下一章骨架完整度：{'达标' if results_payload.get('next_chapter_skeleton_ready', False) else '未达标'}",
        f"- workflow stage contract：{'通过' if results_payload.get('workflow_contract', {}).get('passed', False) else '未通过'}",
        f"- retrieval/context contract：{'通过' if results_payload.get('context_contract', {}).get('passed', False) else '未通过'}（retrieval_status={results_payload.get('context_contract', {}).get('retrieval_status', 'unknown')}）",
        "",
        "## 测试范围",
        "- 使用真实参考文本《天启预报》进行对标分析，不使用合成参考片段。",
        "- 跑通初始化、导入参考、参考拆解、DNA 编译、故事立项、章节规划、场景规划、权限包、上下文编译、试写、整章生成、审阅、重写、定稿、回写真相层。",
        "- 同时验证一致性、剧透和 AI 风格校验器对失败样例的拦截能力。",
        "- 同时记录每个执行环节的提示词，并汇总到 prompt trace 目录。",
        "- 同时审计 Claude Code skills、custom agents 与默认 orchestrator 的 wiring 是否符合当前仓库预期。",
        "",
        "## 执行中发现的问题",
    ]
    if results_payload["issues"]:
        for issue in results_payload["issues"]:
            lines.append(f"- [{issue['severity']}] {issue['stage']}: {issue['message']}")
    else:
        lines.append("- 无额外问题。")
    lines.extend(["", "## 验证项"])
    for item in results_payload["validation_checks"]:
        lines.append(f"- [{'x' if item['passed'] else ' '}] {item['id']}. {item['description']}")
    if results_payload.get("context_contract", {}).get("issues"):
        lines.extend(["", "## Retrieval / Context Issues"])
        for issue in results_payload["context_contract"]["issues"]:
            lines.append(f"- {issue}")
    lines.extend(
        [
            "",
            "## 真实正文校验结果",
            f"- 一致性：{results_payload['validation_results']['validate_consistency_actual']['summary']}",
            f"- 剧透：{results_payload['validation_results']['validate_spoiler_actual']['summary']}",
            f"- AI 风格：{results_payload['validation_results']['validate_ai_style_actual']['summary']}",
            "",
            "## 失败样例校验结果",
            f"- 一致性失败样例：{results_payload['validation_results']['validate_consistency_fail_case']['summary']}",
            f"- 剧透失败样例：{results_payload['validation_results']['validate_spoiler_fail_case']['summary']}",
            f"- AI 风格失败样例：{results_payload['validation_results']['validate_ai_style_fail_case']['summary']}",
            "",
            "## 提示词追踪",
            f"- 提示词记录总数：{results_payload['prompt_trace']['prompt_count']}",
            f"- 必需步骤数：{results_payload['prompt_trace']['required_step_count']}",
            f"- 完整性：{'通过' if results_payload['prompt_trace']['complete'] else '未通过'}",
            f"- 提示词目录：{test_root / 'prompt_trace'}",
            "",
            "## Claude Code 配置审计",
            f"- 审计结论：{results_payload['claude_code_audit']['summary']}",
            f"- 默认 agent：{results_payload['claude_code_audit'].get('settings', {}).get('agent', '未设置')}",
            f"- skills 数量：{results_payload['claude_code_audit'].get('skills', {}).get('count', 0)}",
            f"- agents 数量：{results_payload['claude_code_audit'].get('agents', {}).get('count', 0)}",
            "",
            "## 关键测试文件",
            f"- {test_root / 'execution_log.md'}",
            f"- {test_root / 'prompt_trace_manifest.json'}",
            f"- {test_root / 'prompt_trace_index.md'}",
            f"- {test_root / 'prompt_trace_all.md'}",
            f"- {test_root / 'claude_code_audit.json'}",
            f"- {test_root / 'claude_code_audit.md'}",
            f"- {test_root / 'issues.md'}",
            f"- {test_root / 'results.json'}",
            f"- {test_root / 'reference_info.json'}",
            f"- {snapshot_dir / 'analysis/style_dna.json'}",
            f"- {snapshot_dir / 'analysis/references/天启预报.json'}",
            f"- {snapshot_dir / 'compiled/current_context_pack.json'}",
            f"- {snapshot_dir / 'chapters/ch001/final.md'}",
            f"- {snapshot_dir / 'workflow/current_stage.json'}",
            f"- {snapshot_dir / 'workflow/progress.json'}",
            "",
        ]
    )
    return "\n".join(lines)


def _remove_project_if_exists(project_id: str) -> None:
    project_root = get_project_root(project_id)
    if project_root.exists():
        shutil.rmtree(project_root)


def _reset_test_outputs(test_root: Path) -> None:
    if test_root.exists():
        shutil.rmtree(test_root)
    test_root.mkdir(parents=True, exist_ok=True)
