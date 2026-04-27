from __future__ import annotations

import json
from typing import Any

from scripts.authoring_view import authoring_section, load_authoring_view
from scripts.bridge.compiled_pack import compiled_pack_paths, register_compiled_artifact
from scripts.common import (
    V2_SCHEMA_VERSION,
    current_timestamp,
    dna_assets_root,
    get_project_root,
    published_effective_views_root,
    read_json,
    read_json_if_exists,
    update_workflow_stage,
    write_json,
    write_text,
)
from scripts.retrieve_assets import retrieve_assets


def compile_context(
    project_id: str,
    chapter_id: str = "ch001",
) -> dict[str, Any]:
    project_root = get_project_root(project_id)
    chapter_root = project_root / f"chapters/{chapter_id}"
    if not chapter_root.exists():
        raise FileNotFoundError(f"未找到章节目录: {chapter_root}")

    effective_root = published_effective_views_root(project_root)
    story_view = read_json(effective_root / "story_view.json")
    progression_view = read_json(effective_root / "progression_view.json")
    authoring_view = load_authoring_view(project_root)
    input_policy = authoring_section(authoring_view, "input_policy")
    output_policy = authoring_section(authoring_view, "output_policy")
    failure_mode_policy = authoring_section(authoring_view, "failure_mode_policy")
    recent_summary = _recent_summary(project_root, chapter_id)
    scene_beats = read_json(chapter_root / "scene_beats.json")
    permission_pack = _load_permission_pack(project_root, chapter_id)
    retrieved = retrieve_assets(project_id=project_id, chapter_id=chapter_id)
    compiled_paths = compiled_pack_paths(project_root, chapter_id)
    retrieved_payload = read_json(compiled_paths["retrieval_bundle"])
    relevant_characters = retrieved_payload.get("relevant_characters", [])
    relevant_world_info = retrieved_payload.get("relevant_world_info", [])
    relevant_hooks = retrieved_payload.get("relevant_hooks", [])
    retrieval_health = retrieved_payload.get("retrieval_health", {"passed": True, "issues": []})
    voice_constraints = _build_voice_constraints(project_root, story_view)
    banned_patterns = _load_banned_patterns(project_root)
    audit_assets = _build_audit_assets(project_root)
    context_source_priority = _context_source_priority()

    context_pack = {
        "schema_version": V2_SCHEMA_VERSION,
        "stage_id": "context_compile",
        "stage_name": "编译上下文",
        "status": "ready" if retrieval_health.get("passed", False) else "degraded",
        "generated_at": current_timestamp(),
        "chapter_id": chapter_id,
        "pack_role": "writer",
        "context_source_priority": context_source_priority,
        "source_notes": _context_source_notes(retrieved_payload, context_source_priority),
        "retrieval_health": retrieval_health,
        "retrieval_boundary": retrieved_payload.get("retrieval_boundary", {}),
        "story_core": {
            "title_working": story_view.get("story_core", {}).get("title_working", ""),
            "genre": story_view.get("story_core", {}).get("genre", ""),
            "one_line_hook": story_view.get("story_core", {}).get("one_line_hook", ""),
            "reader_emotion_target": story_view.get("story_core", {}).get("reader_emotion_target", []),
            "main_drive": story_view.get("story_core", {}).get("main_drive", ""),
            "forbidden_drift": story_view.get("story_core", {}).get("forbidden_drift", []),
        },
        "arc_summary": progression_view.get("progression", {}),
        "authoring_contract": {
            "input_policy": input_policy,
            "output_policy": output_policy,
            "failure_mode_policy": {
                "draft_blacklist": failure_mode_policy.get("draft_blacklist", []),
                "hard_banned_patterns": failure_mode_policy.get("hard_banned_patterns", []),
                "rewrite_not_rephrase_rules": failure_mode_policy.get("rewrite_not_rephrase_rules", []),
                "stage_bindings": failure_mode_policy.get("stage_bindings", {}),
            },
            "authoring_view_build_id": authoring_view.get("build_id", ""),
        },
        "recent_summary": recent_summary,
        "relevant_characters": relevant_characters,
        "relevant_world_info": relevant_world_info,
        "relevant_hooks": relevant_hooks,
        "scene_beats": scene_beats.get("beats", []),
        "voice_constraints": voice_constraints,
        "banned_patterns": banned_patterns,
        "permission_pack": permission_pack,
        "payload_boundary": _payload_boundary(
            chapter_id=chapter_id,
            relevant_characters=relevant_characters,
            relevant_world_info=relevant_world_info,
            relevant_hooks=relevant_hooks,
            voice_constraints=voice_constraints,
            banned_patterns=banned_patterns,
        ),
        "summary_zh": _context_summary(
            chapter_id,
            relevant_characters,
            relevant_world_info,
            relevant_hooks,
            retrieval_health,
        ),
    }
    context_pack["summary"] = context_pack["summary_zh"]

    audit_pack = {
        **context_pack,
        "pack_role": "audit",
        "audit_assets": audit_assets,
        "writer_pack_path": f"published/compiled/chapters/{chapter_id}/context_pack.json",
        "audit_pack_path": f"published/compiled/chapters/{chapter_id}/context_audit_pack.json",
    }

    write_json(compiled_paths["context_pack"], context_pack)
    write_text(
        compiled_paths["root"] / "context_pack.md",
        _render_context_markdown(context_pack),
    )
    write_json(compiled_paths["root"] / "context_audit_pack.json", audit_pack)
    write_text(
        compiled_paths["root"] / "context_audit_pack.md",
        _render_context_markdown(audit_pack, include_audit=True),
    )
    write_json(project_root / "compiled/current_context_pack.json", context_pack)
    write_text(
        project_root / "compiled/current_context_pack.md",
        _render_context_markdown(context_pack),
    )
    write_json(project_root / "compiled/current_context_audit_pack.json", audit_pack)
    write_text(
        project_root / "compiled/current_context_audit_pack.md",
        _render_context_markdown(audit_pack, include_audit=True),
    )

    register_compiled_artifact(
        project_root,
        chapter_id,
        "context_pack",
        compiled_paths["context_pack"],
        summary_zh=context_pack["summary_zh"],
        extra={"health_status": context_pack["status"]},
    )
    update_workflow_stage(
        project_root,
        stage_id="trial_draft",
        summary=(
            "上下文编译已完成，下一步建议先导出 trial prompt 并执行试写。"
            if retrieval_health.get("passed", False)
            else "上下文编译已完成，但 retrieval 存在告警；导出 prompt 前应先检查 retrieval_health 与 payload_boundary。"
        ),
        recommended_next=(
            ["export-prompt-pack --mode trial", "draft-chapter --mode trial"]
            if retrieval_health.get("passed", False)
            else ["validate-stage-schemas", "export-prompt-pack --mode trial"]
        ),
        completed_stage_id="context_compile",
    )

    return {
        "project_id": project_id,
        "chapter_id": chapter_id,
        "retrieved_summary": retrieved["summary"],
        "summary": context_pack["summary_zh"],
    }


def _load_permission_pack(project_root, chapter_id: str) -> dict[str, Any]:
    compiled_path = compiled_pack_paths(project_root, chapter_id)["permission_pack"]
    if compiled_path.exists():
        compiled = read_json(compiled_path)
        if compiled.get("chapter_id") == chapter_id:
            return compiled

    legacy_compiled_path = project_root / "compiled/current_permission_pack.json"
    if legacy_compiled_path.exists():
        compiled = read_json(legacy_compiled_path)
        if compiled.get("chapter_id") == chapter_id:
            return compiled

    chapter_permission_path = project_root / f"chapters/{chapter_id}/context_permission_source.json"
    if not chapter_permission_path.exists():
        chapter_permission_path = project_root / f"chapters/{chapter_id}/context_permission.json"
    permission = read_json(chapter_permission_path)
    return {
        "schema_version": V2_SCHEMA_VERSION,
        "chapter_id": chapter_id,
        "stage_id": "context_compile",
        "stage_name": "编译上下文",
        "status": "source_loaded",
        **permission,
    }


def _build_voice_constraints(project_root, story_view: dict[str, Any]) -> dict[str, Any]:
    style_dna = read_json_if_exists(dna_assets_root(project_root) / "style_dna.json", {})
    prose_constraints = read_json_if_exists(
        dna_assets_root(project_root) / "prose_constraints.json",
        {},
    )
    story_voice = story_view.get("voice_constraints", {})
    prompt_bundle = story_voice.get("prompt_constraint_bundle", {})
    story_prose = story_voice.get("prose_constraints", {})
    return {
        "summary_zh": _first_nonempty(
            story_voice.get("summary_zh"),
            prose_constraints.get("summary_zh"),
            style_dna.get("summary_zh"),
            "正文约束已压缩为 writer-facing 摘要。",
        ),
        "language_register": _first_nonempty(
            story_view.get("story_core", {}).get("platform_target"),
            "/".join(style_dna.get("style_tags", [])[:3]),
            "现代中文，短段推进。",
        ),
        "sentence_style": _dedupe_list(
            story_prose.get("sentence_style", [])
            + prose_constraints.get("sentence_style", [])
        )[:5],
        "dialogue_density": _first_nonempty(
            prompt_bundle.get("dialogue_density"),
            prose_constraints.get("dialogue_ratio_target"),
        ),
        "narrative_distance": _first_nonempty(
            prompt_bundle.get("narrative_distance"),
            style_dna.get("prompt_constraint_bundle", {}).get("narrative_distance"),
        ),
        "show_not_tell": _dedupe_list(
            story_prose.get("show_not_tell", [])
            + prose_constraints.get("show_not_tell", [])
        )[:5],
        "ending_hook_rule": _first_nonempty(
            *(prompt_bundle.get("ending_hooks", [])[:1]),
            *(style_dna.get("prompt_constraint_bundle", {}).get("ending_hooks", [])[:1]),
        ),
    }


def _load_banned_patterns(project_root) -> Any:
    data = read_json_if_exists(dna_assets_root(project_root) / "banned_patterns.json", {})
    patterns = data.get("patterns")
    if isinstance(patterns, list) and patterns:
        return {
            "patterns": patterns[:10],
            "summary_zh": data.get("summary_zh", "已提取 writer-facing 禁用模式摘要。"),
        }
    flattened = _extract_banned_pattern_candidates(data)[:10]
    return {
        "patterns": flattened,
        "summary_zh": data.get("summary_zh", "已提取 writer-facing 禁用模式摘要。"),
    }


def _build_audit_assets(project_root) -> dict[str, Any]:
    return {
        "style_dna": read_json_if_exists(dna_assets_root(project_root) / "style_dna.json", {}),
        "prose_constraints": read_json_if_exists(dna_assets_root(project_root) / "prose_constraints.json", {}),
        "banned_patterns": read_json_if_exists(dna_assets_root(project_root) / "banned_patterns.json", {}),
    }


def _context_source_priority() -> list[dict[str, Any]]:
    return [
        {"source": "authoring_contract", "priority": 1, "reason": "输入解释、sidecar 和 failure-mode policy 是 writer/audit 正式约束。"},
        {"source": "story_core", "priority": 1, "reason": "主线承诺和平台约束优先于其他上下文。"},
        {"source": "permission_pack", "priority": 1, "reason": "越权边界与禁区必须先于正文消费。"},
        {"source": "scene_beats", "priority": 1, "reason": "当前章场景合同直接决定正文骨架。"},
        {"source": "relevant_characters", "priority": 2, "reason": "人物相关集只保留当前章出场与冲突需要。"},
        {"source": "relevant_hooks", "priority": 2, "reason": "只召回当前 thread 的开放钩子。"},
        {"source": "relevant_world_info", "priority": 3, "reason": "世界信息只保留当前关键词命中的最小必要集。"},
        {"source": "recent_archives", "priority": 4, "reason": "历史摘要只保留最近两章，不做无界扩读。"},
    ]


def _context_source_notes(retrieved_payload: dict[str, Any], context_source_priority: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "priority_order": context_source_priority,
        "retrieval_sources": retrieved_payload.get("source_notes", {}),
        "stop_boundary": retrieved_payload.get("retrieval_boundary", {}).get("stop_boundary", "未设置停止边界。"),
    }


def _payload_boundary(
    chapter_id: str,
    relevant_characters: list[dict[str, Any]],
    relevant_world_info: list[Any],
    relevant_hooks: list[dict[str, Any]],
    voice_constraints: dict[str, Any],
    banned_patterns: dict[str, Any],
) -> dict[str, Any]:
    writer_preview = {
        "chapter_id": chapter_id,
        "relevant_characters": relevant_characters,
        "relevant_world_info": relevant_world_info,
        "relevant_hooks": relevant_hooks,
        "voice_constraints": voice_constraints,
        "banned_patterns": banned_patterns,
    }
    return {
        "writer_pack_path": f"published/compiled/chapters/{chapter_id}/context_pack.json",
        "audit_pack_path": f"published/compiled/chapters/{chapter_id}/context_audit_pack.json",
        "writer_only_rule": "writer-facing pack 只保留摘要化约束和最小相关集，不内联完整分析原文。",
        "audit_only_summary": "完整分析资产仅保留在 audit pack，用于审计和回归，不进入 writer-facing prompt。",
        "audit_payload_count": 3,
        "writer_pack_json_chars": len(json.dumps(writer_preview, ensure_ascii=False)),
        "minimal_relevant_set_complete": bool(relevant_characters) and bool(relevant_world_info),
    }


def _context_summary(
    chapter_id: str,
    relevant_characters: list[dict[str, Any]],
    relevant_world_info: list[Any],
    relevant_hooks: list[dict[str, Any]],
    retrieval_health: dict[str, Any],
) -> str:
    base = (
        f"已为 {chapter_id} 编译上下文："
        f"角色 {len(relevant_characters)} 个，世界信息 {len(relevant_world_info)} 条，"
        f"开放钩子 {len(relevant_hooks)} 条。"
    )
    if retrieval_health.get("passed", False):
        return base + " 已按最小相关集和来源优先级裁剪 writer-facing pack。"
    return base + f" 但 retrieval 存在 {len(retrieval_health.get('issues', []))} 项告警，当前 pack 为降级结果。"


def _recent_summary(project_root, chapter_id: str) -> str:
    chapters_root = project_root / "chapters"
    completed: list[str] = []
    if chapters_root.exists():
        for final_path in sorted(chapters_root.glob("ch*/final.md")):
            if final_path.parent.name == chapter_id:
                continue
            completed.append(final_path.read_text(encoding="utf-8").strip())
    if not completed:
        return "当前暂无已定稿历史章节。"
    return "\n\n".join(completed[-2:])[:600]


def _first_nonempty(*values: Any) -> str:
    for value in values:
        text = str(value or "").strip()
        if text:
            return text
    return ""


def _dedupe_list(values: list[Any]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for value in values:
        text = str(value or "").strip()
        if not text:
            continue
        marker = text.casefold()
        if marker in seen:
            continue
        seen.add(marker)
        ordered.append(text)
    return ordered


def _flatten_text_values(payload: Any) -> list[str]:
    if isinstance(payload, str):
        text = payload.strip()
        return [text] if text else []
    if isinstance(payload, list):
        values: list[str] = []
        for item in payload:
            values.extend(_flatten_text_values(item))
        return values
    if isinstance(payload, dict):
        values: list[str] = []
        for value in payload.values():
            values.extend(_flatten_text_values(value))
        return values
    return []


def _extract_banned_pattern_candidates(payload: Any, parent_key: str = "") -> list[str]:
    if isinstance(payload, list):
        values: list[str] = []
        for item in payload:
            values.extend(_extract_banned_pattern_candidates(item, parent_key))
        return values
    if isinstance(payload, dict):
        values: list[str] = []
        for key, value in payload.items():
            if key in {"metadata", "reference_examples", "enforcement_mechanisms", "summary_zh"}:
                continue
            values.extend(_extract_banned_pattern_candidates(value, key))
        return values
    text = str(payload or "").strip()
    if not text:
        return []
    if parent_key in {"purpose", "source_reference", "extraction_date"}:
        return []
    if len(text) > 40 and all(marker not in parent_key for marker in ["ban", "error", "fault", "issue", "pitfall", "taboo", "violation"]):
        return []
    return [text]


def _render_context_markdown(context_pack: dict[str, Any], include_audit: bool = False) -> str:
    sections = [
        "# 当前章节上下文包" if not include_audit else "# 当前章节上下文审计包",
        "",
        f"- 章节：{context_pack['chapter_id']}",
        f"- 状态：{context_pack['status']}",
        f"- 类型：{context_pack.get('pack_role', 'writer')}",
        f"- 摘要：{context_pack['summary']}",
        "",
        "## 故事核心",
        json.dumps(context_pack["story_core"], ensure_ascii=False, indent=2),
        "",
        "## 来源优先级",
        json.dumps(context_pack["context_source_priority"], ensure_ascii=False, indent=2),
        "",
        "## 来源说明",
        json.dumps(context_pack["source_notes"], ensure_ascii=False, indent=2),
        "",
        "## Retrieval Health",
        json.dumps(context_pack.get("retrieval_health", {}), ensure_ascii=False, indent=2),
        "",
        "## Payload Boundary",
        json.dumps(context_pack.get("payload_boundary", {}), ensure_ascii=False, indent=2),
        "",
        "## 当前卷状态",
        json.dumps(context_pack["arc_summary"], ensure_ascii=False, indent=2),
        "",
        "## Authoring Contract",
        json.dumps(context_pack.get("authoring_contract", {}), ensure_ascii=False, indent=2),
        "",
        "## 最近摘要",
        context_pack["recent_summary"] or "暂无摘要。",
        "",
        "## 相关角色",
        json.dumps(context_pack["relevant_characters"], ensure_ascii=False, indent=2),
        "",
        "## 相关世界信息",
        json.dumps(context_pack["relevant_world_info"], ensure_ascii=False, indent=2),
        "",
        "## 当前开放钩子",
        json.dumps(context_pack["relevant_hooks"], ensure_ascii=False, indent=2),
        "",
        "## 召回停止边界",
        json.dumps(context_pack["retrieval_boundary"], ensure_ascii=False, indent=2),
        "",
        "## Scene Beats",
        json.dumps(context_pack["scene_beats"], ensure_ascii=False, indent=2),
        "",
        "## 文风约束",
        json.dumps(context_pack["voice_constraints"], ensure_ascii=False, indent=2),
        "",
        "## 禁用模式",
        json.dumps(context_pack["banned_patterns"], ensure_ascii=False, indent=2),
        "",
        "## 权限包",
        json.dumps(context_pack["permission_pack"], ensure_ascii=False, indent=2),
        "",
    ]
    if include_audit:
        sections.extend(
            [
                "## Audit Assets",
                json.dumps(context_pack.get("audit_assets", {}), ensure_ascii=False, indent=2),
                "",
            ]
        )
    return "\n".join(sections) + "\n"
