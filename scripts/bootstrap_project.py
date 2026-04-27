from __future__ import annotations

from pathlib import Path
from typing import Any

from scripts.common import (
    V2_SCHEMA_VERSION,
    authoring_setup_root,
    current_timestamp,
    ensure_directory,
    get_project_root,
    published_base_views_root,
    published_build_reports_root,
    published_compiled_chapter_root,
    published_effective_views_root,
    reference_analysis_root,
    runtime_apply_reports_root,
    runtime_chapter_deltas_root,
    runtime_fact_log_root,
    runtime_facts_root,
    runtime_view_change_evidence_root,
    story_setup_root,
    dna_assets_root,
    write_json,
    write_text,
)
from scripts.source_assets.authoring_asset_builders import build_authoring_setup_assets


STORY_SETUP_VIEW_IDS = (
    "story_view",
    "character_view",
    "world_view",
    "relationship_view",
    "thread_view",
    "progression_view",
)

VIEW_IDS = (
    *STORY_SETUP_VIEW_IDS,
    "authoring_view",
)


def bootstrap_project(
    project_id: str,
    title: str,
    genre: str,
    platform_target: str,
    one_line_hook: str,
) -> dict[str, Any]:
    project_root = get_project_root(project_id)
    if project_root.exists():
        raise FileExistsError(f"项目已存在: {project_root}")

    for directory in _project_directories(project_root):
        ensure_directory(directory)

    _write_json_files(
        project_root,
        project_id=project_id,
        title=title,
        genre=genre,
        platform_target=platform_target,
        one_line_hook=one_line_hook,
    )
    _write_text_files(project_root)

    return {
        "project_id": project_id,
        "project_root": str(project_root),
        "summary": (
            f"已完成项目初始化：{project_id}。"
            "v2 骨架目录、source assets 占位、published 视图占位、runtime facts 目录与 workflow 状态已落盘。"
            "下一步建议导入参考作品后进入“拆解参考书”。"
        ),
    }


def _project_directories(project_root: Path) -> list[Path]:
    chapter_id = "ch001"
    return [
        project_root / "references" / "raw",
        project_root / "logs",
        reference_analysis_root(project_root) / "reports",
        dna_assets_root(project_root),
        story_setup_root(project_root),
        authoring_setup_root(project_root),
        project_root / "workflow" / "pending_confirmations",
        project_root / "chapters" / chapter_id,
        published_build_reports_root(project_root),
        published_base_views_root(project_root),
        published_effective_views_root(project_root),
        published_compiled_chapter_root(project_root, chapter_id),
        runtime_facts_root(project_root),
        runtime_chapter_deltas_root(project_root),
        runtime_view_change_evidence_root(project_root),
        runtime_fact_log_root(project_root),
        runtime_apply_reports_root(project_root),
    ]


def _write_json_files(
    project_root: Path,
    project_id: str,
    title: str,
    genre: str,
    platform_target: str,
    one_line_hook: str,
) -> None:
    timestamp = current_timestamp()
    chapter_id = "ch001"
    compiled_chapter_dir = published_compiled_chapter_root(project_root, chapter_id)
    story_setup_brief = {
        "schema_version": V2_SCHEMA_VERSION,
        "project_id": project_id,
        "title_candidates": [title],
        "genre": genre,
        "target_platform": platform_target,
        "core_hook": one_line_hook,
        "main_drive": "",
        "target_reader_fantasy": "",
        "must_have_elements": [],
        "must_avoid_elements": [],
        "tone_preferences": [],
        "world_complexity_target": "",
        "character_complexity_target": "",
        "spoiler_boundaries": {},
        "discussion_summary": "项目刚初始化，尚未完成 story setup brief。",
        "user_confirmed_constraints": [],
    }
    story_core_asset = {
        "schema_version": V2_SCHEMA_VERSION,
        "title_working": title,
        "genre": genre,
        "platform_target": platform_target,
        "one_line_hook": one_line_hook,
        "main_drive": "",
        "platform_promise": {},
        "reader_payoff_cycle": {},
        "long_arc_mystery": {},
        "power_growth_track": {},
        "relationship_mainline": {},
        "world_rule_pressure": {},
        "forbidden_drift": [],
        "reader_emotion_target": [],
        "consumer_routes": {},
        "compile_hints": {},
        "source_notes": {},
        "summary_zh": "项目刚初始化，尚未完成正式故事立项。",
    }
    authoring_assets = build_authoring_setup_assets(
        project_id=project_id,
        story_setup_brief=story_setup_brief,
        story_core_asset=story_core_asset,
    )

    json_files = {
        "source_assets/reference_analysis/reference_manifest.json": {
            "schema_version": V2_SCHEMA_VERSION,
            "asset_bundle_id": f"{project_id}:reference_analysis",
            "generated_at": timestamp,
            "producer_stage": "reference_analysis",
            "source_files": [],
            "content_hashes": {},
            "depends_on": ["references/raw"],
            "status": "missing",
            "reference_ids": [],
        },
        "source_assets/reference_analysis/reference_summary.json": {
            "schema_version": V2_SCHEMA_VERSION,
            "generated_at": timestamp,
            "reference_count": 0,
            "references": [],
            "combined_keywords": [],
            "structured_constraints": [],
            "structured_field_coverage": [],
            "cleaning_notes": [],
            "summary_zh": "尚未导入参考作品分析结果。",
        },
        "source_assets/dna/dna_manifest.json": {
            "schema_version": V2_SCHEMA_VERSION,
            "asset_bundle_id": f"{project_id}:dna",
            "generated_at": timestamp,
            "producer_stage": "dna_build",
            "source_files": [],
            "content_hashes": {},
            "depends_on": [
                "source_assets/reference_analysis/reference_manifest.json",
                "source_assets/reference_analysis/reference_summary.json",
            ],
            "status": "missing",
        },
        "source_assets/dna/style_dna.json": {
            "schema_version": V2_SCHEMA_VERSION,
            "generated_at": timestamp,
            "reference_count": 0,
            "style_tags": [],
            "core_keywords": [],
            "style_directives": [],
            "prompt_constraints": [],
            "prompt_constraint_bundle": {},
            "summary_zh": "尚未生成创作 DNA。",
        },
        "source_assets/dna/scene_formulas.json": {
            "schema_version": V2_SCHEMA_VERSION,
            "formulae": [],
            "summary_zh": "尚未生成场景公式。",
        },
        "source_assets/dna/reader_hook_map.json": {
            "schema_version": V2_SCHEMA_VERSION,
            "hooks": [],
            "summary_zh": "尚未生成读者钩子策略。",
        },
        "source_assets/dna/banned_patterns.json": {
            "schema_version": V2_SCHEMA_VERSION,
            "patterns": [],
            "summary_zh": "尚未生成禁用模式。",
        },
        "source_assets/dna/prose_constraints.json": {
            "schema_version": V2_SCHEMA_VERSION,
            "sentence_style": [],
            "dialogue_ratio_target": "",
            "show_not_tell": [],
            "summary_zh": "尚未生成 prose 约束。",
        },
        "source_assets/story_setup/story_core_asset.json": story_core_asset,
        "source_assets/story_setup/story_setup_brief.json": story_setup_brief,
        "source_assets/story_setup/character_cards/manifest.json": {
            "schema_version": V2_SCHEMA_VERSION,
            "asset_type": "character_cards",
            "active_character_ids": [],
            "inactive_character_ids": [],
            "archived_character_ids": [],
            "default_cast": [],
            "updated_at": timestamp,
        },
        "source_assets/story_setup/worldbook_entries/manifest.json": {
            "schema_version": V2_SCHEMA_VERSION,
            "asset_type": "worldbook_entries",
            "active_entry_ids": [],
            "inactive_entry_ids": [],
            "archived_entry_ids": [],
            "default_enabled_sets": [],
            "updated_at": timestamp,
        },
        "source_assets/story_setup/story_thread_pack.json": {
            "schema_version": V2_SCHEMA_VERSION,
            "threads": [],
            "foreshadows": [],
            "open_hooks": [],
            "progression_baseline": {},
            "payoff_windows": [],
            "summary_zh": "尚未生成故事线程资产。",
        },
        "source_assets/story_setup/story_setup_manifest.json": {
            "schema_version": V2_SCHEMA_VERSION,
            "asset_bundle_id": f"{project_id}:story_setup",
            "generated_at": timestamp,
            "producer_stage": "story_setup",
            "source_files": ["source_assets/story_setup/story_setup_brief.json"],
            "content_hashes": {},
            "depends_on": [],
            "status": "seeded",
            "projection_targets": list(STORY_SETUP_VIEW_IDS),
            "published_view_targets": list(STORY_SETUP_VIEW_IDS),
            "consumer_contracts": {
                "chapter_room": ["published/effective_views/story_view.json", "published/effective_views/progression_view.json"],
                "scene_room": [
                    "published/effective_views/story_view.json",
                    "published/effective_views/character_view.json",
                    "published/effective_views/world_view.json",
                    "published/effective_views/relationship_view.json",
                    "published/effective_views/thread_view.json",
                    "published/effective_views/progression_view.json",
                ],
            },
            "compile_hints": {
                "compiler": "scripts/bridge/story_setup_compiler.py",
                "merge": "scripts/bridge/merge_runtime_facts.py",
                "asset_layout": {
                    "character_cards": "directory_manifest",
                    "worldbook_entries": "directory_manifest",
                },
            },
        },
        "source_assets/authoring_setup/project_playbook_asset.json": authoring_assets["project_playbook"],
        "source_assets/authoring_setup/input_interpretation_policy.json": authoring_assets["input_policy"],
        "source_assets/authoring_setup/output_sidecar_contract.json": authoring_assets["output_policy"],
        "source_assets/authoring_setup/failure_mode_policy.json": authoring_assets["failure_mode_policy"],
        "source_assets/authoring_setup/planning_branch_registry.json": authoring_assets["planning_branch_registry"],
        "source_assets/authoring_setup/authoring_setup_manifest.json": {
            "schema_version": V2_SCHEMA_VERSION,
            "asset_bundle_id": f"authoring-setup:{project_id}",
            "generated_at": timestamp,
            "producer_stage": "authoring_setup",
            "source_files": [
                "source_assets/story_setup/story_setup_brief.json",
                "source_assets/story_setup/story_core_asset.json",
            ],
            "content_hashes": {},
            "depends_on": [
                "source_assets/story_setup/story_setup_brief.json",
                "source_assets/story_setup/story_core_asset.json",
            ],
            "status": "seeded",
            "projection_targets": ["authoring_view"],
            "published_view_targets": ["authoring_view"],
            "consumer_contracts": {
                "chapter_room": ["published/effective_views/authoring_view.json"],
                "scene_room": ["published/effective_views/authoring_view.json"],
                "compile_context": ["published/effective_views/authoring_view.json"],
                "export_prompt_pack": ["published/effective_views/authoring_view.json"],
                "review_chapter": ["published/effective_views/authoring_view.json"],
            },
            "compile_hints": {
                "compiler": "scripts/bridge/authoring_setup_compiler.py",
                "rebuild": "scripts/bridge/rebuild_published_views.py",
                "consumer_boundary": "published/effective_views/authoring_view.json",
            },
        },
        "published/published_view_registry.json": _published_view_registry(chapter_id),
        "published/view_freshness.json": _view_freshness(timestamp),
        "published/build_reports/latest_view_build_report.json": {
            "schema_version": V2_SCHEMA_VERSION,
            "build_id": f"bootstrap:{project_id}",
            "generated_at": timestamp,
            "status": "seeded",
            "base_views": {view_id: "missing" for view_id in VIEW_IDS},
            "effective_views": {view_id: "missing" for view_id in VIEW_IDS},
            "compiled_packs": {chapter_id: "missing"},
            "conflicts": [],
            "errors": [],
        },
        "published/base_views/base_view_manifest.json": {
            "schema_version": V2_SCHEMA_VERSION,
            "view_ids": list(VIEW_IDS),
            "source_asset_refs": [],
            "schema_refs": [f"published_views/{view_id}.schema.json" for view_id in VIEW_IDS],
            "generated_at": timestamp,
            "build_id": "bootstrap",
        },
        "published/effective_views/effective_view_manifest.json": {
            "schema_version": V2_SCHEMA_VERSION,
            "base_build_id": "bootstrap",
            "applied_fact_ids": [],
            "conflict_count": 0,
            "generated_at": timestamp,
            "consumer_ready": False,
        },
        f"{compiled_chapter_dir.relative_to(project_root).as_posix()}/retrieval_bundle.json": {
            "schema_version": V2_SCHEMA_VERSION,
            "chapter_id": chapter_id,
            "status": "missing",
            "summary_zh": "尚未裁出章节检索结果。",
        },
        f"{compiled_chapter_dir.relative_to(project_root).as_posix()}/permission_pack.json": {
            "schema_version": V2_SCHEMA_VERSION,
            "chapter_id": chapter_id,
            "status": "missing",
            "summary_zh": "尚未生成章节权限包。",
        },
        f"{compiled_chapter_dir.relative_to(project_root).as_posix()}/context_pack.json": {
            "schema_version": V2_SCHEMA_VERSION,
            "chapter_id": chapter_id,
            "status": "missing",
            "summary_zh": "尚未生成章节上下文包。",
        },
        f"{compiled_chapter_dir.relative_to(project_root).as_posix()}/prompt_pack.json": {
            "schema_version": V2_SCHEMA_VERSION,
            "chapter_id": chapter_id,
            "status": "missing",
            "summary_zh": "尚未导出 prompt pack。",
        },
        f"{compiled_chapter_dir.relative_to(project_root).as_posix()}/compiled_pack_manifest.json": {
            "schema_version": V2_SCHEMA_VERSION,
            "chapter_id": chapter_id,
            "generated_at": timestamp,
            "dependencies": [
                "chapters/ch001/scene_beats.json",
                "chapters/ch001/context_query.json",
                "chapters/ch001/context_permission_source.json",
                "published/effective_views/story_view.json",
                "published/effective_views/progression_view.json",
            ],
            "status": "missing",
            "consumer_ready": False,
        },
        "runtime_facts/runtime_fact_manifest.json": {
            "schema_version": V2_SCHEMA_VERSION,
            "generated_at": timestamp,
            "covered_chapters": [],
            "fact_event_count": 0,
            "status": "ready",
        },
        f"runtime_facts/chapter_deltas/{chapter_id}.json": {
            "schema_version": V2_SCHEMA_VERSION,
            "chapter_id": chapter_id,
            "facts": [],
            "summary_for_next_chapter": "",
            "status": "empty",
        },
        f"runtime_facts/view_change_evidence/{chapter_id}.json": {
            "schema_version": V2_SCHEMA_VERSION,
            "chapter_id": chapter_id,
            "evidence": [],
            "status": "empty",
        },
        f"runtime_facts/runtime_fact_log/{chapter_id}.json": {
            "schema_version": V2_SCHEMA_VERSION,
            "chapter_id": chapter_id,
            "events": [],
            "status": "empty",
        },
        f"runtime_facts/apply_reports/{chapter_id}.json": {
            "schema_version": V2_SCHEMA_VERSION,
            "chapter_id": chapter_id,
            "applied": [],
            "rejected": [],
            "conflicted": [],
            "status": "empty",
        },
        "workflow/progress.json": {
            "schema_version": V2_SCHEMA_VERSION,
            "project_id": project_id,
            "current_stage_id": "reference_analysis",
            "current_stage_name": "拆解参考书",
            "completed_stages": ["project_init"],
            "pending_user_confirmation": False,
            "confirmation_context": {},
            "chapter_count": 0,
            "last_completed_chapter": None,
            "updated_at": timestamp,
        },
        "workflow/current_stage.json": {
            "schema_version": V2_SCHEMA_VERSION,
            "stage_id": "reference_analysis",
            "stage_name": "拆解参考书",
            "status": "ready",
            "summary": "项目骨架已就绪，等待导入参考作品。",
            "recommended_next": ["analyze-reference"],
            "pending_user_confirmation": False,
            "confirmation_context": {},
            "updated_at": timestamp,
        },
        "workflow/capability_status.json": {
            "schema_version": V2_SCHEMA_VERSION,
            "generated_at": timestamp,
            "stages": {
                "reference_analysis": {"status": "ready", "requires": ["references/raw"], "provides": ["source_assets/reference_analysis"]},
                "dna_build": {"status": "blocked", "requires": ["source_assets/reference_analysis/reference_manifest.json"]},
                "story_setup": {"status": "blocked", "requires": ["source_assets/dna/dna_manifest.json"]},
                "authoring_setup": {"status": "seeded", "requires": ["source_assets/authoring_setup"]},
                "chapter_planning": {"status": "blocked", "requires": ["published/effective_views/story_view.json", "published/effective_views/progression_view.json", "published/effective_views/authoring_view.json"]},
            },
        },
        "workflow/view_readiness_report.json": {
            "schema_version": V2_SCHEMA_VERSION,
            "generated_at": timestamp,
            "overall_status": "missing",
            "base_views": {view_id: {"status": "missing", "blocking_reason": "尚未完成 story setup 编译。"} for view_id in VIEW_IDS},
            "effective_views": {view_id: {"status": "missing", "blocking_reason": "尚未完成有效视图重建。"} for view_id in VIEW_IDS},
            "compiled_packs": {chapter_id: {"status": "missing", "blocking_reason": "尚未进入章节编译阶段。"}},
        },
        "workflow/freshness_report.json": {
            "schema_version": V2_SCHEMA_VERSION,
            "generated_at": timestamp,
            "overall_status": "missing",
            "blocking_items": [],
            "base_views": {},
            "effective_views": {},
            "compiled_packs": {},
            "summary_zh": "freshness 报告待首次 published view 构建后刷新。",
        },
        "workflow/evidence_completeness_report.json": {
            "schema_version": V2_SCHEMA_VERSION,
            "generated_at": timestamp,
            "chapter_id": chapter_id,
            "status": "missing",
            "checks": {
                "delta_present": False,
                "evidence_present": False,
                "apply_report_present": False,
                "delta_fact_count": 0,
                "evidence_entry_count": 0,
                "supporting_change_count": 0,
                "evidence_ratio": 1.0,
            },
            "warnings": [],
            "summary_zh": "evidence completeness 报告待首章定稿后刷新。",
        },
        "workflow/runtime_conflict_report.json": {
            "schema_version": V2_SCHEMA_VERSION,
            "generated_at": timestamp,
            "chapter_id": chapter_id,
            "status": "clear",
            "conflicted_fact_ids": [],
            "conflicts": [],
            "summary_zh": "runtime conflict 报告待首轮 runtime facts 应用后刷新。",
        },
        "chapters/ch001/chapter_alignment_card.json": {
            "chapter_id": chapter_id,
            "stage_name": "章节对齐",
            "micro_plot_points": [],
            "confirmation": {
                "status": "pending",
                "required_before_outline": True,
                "confirmed_points": [],
            },
        },
        "chapters/ch001/chapter_goal.json": {
            "chapter_id": chapter_id,
            "chapter_function": "",
            "plot_progress": {},
            "relationship_progress": {},
            "information_release": {},
            "reader_hook_target": {},
            "ending_question": "",
            "must_achieve": [],
            "forbidden": [],
            "target_reader_effect": [],
            "summary": "待在章节规划阶段补充。",
        },
        "chapters/ch001/chapter_outline.json": {
            "chapter_id": chapter_id,
            "outline": [],
            "summary": "待在章节规划阶段补充。",
        },
        "chapters/ch001/scene_beats.json": {
            "chapter_id": chapter_id,
            "beats": [],
            "climax_beat_id": None,
        },
        "chapters/ch001/context_query.json": {
            "chapter_id": chapter_id,
            "character_ids": [],
            "thread_ids": [],
            "keyword_queries": [],
        },
        "chapters/ch001/context_permission_source.json": {
            "chapter_id": chapter_id,
            "max_reveal_level": 0,
            "thread_permissions": [],
            "character_knowledge_limits": [],
            "forbidden_topics": [],
        },
        "chapters/ch001/review_report.json": {
            "chapter_id": chapter_id,
            "passed": False,
            "issues": [],
            "summary_zh": "尚未执行章节审阅。",
        },
        "chapters/ch001/review_annotations.json": {
            "chapter_id": chapter_id,
            "chunks": [],
        },
        "chapters/ch001/rewrite_plan.json": {
            "chapter_id": chapter_id,
            "tasks": [],
        },
        "chapters/ch001/finalize_report.json": {
            "chapter_id": chapter_id,
            "passed": False,
            "issues": [],
            "summary_zh": "尚未执行章节定稿。",
        },
    }
    for view_id in VIEW_IDS:
        json_files[f"published/base_views/{view_id}.json"] = _placeholder_view(view_id, "base", timestamp)
        json_files[f"published/effective_views/{view_id}.json"] = _placeholder_view(view_id, "effective", timestamp)

    for relative_path, content in json_files.items():
        write_json(project_root / relative_path, content)


def _write_text_files(project_root: Path) -> None:
    text_files = {
        "workflow/session_notes.md": "# 会话笔记\n\n当前尚无会话笔记。\n",
        "chapters/ch001/draft.md": "",
        "chapters/ch001/final.md": "",
    }
    for relative_path, content in text_files.items():
        write_text(project_root / relative_path, content)


def _placeholder_view(view_id: str, layer: str, timestamp: str) -> dict[str, Any]:
    return {
        "schema_version": V2_SCHEMA_VERSION,
        "view_id": view_id,
        "layer": layer,
        "build_id": "bootstrap",
        "generated_at": timestamp,
        "consumer_ready": False,
        "status": "missing",
        "summary_zh": "尚未从 story setup 资产投影。",
        "data": {},
    }


def _view_freshness(timestamp: str) -> dict[str, Any]:
    def status_entry(reason: str) -> dict[str, Any]:
        return {
            "status": "missing",
            "last_build_id": None,
            "last_success_at": None,
            "input_hash": None,
            "blocking_reason": reason,
        }

    return {
        "schema_version": V2_SCHEMA_VERSION,
        "generated_at": timestamp,
        "base_views": {
            view_id: status_entry("尚未完成 story setup compiler。")
            for view_id in VIEW_IDS
        },
        "effective_views": {
            view_id: status_entry("尚未完成 effective view 合成。")
            for view_id in VIEW_IDS
        },
        "compiled_packs": {
            "ch001": status_entry("尚未生成章节 compiled pack。")
        },
    }


def _published_view_registry(chapter_id: str) -> dict[str, Any]:
    def producer_for(view_id: str, layer: str) -> str:
        if layer == "effective":
            return "scripts/bridge/merge_runtime_facts.py"
        if view_id == "authoring_view":
            return "scripts/bridge/authoring_setup_compiler.py"
        return "scripts/bridge/story_setup_compiler.py"

    return {
        "schema_version": V2_SCHEMA_VERSION,
        "generated_at": current_timestamp(),
        "base_views": {
            view_id: {
                "path": f"published/base_views/{view_id}.json",
                "schema": f"published_views/{view_id}.schema.json",
                "producer": producer_for(view_id, "base"),
                "consumers": [],
            }
            for view_id in VIEW_IDS
        },
        "effective_views": {
            view_id: {
                "path": f"published/effective_views/{view_id}.json",
                "schema": f"published_views/{view_id}.schema.json",
                "producer": producer_for(view_id, "effective"),
                "consumers": [],
            }
            for view_id in VIEW_IDS
        },
        "compiled_packs": {
            chapter_id: {
                "path": f"published/compiled/chapters/{chapter_id}",
                "files": [
                    "retrieval_bundle.json",
                    "permission_pack.json",
                    "context_pack.json",
                    "prompt_pack.json",
                    "compiled_pack_manifest.json",
                ],
            }
        },
    }
