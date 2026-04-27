from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from scripts.build_permission_pack import build_permission_pack
from scripts.bootstrap_project import bootstrap_project
from scripts.chapter_room import chapter_room, confirm_chapter_room
from scripts.common import ENGINE_ROOT, context_pack_contract_report, get_project_root, read_json, workflow_contract_report, write_json, write_text
from scripts.compile_context import compile_context
from scripts.ensure_prereq import ensure_prerequisites
from scripts.export_prompt_pack import export_prompt_pack
from scripts.retrieve_assets import retrieve_assets
from scripts.scene_room import confirm_scene_room, scene_room
from scripts.story_room import confirm_story_room, story_room
from scripts.validate_stage_schemas import validate_stage_schemas

WORKSPACE_ROOT = ENGINE_ROOT.parent
TEST_ROOT = WORKSPACE_ROOT / "test" / "v1.1.6-test"
PROJECT_ID = "v116_schema_confirmation_probe"
DRIFT_STYLE_PROJECT_ID = "v116_prereq_drift_style"
DRIFT_STAGE_PROJECT_ID = "v116_prereq_drift_stage"


def run_v116_focused_regressions(output_root: Path | None = None) -> dict[str, Any]:
    root = output_root or TEST_ROOT
    root.mkdir(parents=True, exist_ok=True)
    _reset_outputs(root)

    project_root = _bootstrap_probe_project(PROJECT_ID)
    _seed_story_setup_inputs(project_root)

    story_prereq = ensure_prerequisites(PROJECT_ID, "story_setup")
    drift_style_prereq = _probe_style_dna_drift()
    story_proposal = story_room(
        PROJECT_ID,
        title="灰境回声",
        genre="都市异常冒险",
        platform_target="番茄男频",
        one_line_hook="在深夜之后听见异常",
        main_drive="主角被迫卷入异常秩序",
    )
    chapter_blocked = ensure_prerequisites(PROJECT_ID, "chapter_planning")
    confirm_story_room(PROJECT_ID)

    chapter_proposal = chapter_room(
        PROJECT_ID,
        "ch001",
        brief="第一章要立住危险和钩子。",
    )
    pending_alignment = read_json(project_root / "chapters/ch001/chapter_alignment_card.json")
    pending_outline = read_json(project_root / "chapters/ch001/chapter_outline.json")
    scene_blocked = ensure_prerequisites(PROJECT_ID, "scene_planning", "ch001")
    confirm_chapter_room(PROJECT_ID, "ch001")
    scene_prereq = ensure_prerequisites(PROJECT_ID, "scene_planning", "ch001")

    scene_proposal = scene_room(PROJECT_ID, "ch001", beat_count=5)
    pending_beats = read_json(project_root / "chapters/ch001/scene_beats.json")
    context_blocked = ensure_prerequisites(PROJECT_ID, "context_compile", "ch001")
    confirm_scene_room(PROJECT_ID, "ch001")
    context_prereq = ensure_prerequisites(PROJECT_ID, "context_compile", "ch001")
    drift_stage_prereqs = _probe_drift_stage_contracts()

    _seed_writer_asset_inputs(project_root)
    build_permission_pack(PROJECT_ID, "ch001")
    retrieve_assets(PROJECT_ID, "ch001")
    retrieval_payload = read_json(project_root / "assets/retrieval_index/ch001_retrieval.json")
    canonical_context_query = read_json(project_root / "chapters/ch001/context_query.json")
    _seed_bad_context_query(project_root)
    retrieve_assets(PROJECT_ID, "ch001")
    degraded_retrieval = read_json(project_root / "assets/retrieval_index/ch001_retrieval.json")
    write_json(root / "retrieval_degraded_payload.json", degraded_retrieval)
    write_json(project_root / "chapters/ch001/context_query.json", canonical_context_query)
    compile_context(PROJECT_ID, "ch001")
    context_pack = read_json(project_root / "compiled/current_context_pack.json")
    audit_pack = read_json(project_root / "compiled/current_context_audit_pack.json")
    export_prompt_pack(PROJECT_ID, "ch001", "trial")
    prompt_pack_text = (project_root / "compiled/prompt_pack_ch001_trial.md").read_text(encoding="utf-8")
    context_contract = context_pack_contract_report(project_root, "ch001")
    schema_validation = validate_stage_schemas(PROJECT_ID, "ch001")

    workflow_contract = workflow_contract_report(project_root)
    snapshot_dir = root / "schema_confirmation_probe_snapshot"
    if snapshot_dir.exists():
        shutil.rmtree(snapshot_dir)
    shutil.copytree(project_root, snapshot_dir)

    _seed_drift_retrieval_inputs(project_root)
    retrieve_assets(PROJECT_ID, "ch001")
    drift_retrieval = read_json(project_root / "assets/retrieval_index/ch001_retrieval.json")
    write_json(root / "retrieval_schema_drift_payload.json", drift_retrieval)

    checks = [
        _check(
            "16.1.1",
            "story_setup 前置检查只接受 canonical style_dna，并拦截 drift 形状",
            not story_prereq.get("missing_requirements") and bool(drift_style_prereq.get("missing_requirements")),
            f"canonical={story_prereq.get('missing_requirements', [])}; drift={drift_style_prereq.get('missing_requirements', [])}",
        ),
        _check(
            "16.3.1",
            "story-room 提案会阻断 chapter_planning 直到确认",
            bool(chapter_blocked.get("missing_requirements")) and story_proposal.get("pending_confirmation") is True,
            str(chapter_blocked.get("missing_requirements", [])),
        ),
        _check(
            "16.3.2",
            "chapter-room 只先落待确认 alignment card，不直接落正式章纲",
            pending_alignment.get("confirmation", {}).get("status") == "pending" and not pending_outline.get("outline"),
            f"alignment_status={pending_alignment.get('confirmation', {}).get('status')}; outline_count={len(pending_outline.get('outline', []))}",
        ),
        _check(
            "16.1.2",
            "chapter_planning / scene_planning / context_compile 前置检查回到 canonical contract，并拦截 drift 文件形状",
            not scene_prereq.get("missing_requirements")
            and not context_prereq.get("missing_requirements")
            and bool(drift_stage_prereqs["scene_prereq"].get("missing_requirements"))
            and bool(drift_stage_prereqs["context_prereq"].get("missing_requirements")),
            (
                f"canonical_scene={scene_prereq.get('missing_requirements', [])}; canonical_context={context_prereq.get('missing_requirements', [])}; "
                f"drift_scene={drift_stage_prereqs['scene_prereq'].get('missing_requirements', [])}; "
                f"drift_context={drift_stage_prereqs['context_prereq'].get('missing_requirements', [])}"
            ),
        ),
        _check(
            "16.3.3",
            "scene-room 提案不会在确认前直接覆盖正式 scene/context 文件",
            scene_proposal.get("pending_confirmation") is True and not pending_beats.get("beats"),
            f"pending_scene_beats={len(pending_beats.get('beats', []))}; context_blocked={context_blocked.get('missing_requirements', [])}",
        ),
        _check(
            "16.2.1",
            "workflow stage id 与 pending 状态保持 canonical contract",
            workflow_contract.get("passed", False),
            str(workflow_contract.get("issues", [])),
        ),
        _check(
            "16.4.1",
            "canonical context_query 与 canonical canon schema 能召回非空 retrieval 且 health 为 ready",
            bool(retrieval_payload.get("relevant_characters"))
            and bool(retrieval_payload.get("relevant_world_info"))
            and bool(retrieval_payload.get("relevant_hooks"))
            and retrieval_payload.get("retrieval_health", {}).get("passed") is True,
            str(retrieval_payload.get("retrieval_health", {})),
        ),
        _check(
            "16.4.2",
            "drift query / canon 不再被当作 retrieval success case，而是显式 schema_drift",
            drift_retrieval.get("retrieval_health", {}).get("status") == "schema_drift"
            and not drift_retrieval.get("relevant_characters")
            and not drift_retrieval.get("relevant_world_info")
            and not drift_retrieval.get("relevant_hooks"),
            str(drift_retrieval.get("retrieval_health", {})),
        ),
        _check(
            "16.4.3",
            "canonical query 非空但命中为空时 retrieval_health 会红灯",
            degraded_retrieval.get("retrieval_health", {}).get("passed") is False,
            str(degraded_retrieval.get("retrieval_health", {})),
        ),
        _check(
            "16.5.1",
            "writer-facing current_context_pack 不再内联完整 DNA / prose 原文",
            context_contract.get("writer_pack_compact", False)
            and "audit_assets" not in context_pack
            and "style_dna" not in context_pack.get("voice_constraints", {}),
            str(context_pack.get("voice_constraints", {})),
        ),
        _check(
            "16.5.2",
            "audit pack 保留完整约束而 prompt pack 只暴露 writer summary",
            "audit_assets" in audit_pack
            and "core_style_principles" not in prompt_pack_text
            and "prose_constraints" not in prompt_pack_text,
            f"audit_assets={list(audit_pack.get('audit_assets', {}).keys())}; prompt_pack_has_writer_summary={'## Writer DNA Summary' in prompt_pack_text}",
        ),
        _check(
            "16.5.3",
            "context pack schema / contract 能拦 writer pack 过肥或空召回回归",
            context_contract.get("passed", False) and schema_validation.get("passed", False),
            f"context_contract={context_contract.get('issues', [])}; schema_validation={schema_validation.get('summary', '')}",
        ),
    ]
    passed = all(item["passed"] for item in checks)
    payload = {
        "passed": passed,
        "checks": checks,
        "artifacts": [
            str(root / "focused_regressions.json"),
            str(root / "focused_regressions.md"),
            str(snapshot_dir),
            str(root / "retrieval_degraded_payload.json"),
            str(root / "retrieval_schema_drift_payload.json"),
            schema_validation.get("report_file", ""),
        ],
    }
    write_json(root / "focused_regressions.json", payload)
    write_text(root / "focused_regressions.md", _render_report(payload))
    _remove_project_if_exists(PROJECT_ID)
    return {
        "passed": passed,
        "summary": (
            "已完成 v1.1.6 focused regressions，schema drift 与 confirmation gate 检查全部通过。"
            if passed
            else "v1.1.6 focused regressions 已执行，但仍有未通过项，请查看 test/v1.1.6-test/focused_regressions.md。"
        ),
        "report_file": str(root / "focused_regressions.json"),
    }


def _bootstrap_probe_project(project_id: str) -> Path:
    _remove_project_if_exists(project_id)
    bootstrap_project(
        project_id=project_id,
        title="v1.1.6 focused regression probe",
        genre="都市异常冒险",
        platform_target="番茄男频",
        one_line_hook="黑戒指在深夜发热",
    )
    return get_project_root(project_id)


def _seed_story_setup_inputs(project_root: Path) -> None:
    write_json(
        project_root / "analysis/style_dna.json",
        {
            "summary_zh": "canonical style dna",
            "generated_at": "2026-04-23T00:00:00+00:00",
            "style_tags": ["都市", "压迫推进"],
            "prompt_constraint_bundle": {"opening": ["开篇先给现实压力。"]},
        },
    )
    write_json(project_root / "analysis/scene_formulas.json", {"formulae": [], "summary_zh": "ok"})
    write_json(project_root / "analysis/reader_hook_map.json", {"hooks": [], "summary_zh": "ok"})
    write_json(project_root / "analysis/banned_patterns.json", {"patterns": [], "summary_zh": "ok"})
    write_json(project_root / "analysis/prose_constraints.json", {"sentence_style": ["短句为主"], "summary_zh": "ok"})


def _seed_writer_asset_inputs(project_root: Path) -> None:
    write_json(
        project_root / "analysis/style_dna.json",
        {
            "metadata": {"source_reference": "probe-rich"},
            "core_style_principles": {
                "language_register": {"primary_register": "现代口语化中文"},
                "sentence_architecture": {
                    "preferred_length": "短句为主（8-15字），适度使用中长句（20-30字）",
                    "paragraph_structure": "2-5行/段，频繁换行适应手机阅读",
                },
                "descriptive_priorities": {
                    "detail_selectivity": "通过角色行动展现信息",
                },
            },
            "dialogue_craft": {
                "dialogue_functions": {"character_revelation": "40% - 展现性格特质"},
                "subtext_handling": {
                    "implicit_vs_explicit": "70%暗示，30%明说",
                    "reveal_timing": "关键信息分2-3次逐步揭示",
                },
            },
            "pacing_techniques": {
                "chapter_level_pacing": {"hook_placement": "章节结尾必须留悬念"},
            },
        },
    )
    write_json(
        project_root / "analysis/prose_constraints.json",
        {
            "summary_zh": "正文约束已压缩为 writer-facing 摘要。",
            "exposition_constraints": {
                "integration_methods": {"action_reveal": "通过角色行动展现信息"},
                "dosage_control": {"distribution_pattern": "信息分多次小剂量释放"},
            },
            "pacing_constraints": {
                "chapter_composition": {"hook_placement": "章节结尾必须留悬念"},
            },
        },
    )
    write_json(
        project_root / "analysis/banned_patterns.json",
        {
            "characterization_bans": {
                "protagonist_taboos": {
                    "mary_sue_traits": ["无缺点的完美人格", "立即被所有人喜爱"],
                    "growth_violations": ["实力突然暴涨无合理铺垫"],
                }
            }
        },
    )


def _seed_drift_retrieval_inputs(project_root: Path) -> None:
    write_json(
        project_root / "canon/character_public.json",
        {
            "protagonist": {
                "name": "林晓",
                "occupation": "大学生",
                "appearance": "略显瘦弱",
                "current_situation": "经济压力大",
            },
            "major_supporting_characters": {
                "王胖子": {
                    "role": "室友兼好友",
                    "appearance": "微胖",
                    "public_personality": ["乐观开朗"],
                },
                "陈教官": {
                    "role": "黑衣人领队",
                    "appearance": "中年男性",
                    "known_ability": "格斗和战术专家",
                },
            },
        },
    )
    write_json(
        project_root / "canon/world_public.json",
        {
            "surface_reality": {
                "city_setting": {"name": "东海市", "description": "表面现代繁华，暗藏轻度异常现象"},
                "anomaly_acceptance": {"official_explanation": "政府有专门部门处理异常"},
            },
            "visible_organizations": {
                "urban_anomaly_management_bureau": {"public_face": "都市异常管理局（UAMB）"}
            },
        },
    )
    write_json(
        project_root / "canon/open_hooks.json",
        {
            "unresolved_hooks": [
                {"hook_id": "hook_001", "description": "异常残留物究竟是什么？", "priority": "高"},
                {"hook_id": "hook_002", "description": "王胖子是否会被卷入？", "priority": "中"},
            ]
        },
    )
    write_json(
        project_root / "chapters/ch001/context_query.json",
        {
            "chapter_id": "ch001",
            "required_context_elements": [
                {
                    "element": "protagonist_bio",
                    "reason": "需要林晓的角色设定确保行为一致性",
                    "fields": ["name", "occupation", "appearance"],
                },
                {
                    "element": "wang_pangzi_bio",
                    "reason": "王胖子需要参与对话和关系推进",
                    "fields": ["name", "relationship_with_protagonist"],
                },
                {
                    "element": "setting_old_town",
                    "reason": "老城区是本章主要场景",
                    "fields": ["description"],
                },
            ],
            "character_invocations": [
                {"character_id": "lin_xiao", "purpose": "主角，全程出场", "priority": "high"},
                {"character_id": "wang_pangzi", "purpose": "室友王胖子负责对话", "priority": "high"},
                {"character_id": "chen_instructor", "purpose": "黑衣人领队在章尾出场", "priority": "medium"},
            ],
            "world_invocations": [
                {"world_element": "urban_noir_atmosphere", "reason": "老城区的夜景氛围需要"},
                {"world_element": "setting_old_town", "reason": "需要环境设定"},
            ],
            "hook_references": [
                {"hook_id": "hook_001", "reason": "本章需要留下异常残留物悬念"}
            ],
        },
    )


def _seed_bad_context_query(project_root: Path) -> None:
    write_json(
        project_root / "chapters/ch001/context_query.json",
        {
            "chapter_id": "ch001",
            "character_ids": ["ghost_character"],
            "thread_ids": ["thread_missing"],
            "keyword_queries": ["不存在的世界线索"],
        },
    )


def _probe_style_dna_drift() -> dict[str, Any]:
    _remove_project_if_exists(DRIFT_STYLE_PROJECT_ID)
    bootstrap_project(
        project_id=DRIFT_STYLE_PROJECT_ID,
        title="v1.1.6 drift style probe",
        genre="都市异常冒险",
        platform_target="番茄男频",
        one_line_hook="黑戒指在深夜发热",
    )
    project_root = get_project_root(DRIFT_STYLE_PROJECT_ID)
    write_json(
        project_root / "analysis/style_dna.json",
        {
            "metadata": {"source_reference": "drift-style"},
            "core_style_principles": {"language_register": {"primary_register": "现代口语化中文"}},
        },
    )
    write_json(project_root / "analysis/scene_formulas.json", {"formulae": [], "summary_zh": "ok"})
    write_json(project_root / "analysis/reader_hook_map.json", {"hooks": [], "summary_zh": "ok"})
    write_json(project_root / "analysis/banned_patterns.json", {"patterns": [], "summary_zh": "ok"})
    write_json(project_root / "analysis/prose_constraints.json", {"sentence_style": ["短句为主"], "summary_zh": "ok"})
    result = ensure_prerequisites(DRIFT_STYLE_PROJECT_ID, "story_setup")
    _remove_project_if_exists(DRIFT_STYLE_PROJECT_ID)
    return result


def _probe_drift_stage_contracts() -> dict[str, dict[str, Any]]:
    _remove_project_if_exists(DRIFT_STAGE_PROJECT_ID)
    bootstrap_project(
        project_id=DRIFT_STAGE_PROJECT_ID,
        title="v1.1.6 drift stage probe",
        genre="都市异常冒险",
        platform_target="番茄男频",
        one_line_hook="黑戒指在深夜发热",
    )
    project_root = get_project_root(DRIFT_STAGE_PROJECT_ID)
    _seed_story_setup_inputs(project_root)
    story_room(
        DRIFT_STAGE_PROJECT_ID,
        title="灰境回声",
        genre="都市异常冒险",
        platform_target="番茄男频",
        one_line_hook="在深夜之后听见异常",
        main_drive="主角被迫卷入异常秩序",
    )
    confirm_story_room(DRIFT_STAGE_PROJECT_ID)

    write_json(
        project_root / "chapters/ch001/chapter_goal.json",
        {
            "metadata": {"chapter_id": "ch001"},
            "chapter_function": "漂移章目标",
            "plot_tasks": ["只保留旧字段"],
        },
    )
    write_json(
        project_root / "chapters/ch001/chapter_outline.json",
        {
            "metadata": {"chapter_id": "ch001"},
            "outline": [{"title": "漂移章纲"}],
        },
    )
    scene_prereq = ensure_prerequisites(DRIFT_STAGE_PROJECT_ID, "scene_planning", "ch001")

    write_json(
        project_root / "chapters/ch001/scene_beats.json",
        {
            "metadata": {"chapter_id": "ch001"},
            "beats": [{"beat_id": 1}],
        },
    )
    write_json(
        project_root / "chapters/ch001/context_permission.json",
        {
            "chapter_id": "ch001",
            "can_directly_reveal": [],
            "cannot_reveal": [],
        },
    )
    context_prereq = ensure_prerequisites(DRIFT_STAGE_PROJECT_ID, "context_compile", "ch001")

    _remove_project_if_exists(DRIFT_STAGE_PROJECT_ID)
    return {
        "scene_prereq": scene_prereq,
        "context_prereq": context_prereq,
    }


def _check(check_id: str, description: str, passed: bool, evidence: str) -> dict[str, Any]:
    return {
        "id": check_id,
        "description": description,
        "passed": passed,
        "evidence": evidence,
    }


def _render_report(payload: dict[str, Any]) -> str:
    lines = [
        "# Novel Engine v1.1.6 Focused Regressions",
        "",
        f"- 总体结论：{'通过' if payload['passed'] else '未通过'}",
        "",
        "## 检查项",
    ]
    for item in payload["checks"]:
        lines.append(
            f"- [{'x' if item['passed'] else ' '}] {item['id']}. {item['description']}（evidence: {item['evidence']}）"
        )
    lines.extend(["", "## 产物"])
    for artifact in payload["artifacts"]:
        lines.append(f"- {artifact}")
    return "\n".join(lines) + "\n"


def _remove_project_if_exists(project_id: str) -> None:
    project_root = get_project_root(project_id)
    if project_root.exists():
        shutil.rmtree(project_root)


def _reset_outputs(root: Path) -> None:
    for path in [
        root / "focused_regressions.json",
        root / "focused_regressions.md",
        root / "schema_confirmation_probe_snapshot",
    ]:
        if path.is_dir():
            shutil.rmtree(path)
        elif path.exists():
            path.unlink()