from __future__ import annotations

from pathlib import Path
from typing import Any

from scripts.common import ENGINE_ROOT, read_json, read_text, write_json, write_text
from scripts.regression.run_v200_focused_regressions import run_v200_focused_regressions
from scripts.regression.v200_support import (
    PRIMARY_V200_COMMANDS,
    TEST_ROOT,
)


def run_v200_acceptance_test(output_root: Path | None = None) -> dict[str, Any]:
    preferred_root = output_root or TEST_ROOT
    focused_result = run_v200_focused_regressions(preferred_root)
    root = Path(focused_result.get("output_root", str(preferred_root)))
    focused_payload = read_json(root / "focused_regressions.json")
    main_lines = _build_main_line_checks(focused_payload)
    completed_units = sum(1 for item in main_lines if item.get("passed", False))
    blocking_items = [item for item in main_lines if not item.get("passed", False)]
    passed = focused_result["passed"] and all(item["passed"] for item in main_lines)
    payload = {
        "passed": passed,
        "output_root": str(root),
        "preferred_output_root": str(preferred_root),
        "focused_result": focused_result,
        "focused_payload_file": str(root / "focused_regressions.json"),
        "focused_report": str(root / "focused_regressions.md"),
        "main_lines": main_lines,
        "completed_units": {
            "passed": completed_units,
            "total": len(main_lines),
        },
        "blocking_count": len(blocking_items),
        "blocking_items": blocking_items,
        "new_artifacts": [
            str(root / "focused_regressions.json"),
            str(root / "focused_regressions.md"),
            str(root / "acceptance_results.json"),
            str(root / "acceptance_report.md"),
            str(root / "chain_results.json"),
            str(root / "execution_log.md"),
            str(root / "runtime_issues.md"),
            str(root / "schema_validation.json"),
            str(root / "schema_validation.md"),
            str(root / "schema_validation_contracts.md"),
            str(root / "claude_code_audit.json"),
            str(root / "claude_code_audit.md"),
            focused_payload.get("snapshot_dir", ""),
        ],
        "project_root": focused_payload.get("project_root", ""),
        "snapshot_dir": focused_payload.get("snapshot_dir", ""),
    }
    write_json(root / "acceptance_results.json", payload)
    write_text(root / "acceptance_report.md", _render_acceptance_report(payload))
    return {
        "passed": passed,
        "summary": (
            f"已完成 v2.0.0 acceptance，结果与报告已输出到 {root}。"
            if passed
            else f"v2.0.0 acceptance 已执行，但仍有未通过项，请查看 {root / 'acceptance_report.md'}。"
        ),
        "report_file": str(root / "acceptance_results.json"),
        "output_root": str(root),
    }


def _build_main_line_checks(focused_payload: dict[str, Any]) -> list[dict[str, Any]]:
    contract = focused_payload.get("v2_contract_report", {})
    schema = focused_payload.get("schema_validation", {})
    audit = focused_payload.get("claude_audit", {})
    next_chapter_prereq = focused_payload.get("next_chapter_prereq", {})
    story_setup_proposal = focused_payload.get("story_setup_proposal_probe", {})
    story_setup_consumers = focused_payload.get("story_setup_consumer_probe", {})
    story_setup_confirm_failure = focused_payload.get("story_setup_confirm_failure_probe", {})
    story_setup_scoped_publish = focused_payload.get("story_setup_scoped_publish_probe", {})
    story_setup_lifecycle = focused_payload.get("story_setup_lifecycle_probe", {})
    planning_probe = focused_payload.get("chapter_planning_probe", {})
    schema_drift_probe = focused_payload.get("schema_drift_probe", {})
    v2_only_skill_probe = focused_payload.get("v2_only_skill_probe", {})
    discussion_contract_probe = focused_payload.get("discussion_contract_probe", {})
    skill_contract_regression = focused_payload.get("skill_contract_regression", {})
    authoring_prompt_trace_probe = focused_payload.get("authoring_prompt_trace_probe", {})
    failure_mode_route_probe = focused_payload.get("failure_mode_route_probe", {})
    branch_skill_contract_probe = focused_payload.get("branch_skill_contract_probe", {})
    execution_steps = {item.get("step"): item for item in focused_payload.get("step_results", [])}
    app_text = read_text(ENGINE_ROOT / "app.py")
    claude_text = read_text(ENGINE_ROOT / "CLAUDE.md")
    return [
        _main_line(
            1,
            "12.8.1 clean fixture 建立",
            bool(focused_payload.get("project_root")) and bool(focused_payload.get("snapshot_dir")),
            f"fixture={focused_payload.get('project_root', '')}; snapshot={focused_payload.get('snapshot_dir', '')}",
        ),
        _main_line(
            2,
            "12.8.1 story setup 资产就绪",
            contract.get("checks", {}).get("story_setup_assets_ready", False),
            str(contract.get("statuses", {})),
        ),
        _main_line(
            3,
            "12.8.1 story setup bridge 重建就绪",
            contract.get("checks", {}).get("story_setup_bridge_ready", False)
            and contract.get("checks", {}).get("story_setup_readiness_ready", False),
            str(contract.get("statuses", {})),
        ),
        _main_line(
            4,
            "12.8.1 story setup 下游 consumer 已可读取 effective views 与 compiled packs",
            contract.get("checks", {}).get("story_setup_consumers_ready", False)
            and story_setup_consumers.get("passed", False),
            str(story_setup_consumers),
        ),
        _main_line(
            5,
            "12.8.1 story setup workflow 已正确推进到 chapter_planning",
            contract.get("checks", {}).get("story_setup_workflow_advanced", False)
            and story_setup_proposal.get("workflow_stage_after_confirm") == "chapter_planning",
            str(story_setup_proposal),
        ),
        _main_line(
            6,
            "12.8.1 story setup 已支持 asset-level proposal 与 scoped publish",
            story_setup_scoped_publish.get("passed", False),
            str(story_setup_scoped_publish),
        ),
        _main_line(
            7,
            "12.8.1 lifecycle_status / manifest / thread active-only 链已收口",
            story_setup_lifecycle.get("passed", False),
            str(story_setup_lifecycle),
        ),
        _main_line(
            8,
            "12.8.2 focused regression 主链闭环",
            focused_payload.get("chain_passed", False)
            and execution_steps.get("finalize_chapter", {}).get("status") == "passed"
            and execution_steps.get("update_canon", {}).get("status") == "passed",
            focused_payload.get("focused_report", execution_steps.get("update_canon", {}).get("summary", "")),
        ),
        _main_line(
            9,
            "12.8.2 runtime facts / evidence / apply report 完整并清空冲突",
            contract.get("checks", {}).get("runtime_fact_chain_ready", False)
            and contract.get("checks", {}).get("runtime_conflict_clear", False),
            str(contract.get("statuses", {})),
        ),
        _main_line(
            10,
            "12.8.3 acceptance 样例具备下一章自动起步能力",
            contract.get("checks", {}).get("next_chapter_ready", False)
            and not next_chapter_prereq.get("missing_requirements"),
            str(next_chapter_prereq.get("missing_requirements", [])),
        ),
        _main_line(
            11,
            "12.8.3 v2 schema validation 全链通过",
            schema.get("passed", False),
            schema.get("summary", ""),
        ),
        _main_line(
            12,
            "12.8.3 story setup 负向保护有效：confirm 失败不推进 workflow，schema_drift 会被硬拦截",
            story_setup_confirm_failure.get("passed", False) and schema_drift_probe.get("passed", False),
            f"confirm_failure={story_setup_confirm_failure}; schema_drift={schema_drift_probe}",
        ),
        _main_line(
            13,
            "12.8.3 story setup v2-only docs / skills / audit 硬约束通过",
            audit.get("passed", False) and v2_only_skill_probe.get("passed", False),
            f"audit={audit.get('summary', '')}; v2_only={v2_only_skill_probe}",
        ),
        _main_line(
            14,
            "12.8.3 chapter/scene planning 已由 planning source 驱动，并显式暴露 scope 与 fallback trace",
            planning_probe.get("passed", False)
            and planning_probe.get("chapter_plan_source_ready", False)
            and planning_probe.get("scene_plan_source_ready", False)
            and planning_probe.get("chapter_projector_primary_source") == "explicit"
            and planning_probe.get("scene_projector_primary_source") == "explicit"
            and set(planning_probe.get("chapter_fallback_fields", [])).issubset({"revision_notes"})
            and set(planning_probe.get("scene_fallback_fields", [])).issubset({"revision_notes"}),
            (
                f"chapter_ready={planning_probe.get('chapter_plan_source_ready', False)}; "
                f"scene_ready={planning_probe.get('scene_plan_source_ready', False)}; "
                f"chapter_primary={planning_probe.get('chapter_projector_primary_source', 'missing')}; "
                f"scene_primary={planning_probe.get('scene_projector_primary_source', 'missing')}; "
                f"chapter_fallback_fields={planning_probe.get('chapter_fallback_fields', [])}; "
                f"scene_fallback_fields={planning_probe.get('scene_fallback_fields', [])}; "
                f"chapter_scope={planning_probe.get('chapter_confirm_scope', 'missing')}; "
                f"scene_scope={planning_probe.get('scene_confirm_scope', 'missing')}"
            ),
        ),
        _main_line(
            15,
            "12.8.3 discussion agents / planning discussion agents / scoped proposal skills / standalone plan-revise entry / CLAUDE contract 已就绪",
            discussion_contract_probe.get("passed", False),
            str(discussion_contract_probe),
        ),
        _main_line(
            16,
            "12.8.4 app.py 与 CLAUDE.md 已把 v200 设为主回归入口",
            all(command in app_text for command in PRIMARY_V200_COMMANDS)
            and all(command in claude_text for command in PRIMARY_V200_COMMANDS),
            "; ".join(PRIMARY_V200_COMMANDS),
        ),
        _main_line(
            17,
            "15.9 authoring_view readiness 已显式通过",
            contract.get("checks", {}).get("authoring_setup_assets_ready", False)
            and contract.get("statuses", {}).get("effective_authoring_view_consumer_ready", False),
            str(contract.get("statuses", {})),
        ),
        _main_line(
            18,
            "15.9 consumer cutover 已显式通过",
            failure_mode_route_probe.get("checks", {}).get("context_authoring_contract", False)
            and failure_mode_route_probe.get("checks", {}).get("chapter_authoring_contract", False)
            and failure_mode_route_probe.get("checks", {}).get("scene_authoring_contract", False),
            str(failure_mode_route_probe),
        ),
        _main_line(
            19,
            "15.9 branch contract 已显式通过",
            branch_skill_contract_probe.get("passed", False),
            str(branch_skill_contract_probe),
        ),
        _main_line(
            20,
            "15.9 final failure-mode review 已显式通过",
            failure_mode_route_probe.get("checks", {}).get("finalize_failure_mode", False)
            and failure_mode_route_probe.get("checks", {}).get("review_failure_mode", False)
            and failure_mode_route_probe.get("checks", {}).get("prompt_authoring_contract", False),
            str(failure_mode_route_probe),
        ),
        _main_line(
            21,
            "15.9 skill contract regression 与 authoring prompt trace 已显式通过",
            skill_contract_regression.get("passed", False)
            and authoring_prompt_trace_probe.get("passed", False),
            f"skill={skill_contract_regression.get('summary', '')}; prompt_trace={authoring_prompt_trace_probe}",
        ),
    ]


def _main_line(line_id: int, title: str, passed: bool, evidence: str) -> dict[str, Any]:
    return {
        "id": line_id,
        "title": title,
        "description": title,
        "passed": passed,
        "evidence": evidence,
    }


def _render_acceptance_report(payload: dict[str, Any]) -> str:
    lines = [
        "# Novel Engine v2.0.0 Acceptance Report",
        "",
        f"- Overall: {'passed' if payload['passed'] else 'failed'}",
        f"- Completed units: {payload['completed_units']['passed']} / {payload['completed_units']['total']}",
        f"- Blocking count: {payload['blocking_count']}",
        f"- Focused report: {payload['focused_report']}",
        f"- Project root: {payload['project_root']}",
        f"- Snapshot: {payload['snapshot_dir']}",
        "",
        "## Main lines",
    ]
    for item in payload['main_lines']:
        lines.append(
            f"- [{'x' if item['passed'] else ' '}] {item['id']}. {item['title']}: {item['evidence']}"
        )
    lines.extend(["", "## Blocking items"])
    if payload['blocking_items']:
        for item in payload['blocking_items']:
            lines.append(f"- {item['title']}")
    else:
        lines.append("- None.")
    lines.extend(["", "## Artifacts"])
    for item in payload['new_artifacts']:
        lines.append(f"- {item}")
    lines.append("")
    return "\n".join(lines)
