from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from scripts.annotate_chunks import annotate_chunks
from scripts.bootstrap_project import bootstrap_project
from scripts.build_permission_pack import build_permission_pack
from scripts.build_rewrite_plan import build_rewrite_plan
from scripts.chapter_room import chapter_room
from scripts.chapter_room import confirm_chapter_room
from scripts.common import ENGINE_ROOT, get_project_root, next_chapter_skeleton_ready, read_json, read_text, write_json, write_text
from scripts.compile_context import compile_context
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
from scripts.validate_ai_style import META_RISK_PATTERNS, validate_ai_style

WORKSPACE_ROOT = ENGINE_ROOT.parent
TEST_ROOT = WORKSPACE_ROOT / "test" / "v1.1.5-test"

SCENE_PROMPT_PROJECT_ID = "v115_scene_prompt_probe"
REVIEW_REWRITE_PROJECT_ID = "v115_review_rewrite_probe"
FINALIZE_PROJECT_ID = "v115_finalize_probe"

RAW_CONTRACT_KEYS = ["beat_goal", "exit_state", "promise_alignment"]
LEAK_PHRASES = ["场面停在", "本章", "根据上下文", "下一章必须立刻应对", "完成“"]


def run_v115_focused_regressions(output_root: Path | None = None) -> dict[str, Any]:
    root = output_root or TEST_ROOT
    root.mkdir(parents=True, exist_ok=True)
    _cleanup_output_paths(root)

    scene_prompt_probe = _run_scene_prompt_probe(root)
    review_rewrite_probe = _run_review_rewrite_probe(root)
    finalize_probe = _run_finalize_probe(root)

    checks = [
        _check("15.8.1", "scene_room writer view 无元话术泄漏", scene_prompt_probe["scene_writer_view_clean"], scene_prompt_probe["scene_evidence"]),
        _check("15.8.2", "writer pack 不再暴露原始合同字段", scene_prompt_probe["writer_pack_clean"], scene_prompt_probe["prompt_evidence"]),
        _check("15.8.3", "planning/meta leak 能在审阅前被显式识别", review_rewrite_probe["review_blocks_leak"], review_rewrite_probe["review_evidence"]),
        _check("15.8.4", "rewrite_chunk 能清掉 planning/contract leak", review_rewrite_probe["rewrite_cleans_leak"], review_rewrite_probe["rewrite_evidence"]),
        _check("15.8.5", "finalize / chapter_delta / canon 不再扩散合同句", finalize_probe["finalize_guarded"], finalize_probe["finalize_evidence"]),
        _check("15.8.6", "下一章骨架完整且 seed_only 不会误过前置", finalize_probe["next_skeleton_ready"], finalize_probe["skeleton_evidence"]),
    ]
    passed = all(item["passed"] for item in checks)
    payload = {
        "passed": passed,
        "checks": checks,
        "artifacts": [
            str(root / "focused_regressions.json"),
            str(root / "focused_regressions.md"),
            str(root / "scene_prompt_probe_snapshot"),
            str(root / "review_rewrite_probe_snapshot"),
            str(root / "finalize_probe_snapshot"),
        ],
    }
    write_json(root / "focused_regressions.json", payload)
    write_text(root / "focused_regressions.md", _render_focused_regressions(payload))
    _cleanup_probe_projects()
    return {
        "passed": passed,
        "summary": (
            "已完成 v1.1.5 focused regressions，正文污染与骨架回归检查全部通过。"
            if passed
            else "v1.1.5 focused regressions 已执行，但有未通过项，请查看 test/v1.1.5-test/focused_regressions.md。"
        ),
        "report_file": str(root / "focused_regressions.json"),
    }


def _run_scene_prompt_probe(root: Path) -> dict[str, Any]:
    _reset_project(SCENE_PROMPT_PROJECT_ID)
    project_root = _bootstrap_probe_project(SCENE_PROMPT_PROJECT_ID)
    _seed_style_dna(project_root)
    story_room(
        SCENE_PROMPT_PROJECT_ID,
        title="灰境回声",
        genre="都市异常冒险",
        platform_target="番茄男频",
        one_line_hook="在日常之后的异常世界里，主角第一次听见深渊向自己说话",
        main_drive="主角被迫踏入现境之外的危险秩序，在求生中接近更大的灾厄真相",
    )
    confirm_story_room(SCENE_PROMPT_PROJECT_ID)
    chapter_room(
        SCENE_PROMPT_PROJECT_ID,
        "ch001",
        brief="第一章要立住危险世界的门缝感、普通人被卷入的压迫感，以及段尾追更钩子。",
    )
    confirm_chapter_room(SCENE_PROMPT_PROJECT_ID, "ch001")
    scene_room(SCENE_PROMPT_PROJECT_ID, "ch001", beat_count=6)
    confirm_scene_room(SCENE_PROMPT_PROJECT_ID, "ch001")
    build_permission_pack(SCENE_PROMPT_PROJECT_ID, "ch001")
    retrieve_assets(SCENE_PROMPT_PROJECT_ID, "ch001")
    compile_context(SCENE_PROMPT_PROJECT_ID, "ch001")
    export_prompt_pack(SCENE_PROMPT_PROJECT_ID, "ch001", "trial")

    scene_beats = read_json(project_root / "chapters/ch001/scene_beats.json")
    writer_view_payload = json.dumps([beat.get("writer_view", {}) for beat in scene_beats.get("beats", [])], ensure_ascii=False)
    draft_map_payload = json.dumps(scene_beats.get("draft_consumption_map", []), ensure_ascii=False)
    scene_writer_view_clean = not _has_meta_leak(writer_view_payload) and "exit_state" not in draft_map_payload

    writer_pack = read_text(project_root / "compiled/prompt_pack_ch001_trial.md")
    writer_pack_clean = _writer_pack_sections_clean(writer_pack)

    snapshot_dir = root / "scene_prompt_probe_snapshot"
    if snapshot_dir.exists():
        shutil.rmtree(snapshot_dir)
    shutil.copytree(project_root, snapshot_dir)
    return {
        "scene_writer_view_clean": scene_writer_view_clean,
        "writer_pack_clean": writer_pack_clean,
        "scene_evidence": f"writer_view_sample={_compact_json(scene_beats.get('beats', [])[:1])}; closing_map={_compact_json(scene_beats.get('draft_consumption_map', [])[:1])}",
        "prompt_evidence": f"writer_pack_forbidden_keys_present={[(token, token in writer_pack) for token in RAW_CONTRACT_KEYS]}",
    }


def _run_review_rewrite_probe(root: Path) -> dict[str, Any]:
    _reset_project(REVIEW_REWRITE_PROJECT_ID)
    project_root = _bootstrap_probe_project(REVIEW_REWRITE_PROJECT_ID)
    bad_paragraph = (
        "本章要先立钩再给反压。完成“压住异常”后，场面停在：下一章必须立刻应对。"
        "根据上下文，林砚只能继续拖延。沈霜没有把话说破，可危险已经逼近。"
    )
    write_text(project_root / "chapters/ch001/draft.md", "\n\n".join([bad_paragraph for _ in range(18)]) + "\n")
    write_json(
        project_root / "logs/draft_metrics_ch001.json",
        {
            "repeated_opening_rate": 0.0,
            "approx_duplicate_paragraph_rate": 0.0,
            "conflict_paragraph_ratio": 0.9,
            "dialogue_paragraph_ratio": 0.0,
            "information_release_paragraph_ratio": 0.3,
            "ending_hook_strength": {"score": 1, "label": "weak"},
        },
    )

    ai_style = validate_ai_style(REVIEW_REWRITE_PROJECT_ID, "ch001")
    annotate_chunks(REVIEW_REWRITE_PROJECT_ID, "ch001")
    annotations = read_json(project_root / "chapters/ch001/review_annotations.json")
    review_result = review_chapter(REVIEW_REWRITE_PROJECT_ID, "ch001")
    review_report = read_json(project_root / "logs/review_report_ch001.json")
    build_rewrite_plan(REVIEW_REWRITE_PROJECT_ID, "ch001", mode="auto")
    rewrite_plan = read_json(project_root / "chapters/ch001/rewrite_plan.json")
    rewrite_chunk(REVIEW_REWRITE_PROJECT_ID, "ch001")
    rewritten = read_text(project_root / "chapters/ch001/draft.md")

    first_chunk = annotations.get("chunks", [{}])[0]
    review_blocks_leak = (
        (not review_result.get("passed", True))
        and review_report.get("meta_blocking_issue_count", 0) > 0
        and any(problem_type in {"contract_leak", "meta_instruction_leak", "beat_state_leak"} for problem_type in first_chunk.get("problem_types", []))
        and any(issue.get("type") in {"scene_contract_exit", "planning_label", "instructional_meta", "planning_jargon"} for issue in ai_style.get("issues", []))
    )
    rewrite_cleans_leak = all(token not in rewritten for token in LEAK_PHRASES[:-1]) and "场面停在" not in rewritten

    snapshot_dir = root / "review_rewrite_probe_snapshot"
    if snapshot_dir.exists():
        shutil.rmtree(snapshot_dir)
    shutil.copytree(project_root, snapshot_dir)
    return {
        "review_blocks_leak": review_blocks_leak,
        "rewrite_cleans_leak": rewrite_cleans_leak,
        "review_evidence": f"first_chunk_problem_types={first_chunk.get('problem_types', [])}; meta_blocking_issue_count={review_report.get('meta_blocking_issue_count', 0)}",
        "rewrite_evidence": f"rewrite_task_types={[task.get('task_type') for task in rewrite_plan.get('tasks', [])[:4]]}; leak_tokens_remaining={[(token, token in rewritten) for token in LEAK_PHRASES[:-1]]}",
    }


def _run_finalize_probe(root: Path) -> dict[str, Any]:
    _reset_project(FINALIZE_PROJECT_ID)
    project_root = _bootstrap_probe_project(FINALIZE_PROJECT_ID)

    blocked = False
    leak_text = "本章要先立钩。完成“压住异常”后，场面停在：下一章必须立刻应对。根据上下文，林砚只能继续拖延。" * 260
    write_text(project_root / "chapters/ch001/draft.md", leak_text + "\n")
    write_json(
        project_root / "logs/review_report_ch001.json",
        {
            "passed": True,
            "blocking_issue_count": 0,
            "reports": {"diagnostics": {"ending_hook_strength": {"score": 1, "label": "weak"}}},
        },
    )
    try:
        finalize_chapter(FINALIZE_PROJECT_ID, "ch001")
    except ValueError as exc:
        blocked = "泄漏" in str(exc)

    clean_paragraph = "林砚把呼吸压得很低，先盯住门口那一下异样。沈霜没有继续逼问，只把视线压在他手腕上，像在等更近的危险自己露面。"
    write_text(project_root / "chapters/ch001/draft.md", "\n\n".join([clean_paragraph for _ in range(80)]) + "\n")
    write_json(
        project_root / "logs/review_report_ch001.json",
        {
            "passed": True,
            "blocking_issue_count": 0,
            "reports": {"diagnostics": {"ending_hook_strength": {"score": 1, "label": "weak"}}},
        },
    )
    write_json(
        project_root / "chapters/ch001/scene_beats.json",
        {
            "chapter_id": "ch001",
            "beats": [
                {
                    "beat_id": 1,
                    "beat_type": "reverse_hook",
                    "information_drop": "更近的追索已经贴到门口",
                    "micro_hook": "他知道自己已经没有退路",
                    "exit_state": "完成“压住异常”后，场面停在：下一章必须立刻应对",
                    "relationship_shift": "主角-关键配角 从 陌生 推进到 怀疑加深。",
                    "writer_view": {
                        "information_event": "更近的追索已经贴到门口",
                        "closing_hook": "真正的危险已经逼到眼前",
                        "world_pressure_hint": "再拖一步就会被更高层顺着痕迹找到",
                        "relationship_note": "两人之间的怀疑已经坐实，谁都没打算先退",
                    },
                }
            ],
        },
    )
    finalize_chapter(FINALIZE_PROJECT_ID, "ch001")
    delta = read_json(project_root / "chapters/ch001/chapter_delta.json")
    update_canon(FINALIZE_PROJECT_ID, "ch001")

    next_goal = read_json(project_root / "chapters/ch002/chapter_goal.json")
    next_outline = read_json(project_root / "chapters/ch002/chapter_outline.json")
    next_beats = read_json(project_root / "chapters/ch002/scene_beats.json")
    scene_prereq = ensure_prerequisites(FINALIZE_PROJECT_ID, "scene_planning", "ch002")
    final_text = read_text(project_root / "chapters/ch001/final.md")
    canon_character_state = read_json(project_root / "canon/character_public.json").get("characters", [{}])[0].get("public_state", "")
    all_public_text = " ".join(
        [
            str(delta.get("character_state_updates", [{}])[0].get("public_state", "")),
            str(delta.get("new_hooks", [{}])[0].get("content", "")),
            str(delta.get("summary_for_next_chapter", "")),
            canon_character_state,
        ]
    )
    finalize_guarded = blocked and not _has_meta_leak(final_text) and not _has_meta_leak(all_public_text)
    next_skeleton_ready = (
        next_goal.get("seed_only", False)
        and bool(next_outline.get("outline"))
        and bool(next_beats.get("beats"))
        and next_chapter_skeleton_ready(project_root / "chapters/ch002")
        and bool(scene_prereq.get("missing_requirements"))
    )

    snapshot_dir = root / "finalize_probe_snapshot"
    if snapshot_dir.exists():
        shutil.rmtree(snapshot_dir)
    shutil.copytree(project_root, snapshot_dir)
    return {
        "finalize_guarded": finalize_guarded,
        "next_skeleton_ready": next_skeleton_ready,
        "finalize_evidence": f"final_contains_leak={_has_meta_leak(final_text)}; public_text_contains_leak={_has_meta_leak(all_public_text)}",
        "skeleton_evidence": f"seed_only={next_goal.get('seed_only', False)}; outline_count={len(next_outline.get('outline', []))}; beat_count={len(next_beats.get('beats', []))}; scene_prereq_missing={scene_prereq.get('missing_requirements', [])}",
    }


def _bootstrap_probe_project(project_id: str) -> Path:
    bootstrap_project(
        project_id=project_id,
        title="v1.1.5 probe",
        genre="都市异常冒险",
        platform_target="番茄男频",
        one_line_hook="异常逼近到普通人脚边",
    )
    project_root = get_project_root(project_id)
    write_json(
        project_root / "canon/character_public.json",
        {
            "characters": [
                {"id": "char_protagonist", "name": "林砚", "role": "主角", "public_state": "普通日常"},
                {"id": "char_partner", "name": "沈霜", "role": "关键配角", "public_state": "保持观察"},
                {"id": "char_observer", "name": "周鹫", "role": "观察者", "public_state": "远处观察"},
            ]
        },
    )
    write_json(
        project_root / "canon/relationship_public.json",
        {"relations": [{"pair": "主角-关键配角", "before": "陌生", "after": "陌生"}]},
    )
    write_json(
        project_root / "canon/open_hooks.json",
        {
            "unresolved_hooks": [
                {"id": "hook_001", "content": "黑戒指为什么会主动认出林砚？", "owner_thread": "thread_black_ring"},
                {"id": "hook_002", "content": "更高层的追索已经逼近。", "owner_thread": "thread_main"},
            ]
        },
    )
    return project_root


def _seed_style_dna(project_root: Path) -> None:
    write_json(
        project_root / "analysis/style_dna.json",
        {
            "prompt_constraint_bundle": {
                "opening": ["开篇先给现实压力或异常信号，再补最少必要背景。"],
                "conflict_escalation": ["升级先加外部压力，再加暴露风险。"],
                "ending_hooks": ["段尾优先让更近的危险落地。"],
                "forbidden_expressions": ["总之", "可以说"],
                "dialogue_density": "每个关键场景至少保留一轮带压力的对白。",
            }
        },
    )
    write_json(
        project_root / "analysis/prose_constraints.json",
        {
            "opening_pressure": ["先给现实压力，再让异常贴脸。"],
            "ending_hooks": ["结尾必须落到更近的危险。"],
        },
    )
    write_json(project_root / "analysis/banned_patterns.json", {"patterns": ["总之", "可以说"]})
    write_json(project_root / "analysis/scene_formulas.json", {"formulas": ["压迫起手 -> 异常落地 -> 关系试探 -> 危机收口"]})
    write_json(project_root / "analysis/reader_hook_map.json", {"hooks": ["更近的危险已经逼到眼前"]})


def _has_meta_leak(text: str) -> bool:
    if any(key in text for key in RAW_CONTRACT_KEYS):
        return True
    if any(phrase in text for phrase in LEAK_PHRASES):
        return True
    return any(pattern.search(text) for pattern, _issue_type, _message in META_RISK_PATTERNS)


def _writer_pack_sections_clean(writer_pack: str) -> bool:
    writer_brief = _section_text(writer_pack, "## Writer Brief", "## Story Core")
    writer_cards = _section_text(writer_pack, "## Writer Scene Cards", "## Permission Pack")
    if any(token in writer_brief or token in writer_cards for token in RAW_CONTRACT_KEYS):
        return False
    forbidden_phrases = ["场面停在", "完成“", "完成\"", "下一章必须立刻应对", "根据上下文"]
    return not any(phrase in writer_brief or phrase in writer_cards for phrase in forbidden_phrases)


def _section_text(text: str, start_marker: str, end_marker: str) -> str:
    if start_marker not in text:
        return ""
    section = text.split(start_marker, 1)[1]
    if end_marker in section:
        section = section.split(end_marker, 1)[0]
    return section


def _check(check_id: str, description: str, passed: bool, evidence: str) -> dict[str, Any]:
    return {"id": check_id, "description": description, "passed": passed, "evidence": evidence}


def _render_focused_regressions(payload: dict[str, Any]) -> str:
    lines = [
        "# Novel Engine v1.1.5 Focused Regressions",
        "",
        f"- 总体结论：{'通过' if payload['passed'] else '未通过'}",
        "",
        "## 校验项",
    ]
    for item in payload["checks"]:
        lines.append(f"- [{'x' if item['passed'] else ' '}] {item['id']} {item['description']}：{item['evidence']}")
    lines.extend(["", "## 产物"])
    for item in payload["artifacts"]:
        lines.append(f"- {item}")
    return "\n".join(lines)


def _compact_json(payload: Any) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=2)[:220]


def _reset_project(project_id: str) -> None:
    project_root = get_project_root(project_id)
    if project_root.exists():
        shutil.rmtree(project_root)


def _cleanup_output_paths(root: Path) -> None:
    for name in ["focused_regressions.json", "focused_regressions.md"]:
        path = root / name
        if path.exists():
            path.unlink()
    for name in ["scene_prompt_probe_snapshot", "review_rewrite_probe_snapshot", "finalize_probe_snapshot"]:
        path = root / name
        if path.exists():
            shutil.rmtree(path)


def _cleanup_probe_projects() -> None:
    for project_id in [SCENE_PROMPT_PROJECT_ID, REVIEW_REWRITE_PROJECT_ID, FINALIZE_PROJECT_ID]:
        _reset_project(project_id)