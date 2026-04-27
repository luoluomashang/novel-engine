from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from scripts.common import canonical_stage_id


@dataclass(frozen=True)
class FileContract:
    label: str
    path_template: str
    required_fields: tuple[str, ...]
    summary: str
    contract_kind: str = "file"


@dataclass(frozen=True)
class ContractGroup:
    group_id: str
    summary: str
    files: tuple[FileContract, ...]


def stage_schema_contracts(chapter_id: str = "ch001") -> tuple[ContractGroup, ...]:
    return (
        ContractGroup(
            group_id="source_assets",
            summary="第一类 source assets 正式 contract。",
            files=(
                FileContract("reference_manifest", "source_assets/reference_analysis/reference_manifest.json", ("schema_version", "asset_bundle_id", "generated_at", "producer_stage", "source_files", "content_hashes", "depends_on", "status"), "参考分析资产清单。"),
                FileContract("reference_summary", "source_assets/reference_analysis/reference_summary.json", ("schema_version", "reference_count", "generated_at", "references", "structured_field_coverage", "summary_zh"), "参考分析汇总。"),
                FileContract("dna_manifest", "source_assets/dna/dna_manifest.json", ("schema_version", "asset_bundle_id", "generated_at", "producer_stage", "source_files", "content_hashes", "depends_on", "status"), "DNA 资产清单。"),
                FileContract("style_dna", "source_assets/dna/style_dna.json", ("schema_version", "generated_at", "reference_count", "style_tags", "prompt_constraint_bundle", "summary_zh"), "风格 DNA。"),
                FileContract("scene_formulas", "source_assets/dna/scene_formulas.json", ("schema_version", "formulae", "summary_zh"), "场景公式。"),
                FileContract("reader_hook_map", "source_assets/dna/reader_hook_map.json", ("schema_version", "hooks", "summary_zh"), "读者钩子映射。"),
                FileContract("banned_patterns", "source_assets/dna/banned_patterns.json", ("schema_version", "patterns", "summary_zh"), "禁用模式。"),
                FileContract("prose_constraints", "source_assets/dna/prose_constraints.json", ("schema_version", "sentence_style", "dialogue_ratio_target", "show_not_tell", "summary_zh"), "prose 约束。"),
                FileContract("story_setup_brief", "source_assets/story_setup/story_setup_brief.json", ("schema_version", "project_id", "title_candidates", "genre", "target_platform", "core_hook", "main_drive", "target_reader_fantasy", "must_have_elements", "must_avoid_elements", "tone_preferences", "world_complexity_target", "character_complexity_target", "spoiler_boundaries", "discussion_summary", "user_confirmed_constraints"), "故事立项 brief。"),
                FileContract("story_core_asset", "source_assets/story_setup/story_core_asset.json", ("schema_version", "title_working", "genre", "platform_target", "one_line_hook", "main_drive", "platform_promise", "reader_payoff_cycle", "long_arc_mystery", "power_growth_track", "relationship_mainline", "world_rule_pressure", "forbidden_drift", "reader_emotion_target", "consumer_routes", "compile_hints", "source_notes"), "故事核心资产。"),
                FileContract("character_cards_manifest", "source_assets/story_setup/character_cards/manifest.json", ("schema_version", "asset_type", "active_character_ids", "inactive_character_ids", "archived_character_ids", "default_cast", "updated_at"), "角色卡 manifest。"),
                FileContract("character_card_assets", "source_assets/story_setup/character_cards/<character_id>.json", ("schema_version", "character_id", "lifecycle_status", "name", "role", "public_profile", "hidden_profile", "personality_core", "voice_profile", "behavior_rules", "motivation_stack", "fear_trigger", "desire_trigger", "relationship_edges", "dialogue_samples", "knowledge_boundary", "world_bindings", "thread_bindings", "spoiler_policy", "projection_targets", "source_discussion_ref"), "角色卡资产。", contract_kind="character_assets"),
                FileContract("worldbook_entries_manifest", "source_assets/story_setup/worldbook_entries/manifest.json", ("schema_version", "asset_type", "active_entry_ids", "inactive_entry_ids", "archived_entry_ids", "default_enabled_sets", "updated_at"), "世界书 manifest。"),
                FileContract("worldbook_entry_assets", "source_assets/story_setup/worldbook_entries/<entry_id>.json", ("schema_version", "entry_id", "lifecycle_status", "title", "entry_type", "visibility", "content", "keys", "secondary_keys", "binding_scope", "binding_targets", "insertion_phase", "priority", "enabled", "activation_terms", "related_characters", "related_threads", "reveal_policy", "retrieval_weight", "projection_targets", "source_discussion_ref"), "世界书条目资产。", contract_kind="world_assets"),
                FileContract("story_thread_pack", "source_assets/story_setup/story_thread_pack.json", ("schema_version", "threads", "open_hooks", "foreshadows", "progression_baseline", "payoff_windows", "summary_zh"), "线程资产。"),
                FileContract("story_setup_manifest", "source_assets/story_setup/story_setup_manifest.json", ("schema_version", "asset_bundle_id", "generated_at", "producer_stage", "source_files", "content_hashes", "depends_on", "status", "projection_targets", "published_view_targets", "consumer_contracts", "compile_hints"), "故事立项资产清单。"),
                FileContract("project_playbook_asset", "source_assets/authoring_setup/project_playbook_asset.json", ("schema_version", "project_id", "platform_target", "target_reader_profile", "genre_stack", "core_payoff_loop", "protagonist_bias_policy", "pov_default", "tone_baseline", "dialogue_density_target", "must_have", "must_avoid", "pruning_rules", "branch_mode_preferences", "spoiler_boundary", "consumer_routes", "source_discussion_ref"), "项目级写法基线资产。"),
                FileContract("input_interpretation_policy", "source_assets/authoring_setup/input_interpretation_policy.json", ("schema_version", "user_agency_mode", "dialogue_integration_mode", "action_attempt_translation", "decision_boundary", "auto_action_forbidden_types", "implicit_expansion_rules", "ooc_filter_rules", "retry_when_ambiguous", "projection_targets", "source_discussion_ref"), "输入解释 policy。"),
                FileContract("output_sidecar_contract", "source_assets/authoring_setup/output_sidecar_contract.json", ("schema_version", "summary_policy", "state_delta_policy", "option_policy", "display_block_policy", "trigger_rules", "meta_leak_forbidden", "writer_visible_only_blocks", "chapter_end_policy", "projection_targets", "source_discussion_ref"), "输出 sidecar contract。"),
                FileContract("failure_mode_policy", "source_assets/authoring_setup/failure_mode_policy.json", ("schema_version", "planning_blacklist", "draft_blacklist", "final_review_blacklist", "hard_banned_patterns", "rewrite_not_rephrase_rules", "allowlist_exceptions", "stage_bindings", "severity_levels", "review_routes", "source_discussion_ref"), "失败模式治理 policy。"),
                FileContract("planning_branch_registry", "source_assets/authoring_setup/planning_branch_registry.json", ("schema_version", "modes", "modes[].mode_id", "modes[].mode_name", "modes[].stage_scope", "modes[].target_effect", "modes[].can_change_end_goal", "modes[].requires_user_confirm", "modes[].forbidden_changes", "modes[].output_contract", "summary_zh"), "planning branch mode registry。"),
                FileContract("authoring_setup_manifest", "source_assets/authoring_setup/authoring_setup_manifest.json", ("schema_version", "asset_bundle_id", "generated_at", "producer_stage", "source_files", "content_hashes", "projection_targets", "consumer_contracts", "compile_hints"), "authoring setup 资产清单。"),
            ),
        ),
        ContractGroup(
            group_id="published_views",
            summary="桥接层正式发布契约。",
            files=(
                FileContract("published_view_registry", "published/published_view_registry.json", ("schema_version", "generated_at", "base_views", "effective_views", "compiled_packs"), "发布视图注册表。"),
                FileContract("view_freshness", "published/view_freshness.json", ("schema_version", "generated_at", "base_views", "effective_views", "compiled_packs"), "freshness 状态表。"),
                FileContract("view_build_report", "published/build_reports/latest_view_build_report.json", ("schema_version", "build_id", "generated_at", "status", "base_views", "effective_views", "compiled_packs", "conflicts", "errors"), "最近一次 view build 报告。"),
                FileContract("base_view_manifest", "published/base_views/base_view_manifest.json", ("schema_version", "view_ids", "source_asset_refs", "schema_refs", "generated_at", "build_id"), "base view manifest。"),
                FileContract("effective_view_manifest", "published/effective_views/effective_view_manifest.json", ("schema_version", "base_build_id", "applied_fact_ids", "conflict_count", "generated_at", "consumer_ready"), "effective view manifest。"),
                FileContract("story_view", "published/effective_views/story_view.json", ("schema_version", "view_id", "layer", "build_id", "generated_at", "story_core.title_working", "story_core.genre", "story_core.platform_target", "story_core.one_line_hook", "story_core.main_drive", "story_core.platform_promise", "story_core.reader_payoff_cycle", "story_core.long_arc_mystery", "story_core.power_growth_track", "story_core.relationship_mainline", "story_core.world_rule_pressure", "story_core.forbidden_drift", "story_core.reader_emotion_target", "story_core.consumer_routes"), "story view。"),
                FileContract("character_view", "published/effective_views/character_view.json", ("schema_version", "view_id", "layer", "build_id", "generated_at", "characters", "characters[].character_id", "characters[].name", "characters[].role", "characters[].public_profile", "characters[].hidden_profile", "characters[].voice_profile", "characters[].behavior_rules", "characters[].relationship_edges", "characters[].knowledge_boundary", "characters[].world_bindings", "characters[].thread_bindings"), "character view。"),
                FileContract("world_view", "published/effective_views/world_view.json", ("schema_version", "view_id", "layer", "build_id", "generated_at", "entries", "entries[].entry_id", "entries[].title", "entries[].entry_type", "entries[].visibility", "entries[].content", "entries[].keys", "entries[].binding_scope", "entries[].binding_targets", "entries[].related_characters", "entries[].related_threads", "entries[].reveal_policy", "entries[].enabled"), "world view。"),
                FileContract("relationship_view", "published/effective_views/relationship_view.json", ("schema_version", "view_id", "layer", "build_id", "generated_at", "relationships"), "relationship view。"),
                FileContract("thread_view", "published/effective_views/thread_view.json", ("schema_version", "view_id", "layer", "build_id", "generated_at", "threads", "open_hooks", "foreshadows", "payoff_windows"), "thread view。"),
                FileContract("progression_view", "published/effective_views/progression_view.json", ("schema_version", "view_id", "layer", "build_id", "generated_at", "progression.current_arc", "progression.arc_goal", "progression.progression_baseline", "payoff_windows"), "progression view。"),
                FileContract("authoring_view", "published/effective_views/authoring_view.json", ("schema_version", "view_id", "layer", "build_id", "generated_at", "project_playbook", "project_playbook.core_payoff_loop", "project_playbook.must_have", "project_playbook.must_avoid", "input_policy", "output_policy", "failure_mode_policy", "failure_mode_policy.planning_blacklist", "failure_mode_policy.draft_blacklist", "planning_branch_modes", "planning_branch_modes[].mode_id", "planning_branch_modes[].output_contract"), "authoring view。"),
                FileContract("retrieval_bundle", "published/compiled/chapters/{chapter_id}/retrieval_bundle.json", ("schema_version", "chapter_id", "status"), "章节 retrieval bundle。"),
                FileContract("permission_pack", "published/compiled/chapters/{chapter_id}/permission_pack.json", ("schema_version", "chapter_id", "status"), "章节 permission pack。"),
                FileContract("context_pack", "published/compiled/chapters/{chapter_id}/context_pack.json", ("schema_version", "chapter_id", "status"), "章节 context pack。"),
                FileContract("prompt_pack", "published/compiled/chapters/{chapter_id}/prompt_pack.json", ("schema_version", "chapter_id", "status"), "章节 prompt pack 元数据。"),
                FileContract("compiled_pack_manifest", "published/compiled/chapters/{chapter_id}/compiled_pack_manifest.json", ("schema_version", "chapter_id", "dependencies", "status", "consumer_ready"), "章节 compiled pack manifest。"),
            ),
        ),
        ContractGroup(
            group_id="planning",
            summary="章节与场景规划 contract。",
            files=(
                FileContract(
                    "planning_manifest",
                    "chapters/{chapter_id}/planning_manifest.json",
                    (
                        "schema_version",
                        "chapter_id",
                        "chapter_plan_source_id",
                        "scene_plan_source_id",
                        "latest_chapter_proposal_id",
                        "latest_scene_proposal_id",
                        "latest_confirmed_chapter_proposal_id",
                        "latest_confirmed_scene_proposal_id",
                        "status",
                        "updated_at",
                    ),
                    "规划阶段 manifest。",
                ),
                FileContract(
                    "chapter_plan_source",
                    "chapters/{chapter_id}/chapter_plan_source.json",
                    (
                        "schema_version",
                        "plan_id",
                        "chapter_id",
                        "discussion_summary",
                        "user_intent_summary",
                        "chapter_role_options",
                        "must_hit_events",
                        "must_keep_constraints",
                        "relationship_focus.pair",
                        "information_release_budget.surface_truths",
                        "ending_hook_options",
                        "candidate_scene_axes",
                        "source_discussion_ref",
                    ),
                    "章节规划源合同。",
                ),
                FileContract(
                    "chapter_goal",
                    "chapters/{chapter_id}/chapter_goal.json",
                    (
                        "chapter_id",
                        "chapter_role",
                        "chapter_function",
                        "plot_progress.chapter_task",
                        "plot_progress.arc_task",
                        "relationship_progress.pair",
                        "information_release.surface_truths",
                        "reader_hook_target.hook_type",
                        "ending_question",
                        "must_achieve",
                        "forbidden",
                        "target_reader_effect",
                        "summary",
                    ),
                    "章节任务合同。",
                ),
                FileContract(
                    "chapter_outline",
                    "chapters/{chapter_id}/chapter_outline.json",
                    (
                        "chapter_id",
                        "outline",
                        "outline[].scene_id",
                        "outline[].title",
                        "outline[].goal",
                        "outline[].conflict",
                        "outline[].turn",
                        "outline[].exit_hook",
                        "contract_validation.passed",
                        "summary",
                    ),
                    "正式章纲合同。",
                ),
                FileContract(
                    "scene_plan_source",
                    "chapters/{chapter_id}/scene_plan_source.json",
                    (
                        "schema_version",
                        "plan_id",
                        "chapter_id",
                        "discussion_summary",
                        "beat_count_target",
                        "beat_strategy",
                        "beat_candidates",
                        "reveal_budget.max_reveal_level",
                        "permission_intent.thread_permissions",
                        "query_focus.keyword_queries",
                        "source_discussion_ref",
                    ),
                    "场景规划源合同。",
                ),
                FileContract(
                    "scene_beats",
                    "chapters/{chapter_id}/scene_beats.json",
                    (
                        "chapter_id",
                        "beats",
                        "beats[].beat_id",
                        "beats[].beat_type",
                        "beats[].beat_goal",
                        "beats[].beat_conflict",
                        "beats[].visible_action",
                        "beats[].relationship_shift",
                        "beats[].information_drop",
                        "beats[].emotion_curve",
                        "beats[].micro_hook",
                        "beats[].exit_state",
                        "coverage_validation.passed",
                        "draft_consumption_map",
                        "story_promise_inputs",
                        "summary",
                    ),
                    "场景合同。",
                ),
                FileContract(
                    "planning_branch_proposal",
                    "chapters/{chapter_id}/planning_branches/<branch_id>.json",
                    (
                        "schema_version",
                        "branch_id",
                        "mode_id",
                        "chapter_id",
                        "status",
                        "requires_user_confirm",
                        "forbidden_changes",
                        "output_contract",
                    ),
                    "planning branch proposal 合同。",
                    contract_kind="planning_branch_assets",
                ),
            ),
        ),
        ContractGroup(
            group_id="runtime_facts",
            summary="运行态事实与 evidence contract。",
            files=(
                FileContract("runtime_fact_manifest", "runtime_facts/runtime_fact_manifest.json", ("schema_version", "generated_at", "covered_chapters", "fact_event_count", "status"), "runtime fact 清单。"),
                FileContract("chapter_delta", "runtime_facts/chapter_deltas/{chapter_id}.json", ("schema_version", "chapter_id", "facts", "summary_for_next_chapter", "status"), "正式章节事实候选。"),
                FileContract("view_change_evidence", "runtime_facts/view_change_evidence/{chapter_id}.json", ("schema_version", "chapter_id", "evidence", "status"), "视图变更依据。"),
                FileContract("runtime_fact_log", "runtime_facts/runtime_fact_log/{chapter_id}.json", ("schema_version", "chapter_id", "events", "status"), "事实事件流。"),
                FileContract("runtime_apply_report", "runtime_facts/apply_reports/{chapter_id}.json", ("schema_version", "chapter_id", "applied", "rejected", "conflicted", "status"), "事实应用结果。"),
            ),
        ),
        ContractGroup(
            group_id="results",
            summary="章节结果物 contract。",
            files=(
                FileContract("review_report", "chapters/{chapter_id}/review_report.json", ("chapter_id", "passed", "issues"), "审阅报告。"),
                FileContract("review_annotations", "chapters/{chapter_id}/review_annotations.json", ("chapter_id", "chunks"), "审阅标注。"),
                FileContract("rewrite_plan", "chapters/{chapter_id}/rewrite_plan.json", ("chapter_id", "tasks"), "重写计划。"),
                FileContract("finalize_report", "chapters/{chapter_id}/finalize_report.json", ("chapter_id", "passed", "issues"), "定稿报告。"),
            ),
        ),
        ContractGroup(
            group_id="control_plane",
            summary="控制平面正式 contract。",
            files=(
                FileContract("workflow_progress", "workflow/progress.json", ("schema_version", "project_id", "current_stage_id", "current_stage_name", "completed_stages", "pending_user_confirmation", "updated_at"), "工作流进度。"),
                FileContract("capability_status", "workflow/capability_status.json", ("schema_version", "generated_at", "stages"), "阶段能力状态。"),
                FileContract("view_readiness_report", "workflow/view_readiness_report.json", ("schema_version", "generated_at", "overall_status", "base_views", "effective_views", "compiled_packs"), "视图 readiness 报告。"),
                FileContract("freshness_report", "workflow/freshness_report.json", ("schema_version", "generated_at", "overall_status", "blocking_items", "base_views", "effective_views", "compiled_packs"), "freshness 显式报告。"),
                FileContract("evidence_completeness_report", "workflow/evidence_completeness_report.json", ("schema_version", "generated_at", "chapter_id", "status", "checks"), "evidence completeness 显式报告。"),
                FileContract("runtime_conflict_report", "workflow/runtime_conflict_report.json", ("schema_version", "generated_at", "chapter_id", "status", "conflicted_fact_ids", "conflicts"), "runtime conflict 显式报告。"),
            ),
        ),
    )


def validate_stage_schema_contracts(
    project_root: Path,
    chapter_id: str = "ch001",
    active_stage_id: str | None = None,
) -> dict[str, Any]:
    group_results: list[dict[str, Any]] = []
    all_issues: list[str] = []
    validated_file_count = 0
    for group in stage_schema_contracts(chapter_id):
        file_results: list[dict[str, Any]] = []
        for contract in group.files:
            if not contract_is_active(project_root, contract, active_stage_id=active_stage_id):
                file_results.append(
                    {
                        "label": contract.label,
                        "path": contract.path_template.format(chapter_id=chapter_id),
                        "passed": True,
                        "issues": [],
                        "summary": f"{contract.summary}（当前 workflow stage 未要求正式校验）",
                        "skipped": True,
                    }
                )
                continue
            resolved_paths = _resolve_contract_paths(project_root, contract, chapter_id)
            display_path = ", ".join(str(path) for path in resolved_paths) if resolved_paths else contract.path_template
            issues: list[str] = []
            for resolved_path in resolved_paths:
                path_issues = _validate_file(resolved_path, contract.required_fields)
                issues.extend(f"{resolved_path.name}: {issue}" for issue in path_issues)
                if resolved_path.exists():
                    validated_file_count += 1
            file_results.append(
                {
                    "label": contract.label,
                    "path": display_path,
                    "passed": not issues,
                    "issues": issues,
                    "summary": contract.summary,
                }
            )
            all_issues.extend(f"{contract.path_template}: {issue}" for issue in issues)
        group_results.append(
            {
                "group_id": group.group_id,
                "summary": group.summary,
                "passed": all(item["passed"] for item in file_results),
                "files": file_results,
            }
        )
    return {
        "passed": not all_issues,
        "schema_count": sum(len(group.files) for group in stage_schema_contracts(chapter_id)),
        "validated_file_count": validated_file_count,
        "groups": group_results,
        "issues": all_issues,
    }


def resolve_contract_paths(project_root: Path, contract: FileContract, chapter_id: str = "ch001") -> list[Path]:
    return _resolve_contract_paths(project_root, contract, chapter_id)


def contract_is_active(
    project_root: Path,
    contract: FileContract,
    active_stage_id: str | None = None,
) -> bool:
    min_stage = _FORMAL_STAGE_MINIMUMS.get(contract.label)
    if not min_stage:
        return True
    current_stage, completed_stages = _workflow_stage_context(project_root, active_stage_id)
    return _stage_at_or_after(current_stage, min_stage) or min_stage in completed_stages


def render_stage_schema_contracts_markdown(chapter_id: str = "ch001") -> str:
    lines = ["# v2 Stage Schema Contracts", ""]
    for group in stage_schema_contracts(chapter_id):
        lines.append(f"## {group.group_id}")
        lines.append(group.summary)
        lines.append("")
        for contract in group.files:
            lines.append(f"- {contract.path_template}: {', '.join(contract.required_fields)}")
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def render_stage_schema_validation_markdown(validation: dict[str, Any]) -> str:
    lines = ["# v2 Stage Schema Validation", ""]
    lines.append(f"- Passed: {validation['passed']}")
    lines.append(f"- Schema Count: {validation['schema_count']}")
    lines.append(f"- Validated File Count: {validation['validated_file_count']}")
    if "schema_violations" in validation:
        lines.append(f"- JSON Schema Violations: {len(validation.get('schema_violations', []))}")
    if "semantic_violations" in validation:
        lines.append(f"- Semantic Violations: {len(validation.get('semantic_violations', []))}")
    lines.append("")

    if validation.get("schema_groups"):
        lines.append("## JSON Schema Checks")
        lines.append("")
        for group in validation.get("schema_groups", []):
            lines.append(f"### {group['group_id']}")
            lines.append(f"- Passed: {group['passed']}")
            for file_result in group.get("files", []):
                schema_path = file_result.get("schema_path", "missing")
                lines.append(
                    f"- {file_result['path']} [{schema_path}]: {'passed' if file_result['passed'] else 'failed'}"
                )
                for issue in file_result.get("issues", []):
                    lines.append(f"  - {issue}")
            lines.append("")

    semantic_groups = validation.get("semantic_groups", validation.get("groups", []))
    if semantic_groups:
        lines.append("## Semantic Checks")
        lines.append("")
        for group in semantic_groups:
            lines.append(f"### {group['group_id']}")
            lines.append(f"- Passed: {group['passed']}")
            for file_result in group.get("files", []):
                lines.append(f"- {file_result['path']}: {'passed' if file_result['passed'] else 'failed'}")
                for issue in file_result.get("issues", []):
                    lines.append(f"  - {issue}")
            lines.append("")
    return "\n".join(lines).strip() + "\n"


def _validate_file(path: Path, required_fields: tuple[str, ...]) -> list[str]:
    if not path.exists():
        return ["文件不存在"]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return [f"JSON 解析失败: {exc.msg}"]
    if not isinstance(data, dict):
        return ["顶层必须是 object"]
    issues: list[str] = []
    for field in required_fields:
        if not _has_required_field(data, field):
            issues.append(f"缺少字段: {field}")
    return issues


_FORMAL_STAGE_SEQUENCE = (
    "project_init",
    "reference_analysis",
    "dna_build",
    "story_setup",
    "authoring_setup",
    "chapter_planning",
    "scene_planning",
    "context_compile",
    "trial_draft",
    "full_draft",
    "chapter_review",
    "chunk_rewrite",
    "chapter_finalize",
    "canon_update",
)

_FORMAL_STAGE_MINIMUMS = {
    "planning_manifest": "chapter_planning",
    "chapter_plan_source": "chapter_planning",
    "chapter_goal": "chapter_planning",
    "chapter_outline": "chapter_planning",
    "scene_plan_source": "scene_planning",
    "scene_beats": "scene_planning",
}


def _workflow_stage_context(
    project_root: Path,
    active_stage_id: str | None = None,
) -> tuple[str, set[str]]:
    progress_path = project_root / "workflow/progress.json"
    current_stage_path = project_root / "workflow/current_stage.json"
    progress = _load_json_if_exists(progress_path)
    current_stage = _load_json_if_exists(current_stage_path)
    stage_id = canonical_stage_id(
        str(
            active_stage_id
            or progress.get("current_stage_id")
            or current_stage.get("stage_id")
            or ""
        )
    )
    completed = {
        canonical_stage_id(str(item))
        for item in progress.get("completed_stages", [])
        if str(item).strip()
    }
    return stage_id, completed


def _load_json_if_exists(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def _stage_at_or_after(current_stage: str, min_stage: str) -> bool:
    if current_stage not in _FORMAL_STAGE_SEQUENCE or min_stage not in _FORMAL_STAGE_SEQUENCE:
        return False
    return _FORMAL_STAGE_SEQUENCE.index(current_stage) >= _FORMAL_STAGE_SEQUENCE.index(min_stage)


def _resolve_contract_paths(project_root: Path, contract: FileContract, chapter_id: str) -> list[Path]:
    if contract.contract_kind == "character_assets":
        return _resolve_story_asset_paths(project_root, "character_cards", ("active_character_ids", "inactive_character_ids", "archived_character_ids"))
    if contract.contract_kind == "world_assets":
        return _resolve_story_asset_paths(project_root, "worldbook_entries", ("active_entry_ids", "inactive_entry_ids", "archived_entry_ids"))
    if contract.contract_kind == "planning_branch_assets":
        branch_root = project_root / "chapters" / chapter_id / "planning_branches"
        if not branch_root.exists():
            return []
        return sorted(path for path in branch_root.glob("*.json") if path.is_file())
    return [project_root / contract.path_template.format(chapter_id=chapter_id)]


def _resolve_story_asset_paths(project_root: Path, directory_name: str, status_keys: tuple[str, ...]) -> list[Path]:
    directory_root = project_root / "source_assets" / "story_setup" / directory_name
    manifest_path = directory_root / "manifest.json"
    paths: set[Path] = set()
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for key in status_keys:
            for asset_id in manifest.get(key, []):
                if str(asset_id).strip():
                    paths.add(directory_root / f"{asset_id}.json")
    if directory_root.exists():
        for path in directory_root.glob("*.json"):
            if path.name != "manifest.json":
                paths.add(path)
    return sorted(paths)


def _has_required_field(data: Any, field: str) -> bool:
    return _has_required_field_segments(data, field.split("."))


def _has_required_field_segments(data: Any, segments: list[str]) -> bool:
    if not segments:
        return True
    segment = segments[0]
    if segment.endswith("[]"):
        key = segment[:-2]
        if not isinstance(data, dict) or key not in data or not isinstance(data[key], list):
            return False
        if len(segments) == 1:
            return True
        return all(_has_required_field_segments(item, segments[1:]) for item in data[key])
    if not isinstance(data, dict) or segment not in data:
        return False
    return _has_required_field_segments(data[segment], segments[1:])
