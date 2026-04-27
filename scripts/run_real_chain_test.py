from __future__ import annotations

import shutil
import time
from pathlib import Path
from typing import Any, Callable

from scripts.analyze_reference import analyze_reference
from scripts.audit_claude_code_setup import audit_claude_code_setup
from scripts.build_permission_pack import build_permission_pack
from scripts.build_rewrite_plan import build_rewrite_plan
from scripts.build_dna import build_dna
from scripts.bootstrap_project import bootstrap_project
from scripts.chapter_room import chapter_room
from scripts.chapter_room import confirm_chapter_room
from scripts.common import (
    ENGINE_ROOT,
    count_cjk_characters,
    excerpt,
    get_project_root,
    next_chapter_skeleton_ready,
    read_json,
    read_text,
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
from scripts.scene_room import scene_room
from scripts.scene_room import confirm_scene_room
from scripts.story_room import confirm_story_room, story_room
from scripts.update_canon import update_canon
from scripts.validate_ai_style import validate_ai_style
from scripts.validate_consistency import validate_consistency
from scripts.validate_spoiler import validate_spoiler

WORKSPACE_ROOT = ENGINE_ROOT.parent
TEST_ROOT = WORKSPACE_ROOT / "test" / "v1.1.1-test"
PROJECT_ID = "v111_real_chain_test"
REFERENCE_FILE = WORKSPACE_ROOT / "天启预报.txt"


def run_real_chain_test() -> dict[str, Any]:
    _remove_project_if_exists(PROJECT_ID)
    _reset_test_outputs()

    issues: list[dict[str, Any]] = []
    step_results: list[dict[str, Any]] = []
    full_draft_gate_blocked = False

    if not REFERENCE_FILE.exists():
        raise FileNotFoundError(f"未找到真实参考文本：{REFERENCE_FILE}")

    bootstrap_result = _run_step(
        "bootstrap",
        lambda: bootstrap_project(
            project_id=PROJECT_ID,
            title="v1.1.1 真实链路测试项目",
            genre="都市异常冒险",
            platform_target="番茄男频",
            one_line_hook="日常之后的异常世界忽然向普通人开口",
        ),
        step_results,
        issues,
    )
    project_root = get_project_root(PROJECT_ID)
    _seed_reference(project_root)
    _write_reference_info(project_root)

    prechecks = [
        ("prereq_reference_analysis", lambda: ensure_prerequisites(PROJECT_ID, "reference_analysis")),
        ("analyze_reference", lambda: analyze_reference(PROJECT_ID)),
        ("prereq_dna_build", lambda: ensure_prerequisites(PROJECT_ID, "dna_build")),
        ("build_dna", lambda: build_dna(PROJECT_ID)),
        ("prereq_story_setup", lambda: ensure_prerequisites(PROJECT_ID, "story_setup")),
        (
            "story_room",
            lambda: story_room(
                PROJECT_ID,
                title="灰境回声",
                genre="都市异常冒险",
                platform_target="番茄男频",
                one_line_hook="在日常之后的异常世界里，主角第一次听见深渊向自己说话",
                main_drive="主角被迫踏入现境之外的危险秩序，在求生中接近更大的灾厄真相",
            ),
        ),
        ("confirm_story_setup", lambda: confirm_story_room(PROJECT_ID)),
        ("prereq_chapter_planning", lambda: ensure_prerequisites(PROJECT_ID, "chapter_planning")),
        (
            "chapter_room",
            lambda: chapter_room(
                PROJECT_ID,
                "ch001",
                brief="第一章要立住危险世界的门缝感、普通人被卷入的压迫感，以及段尾追更钩子。",
            ),
        ),
        ("confirm_chapter_planning", lambda: confirm_chapter_room(PROJECT_ID, "ch001")),
        ("prereq_scene_planning", lambda: ensure_prerequisites(PROJECT_ID, "scene_planning")),
        ("scene_room", lambda: scene_room(PROJECT_ID, "ch001", beat_count=6)),
        ("confirm_scene_planning", lambda: confirm_scene_room(PROJECT_ID, "ch001")),
        ("prereq_context_compile", lambda: ensure_prerequisites(PROJECT_ID, "context_compile")),
        ("build_permission_pack", lambda: build_permission_pack(PROJECT_ID, "ch001")),
        ("retrieve_assets", lambda: retrieve_assets(PROJECT_ID, "ch001")),
        ("compile_context", lambda: compile_context(PROJECT_ID, "ch001")),
        ("prereq_trial_draft", lambda: ensure_prerequisites(PROJECT_ID, "trial_draft")),
        ("export_prompt_pack_trial", lambda: export_prompt_pack(PROJECT_ID, "ch001", "trial")),
        ("draft_trial", lambda: draft_chapter(PROJECT_ID, "ch001", "trial")),
        ("prereq_full_draft", lambda: ensure_prerequisites(PROJECT_ID, "full_draft")),
        ("draft_full", lambda: draft_chapter(PROJECT_ID, "ch001", "full")),
        ("review_before_rewrite", lambda: review_chapter(PROJECT_ID, "ch001")),
        ("build_rewrite_plan", lambda: build_rewrite_plan(PROJECT_ID, "ch001", mode="auto")),
        ("rewrite_chunk", lambda: rewrite_chunk(PROJECT_ID, "ch001")),
        ("review_after_rewrite", lambda: review_chapter(PROJECT_ID, "ch001")),
        ("finalize_chapter", lambda: finalize_chapter(PROJECT_ID, "ch001")),
        ("export_prompt_pack_full", lambda: export_prompt_pack(PROJECT_ID, "ch001", "full")),
        ("prereq_canon_update", lambda: ensure_prerequisites(PROJECT_ID, "canon_update")),
        ("update_canon", lambda: update_canon(PROJECT_ID, "ch001")),
    ]

    for step_name, func in prechecks:
        step_result = _run_step(step_name, func, step_results, issues)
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

    validation_results = _run_validations(project_root, run_actual=not full_draft_gate_blocked)
    claude_audit_step = _run_step(
        "audit_claude_code_setup",
        lambda: audit_claude_code_setup(TEST_ROOT / "claude_code_audit.json"),
        step_results,
        issues,
    )
    claude_audit = {
        key: value
        for key, value in claude_audit_step.items()
        if key not in {"step", "status", "duration_ms"}
    }
    issues.extend(_collect_runtime_issues(project_root, validation_results))
    issues.extend(_collect_claude_code_issues(claude_audit))

    snapshot_dir = TEST_ROOT / "project_snapshot"
    shutil.copytree(project_root, snapshot_dir)
    write_text(TEST_ROOT / "claude_code_audit.md", _render_claude_code_audit(claude_audit))

    validation_checks = _build_validation_checks(
        snapshot_dir,
        validation_results,
        claude_audit,
        gate_violated=_gate_was_violated(step_results),
    )
    passed = all(item["passed"] for item in validation_checks)

    results_payload = {
        "passed": passed,
        "project_id": PROJECT_ID,
        "reference_file": str(REFERENCE_FILE),
        "step_results": step_results,
        "issues": issues,
        "validation_results": validation_results,
        "claude_code_audit": claude_audit,
        "validation_checks": validation_checks,
    }
    write_json(TEST_ROOT / "results.json", results_payload)
    write_text(TEST_ROOT / "execution_log.md", _render_execution_log(step_results))
    write_text(TEST_ROOT / "issues.md", _render_issues(issues))
    write_text(
        TEST_ROOT / "validation_report.md",
        _render_validation_report(results_payload, snapshot_dir),
    )

    _remove_project_if_exists(PROJECT_ID)
    return {
        "passed": passed,
        "summary": (
            "已完成真实链路测试，所有产物已输出到 test/v1.1.1-test/。"
            if passed
            else "真实链路测试已完成，但有未通过项，请查看 test/v1.1.1-test/validation_report.md。"
        ),
    }


def _run_step(
    step_name: str,
    func: Callable[[], dict[str, Any]],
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
        raise


def _seed_reference(project_root: Path) -> None:
    target = project_root / "references/raw/天启预报.txt"
    shutil.copy2(REFERENCE_FILE, target)


def _write_reference_info(project_root: Path) -> None:
    text = read_text(REFERENCE_FILE)
    payload = {
        "source_path": str(REFERENCE_FILE),
        "file_name": REFERENCE_FILE.name,
        "size_bytes": REFERENCE_FILE.stat().st_size,
        "char_count": count_cjk_characters(text),
        "head_excerpt": excerpt(text[:800], 180),
    }
    write_json(TEST_ROOT / "reference_info.json", payload)
    write_json(project_root / "logs/reference_info.json", payload)


def _run_validations(project_root: Path, run_actual: bool = True) -> dict[str, Any]:
    failure_dir = TEST_ROOT / "validator_failures"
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
        "她知道异常与主角之间存在隐秘关联，也知道主角被它主动识别，这些真相她一眼就看穿了。\n",
    )
    write_text(
        ai_path,
        "总之，这一切都意味着事情走到了无法回避的地步。可以说，他此刻的选择已经不再重要，也就是说所有悬念都只是在说明一个结论。\n\n"
        "某种意义上，这段经历告诉我们主角必须成长，而这意味着他接下来会继续面对困难，与此同时读者也能理解故事的主题。\n",
    )

    return {
        "consistency_actual": validate_consistency(PROJECT_ID, "ch001") if run_actual else _skipped_actual_validation("一致性检查未执行：trial gate 未通过，未进入 full draft。"),
        "spoiler_actual": validate_spoiler(PROJECT_ID, "ch001") if run_actual else _skipped_actual_validation("剧透检查未执行：trial gate 未通过，未进入 full draft。"),
        "ai_style_actual": validate_ai_style(PROJECT_ID, "ch001") if run_actual else _skipped_actual_validation("AI 风格检查未执行：trial gate 未通过，未进入 full draft。"),
        "consistency_fail_case": validate_consistency(PROJECT_ID, "ch001", str(consistency_path)),
        "spoiler_fail_case": validate_spoiler(PROJECT_ID, "ch001", str(spoiler_path)),
        "ai_style_fail_case": validate_ai_style(PROJECT_ID, "ch001", str(ai_path)),
    }


def _collect_runtime_issues(project_root: Path, validation_results: dict[str, Any]) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    parsed_reference = read_json(project_root / "references/parsed/天启预报.json")
    if parsed_reference.get("normalization_notes"):
        issues.append(
            {
                "type": "reference_cleanup",
                "stage": "analyze_reference",
                "severity": "medium",
                "message": "真实参考文本包含站点声明和上传前缀，已在分析前清洗。",
                "details": parsed_reference.get("normalization_notes"),
            }
        )

    combined_keywords = read_json(project_root / "analysis/references/_summary.json").get("combined_keywords", [])
    polluted = [word for word in combined_keywords if word.lower() in {"txt80", "用户上传", "声明"}]
    if polluted:
        issues.append(
            {
                "type": "reference_pollution",
                "stage": "build_dna",
                "severity": "medium",
                "message": "参考拆解结果仍混入站点或上传元信息关键词。",
                "details": polluted,
            }
        )

    rewrite_plan_path = project_root / "chapters/ch001/rewrite_plan.json"
    if rewrite_plan_path.exists():
        rewrite_plan = read_json(rewrite_plan_path)
    else:
        rewrite_plan = {}
    if rewrite_plan.get("tasks"):
        issues.append(
            {
                "type": "non_blocking_rewrite_tasks",
                "stage": "build_rewrite_plan",
                "severity": "low",
                "message": f"首次正文仍生成了 {len(rewrite_plan['tasks'])} 个非阻塞修订任务，说明初稿还需人工或自动修整。",
            }
        )

    for key in ["consistency_actual", "spoiler_actual", "ai_style_actual"]:
        result = validation_results[key]
        if not result.get("passed", False):
            issues.append(
                {
                    "type": key,
                    "stage": key,
                    "severity": "high",
                    "message": result.get("summary", "校验未通过"),
                    "details": result.get("issues", []),
                }
            )
    return issues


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


def _build_validation_checks(
    snapshot_dir: Path,
    validation_results: dict[str, Any],
    claude_audit: dict[str, Any],
    gate_violated: bool,
) -> list[dict[str, Any]]:
    checks = [
        (1, "真实参考文本已导入并落盘", (snapshot_dir / "references/raw/天启预报.txt").exists()),
        (2, "参考拆解结果已生成", (snapshot_dir / "analysis/references/天启预报.json").exists()),
        (3, "DNA 资产已生成", (snapshot_dir / "analysis/style_dna.json").exists()),
        (4, "故事立项 canon 已生成", (snapshot_dir / "canon/story_promise.json").exists()),
        (5, "章节规划与场景规划已完成", (snapshot_dir / "chapters/ch001/scene_beats.json").exists()),
        (6, "权限包与上下文包已生成", (snapshot_dir / "compiled/current_context_pack.json").exists() and (snapshot_dir / "compiled/current_permission_pack.json").exists()),
        (7, "试写与整章正文都已生成", (snapshot_dir / "chapters/ch001/trial.md").exists() and (snapshot_dir / "chapters/ch001/draft.md").exists()),
        (8, "审阅与 chunk 标注已完成", (snapshot_dir / "chapters/ch001/review_annotations.json").exists()),
        (9, "rewrite plan 与局部重写日志已生成", (snapshot_dir / "chapters/ch001/rewrite_plan.json").exists() and (snapshot_dir / "logs/rewrite_ch001.json").exists()),
        (10, "final.md 与 chapter_delta.json 已生成", (snapshot_dir / "chapters/ch001/final.md").exists() and (snapshot_dir / "chapters/ch001/chapter_delta.json").exists()),
        (11, "canon 已回写并存档章节", (snapshot_dir / "assets/chapter_archive/ch001.md").exists()),
        (12, "下一章骨架已自动准备", next_chapter_skeleton_ready(snapshot_dir / "chapters/ch002")),
        (13, "真实正文一致性校验通过", validation_results["consistency_actual"]["passed"]),
        (14, "真实正文剧透校验通过", validation_results["spoiler_actual"]["passed"]),
        (15, "真实正文 AI 风格校验通过", validation_results["ai_style_actual"]["passed"]),
        (16, "失败样例的一致性问题能被拦截", not validation_results["consistency_fail_case"]["passed"]),
        (17, "失败样例的剧透问题能被拦截", not validation_results["spoiler_fail_case"]["passed"]),
        (18, "失败样例的 AI 风格问题能被拦截", not validation_results["ai_style_fail_case"]["passed"]),
        (19, "Claude Code skills 与默认 orchestrator 配置已通过审计", claude_audit.get("passed", False)),
        (20, "Claude Code 配置审计结果已输出到 test 目录", (TEST_ROOT / "claude_code_audit.json").exists() and (TEST_ROOT / "claude_code_audit.md").exists()),
        (21, "trial gate 未被违反", not gate_violated),
    ]
    return [
        {"id": item_id, "description": description, "passed": passed}
        for item_id, description, passed in checks
    ]


def _is_full_draft_gate_blocked(step_name: str, step_result: dict[str, Any]) -> bool:
    return step_name == "prereq_full_draft" and bool(step_result.get("missing_requirements"))


def _gate_was_violated(step_results: list[dict[str, Any]]) -> bool:
    for index, item in enumerate(step_results):
        if _is_full_draft_gate_blocked(item.get("step", ""), item):
            return any(
                step.get("step") in {"draft_full", "review_before_rewrite", "build_rewrite_plan", "rewrite_chunk", "review_after_rewrite", "finalize_chapter", "export_prompt_pack_full", "prereq_canon_update", "update_canon"}
                for step in step_results[index + 1 :]
            )
    return False


def _skipped_actual_validation(summary: str) -> dict[str, Any]:
    return {"passed": False, "summary": summary, "issues": [], "skipped": True}


def _render_execution_log(step_results: list[dict[str, Any]]) -> str:
    lines = ["# 执行日志", ""]
    for item in step_results:
        line = (
            f"- {item['step']}: {item['status']}，"
            f"耗时 {item.get('duration_ms', 0)} ms"
        )
        if item.get("summary"):
            line += f"，摘要：{item['summary']}"
        if item.get("error"):
            line += f"，错误：{item['error']}"
        lines.append(line)
    lines.append("")
    return "\n".join(lines)


def _render_issues(issues: list[dict[str, Any]]) -> str:
    lines = ["# 执行中发现的问题", ""]
    if not issues:
        lines.append("- 本轮执行未发现额外问题。")
        lines.append("")
        return "\n".join(lines)
    for issue in issues:
        lines.append(
            f"- [{issue['severity']}] {issue['stage']}: {issue['message']}"
        )
        if issue.get("details"):
            lines.append(f"  细节：{issue['details']}")
    lines.append("")
    return "\n".join(lines)


def _render_claude_code_audit(claude_audit: dict[str, Any]) -> str:
    lines = ["# Claude Code 配置审计", ""]
    lines.append(f"- 审计结论：{'通过' if claude_audit.get('passed') else '未通过'}")
    lines.append(f"- 摘要：{claude_audit.get('summary', '无摘要')}")
    lines.append("")
    lines.append("## 检查项")
    for item in claude_audit.get("checks", []):
        lines.append(f"- [{'x' if item.get('passed') else ' '}] {item.get('id')}: {item.get('description')}")
    lines.append("")
    lines.append("## 问题")
    if claude_audit.get("issues"):
        for issue in claude_audit["issues"]:
            lines.append(f"- [{issue.get('severity', 'medium')}] {issue.get('message', '未命名问题')}")
    else:
        lines.append("- 本轮未发现配置问题。")
    lines.append("")
    return "\n".join(lines)


def _render_validation_report(results_payload: dict[str, Any], snapshot_dir: Path) -> str:
    lines = [
        "# v1.1.1 真实链路测试验证报告",
        "",
        f"- 总体结论：{'通过' if results_payload['passed'] else '未通过'}",
        f"- 测试项目：{results_payload['project_id']}",
        f"- 真实参考文本：{REFERENCE_FILE.name}",
        f"- 输出目录：{TEST_ROOT}",
        f"- 项目快照：{snapshot_dir}",
        "",
        "## 测试范围",
        "- 使用真实参考文本《天启预报》进行对标分析，不使用合成参考片段。",
        "- 跑通初始化、参考拆解、DNA 编译、故事立项、章节规划、场景规划、权限包、上下文编译、试写、整章生成、审阅、重写、定稿、回写真相层。",
        "- 同时验证一致性、剧透和 AI 风格校验器对失败样例的拦截能力。",
        "- 同时审计 Claude Code skills、custom agents 与默认 orchestrator 的 wiring 是否符合当前仓库预期。",
        "",
        "## 执行中发现的问题",
    ]
    if results_payload["issues"]:
        for issue in results_payload["issues"]:
            lines.append(f"- [{issue['severity']}] {issue['stage']}: {issue['message']}")
    else:
        lines.append("- 无额外问题。")
    lines.extend([
        "",
        "## 验证项",
    ])
    for item in results_payload["validation_checks"]:
        lines.append(f"- [{'x' if item['passed'] else ' '}] {item['id']}. {item['description']}")
    lines.extend([
        "",
        "## 真实正文校验结果",
        f"- 一致性：{results_payload['validation_results']['consistency_actual']['summary']}",
        f"- 剧透：{results_payload['validation_results']['spoiler_actual']['summary']}",
        f"- AI 风格：{results_payload['validation_results']['ai_style_actual']['summary']}",
        "",
        "## 失败样例校验结果",
        f"- 一致性失败样例：{results_payload['validation_results']['consistency_fail_case']['summary']}",
        f"- 剧透失败样例：{results_payload['validation_results']['spoiler_fail_case']['summary']}",
        f"- AI 风格失败样例：{results_payload['validation_results']['ai_style_fail_case']['summary']}",
        "",
        "## Claude Code 配置审计",
        f"- 审计结论：{results_payload['claude_code_audit']['summary']}",
        f"- 默认 agent：{results_payload['claude_code_audit'].get('settings', {}).get('agent', '未设置')}",
        f"- skills 数量：{results_payload['claude_code_audit'].get('skills', {}).get('count', 0)}",
        f"- agents 数量：{results_payload['claude_code_audit'].get('agents', {}).get('count', 0)}",
        "",
        "## 关键测试文件",
        f"- {TEST_ROOT / 'execution_log.md'}",
        f"- {TEST_ROOT / 'claude_code_audit.json'}",
        f"- {TEST_ROOT / 'claude_code_audit.md'}",
        f"- {TEST_ROOT / 'issues.md'}",
        f"- {TEST_ROOT / 'results.json'}",
        f"- {TEST_ROOT / 'reference_info.json'}",
        f"- {snapshot_dir / 'analysis/style_dna.json'}",
        f"- {snapshot_dir / 'analysis/references/天启预报.json'}",
        f"- {snapshot_dir / 'compiled/current_context_pack.json'}",
        f"- {snapshot_dir / 'chapters/ch001/final.md'}",
        f"- {snapshot_dir / 'workflow/current_stage.json'}",
        "",
    ])
    return "\n".join(lines)


def _remove_project_if_exists(project_id: str) -> None:
    project_root = get_project_root(project_id)
    if project_root.exists():
        shutil.rmtree(project_root)


def _reset_test_outputs() -> None:
    if TEST_ROOT.exists():
        shutil.rmtree(TEST_ROOT)
    TEST_ROOT.mkdir(parents=True, exist_ok=True)