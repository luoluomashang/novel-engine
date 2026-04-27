from __future__ import annotations

from pathlib import Path
from typing import Any

from scripts.chapter_room import chapter_room
from scripts.common import V2_SCHEMA_VERSION, current_timestamp, get_project_root, read_json, read_json_if_exists, write_json


def merge_planning_branch(
    project_id: str,
    *,
    chapter_id: str = "ch001",
    branch_file: str,
) -> dict[str, Any]:
    project_root = get_project_root(project_id)
    branch_path = _resolve_branch_path(project_root, chapter_id, branch_file)
    branch = read_json(branch_path)
    if branch.get("chapter_id") != chapter_id:
        raise ValueError(f"branch chapter_id={branch.get('chapter_id')} 与请求章节 {chapter_id} 不一致。")
    if branch.get("status") != "proposal":
        raise ValueError("只能 merge status=proposal 的 planning branch。")

    source_path = project_root / f"chapters/{chapter_id}/chapter_plan_source.json"
    source = read_json_if_exists(source_path, {})
    merged_source = _merge_branch_into_plan_source(chapter_id, source, branch)
    merge_dir = project_root / f"chapters/{chapter_id}/planning_branches/merged"
    merge_dir.mkdir(parents=True, exist_ok=True)
    merged_path = merge_dir / f"merged_{branch.get('mode_id', 'branch')}_{current_timestamp().replace(':', '').replace('+', 'Z')}.json"
    write_json(merged_path, merged_source)
    result = chapter_room(
        project_id=project_id,
        chapter_id=chapter_id,
        plan_source=str(merged_path),
        proposal_scope="outline-patch",
        discussion_ref=f"planning_branch:{branch.get('branch_id', branch_path.name)}",
    )
    return {
        **result,
        "branch_file": str(branch_path.relative_to(project_root).as_posix()),
        "merged_plan_source": str(merged_path.relative_to(project_root).as_posix()),
        "summary": f"planning branch 已收束为 chapter_planning proposal：{branch.get('mode_id')} -> outline-patch。",
    }


def _merge_branch_into_plan_source(chapter_id: str, source: dict[str, Any], branch: dict[str, Any]) -> dict[str, Any]:
    merged = dict(source) if isinstance(source, dict) else {}
    merged.update(
        {
            "schema_version": V2_SCHEMA_VERSION,
            "plan_id": f"chapter_plan:{chapter_id}:branch:{current_timestamp()}",
            "chapter_id": chapter_id,
            "discussion_summary": _append_text(
                merged.get("discussion_summary", ""),
                f"已合入 planning branch：{branch.get('mode_name', branch.get('mode_id', 'branch'))}。",
            ),
            "user_intent_summary": _append_text(
                merged.get("user_intent_summary", ""),
                branch.get("branch_goal", ""),
            ),
            "must_hit_events": _dedupe_list([
                *merged.get("must_hit_events", []),
                *[item.get("change", "") for item in branch.get("changed_chain", []) if isinstance(item, dict)],
            ]),
            "must_keep_constraints": _dedupe_list([
                *merged.get("must_keep_constraints", []),
                f"branch_mode:{branch.get('mode_id', '')}",
                *(["保持章末目标不变。"] if branch.get("mode_id") == "same_goal_amplifier" else []),
            ]),
            "forbidden_moves": _dedupe_list([
                *merged.get("forbidden_moves", []),
                *branch.get("forbidden_changes", []),
            ]),
            "ending_hook_options": _ending_options(merged, branch),
            "revision_notes": _dedupe_list([
                *merged.get("revision_notes", []),
                f"merged_branch:{branch.get('branch_id', '')}",
                *branch.get("amplified_steps", []),
            ]),
            "source_discussion_ref": f"planning_branch:{branch.get('branch_id', '')}",
            "planning_branch_refs": _dedupe_list([
                *merged.get("planning_branch_refs", []),
                branch.get("branch_id", ""),
            ]),
        }
    )
    axes = merged.get("candidate_scene_axes", [])
    if not isinstance(axes, list):
        axes = []
    for item in branch.get("changed_chain", []):
        if isinstance(item, dict):
            axes.append(
                {
                    "point_id": len(axes) + 1,
                    "label": item.get("source_label", "branch patch"),
                    "point_origin": f"planning_branch:{branch.get('mode_id', '')}",
                    "who": "主角",
                    "what": item.get("change", branch.get("branch_goal", "")),
                    "why": branch.get("pressure_source", ""),
                    "where": "当前章最容易承受压力的行动现场。",
                    "when": "原推进链开始变薄或泄力的时候。",
                    "how": "用可见阻力、代价或关系误判把过程压实。",
                }
            )
    merged["candidate_scene_axes"] = axes
    return merged


def _resolve_branch_path(project_root: Path, chapter_id: str, branch_file: str) -> Path:
    path = Path(branch_file)
    if path.is_absolute():
        return path
    direct = project_root / path
    if direct.exists():
        return direct
    return project_root / f"chapters/{chapter_id}/planning_branches" / branch_file


def _ending_options(source: dict[str, Any], branch: dict[str, Any]) -> list[str]:
    existing = source.get("ending_hook_options", [])
    if not isinstance(existing, list):
        existing = []
    if branch.get("mode_id") == "same_goal_amplifier" and branch.get("same_end_goal"):
        return _dedupe_list([branch.get("same_end_goal"), *existing])
    return _dedupe_list([*existing, "章末让更大的威胁或代价露头。"])


def _append_text(base: Any, addition: Any) -> str:
    parts = [str(base or "").strip(), str(addition or "").strip()]
    return " ".join(part for part in parts if part).strip()


def _dedupe_list(values: list[Any]) -> list[str]:
    result: list[str] = []
    for item in values:
        text = str(item or "").strip()
        if text and text not in result:
            result.append(text)
    return result
