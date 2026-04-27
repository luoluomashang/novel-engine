from __future__ import annotations

from typing import Any

from scripts.common import (
    V2_SCHEMA_VERSION,
    current_timestamp,
    dna_assets_root,
    get_project_root,
    reference_analysis_root,
    read_json,
    update_workflow_stage,
    write_json,
)
from scripts.source_assets.source_asset_manifest import build_asset_manifest, write_asset_manifest


def build_dna(project_id: str) -> dict[str, Any]:
    project_root = get_project_root(project_id)
    reference_root = reference_analysis_root(project_root)
    dna_root = dna_assets_root(project_root)
    summary_path = reference_root / "reference_summary.json"
    if not summary_path.exists():
        raise FileNotFoundError("未找到参考拆解汇总，请先运行 analyze-reference。")

    reference_summary = read_json(summary_path)
    reference_files = [
        path
        for path in sorted((reference_root / "reports").glob("*.json"))
    ]
    if not reference_files:
        raise FileNotFoundError("source_assets/reference_analysis/reports/ 为空，无法生成创作 DNA。")

    reports = [read_json(path) for path in reference_files]
    keywords = reference_summary.get("combined_keywords", [])
    style_tags = _merge_lists(reports, "style_tags")
    takeaways = _merge_lists(reports, "recommended_takeaways")
    risks = _merge_lists(reports, "banned_risks")
    prompt_constraints = _merge_lists(reports, "executable_constraints") or reference_summary.get("structured_constraints", [])
    opening_constraints = _merge_lists(reports, "opening_patterns")
    conflict_constraints = _merge_lists(reports, "conflict_escalation_patterns")
    ending_constraints = _merge_lists(reports, "ending_hook_patterns")
    pressure_modes = _merge_lists(reports, "paragraph_pressure_modes")
    forbidden_expressions = _merge_lists(reports, "forbidden_expressions")
    reveal_rhythm = _merge_profile_strings(reports, "reveal_rhythm", "directive")
    dialogue_density_target = _merge_profile_dicts(reports, "dialogue_density")
    narrative_distance = _merge_profile_dicts(reports, "narrative_distance")
    exposition_ratio = _merge_profile_dicts(reports, "exposition_ratio")
    action_psychology_ratio = _merge_profile_dicts(reports, "action_psychology_ratio")

    style_dna = {
        "schema_version": V2_SCHEMA_VERSION,
        "generated_at": current_timestamp(),
        "reference_count": len(reports),
        "style_tags": style_tags,
        "core_keywords": keywords[:10],
        "style_directives": prompt_constraints[:8] or takeaways[:6],
        "prompt_constraints": prompt_constraints[:12],
        "opening_constraints": opening_constraints[:4],
        "conflict_escalation_constraints": conflict_constraints[:4],
        "reveal_rhythm_constraints": reveal_rhythm[:3],
        "ending_hook_constraints": ending_constraints[:4],
        "forbidden_expressions": forbidden_expressions[:8],
        "dialogue_density_target": dialogue_density_target,
        "narrative_distance": narrative_distance,
        "exposition_ratio": exposition_ratio,
        "action_psychology_ratio": action_psychology_ratio,
        "prompt_constraint_bundle": {
            "opening": opening_constraints[:3],
            "conflict_escalation": conflict_constraints[:3],
            "reveal_rhythm": reveal_rhythm[:2],
            "ending_hooks": ending_constraints[:3],
            "forbidden_expressions": forbidden_expressions[:6],
            "narrative_distance": narrative_distance.get("directive", ""),
            "dialogue_density": dialogue_density_target.get("directive", ""),
            "exposition_ratio": exposition_ratio.get("directive", ""),
            "action_psychology_ratio": action_psychology_ratio.get("directive", ""),
        },
        "summary_zh": (
            f"本次 DNA 来自 {len(reports)} 部参考作品，"
            f"主风格集中在 {', '.join(style_tags[:4]) or '场面推进'}，"
            f"并已整理出 {len(prompt_constraints[:12])} 条下游可直接消费的约束。"
        ),
    }
    scene_formulas = {
        "schema_version": V2_SCHEMA_VERSION,
        "formulae": [
            {
                "phase": "起手",
                "goal": opening_constraints[0] if opening_constraints else "先抛出异常或压力，而不是解释背景。",
            },
            {
                "phase": "对撞",
                "goal": conflict_constraints[0] if conflict_constraints else "让人物在动作或对话里正面交锋。",
            },
            {
                "phase": "转折",
                "goal": reveal_rhythm[0] if reveal_rhythm else "抛出一条新信息，但保留更大的真相。",
            },
            {
                "phase": "收尾",
                "goal": ending_constraints[0] if ending_constraints else "段尾留下情绪推力或下一步危机。",
            },
        ],
        "summary_zh": "场景公式已改为直接引用参考分析沉淀出的开篇、升级、揭示和收尾约束。",
    }
    reader_hook_map = {
        "schema_version": V2_SCHEMA_VERSION,
        "hooks": [
            {"hook_type": "身份悬念", "usage": ending_constraints[0] if ending_constraints else "用异常细节提示主角并不普通。"},
            {"hook_type": "战力压迫", "usage": conflict_constraints[0] if conflict_constraints else "通过可见差距制造追更欲。"},
            {"hook_type": "关系试探", "usage": dialogue_density_target.get("directive", "让关键配角先起疑，再逐步加深。")},
        ],
        "summary_zh": "读者钩子优先使用身份悬念、压迫感和关系试探。",
    }
    banned_patterns = {
        "schema_version": V2_SCHEMA_VERSION,
        "patterns": (risks + forbidden_expressions)[:10],
        "summary_zh": "需要避免大段解释、空泛总结和无冲突铺陈。",
    }
    prose_constraints = {
        "schema_version": V2_SCHEMA_VERSION,
        "sentence_style": pressure_modes[:4] or ["短中句交替", "段首先给动作或场面", "段尾保留情绪推力"],
        "dialogue_ratio_target": dialogue_density_target.get("directive", "每个关键 beat 至少出现一次有效对话或交锋。"),
        "show_not_tell": [
            exposition_ratio.get("directive", "先写可见动作，再写判断。"),
            action_psychology_ratio.get("directive", "禁止把暗线一次性解释清楚。"),
            narrative_distance.get("directive", "叙述尽量贴主角当前感知走。"),
        ],
        "summary_zh": "正文约束已改为直接引用参考分析沉淀出的叙述距离、对白密度和解释占比约束。",
    }

    style_dna_path = dna_root / "style_dna.json"
    scene_formulas_path = dna_root / "scene_formulas.json"
    reader_hook_map_path = dna_root / "reader_hook_map.json"
    banned_patterns_path = dna_root / "banned_patterns.json"
    prose_constraints_path = dna_root / "prose_constraints.json"

    write_json(style_dna_path, style_dna)
    write_json(scene_formulas_path, scene_formulas)
    write_json(reader_hook_map_path, reader_hook_map)
    write_json(banned_patterns_path, banned_patterns)
    write_json(prose_constraints_path, prose_constraints)
    manifest = build_asset_manifest(
        project_root,
        asset_bundle_id=f"dna:{project_id}",
        producer_stage="dna_build",
        source_files=[summary_path, *reference_files],
        output_files=[
            style_dna_path,
            scene_formulas_path,
            reader_hook_map_path,
            banned_patterns_path,
            prose_constraints_path,
        ],
        depends_on=[reference_root / "reference_manifest.json"],
        status="ready",
    )
    write_asset_manifest(dna_root / "dna_manifest.json", manifest)

    update_workflow_stage(
        project_root,
        stage_id="story_setup",
        summary="创作 DNA 已生成，下一步建议进入“故事立项”。",
        recommended_next=["story-room"],
        completed_stage_id="dna_build",
    )
    return {
        "project_id": project_id,
        "summary": "已生成可直接消费的创作 DNA、场景公式、读者钩子与禁用模式，可进入故事立项。",
    }


def _merge_lists(reports: list[dict[str, Any]], key: str) -> list[str]:
    merged: list[str] = []
    for report in reports:
        for item in report.get(key, []):
            if item not in merged:
                merged.append(item)
    return merged


def _merge_profile_strings(reports: list[dict[str, Any]], key: str, field: str) -> list[str]:
    merged: list[str] = []
    for report in reports:
        value = report.get(key, {})
        if isinstance(value, dict):
            candidate = value.get(field)
            if candidate and candidate not in merged:
                merged.append(candidate)
    return merged


def _merge_profile_dicts(reports: list[dict[str, Any]], key: str) -> dict[str, Any]:
    for report in reports:
        value = report.get(key)
        if isinstance(value, dict) and value:
            return value
    return {}
