from __future__ import annotations

from pathlib import Path
from typing import Any

from scripts.authoring_view import authoring_modes, load_authoring_view
from scripts.common import V2_SCHEMA_VERSION, current_timestamp, get_project_root, read_json_if_exists, write_json


BRANCH_MODE_IDS = {"booming", "same_goal_amplifier"}


def create_planning_branch(
    project_id: str,
    *,
    chapter_id: str = "ch001",
    mode_id: str,
    brief: str = "",
) -> dict[str, Any]:
    if mode_id not in BRANCH_MODE_IDS:
        raise ValueError("planning branch mode 仅支持 booming 或 same_goal_amplifier。")
    project_root = get_project_root(project_id)
    authoring_view = load_authoring_view(project_root)
    mode = _mode_contract(authoring_view, mode_id)
    chapter_root = project_root / "chapters" / chapter_id
    chapter_plan_source = read_json_if_exists(chapter_root / "chapter_plan_source.json", {})
    chapter_goal = read_json_if_exists(chapter_root / "chapter_goal.json", {})
    branch_id = f"{mode_id}:{chapter_id}:{current_timestamp()}"
    payload = {
        "schema_version": V2_SCHEMA_VERSION,
        "branch_id": branch_id,
        "mode_id": mode_id,
        "mode_name": mode.get("mode_name", mode_id),
        "chapter_id": chapter_id,
        "status": "proposal",
        "requires_user_confirm": True,
        "can_change_end_goal": bool(mode.get("can_change_end_goal", False)),
        "target_effect": mode.get("target_effect", ""),
        "forbidden_changes": mode.get("forbidden_changes", []),
        "source_authoring_view_build_id": authoring_view.get("build_id", ""),
        "source_chapter_plan_id": chapter_plan_source.get("plan_id", ""),
        "same_end_goal": _same_end_goal(chapter_goal, chapter_plan_source),
        "branch_goal": _branch_goal(mode_id, brief, chapter_goal, chapter_plan_source),
        "pressure_source": _pressure_source(mode_id, brief, chapter_goal, chapter_plan_source),
        "changed_chain": _changed_chain(mode_id, brief, chapter_plan_source),
        "amplified_steps": _amplified_steps(mode_id, chapter_plan_source),
        "pressure_curve": _pressure_curve(mode_id),
        "risk_notes": [
            "branch proposal 不直接写正式 chapter_goal/chapter_outline。",
            "必须经 planning-branch-merge 生成 chapter_planning proposal 后再 confirm。",
        ],
        "merge_notes": {
            "merge_target": "chapter_plan_source proposal",
            "preserve_end_goal": mode_id == "same_goal_amplifier",
            "requires_confirm_stage": True,
        },
        "user_brief": brief,
        "output_contract": mode.get("output_contract", {}),
        "generated_at": current_timestamp(),
    }
    branch_root = chapter_root / "planning_branches"
    branch_root.mkdir(parents=True, exist_ok=True)
    branch_path = branch_root / f"{_safe_filename(mode_id)}_{current_timestamp().replace(':', '').replace('+', 'Z')}.json"
    write_json(branch_path, payload)
    return {
        "project_id": project_id,
        "chapter_id": chapter_id,
        "mode_id": mode_id,
        "branch_file": str(branch_path.relative_to(project_root).as_posix()),
        "summary": f"{mode.get('mode_name', mode_id)} planning branch proposal 已生成：{branch_path.name}。",
    }


def create_booming(project_id: str, chapter_id: str = "ch001", brief: str = "") -> dict[str, Any]:
    return create_planning_branch(project_id, chapter_id=chapter_id, mode_id="booming", brief=brief)


def create_same_goal_amplifier(project_id: str, chapter_id: str = "ch001", brief: str = "") -> dict[str, Any]:
    return create_planning_branch(project_id, chapter_id=chapter_id, mode_id="same_goal_amplifier", brief=brief)


def _mode_contract(authoring_view: dict[str, Any], mode_id: str) -> dict[str, Any]:
    for mode in authoring_modes(authoring_view):
        if mode.get("mode_id") == mode_id:
            return mode
    raise ValueError(f"authoring_view.planning_branch_modes 未注册 mode：{mode_id}")


def _same_end_goal(chapter_goal: dict[str, Any], chapter_plan_source: dict[str, Any]) -> str:
    return (
        chapter_goal.get("ending_question")
        or (chapter_plan_source.get("ending_hook_options", [""])[0] if isinstance(chapter_plan_source.get("ending_hook_options"), list) and chapter_plan_source.get("ending_hook_options") else "")
        or chapter_goal.get("summary", "")
    )


def _branch_goal(mode_id: str, brief: str, chapter_goal: dict[str, Any], chapter_plan_source: dict[str, Any]) -> str:
    if mode_id == "booming":
        return brief or f"在“{chapter_goal.get('chapter_role') or chapter_plan_source.get('user_intent_summary', '当前章节目标')}”内部引入更强的局势引爆点。"
    return brief or f"不改变章末目标，强化“{chapter_goal.get('chapter_role') or chapter_plan_source.get('user_intent_summary', '当前章节目标')}”的过程阻力和关系拉扯。"


def _pressure_source(mode_id: str, brief: str, chapter_goal: dict[str, Any], chapter_plan_source: dict[str, Any]) -> str:
    if mode_id == "booming":
        return brief or "让外部追索、误判或隐藏代价提前压到当前行动路径上。"
    return "从既有章纲中抽取最薄弱的过程段，加压为可见阻力、误会和行动成本。"


def _changed_chain(mode_id: str, brief: str, chapter_plan_source: dict[str, Any]) -> list[dict[str, Any]]:
    axes = chapter_plan_source.get("candidate_scene_axes", [])
    if not isinstance(axes, list) or not axes:
        axes = [{"label": "当前推进", "what": chapter_plan_source.get("user_intent_summary", "推进当前章节目标")}]
    chain = []
    for index, axis in enumerate(axes[:4], start=1):
        label = axis.get("label", f"推进点{index}") if isinstance(axis, dict) else str(axis)
        if mode_id == "booming" and index == min(2, len(axes)):
            change = f"{label} 不再只是推进，而是直接触发外部压力或反噬。"
        elif mode_id == "same_goal_amplifier":
            change = f"{label} 保持终点不变，但补入更具体的阻力、误判和行动代价。"
        else:
            change = f"{label} 继续服务原章节目标。"
        chain.append({"step": index, "source_label": label, "change": change})
    return chain


def _amplified_steps(mode_id: str, chapter_plan_source: dict[str, Any]) -> list[str]:
    if mode_id == "booming":
        return ["把常规阻力升级为不可忽视的危机。", "让角色选择立刻带来可见代价。", "章末钩子必须换挡到更大问题。"]
    return ["补足行动前的阻力。", "补足行动中的误判或关系拉扯。", "补足行动后的代价和余波。"]


def _pressure_curve(mode_id: str) -> list[str]:
    if mode_id == "booming":
        return ["压迫贴脸", "局势引爆", "代价落地", "更大威胁露头"]
    return ["目标不变", "阻力加厚", "关系加压", "代价补足", "章末照旧抵达"]


def _safe_filename(value: str) -> str:
    return "".join(ch for ch in value if ch.isalnum() or ch in {"_", "-"}) or "branch"
