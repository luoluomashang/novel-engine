from __future__ import annotations

from typing import Any

from scripts.bridge.rebuild_published_views import rebuild_published_views
from scripts.bridge.merge_runtime_facts import analyze_runtime_fact_conflicts
from scripts.common import (
    V2_SCHEMA_VERSION,
    current_timestamp,
    ensure_chapter_structure,
    get_project_root,
    next_chapter_id,
    published_effective_views_root,
    read_json,
    runtime_apply_reports_root,
    runtime_chapter_deltas_root,
    runtime_view_change_evidence_root,
    write_json,
    write_text,
)


def update_canon(
    project_id: str,
    chapter_id: str = "ch001",
) -> dict[str, Any]:
    project_root = get_project_root(project_id)
    delta_path = runtime_chapter_deltas_root(project_root) / f"{chapter_id}.json"
    evidence_path = runtime_view_change_evidence_root(project_root) / f"{chapter_id}.json"
    final_path = project_root / f"chapters/{chapter_id}/final.md"
    if not delta_path.exists():
        raise FileNotFoundError(f"未找到 runtime chapter_delta.json: {delta_path}")
    if not evidence_path.exists():
        raise FileNotFoundError(f"未找到 view_change_evidence: {evidence_path}")
    if not final_path.exists():
        raise FileNotFoundError(f"未找到 final.md: {final_path}")

    delta = read_json(delta_path)
    evidence = read_json(evidence_path)
    runtime_analysis = analyze_runtime_fact_conflicts(project_root)
    current_conflicts = _current_chapter_conflicts(runtime_analysis, chapter_id)
    if current_conflicts:
        _write_apply_report(
            project_root,
            chapter_id,
            delta,
            evidence,
            {
                "build_id": "",
                "applied_fact_ids": runtime_analysis.get("applied_fact_ids", []),
                "rejected_fact_ids": runtime_analysis.get("rejected_fact_ids", []),
                "conflicted_fact_ids": runtime_analysis.get("conflicted_fact_ids", []),
                "conflicts": current_conflicts,
            },
        )
        raise RuntimeError(
            f"{chapter_id} 的 runtime facts 存在硬冲突，已停止 update-canon。请先处理 workflow/runtime_conflict_report.json 或 apply report。"
        )

    _archive_final_chapter(project_root, chapter_id, final_path.read_text(encoding="utf-8"))
    _update_recent_summary(project_root, delta)
    rebuild_result = rebuild_published_views(project_id)
    _write_apply_report(project_root, chapter_id, delta, evidence, rebuild_result)
    _update_workflow(project_root, chapter_id)
    _prepare_next_chapter(project_root, chapter_id)

    return {
        "project_id": project_id,
        "chapter_id": chapter_id,
        "summary": (
            f"已完成 {chapter_id} 的 runtime facts 应用。"
            "effective views、apply report、workflow 状态与下一章骨架已同步。"
        ),
    }


def _archive_final_chapter(project_root, chapter_id: str, final_text: str) -> None:
    archive_path = project_root / f"assets/chapter_archive/{chapter_id}.md"
    write_text(archive_path, final_text if final_text.endswith("\n") else final_text + "\n")


def _update_recent_summary(project_root, delta: dict[str, Any]) -> None:
    summary = delta.get("summary_for_next_chapter", "").strip()
    if not summary:
        summary = "本章已完成，但尚未填写下一章摘要。"
    write_text(project_root / "logs/recent_summary.md", summary + "\n")


def _update_workflow(project_root, chapter_id: str) -> None:
    progress_path = project_root / "workflow/progress.json"
    progress = read_json(progress_path)
    progress["current_stage_id"] = "chapter_planning"
    progress["current_stage_name"] = "章节规划"
    progress["last_completed_chapter"] = chapter_id
    progress["chapter_count"] = max(progress.get("chapter_count", 0), _chapter_number(chapter_id))
    completed = progress.setdefault("completed_stages", [])
    if "canon_update" not in completed:
        completed.append("canon_update")
    progress["updated_at"] = current_timestamp()
    write_json(progress_path, progress)

    current_stage_path = project_root / "workflow/current_stage.json"
    current_stage = read_json(current_stage_path)
    current_stage.update(
        {
            "stage_id": "chapter_planning",
            "stage_name": "章节规划",
            "status": "ready",
            "summary": f"{chapter_id} 已定稿并完成 runtime facts 应用，下一步可进入下一章规划。",
            "recommended_next": ["chapter-room", "scene-room"],
            "updated_at": current_timestamp(),
        }
    )
    write_json(current_stage_path, current_stage)


def _chapter_number(chapter_id: str) -> int:
    digits = "".join(char for char in chapter_id if char.isdigit())
    return int(digits) if digits else 0


def _prepare_next_chapter(project_root, chapter_id: str) -> None:
    next_id = next_chapter_id(chapter_id)
    ensure_chapter_structure(project_root, next_id)

    delta = read_json(runtime_chapter_deltas_root(project_root) / f"{chapter_id}.json")
    effective_root = published_effective_views_root(project_root)
    story_promise = read_json(effective_root / "story_view.json").get("story_core", {})
    open_hooks = read_json(effective_root / "thread_view.json").get("open_hooks", [])
    next_hook = _next_hook_content(delta, open_hooks)
    next_task = _next_chapter_task(delta, next_hook)
    relationship_changes = delta.get("relationship_changes") or delta.get("relation_changes", [])
    relationship_after = "关系还停在警惕与试探里"
    if relationship_changes:
        relationship_after = relationship_changes[-1].get("after", relationship_after)
    info_seed = ""
    for item in delta.get("new_world_info", []):
        if str(item).strip():
            info_seed = _sanitize_public_state(item)
            break
    if not info_seed:
        info_seed = next_hook

    payoff = story_promise.get("reader_payoff_cycle", {}).get("chapter_expectation", "追更欲")
    chapter_goal = {
        "chapter_id": next_id,
        "chapter_role": _next_chapter_role(next_id),
        "chapter_function": _next_chapter_role(next_id),
        "plot_progress": {
            "chapter_task": next_task,
            "arc_task": story_promise.get("main_drive", "继续推进当前卷主线。"),
            "continuity_rule": f"紧接上一章留下的压力继续推进：{next_hook}",
        },
        "relationship_progress": {
            "pair": relationship_changes[-1].get("pair", "主角-关键配角") if relationship_changes else "主角-关键配角",
            "from": relationship_after,
            "to": relationship_after,
            "progress_mode": "先接住上一章留下的警惕，再决定如何升级关系。",
        },
        "information_release": {
            "surface_truths": [info_seed],
            "withheld_truths": [next_hook],
            "release_rule": "下一章先接住已落地的危险，再决定释放哪条新信息。",
        },
        "reader_hook_target": {
            "hook_type": "危机悬念",
            "target_emotion": payoff,
            "delivery": next_hook,
        },
        "ending_question": f"接住{next_hook}之后，主角还能否先稳住局面？",
        "must_achieve": [
            next_task,
            f"接住上一章留下的危险：{next_hook}",
            "让关系压力继续推进，而不是回头做解释性复盘。",
        ],
        "forbidden": ["不要回头做解释性复盘，先接住上一章留下的危险。"],
        "target_reader_effect": [payoff],
        "story_promise_inputs": {
            "platform_promise": story_promise.get("platform_promise", {}),
            "reader_payoff_cycle": story_promise.get("reader_payoff_cycle", {}),
            "long_arc_mystery": story_promise.get("long_arc_mystery", {}),
        },
        "stage_name": "章节规划",
        "summary": f"下一章先接住：{next_hook}。",
        "seed_only": True,
    }
    chapter_outline = {
        "chapter_id": next_id,
        "stage_name": "章节规划",
        "outline": [
            {
                "scene_id": 1,
                "title": "接住上一章余波",
                "goal": next_task,
                "conflict": next_hook,
                "turn": info_seed,
                "exit_hook": "新的危险还没有真正落地。",
            }
        ],
        "contract_validation": {
            "passed": False,
            "seed_only": True,
            "issues": ["当前为 update-canon 生成的最小骨架，需进入正式 chapter-room 再补完整章纲合同。"],
        },
        "summary": f"{next_id} 先接住上一章留下的危险，再决定如何扩出新的场景合同。",
        "seed_only": True,
    }
    scene_beats = {
        "chapter_id": next_id,
        "beats": [
            {
                "beat_id": 1,
                "beat_type": "opening_pressure",
                "goal_hint": next_task,
                "conflict_hint": next_hook,
                "information_hint": info_seed,
                "writer_view": {
                    "objective": "先接住上一章留下的危险",
                    "conflict_pressure": next_hook,
                    "relationship_note": relationship_after,
                    "information_event": info_seed,
                    "closing_hook": "更近的一轮危险还在继续收口。",
                },
            }
        ],
        "climax_beat_id": 1,
        "summary": f"{next_id} 已生成可继续规划的最小骨架。",
        "seed_only": True,
    }

    write_json(project_root / f"chapters/{next_id}/chapter_goal.json", chapter_goal)
    write_json(project_root / f"chapters/{next_id}/chapter_outline.json", chapter_outline)
    write_json(project_root / f"chapters/{next_id}/scene_beats.json", scene_beats)


def _sanitize_public_state(text: Any) -> str:
    cleaned = str(text or "").strip()
    replacements = {
        "场面停在": "",
        "本章": "",
        "根据上下文": "",
        "根据以上设定": "",
        "按照要求": "",
        "下一章必须立刻应对": "真正的危险已经逼到眼前",
    }
    for old, new in replacements.items():
        cleaned = cleaned.replace(old, new)
    return cleaned.strip("，,。！？；： “”‘’\"")


def _next_hook_content(delta: dict[str, Any], open_hooks: list[dict[str, Any]]) -> str:
    for item in delta.get("new_hooks", []):
        content = _sanitize_public_state(item.get("content", ""))
        if content:
            return content
    for item in open_hooks:
        content = _sanitize_public_state(item.get("content", ""))
        if content:
            return content
    return _sanitize_public_state(delta.get("summary_for_next_chapter", "更近的危险已经逼到眼前。"))


def _next_chapter_task(delta: dict[str, Any], next_hook: str) -> str:
    summary = _sanitize_public_state(delta.get("summary_for_next_chapter", ""))
    if summary:
        return f"先接住{summary}，别让局势在开篇就直接失控。"
    return f"先接住{next_hook}，别让局势在开篇就直接失控。"


def _next_chapter_role(chapter_id: str) -> str:
    digits = "".join(char for char in chapter_id if char.isdigit())
    return "开篇立钩/立规则/立关系/给反压" if digits == "001" else "推进主线/推进关系/释放信息/留危机钩"


def _write_apply_report(project_root, chapter_id: str, delta: dict[str, Any], evidence: dict[str, Any], rebuild_result: dict[str, Any]) -> None:
    fact_ids = [fact.get("fact_id", "") for fact in delta.get("facts", []) if fact.get("fact_id")]
    fact_id_set = set(fact_ids)
    applied = [fact_id for fact_id in rebuild_result.get("applied_fact_ids", fact_ids) if fact_id in fact_id_set]
    rejected_from_rebuild = [fact_id for fact_id in rebuild_result.get("rejected_fact_ids", []) if fact_id in fact_id_set]
    conflicted = [fact_id for fact_id in rebuild_result.get("conflicted_fact_ids", []) if fact_id in fact_id_set]
    rejected = list(dict.fromkeys(([item for item in fact_ids if not evidence.get("evidence")] + rejected_from_rebuild)))
    conflicts = [
        item
        for item in rebuild_result.get("conflicts", [])
        if chapter_id in item.get("chapter_ids", []) or item.get("incoming_fact_id") in fact_id_set
    ]
    if conflicted:
        status = "conflicted"
    elif rejected:
        status = "partial"
    else:
        status = "ready"
    payload = {
        "schema_version": V2_SCHEMA_VERSION,
        "chapter_id": chapter_id,
        "applied": applied,
        "rejected": rejected,
        "conflicted": conflicted,
        "conflicts": conflicts,
        "status": status,
        "build_id": rebuild_result.get("build_id", ""),
        "summary_zh": (
            "runtime facts 已应用到 effective views。"
            if status == "ready"
            else "runtime facts 应用存在拒绝或冲突项，请检查 conflicts/rejected。"
        ),
    }
    write_json(runtime_apply_reports_root(project_root) / f"{chapter_id}.json", payload)


def _current_chapter_conflicts(runtime_analysis: dict[str, Any], chapter_id: str) -> list[dict[str, Any]]:
    return [
        item
        for item in runtime_analysis.get("hard_conflicts", [])
        if chapter_id in item.get("chapter_ids", [])
    ]

