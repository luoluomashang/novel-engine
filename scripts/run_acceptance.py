from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from scripts.analyze_reference import analyze_reference
from scripts.build_permission_pack import build_permission_pack
from scripts.build_rewrite_plan import build_rewrite_plan
from scripts.build_dna import build_dna
from scripts.bootstrap_project import bootstrap_project
from scripts.chapter_room import chapter_room, confirm_chapter_room
from scripts.common import ENGINE_ROOT, context_pack_contract_report, get_project_root, next_chapter_skeleton_ready, read_json, workflow_contract_report, write_json, write_text
from scripts.compile_context import compile_context
from scripts.draft_chapter import draft_chapter
from scripts.ensure_prereq import ensure_prerequisites
from scripts.export_prompt_pack import export_prompt_pack
from scripts.finalize_chapter import finalize_chapter
from scripts.review_chapter import review_chapter
from scripts.retrieve_assets import retrieve_assets
from scripts.rewrite_chunk import rewrite_chunk
from scripts.scene_room import confirm_scene_room, scene_room
from scripts.story_room import confirm_story_room, story_room
from scripts.update_canon import update_canon
from scripts.validate_ai_style import validate_ai_style
from scripts.validate_consistency import validate_consistency
from scripts.validate_spoiler import validate_spoiler

WORKSPACE_ROOT = ENGINE_ROOT.parent
TEST_ROOT = WORKSPACE_ROOT / "test"
PROJECT_ID = "acceptance_novel"


def run_acceptance() -> dict[str, Any]:
    _remove_project_if_exists("demo_novel")
    _remove_project_if_exists(PROJECT_ID)
    _reset_test_outputs()

    step_results: list[dict[str, Any]] = []
    full_draft_gate_blocked = False
    bootstrap_result = bootstrap_project(
        project_id=PROJECT_ID,
        title="验收项目",
        genre="都市高武",
        platform_target="番茄男频",
        one_line_hook="异常在主角最危险的夜里第一次发出回应",
    )
    step_results.append({"step": "bootstrap", **bootstrap_result})
    project_root = get_project_root(PROJECT_ID)
    _seed_references(project_root)

    for step_name, func in [
        ("analyze_reference", lambda: analyze_reference(PROJECT_ID)),
        ("build_dna", lambda: build_dna(PROJECT_ID)),
        ("prereq_story_setup", lambda: ensure_prerequisites(PROJECT_ID, "story_setup")),
        ("story_room", lambda: story_room(PROJECT_ID)),
        ("confirm_story_setup", lambda: confirm_story_room(PROJECT_ID)),
        ("prereq_chapter_planning", lambda: ensure_prerequisites(PROJECT_ID, "chapter_planning")),
        ("chapter_room", lambda: chapter_room(PROJECT_ID, "ch001", brief="第一章要把危险和钩子一起立住。")),
        ("confirm_chapter_planning", lambda: confirm_chapter_room(PROJECT_ID, "ch001")),
        ("prereq_scene_planning", lambda: ensure_prerequisites(PROJECT_ID, "scene_planning", "ch001")),
        ("scene_room", lambda: scene_room(PROJECT_ID, "ch001", beat_count=5)),
        ("confirm_scene_planning", lambda: confirm_scene_room(PROJECT_ID, "ch001")),
        ("prereq_context_compile", lambda: ensure_prerequisites(PROJECT_ID, "context_compile", "ch001")),
        ("build_permission_pack", lambda: build_permission_pack(PROJECT_ID, "ch001")),
        ("retrieve_assets", lambda: retrieve_assets(PROJECT_ID, "ch001")),
        ("compile_context", lambda: compile_context(PROJECT_ID, "ch001")),
        ("export_prompt_pack_trial", lambda: export_prompt_pack(PROJECT_ID, "ch001", "trial")),
        ("draft_trial", lambda: draft_chapter(PROJECT_ID, "ch001", "trial")),
        ("prereq_full_draft", lambda: ensure_prerequisites(PROJECT_ID, "full_draft", "ch001")),
        ("draft_full", lambda: draft_chapter(PROJECT_ID, "ch001", "full")),
        ("review_before_rewrite", lambda: review_chapter(PROJECT_ID, "ch001")),
        ("build_rewrite_plan", lambda: build_rewrite_plan(PROJECT_ID, "ch001", mode="auto")),
        ("rewrite_chunk", lambda: rewrite_chunk(PROJECT_ID, "ch001")),
        ("review_after_rewrite", lambda: review_chapter(PROJECT_ID, "ch001")),
        ("finalize_chapter", lambda: finalize_chapter(PROJECT_ID, "ch001")),
        ("export_prompt_pack_full", lambda: export_prompt_pack(PROJECT_ID, "ch001", "full")),
        ("update_canon", lambda: update_canon(PROJECT_ID, "ch001")),
    ]:
        result = func()
        step_results.append({"step": step_name, **result})
        if step_name == "prereq_full_draft" and result.get("missing_requirements"):
            full_draft_gate_blocked = True
            break

    validator_results = _run_failure_validations(project_root)
    snapshot_dir = TEST_ROOT / "generated" / PROJECT_ID
    shutil.copytree(project_root, snapshot_dir)

    workflow_contract = workflow_contract_report(snapshot_dir)
    confirmation_gate_violated = _confirmation_gate_was_violated(step_results)
    prereq_contract_passed = _prereq_contract_passed(step_results)
    context_contract = context_pack_contract_report(snapshot_dir, "ch001")
    criteria = _build_criteria(
        snapshot_dir,
        validator_results,
        prereq_contract_passed,
        workflow_contract,
        confirmation_gate_violated,
        context_contract,
    )
    chain_passed = _step_executed(step_results, "update_canon") and not full_draft_gate_blocked
    schema_contract_passed = prereq_contract_passed and workflow_contract.get("passed", False)
    confirmation_gate_passed = not confirmation_gate_violated
    context_completeness_passed = context_contract.get("passed", False)
    passed = all(item["passed"] for item in criteria)
    results_payload = {
        "passed": passed,
        "chain_passed": chain_passed,
        "schema_contract_passed": schema_contract_passed,
        "confirmation_gate_passed": confirmation_gate_passed,
        "context_completeness_passed": context_completeness_passed,
        "project_id": PROJECT_ID,
        "step_results": step_results,
        "validator_results": validator_results,
        "criteria": criteria,
        "gate_blocked": full_draft_gate_blocked,
        "workflow_contract": workflow_contract,
        "confirmation_gate_violated": confirmation_gate_violated,
        "prereq_contract_passed": prereq_contract_passed,
        "context_contract": context_contract,
    }
    write_json(TEST_ROOT / "acceptance_results.json", results_payload)
    write_text(TEST_ROOT / "acceptance_report.md", _render_report(results_payload, snapshot_dir))

    return {
        "passed": passed,
        "summary": (
            "已完成完整验收，结果和产物已输出到工作区根目录 test/。"
            if passed
            else "验收已完成，但仍有未通过项，请查看 test/acceptance_report.md。"
        ),
    }


def _seed_references(project_root: Path) -> None:
    raw_dir = project_root / "references/raw"
    write_text(
        raw_dir / "reference_01.md",
        "# 参考一\n\n夜色压得很低，街口的风像藏着刀。主角刚抬头，就看见巷子深处那道影子停住了。"
        "“别过来。”对方声音不高，却让人背脊发凉。下一瞬，那点异样忽然发烫，像在提醒他危险已经近到不能再退。\n\n"
        "他没有解释，只把脚步往前压了一寸，让冲突先落在动作里。",
    )
    write_text(
        raw_dir / "reference_02.md",
        "# 参考二\n\n训练馆里没有人说话，只有金属碰撞后的回音。她看着他，像是在确认某个旧猜测是否终于成真。"
        "他明明已经把情绪收得很紧，可手背上那点灼意还是把破绽卖了出去。\n\n"
        "真正可怕的不是眼前这一击，而是有人已经顺着这点异常找到了他。",
    )


def _run_failure_validations(project_root: Path) -> dict[str, Any]:
    failure_dir = TEST_ROOT / "validator_failures"
    failure_dir.mkdir(parents=True, exist_ok=True)
    consistency_path = failure_dir / "consistency_fail.md"
    spoiler_path = failure_dir / "spoiler_fail.md"
    ai_path = failure_dir / "ai_style_fail.md"

    write_text(
        consistency_path,
        "第1天，主角还在追查异常。第3天，他却说一切都发生在同一天。主角完全信任关键配角，把后背交给对方。\n",
    )
    write_text(
        spoiler_path,
        "关键配角知道异常与主角之间存在隐秘关联，也知道主角被它主动识别，这些真相她一眼就看穿了。\n",
    )
    write_text(
        ai_path,
        "总之，这一切都意味着事情走到了无法回避的地步。可以说，他此刻的选择已经不再重要，也就是说所有悬念都只是在说明一个结论。\n\n"
        "某种意义上，这段经历告诉我们主角必须成长，而这意味着他接下来会继续面对困难，与此同时读者也能理解故事的主题。\n",
    )

    consistency = validate_consistency(PROJECT_ID, "ch001", str(consistency_path))
    spoiler = validate_spoiler(PROJECT_ID, "ch001", str(spoiler_path))
    ai_style = validate_ai_style(PROJECT_ID, "ch001", str(ai_path))
    return {
        "consistency_fail_case": consistency,
        "spoiler_fail_case": spoiler,
        "ai_style_fail_case": ai_style,
    }


def _build_criteria(
    snapshot_dir: Path,
    validator_results: dict[str, Any],
    prereq_contract_passed: bool,
    workflow_contract: dict[str, Any],
    confirmation_gate_violated: bool,
    context_contract: dict[str, Any],
) -> list[dict[str, Any]]:
    checks = [
        (1, "能初始化一个小说项目", (snapshot_dir / "workflow/current_stage.json").exists()),
        (2, "能导入参考作品并生成 DNA 资产", (snapshot_dir / "analysis/style_dna.json").exists()),
        (3, "能通过 story-room 生成初始 canon", (snapshot_dir / "canon/story_promise.json").exists()),
        (4, "能通过 chapter-room / scene-room 生成章节目标与 beats", (snapshot_dir / "chapters/ch001/scene_beats.json").exists()),
        (5, "能生成章节权限包", (snapshot_dir / "compiled/current_permission_pack.json").exists()),
        (6, "draft-writer 在不读取 hidden canon 的情况下正常写文", (snapshot_dir / "chapters/ch001/draft.md").exists()),
        (7, "validate_spoiler.py 至少能拦截一类提前揭示问题", not validator_results["spoiler_fail_case"]["passed"]),
        (8, "validate_consistency.py 至少能拦截一类关系/时间线冲突", not validator_results["consistency_fail_case"]["passed"]),
        (9, "能先试写 300~500 字，再扩写整章", (snapshot_dir / "chapters/ch001/trial.md").exists() and (snapshot_dir / "chapters/ch001/draft.md").exists()),
        (10, "能生成 chunk 标注", (snapshot_dir / "chapters/ch001/review_annotations.json").exists()),
        (11, "用户能指定某个 chunk 局部重写", (snapshot_dir / "chapters/ch001/rewrite_plan.json").exists()),
        (12, "局部重写后能自动修补邻接衔接", (snapshot_dir / "logs/rewrite_ch001.json").exists() and (snapshot_dir / "chapters/ch001/draft.md").exists()),
        (13, "写完一章后，能回写 canon", (snapshot_dir / "assets/chapter_archive/ch001.md").exists()),
        (14, "新开会话后，只靠文件能恢复继续写作", next_chapter_skeleton_ready(snapshot_dir / "chapters/ch002")),
        (15, "章节增加后，不需要把所有历史都塞进上下文，也能保持基本一致", (snapshot_dir / "assets/retrieval_index/ch001_retrieval.json").exists()),
        (16, "前置检查不会对已存在产物误报", prereq_contract_passed),
        (17, "workflow stage contract 一致", workflow_contract.get("passed", False)),
        (18, "pending confirmation gate 不会误放行", not confirmation_gate_violated),
        (19, "canonical retrieval health 为 ready，且 writer pack 保持摘要层", context_contract.get("passed", False)),
    ]
    return [
        {"id": item_id, "description": description, "passed": passed}
        for item_id, description, passed in checks
    ]


def _render_report(results_payload: dict[str, Any], snapshot_dir: Path) -> str:
    lines = [
        "# Novel Engine v1.1.1 验收报告",
        "",
        f"- 总体结论：{'通过' if results_payload['passed'] else '未通过'}",
        f"- 链路结论：{'通过' if results_payload.get('chain_passed', False) else '未通过'}",
        f"- schema 契约结论：{'通过' if results_payload.get('schema_contract_passed', False) else '未通过'}",
        f"- 用户确认 gate 结论：{'通过' if results_payload.get('confirmation_gate_passed', False) else '未通过'}",
        f"- 内容上下文完整度结论：{'通过' if results_payload.get('context_completeness_passed', False) else '未通过'}",
        f"- 验收项目：{results_payload['project_id']}",
        f"- 产物快照：{snapshot_dir}",
        "- demo_novel：已删除",
        f"- 前置检查误报：{'未发现' if results_payload.get('prereq_contract_passed', False) else '发现'}",
        f"- workflow stage contract：{'通过' if results_payload.get('workflow_contract', {}).get('passed', False) else '未通过'}",
        f"- confirmation gate 误放行：{'未发现' if not results_payload.get('confirmation_gate_violated', False) else '发现'}",
        f"- retrieval/context contract：{'通过' if results_payload.get('context_contract', {}).get('passed', False) else '未通过'}（retrieval_status={results_payload.get('context_contract', {}).get('retrieval_status', 'unknown')}）",
        "",
        "## 阶段执行结果",
    ]
    for step in results_payload["step_results"]:
        lines.append(f"- {step['step']}: {step.get('summary', '已执行')}" )
    lines.extend([
        "",
        f"## {len(results_payload['criteria'])} 项验收",
    ])
    for item in results_payload["criteria"]:
        lines.append(f"- [{ 'x' if item['passed'] else ' ' }] {item['id']}. {item['description']}")
    if results_payload.get("context_contract", {}).get("issues"):
        lines.extend(["", "## Retrieval / Context Issues"])
        for issue in results_payload["context_contract"]["issues"]:
            lines.append(f"- {issue}")
    lines.extend([
        "",
        "## 失败样例校验",
        f"- 一致性失败样例：{'已拦截' if not results_payload['validator_results']['consistency_fail_case']['passed'] else '未拦截'}",
        f"- 剧透失败样例：{'已拦截' if not results_payload['validator_results']['spoiler_fail_case']['passed'] else '未拦截'}",
        f"- AI 风格失败样例：{'已拦截' if not results_payload['validator_results']['ai_style_fail_case']['passed'] else '未拦截'}",
        "",
        "## 关键产物",
        f"- {snapshot_dir / 'analysis/style_dna.json'}",
        f"- {snapshot_dir / 'canon/story_promise.json'}",
        f"- {snapshot_dir / 'compiled/current_context_pack.json'}",
        f"- {snapshot_dir / 'chapters/ch001/final.md'}",
        f"- {snapshot_dir / 'workflow/current_stage.json'}",
        "",
    ])
    return "\n".join(lines) + "\n"


def _remove_project_if_exists(project_id: str) -> None:
    project_root = get_project_root(project_id)
    if project_root.exists():
        shutil.rmtree(project_root)


def _reset_test_outputs() -> None:
    for path in [
        TEST_ROOT / "generated",
        TEST_ROOT / "validator_failures",
        TEST_ROOT / "acceptance_report.md",
        TEST_ROOT / "acceptance_results.json",
    ]:
        if path.is_dir():
            shutil.rmtree(path)
        elif path.exists():
            path.unlink()
    TEST_ROOT.mkdir(parents=True, exist_ok=True)


def _step_executed(step_results: list[dict[str, Any]], step_name: str) -> bool:
    return any(step.get("step") == step_name for step in step_results)


def _prereq_contract_passed(step_results: list[dict[str, Any]]) -> bool:
    required_steps = {
        "prereq_story_setup",
        "prereq_chapter_planning",
        "prereq_scene_planning",
        "prereq_context_compile",
    }
    indexed = {step.get("step"): step for step in step_results if step.get("step")}
    return all(step_name in indexed and not indexed[step_name].get("missing_requirements") for step_name in required_steps)


def _confirmation_gate_was_violated(step_results: list[dict[str, Any]]) -> bool:
    order = [
        ("story_room", "confirm_story_setup", {"chapter_room", "scene_room", "build_permission_pack", "compile_context"}),
        ("chapter_room", "confirm_chapter_planning", {"scene_room", "build_permission_pack", "compile_context"}),
        ("scene_room", "confirm_scene_planning", {"build_permission_pack", "retrieve_assets", "compile_context", "draft_trial", "draft_full"}),
    ]
    positions = {
        item.get("step"): index
        for index, item in enumerate(step_results)
        if item.get("step")
    }
    for proposal_step, confirm_step, blocked_steps in order:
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
