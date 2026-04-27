from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from scripts.analyze_reference import analyze_reference
from scripts.bootstrap_project import bootstrap_project
from scripts.common import ENGINE_ROOT, MIN_FULL_CHAPTER_CJK, count_cjk_characters, get_project_root, read_json, read_text, write_json, write_text
from scripts.finalize_chapter import finalize_chapter
from scripts.review_chapter import review_chapter
from scripts.rewrite_chunk import rewrite_chunk
from scripts.run_v112_prompt_trace_test import run_v112_prompt_trace_test
from scripts.validate_ai_style import validate_ai_style
from scripts.validate_stage_schemas import validate_stage_schemas

WORKSPACE_ROOT = ENGINE_ROOT.parent
TEST_ROOT = WORKSPACE_ROOT / "test" / "v1.1.4-test"
BASELINE_ROOT = WORKSPACE_ROOT / "test" / "v1.1.2-test"
BASELINE_SNAPSHOT = BASELINE_ROOT / "project_snapshot"

ANALYZE_PROJECT_ID = "v114_analyze_reference_probe"
RUNTIME_PROJECT_ID = "v114_runtime_focus_probe"
MISSING_CANON_PROJECT_ID = "v114_missing_canon_probe"
OUTLINE_MISMATCH_PROJECT_ID = "v114_outline_mismatch_probe"
REWRITE_PROJECT_ID = "v114_rewrite_probe"
FINALIZE_PROJECT_ID = "v114_finalize_probe"


def run_v114_focused_regressions(output_root: Path | None = None) -> dict[str, Any]:
    root = output_root or TEST_ROOT
    root.mkdir(parents=True, exist_ok=True)
    _cleanup_output_paths(root)
    _ensure_v112_snapshot()

    analyze_probe = _run_analyze_reference_probe(root)
    runtime_probe = _prepare_runtime_probe(root)
    schema_result = validate_stage_schemas(
        RUNTIME_PROJECT_ID,
        chapter_id="ch001",
        output_file=str(root / "schema_validation.json"),
    )
    missing_canon_probe = _run_missing_canon_probe(root)
    outline_mismatch_probe = _run_outline_mismatch_probe(root)
    ai_style_probe = _run_validate_ai_style_probe(root)
    review_probe = _run_review_probe()
    rewrite_probe = _run_rewrite_probe(root)
    finalize_probe = _run_finalize_probe(root)

    checks = [
        _check("14.1", "参考文本头尾杂质回归", analyze_probe["noise_removed"], analyze_probe["noise_evidence"]),
        _check("14.2", "纯数字关键词回归", analyze_probe["numeric_keywords_filtered"], analyze_probe["numeric_evidence"]),
        _check("14.3", "缺字段 canon 回归", missing_canon_probe["caught"], missing_canon_probe["evidence"]),
        _check("14.4", "outline 与 beats 不一致回归", outline_mismatch_probe["caught"], outline_mismatch_probe["evidence"]),
        _check("14.5", "analyze_reference focused regression", analyze_probe["structured_fields_ready"], analyze_probe["structured_evidence"]),
        _check("14.9", "validate_ai_style focused regression", ai_style_probe["caught"], ai_style_probe["evidence"]),
        _check("14.10", "review_chapter focused regression", review_probe["passed"], review_probe["evidence"]),
        _check("14.11", "rewrite_chunk focused regression", rewrite_probe["passed"], rewrite_probe["evidence"]),
        _check("14.12", "finalize_chapter focused regression", finalize_probe["passed"], finalize_probe["evidence"]),
    ]
    passed = all(item["passed"] for item in checks) and schema_result["passed"]
    payload = {
        "passed": passed,
        "checks": checks,
        "schema_validation": schema_result,
        "runtime_snapshot": str(root / "focused_runtime_snapshot"),
        "artifacts": [
            str(root / "focused_regressions.json"),
            str(root / "focused_regressions.md"),
            str(root / "schema_validation.json"),
            str(root / "schema_validation.md"),
            str(root / "schema_validation_contracts.md"),
            str(root / "focused_runtime_snapshot"),
        ],
    }
    write_json(root / "focused_regressions.json", payload)
    write_text(root / "focused_regressions.md", _render_focused_regressions(payload))
    _cleanup_probe_projects()
    return {
        "passed": passed,
        "summary": (
            "已完成 v1.1.4 focused regressions，脏输入与功能级回归全部通过。"
            if passed
            else "v1.1.4 focused regressions 已执行，但有未通过项，请查看 test/v1.1.4-test/focused_regressions.md。"
        ),
        "report_file": str(root / "focused_regressions.json"),
        "schema_report": schema_result["report_file"],
    }


def _run_analyze_reference_probe(root: Path) -> dict[str, Any]:
    _reset_project(ANALYZE_PROJECT_ID)
    bootstrap_project(
        project_id=ANALYZE_PROJECT_ID,
        title="v1.1.4 参考分析 probe",
        genre="都市异常冒险",
        platform_target="番茄男频",
        one_line_hook="异常先在日常边缘露头",
    )
    project_root = get_project_root(ANALYZE_PROJECT_ID)
    raw_dir = project_root / "references/raw"
    dirty_text = (
        "【用户上传内容，仅供测试】\n"
        "手机访问 txt80.com\n"
        "001 002 003 004\n"
        "夜色压得很低，街口的风像藏着刀。主角刚抬头，就看见巷子深处那道影子停住了。\n\n"
        "“别过来。”对方声音不高，却让人背脊发凉。下一瞬，黑戒指发热，像在提醒他危险已经近到不能再退。\n\n"
        "真正可怕的不是眼前这一击，而是有人已经顺着这点异常找到了他。\n"
        "本书来自 txt80.com，更多好书请访问。\n"
    )
    write_text(raw_dir / "dirty_reference.txt", dirty_text)
    analyze_reference(ANALYZE_PROJECT_ID)
    report = read_json(project_root / "analysis/references/dirty_reference.json")
    summary = read_json(project_root / "analysis/references/_summary.json")
    report_text = _compact_json(report)
    keywords = [str(item) for item in report.get("keywords", [])]
    structured_fields = [
        "opening_patterns",
        "conflict_escalation_patterns",
        "reveal_rhythm",
        "dialogue_density",
        "paragraph_pressure_modes",
        "ending_hook_patterns",
        "forbidden_expressions",
        "narrative_distance",
        "exposition_ratio",
        "action_psychology_ratio",
        "cleaning_report",
    ]
    noise_removed = all(token not in report_text for token in ["txt80.com", "用户上传", "手机访问"])
    numeric_keywords_filtered = not any(item.isdigit() for item in keywords)
    structured_fields_ready = all(field in report for field in structured_fields) and len(report.get("executable_constraints", [])) >= 8
    snapshot_dir = root / "analyze_reference_probe_snapshot"
    if snapshot_dir.exists():
        shutil.rmtree(snapshot_dir)
    shutil.copytree(project_root, snapshot_dir)
    return {
        "noise_removed": noise_removed,
        "numeric_keywords_filtered": numeric_keywords_filtered,
        "structured_fields_ready": structured_fields_ready,
        "noise_evidence": f"source_excerpt/keywords 中未再出现 txt80.com、用户上传、手机访问；cleaning_report={_compact_json(report.get('cleaning_report', {}))}",
        "numeric_evidence": f"keywords={keywords[:8]}",
        "structured_evidence": f"structured_field_coverage={summary.get('structured_field_coverage', [])}",
    }


def _prepare_runtime_probe(root: Path) -> dict[str, Any]:
    _copy_snapshot_to_project(RUNTIME_PROJECT_ID)
    snapshot_dir = root / "focused_runtime_snapshot"
    if snapshot_dir.exists():
        shutil.rmtree(snapshot_dir)
    shutil.copytree(get_project_root(RUNTIME_PROJECT_ID), snapshot_dir)
    return {"project_root": get_project_root(RUNTIME_PROJECT_ID), "snapshot_dir": snapshot_dir}


def _run_missing_canon_probe(root: Path) -> dict[str, Any]:
    _copy_snapshot_to_project(MISSING_CANON_PROJECT_ID)
    project_root = get_project_root(MISSING_CANON_PROJECT_ID)
    story_promise = read_json(project_root / "canon/story_promise.json")
    story_promise.pop("consumer_routes", None)
    write_json(project_root / "canon/story_promise.json", story_promise)
    result = validate_stage_schemas(
        MISSING_CANON_PROJECT_ID,
        chapter_id="ch001",
        output_file=str(root / "missing_canon_schema_validation.json"),
    )
    report = read_json(root / "missing_canon_schema_validation.json")
    caught = not result["passed"] and any(issue.get("type") == "schema_contract_gap" for issue in report.get("issues", []))
    return {
        "caught": caught,
        "evidence": "移除 story_promise.consumer_routes 后，schema validator 正确报出缺字段 canon 问题。",
    }


def _run_outline_mismatch_probe(root: Path) -> dict[str, Any]:
    _copy_snapshot_to_project(OUTLINE_MISMATCH_PROJECT_ID)
    project_root = get_project_root(OUTLINE_MISMATCH_PROJECT_ID)
    scene_beats = read_json(project_root / "chapters/ch001/scene_beats.json")
    scene_beats["beats"] = scene_beats.get("beats", [])[:2]
    scene_beats["draft_consumption_map"] = scene_beats.get("draft_consumption_map", [])[:2]
    write_json(project_root / "chapters/ch001/scene_beats.json", scene_beats)
    result = validate_stage_schemas(
        OUTLINE_MISMATCH_PROJECT_ID,
        chapter_id="ch001",
        output_file=str(root / "outline_mismatch_schema_validation.json"),
    )
    report = read_json(root / "outline_mismatch_schema_validation.json")
    caught = not result["passed"] and any(item.get("id") == "schema.cross.outline_beats_alignment" and not item.get("passed", False) for item in report.get("checks", []))
    return {
        "caught": caught,
        "evidence": "scene_beats 数量被缩到小于 outline 项数后，schema validator 正确报出 outline/beats 覆盖不一致。",
    }


def _run_validate_ai_style_probe(root: Path) -> dict[str, Any]:
    project_root = get_project_root(RUNTIME_PROJECT_ID)
    probe_path = root / "ai_style_fail_probe.md"
    write_text(
        probe_path,
        "总之，门口那股冷意还没散。总之，门口那股冷意还没散。\n\n"
        "总之，门口那股冷意还没散。总之，门口那股冷意还没散。\n\n"
        "“先退半步。”\n\n"
        "“先退半步。”\n",
    )
    result = validate_ai_style(RUNTIME_PROJECT_ID, "ch001", str(probe_path))
    issue_types = {item.get("type") for item in result.get("issues", [])}
    caught = (not result["passed"]) and {"summary_tone", "duplicate_paragraph", "reused_opening", "reused_dialogue"}.issubset(issue_types)
    return {
        "caught": caught,
        "evidence": f"issue_types={sorted(issue_types)}",
    }


def _run_review_probe() -> dict[str, Any]:
    result = review_chapter(RUNTIME_PROJECT_ID, "ch001")
    report = read_json(get_project_root(RUNTIME_PROJECT_ID) / "logs/review_report_ch001.json")
    diagnostics = report.get("reports", {}).get("diagnostics", {})
    required_keys = {
        "repetition_score",
        "pressure_score",
        "dialogue_effectiveness",
        "information_density",
        "pacing_efficiency",
        "ending_hook_strength",
        "exposition_heaviness",
        "problem_type_counts",
        "rewrite_problem_map",
        "chunk_count",
    }
    passed = required_keys.issubset(diagnostics) and report.get("chunk_count", 0) > 0
    return {
        "passed": passed,
        "evidence": f"diagnostics_keys={sorted(diagnostics.keys())}",
    }


def _run_rewrite_probe(root: Path) -> dict[str, Any]:
    _copy_snapshot_to_project(REWRITE_PROJECT_ID)
    project_root = get_project_root(REWRITE_PROJECT_ID)
    annotations = read_json(project_root / "chapters/ch001/review_annotations.json").get("chunks", [])
    if not annotations:
        return {"passed": False, "evidence": "review_annotations 为空，无法执行 rewrite probe。"}
    first_chunk = annotations[0]
    manual_plan = {
        "chapter_id": "ch001",
        "tasks": [
            {
                "chunk_id": first_chunk.get("chunk_id"),
                "action": "rewrite",
                "task_type": "repeated_opening",
                "source_problem_type": "repeated_opening",
                "source_index": first_chunk.get("source_index", 0),
                "instruction": "重写首句结构，避免重复起手，并保留当前关键信息。",
                "must_keep": first_chunk.get("must_keep", [])[:2],
                "problem_evidence": {
                    "problem_types": ["repeated_opening"],
                    "diagnostics": first_chunk.get("diagnostics", {}),
                    "ai_risk": ["起手重复"],
                },
                "priority": 3,
                "neighbour_fix": True,
            }
        ],
    }
    write_json(project_root / "chapters/ch001/rewrite_plan.json", manual_plan)
    draft_before = read_text(project_root / "chapters/ch001/draft.md")
    rewrite_chunk(REWRITE_PROJECT_ID, "ch001")
    draft_after = read_text(project_root / "chapters/ch001/draft.md")
    rewrite_log = read_json(project_root / "logs/rewrite_ch001.json")
    snapshot_dir = root / "rewrite_probe_snapshot"
    if snapshot_dir.exists():
        shutil.rmtree(snapshot_dir)
    shutil.copytree(project_root, snapshot_dir)
    passed = draft_before != draft_after and len(rewrite_log.get("changes", [])) == 1
    return {
        "passed": passed,
        "evidence": f"rewrite_changes={len(rewrite_log.get('changes', []))}；draft_changed={draft_before != draft_after}",
    }


def _run_finalize_probe(root: Path) -> dict[str, Any]:
    _copy_snapshot_to_project(FINALIZE_PROJECT_ID)
    project_root = get_project_root(FINALIZE_PROJECT_ID)
    draft_path = project_root / "chapters/ch001/draft.md"
    draft_text = read_text(draft_path).strip()
    if not draft_text:
        fallback_paragraph = read_text(project_root / "chapters/ch001/final.md").strip() or read_text(project_root / "chapters/ch001/trial.md").strip()
        if not fallback_paragraph:
            fallback_paragraph = "林砚把呼吸压得很低，先盯住门口那一下异样。沈霜没有继续逼问，只把视线压在他手腕上，像在等更近的危险自己露面。"
        seeded_paragraphs = [fallback_paragraph]
        while count_cjk_characters("\n\n".join(seeded_paragraphs)) < MIN_FULL_CHAPTER_CJK:
            seeded_paragraphs.append(fallback_paragraph)
        write_text(draft_path, "\n\n".join(seeded_paragraphs) + "\n")
    review_report_path = project_root / "logs/review_report_ch001.json"
    if not review_report_path.exists():
        write_json(
            review_report_path,
            {
                "passed": True,
                "blocking_issue_count": 0,
                "reports": {"diagnostics": {"ending_hook_strength": {"score": 1, "label": "weak"}}},
            },
        )
    finalize_chapter(FINALIZE_PROJECT_ID, "ch001")
    final_text = read_text(project_root / "chapters/ch001/final.md").strip()
    delta = read_json(project_root / "chapters/ch001/chapter_delta.json")
    snapshot_dir = root / "finalize_probe_snapshot"
    if snapshot_dir.exists():
        shutil.rmtree(snapshot_dir)
    shutil.copytree(project_root, snapshot_dir)
    required_fields = {
        "new_world_info",
        "relationship_changes",
        "resolved_hooks",
        "new_hooks",
        "world_rule_updates",
        "character_state_updates",
        "summary_for_next_chapter",
    }
    passed = bool(final_text) and required_fields.issubset(delta)
    return {
        "passed": passed,
        "evidence": f"delta_fields={sorted(delta.keys())}",
    }


def _ensure_v112_snapshot() -> None:
    if BASELINE_SNAPSHOT.exists() and (BASELINE_ROOT / "results.json").exists():
        return
    run_v112_prompt_trace_test()


def _copy_snapshot_to_project(project_id: str) -> None:
    _reset_project(project_id)
    shutil.copytree(BASELINE_SNAPSHOT, get_project_root(project_id))


def _reset_project(project_id: str) -> None:
    project_root = get_project_root(project_id)
    if project_root.exists():
        shutil.rmtree(project_root)


def _cleanup_output_paths(root: Path) -> None:
    for name in [
        "focused_regressions.json",
        "focused_regressions.md",
        "schema_validation.json",
        "schema_validation.md",
        "schema_validation_contracts.md",
        "missing_canon_schema_validation.json",
        "missing_canon_schema_validation.md",
        "missing_canon_schema_validation_contracts.md",
        "outline_mismatch_schema_validation.json",
        "outline_mismatch_schema_validation.md",
        "outline_mismatch_schema_validation_contracts.md",
        "ai_style_fail_probe.md",
    ]:
        path = root / name
        if path.exists():
            path.unlink()
    for name in [
        "focused_runtime_snapshot",
        "analyze_reference_probe_snapshot",
        "rewrite_probe_snapshot",
        "finalize_probe_snapshot",
    ]:
        path = root / name
        if path.exists():
            shutil.rmtree(path)


def _cleanup_probe_projects() -> None:
    for project_id in [
        ANALYZE_PROJECT_ID,
        RUNTIME_PROJECT_ID,
        MISSING_CANON_PROJECT_ID,
        OUTLINE_MISMATCH_PROJECT_ID,
        REWRITE_PROJECT_ID,
        FINALIZE_PROJECT_ID,
    ]:
        _reset_project(project_id)


def _compact_json(payload: Any) -> str:
    return json_dumps(payload)[:220]


def _check(check_id: str, description: str, passed: bool, evidence: str) -> dict[str, Any]:
    return {"id": check_id, "description": description, "passed": passed, "evidence": evidence}


def _render_focused_regressions(payload: dict[str, Any]) -> str:
    lines = [
        "# Novel Engine v1.1.4 Focused Regressions",
        "",
        f"- 总体结论：{'通过' if payload['passed'] else '未通过'}",
        f"- Schema 校验：{'通过' if payload['schema_validation']['passed'] else '未通过'}",
        f"- 运行时快照：{payload['runtime_snapshot']}",
        "",
        "## 校验项",
    ]
    for item in payload["checks"]:
        lines.append(f"- [{'x' if item['passed'] else ' '}] {item['id']} {item['description']}：{item['evidence']}")
    lines.extend(["", "## 产物"])
    for item in payload["artifacts"]:
        lines.append(f"- {item}")
    return "\n".join(lines)


def json_dumps(payload: Any) -> str:
    import json

    return json.dumps(payload, ensure_ascii=False, indent=2)