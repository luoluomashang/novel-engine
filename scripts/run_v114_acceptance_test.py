from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from scripts.common import ENGINE_ROOT, read_json, write_json, write_text
from scripts.run_v112_prompt_trace_test import run_v112_prompt_trace_test
from scripts.run_v114_focused_regressions import run_v114_focused_regressions

WORKSPACE_ROOT = ENGINE_ROOT.parent
TEST_ROOT = WORKSPACE_ROOT / "test" / "v1.1.4-test"
BASELINE_ROOT = WORKSPACE_ROOT / "test" / "v1.1.2-test"


def run_v114_acceptance_test() -> dict[str, Any]:
    _reset_test_outputs()
    baseline_result = run_v112_prompt_trace_test()
    baseline_copy = TEST_ROOT / "real_chain_baseline"
    shutil.copytree(BASELINE_ROOT, baseline_copy)

    focused_result = run_v114_focused_regressions(TEST_ROOT)
    baseline_results = read_json(baseline_copy / "results.json")
    focused_results = read_json(TEST_ROOT / "focused_regressions.json")
    snapshot_dir = baseline_copy / "project_snapshot"

    main_lines = _build_main_line_checks(snapshot_dir, baseline_results, focused_results)
    main_lines[-1]["passed"] = all(item["passed"] for item in main_lines[:-1])
    main_lines[-1]["evidence"] = "前 14 项主线已映射进本报告模板，v1.1.4 acceptance 目录、统计和产物清单已生成。"
    baseline_checks = baseline_results.get("validation_checks", [])
    focused_checks = focused_results.get("checks", [])
    all_units = baseline_checks + focused_checks + main_lines
    completed_units = sum(1 for item in all_units if item.get("passed", False))
    blocking_items = [item for item in all_units if not item.get("passed", False)]
    baseline_chain_passed = baseline_results.get("chain_passed", baseline_result["passed"])
    baseline_content_quality_passed = baseline_results.get("content_quality_passed", baseline_result["passed"])
    passed = baseline_result["passed"] and focused_result["passed"] and all(item["passed"] for item in main_lines)

    new_artifacts = [
        str(TEST_ROOT / "real_chain_baseline"),
        str(TEST_ROOT / "focused_regressions.json"),
        str(TEST_ROOT / "focused_regressions.md"),
        str(TEST_ROOT / "schema_validation.json"),
        str(TEST_ROOT / "schema_validation.md"),
        str(TEST_ROOT / "schema_validation_contracts.md"),
        str(TEST_ROOT / "acceptance_results.json"),
        str(TEST_ROOT / "acceptance_report.md"),
        str(TEST_ROOT / "focused_runtime_snapshot"),
    ]
    payload = {
        "passed": passed,
        "baseline_result": baseline_result,
        "baseline_chain_passed": baseline_chain_passed,
        "baseline_content_quality_passed": baseline_content_quality_passed,
        "focused_result": focused_result,
        "main_lines": main_lines,
        "completed_units": {
            "passed": completed_units,
            "total": len(all_units),
        },
        "blocking_count": len(blocking_items),
        "blocking_items": blocking_items,
        "new_artifacts": new_artifacts,
        "baseline_report": str(baseline_copy / "validation_report.md"),
        "focused_report": str(TEST_ROOT / "focused_regressions.md"),
        "schema_report": str(TEST_ROOT / "schema_validation.md"),
    }
    write_json(TEST_ROOT / "acceptance_results.json", payload)
    write_text(TEST_ROOT / "acceptance_report.md", _render_acceptance_report(payload))
    return {
        "passed": passed,
        "summary": (
            "已完成 v1.1.4 真实链路验收，结果与报告已输出到 test/v1.1.4-test/。"
            if passed
            else "v1.1.4 真实链路验收已完成，但有未通过项，请查看 test/v1.1.4-test/acceptance_report.md。"
        ),
    }


def _build_main_line_checks(snapshot_dir: Path, baseline_results: dict[str, Any], focused_results: dict[str, Any]) -> list[dict[str, Any]]:
    prompt_checks = {item["id"]: item["passed"] for item in baseline_results.get("validation_checks", [])}
    focused_checks = {item["id"]: item["passed"] for item in focused_results.get("checks", [])}
    story_promise = read_json(snapshot_dir / "canon/story_promise.json")
    chapter_goal = read_json(snapshot_dir / "chapters/ch001/chapter_goal.json")
    chapter_outline = read_json(snapshot_dir / "chapters/ch001/chapter_outline.json")
    scene_beats = read_json(snapshot_dir / "chapters/ch001/scene_beats.json")
    return [
        _main_line(1, "章节对齐与试写 Gate", (snapshot_dir / "chapters/ch001/chapter_alignment_card.json").exists() and (snapshot_dir / "chapters/ch001/trial_report.json").exists(), "对齐卡和 trial_report 已进入真实链路基线。"),
        _main_line(2, "参考分析结构化升级", focused_checks.get("14.1", False) and focused_checks.get("14.2", False) and focused_checks.get("14.5", False), "脏文本清洗、数字关键词过滤和结构化字段 probe 已通过。"),
        _main_line(3, "DNA 编译可消费化", all((snapshot_dir / f"analysis/{name}").exists() for name in ["style_dna.json", "scene_formulas.json", "reader_hook_map.json", "banned_patterns.json", "prose_constraints.json"]), "DNA 五类资产已进入 baseline snapshot。"),
        _main_line(4, "故事立项长期承诺层", all(field in story_promise for field in ["platform_promise", "reader_payoff_cycle", "long_arc_mystery", "power_growth_track", "relationship_mainline", "world_rule_pressure"]), "story_promise 已包含长期承诺字段。"),
        _main_line(5, "章节规划合同升级", all(field in chapter_goal for field in ["chapter_function", "plot_progress", "relationship_progress", "information_release", "reader_hook_target", "ending_question"]) and bool(chapter_outline.get("contract_validation")), "chapter_goal / chapter_outline 合同字段已落盘。"),
        _main_line(6, "场景规划合同升级", scene_beats.get("coverage_validation", {}).get("passed", False) and bool(scene_beats.get("draft_consumption_map")), "scene_beats 合同字段、覆盖校验和消费映射已落盘。"),
        _main_line(7, "上下文编译与 Prompt Pack 合同升级", all((snapshot_dir / f"compiled/{name}").exists() for name in ["current_context_pack.json", "current_permission_pack.json", "prompt_pack_ch001_trial.md", "prompt_pack_ch001_full.md"]), "context pack 与 trial/full prompt pack 已进入 baseline snapshot。"),
        _main_line(8, "正文生成策略升级", prompt_checks.get(25, False) and (snapshot_dir / "logs/draft_metrics_ch001.json").exists(), "整章字数门槛与正文质量指标已通过 baseline check。"),
        _main_line(9, "审阅与标注诊断升级", focused_checks.get("14.10", False), "review_chapter focused regression 已验证 diagnostics 输出。"),
        _main_line(10, "重写与定稿链路升级", focused_checks.get("14.11", False) and focused_checks.get("14.12", False), "rewrite_chunk / finalize_chapter focused regressions 已通过。"),
        _main_line(11, "Canon 回写与 Delta 语义升级", prompt_checks.get(27, False) and prompt_checks.get(28, False), "baseline check 27/28 已验证 rich delta 与 delta-driven canon writeback。"),
        _main_line(12, "Claude Code 生产路径与回归路径契约升级", baseline_results.get("claude_code_audit", {}).get("passed", False), "Claude Code wiring audit 已通过。"),
        _main_line(13, "阶段产物 Schema 固化", focused_results.get("schema_validation", {}).get("passed", False), "schema validator、schema 报告和 schema 合同文档已生成。"),
        _main_line(14, "功能级回归与脏输入回归补齐", focused_results.get("passed", False), "v1.1.4 focused regressions 已覆盖 14.1-14.5、14.9-14.12。"),
        _main_line(15, "v1.1.4 真实链路验收与状态回填落地", False, "由本次 acceptance 总结统一决定。"),
    ]


def _main_line(line_id: int, title: str, passed: bool, evidence: str) -> dict[str, Any]:
    return {"id": line_id, "title": title, "description": title, "passed": passed, "evidence": evidence}


def _render_acceptance_report(payload: dict[str, Any]) -> str:
    lines = [
        "# Novel Engine v1.1.4 验收报告",
        "",
        f"- 总体结论：{'通过' if payload['passed'] else '未通过'}",
        f"- 基线链路结论：{'通过' if payload.get('baseline_chain_passed', False) else '未通过'}",
        f"- 基线内容质量结论：{'通过' if payload.get('baseline_content_quality_passed', False) else '未通过'}",
        f"- 最小实施单元统计：{payload['completed_units']['passed']} / {payload['completed_units']['total']}",
        f"- 阻塞项统计：{payload['blocking_count']}",
        f"- baseline 报告：{payload['baseline_report']}",
        f"- focused regression 报告：{payload['focused_report']}",
        f"- schema 报告：{payload['schema_report']}",
        "",
        "## 15 项主线映射",
    ]
    for item in payload["main_lines"]:
        lines.append(f"- [{'x' if item['passed'] else ' '}] {item['id']}. {item['title']}：{item['evidence']}")
    lines.extend(["", "## 阻塞项"])
    if payload["blocking_items"]:
        for item in payload["blocking_items"]:
            title = item.get("title") or item.get("description") or item.get("id")
            lines.append(f"- {title}")
    else:
        lines.append("- 无阻塞项。")
    lines.extend(["", "## 新增产物列表"])
    for item in payload["new_artifacts"]:
        lines.append(f"- {item}")
    return "\n".join(lines)


def _reset_test_outputs() -> None:
    if TEST_ROOT.exists():
        shutil.rmtree(TEST_ROOT)
    TEST_ROOT.mkdir(parents=True, exist_ok=True)