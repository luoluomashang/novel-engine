from __future__ import annotations

from typing import Any

from scripts.annotate_chunks import annotate_chunks
from scripts.authoring_view import authoring_section, load_authoring_view
from scripts.common import MIN_FULL_CHAPTER_CJK, V2_SCHEMA_VERSION, count_cjk_characters, ensure_regression_content_allowed, get_project_root, read_json_if_exists, read_text, update_workflow_stage, write_json
from scripts.validate_ai_style import validate_ai_style
from scripts.validate_consistency import validate_consistency
from scripts.validate_spoiler import validate_spoiler

META_BLOCKING_PROBLEM_TYPES = {"planning_leak", "contract_leak", "meta_instruction_leak", "beat_state_leak"}


def review_chapter(
    project_id: str,
    chapter_id: str = "ch001",
) -> dict[str, Any]:
    ensure_regression_content_allowed(project_id, "review-chapter")
    project_root = get_project_root(project_id)
    failure_mode_policy = authoring_section(load_authoring_view(project_root), "failure_mode_policy")
    draft_text = read_text(project_root / f"chapters/{chapter_id}/draft.md").strip()
    draft_char_count = count_cjk_characters(draft_text)
    consistency = validate_consistency(project_id, chapter_id)
    spoiler = validate_spoiler(project_id, chapter_id)
    ai_style = validate_ai_style(project_id, chapter_id)
    annotations = annotate_chunks(project_id, chapter_id)
    draft_metrics = read_json_if_exists(project_root / f"logs/draft_metrics_{chapter_id}.json", {})
    annotation_payload = read_json_if_exists(project_root / f"chapters/{chapter_id}/review_annotations.json", {})
    chunk_items = annotation_payload.get("chunks", [])
    diagnostics = _chapter_diagnostics(chunk_items, draft_metrics, ai_style)
    failure_mode_review = _failure_mode_review(draft_text, failure_mode_policy, stage="review")
    length_report = {
        "passed": draft_char_count >= MIN_FULL_CHAPTER_CJK,
        "actual_cjk": draft_char_count,
        "min_cjk": MIN_FULL_CHAPTER_CJK,
        "summary": (
            f"章节长度达标：{draft_char_count} / {MIN_FULL_CHAPTER_CJK}。"
            if draft_char_count >= MIN_FULL_CHAPTER_CJK
            else f"章节长度不足：{draft_char_count} / {MIN_FULL_CHAPTER_CJK}。"
        ),
    }

    meta_blocking_issue_count = max(diagnostics.get("meta_leak_chunk_count", 0), _ai_style_meta_issue_count(ai_style))
    blocking_issue_count = (
        consistency["issue_count"]
        + spoiler["issue_count"]
        + (0 if length_report["passed"] else 1)
        + meta_blocking_issue_count
        + failure_mode_review["blocking_issue_count"]
    )
    passed = blocking_issue_count == 0 and ai_style["issue_count"] == 0
    issues = []
    for report_key in ["consistency", "spoiler", "ai_style"]:
        issues.extend(review_issue for review_issue in locals()[report_key].get("issues", []))
    if not length_report["passed"]:
        issues.append({"type": "length", "message": length_report["summary"]})
    issues.extend(failure_mode_review["issues"])
    review_report = {
        "schema_version": V2_SCHEMA_VERSION,
        "chapter_id": chapter_id,
        "passed": passed,
        "blocking_issue_count": blocking_issue_count,
        "meta_blocking_issue_count": meta_blocking_issue_count,
        "style_issue_count": ai_style["issue_count"],
        "draft_char_count": draft_char_count,
        "reports": {
            "consistency": consistency,
            "spoiler": spoiler,
            "ai_style": ai_style,
            "length": length_report,
            "draft_metrics": draft_metrics,
            "diagnostics": diagnostics,
            "failure_mode_review": failure_mode_review,
        },
        "issues": issues,
        "chunk_count": annotations["chunk_count"],
        "next_action": "finalize-chapter" if passed else "build-rewrite-plan",
        "summary_zh": (
            "章节审阅通过，可直接进入定稿。"
            if passed
            else "章节审阅未通过，需先进入定向重写。"
        ),
    }
    write_json(project_root / f"logs/review_report_{chapter_id}.json", review_report)
    write_json(project_root / f"chapters/{chapter_id}/review_report.json", review_report)
    next_stage_id = (
        "chapter_finalize"
        if review_report["next_action"] == "finalize-chapter"
        else "chunk_rewrite"
    )
    update_workflow_stage(
        project_root,
        stage_id=next_stage_id,
        summary=(
            "章节审阅通过，可进入定稿。"
            if review_report["next_action"] == "finalize-chapter"
            else "章节审阅已完成，建议根据标注进入定向重写。"
        ),
        recommended_next=[review_report["next_action"]],
        completed_stage_id="chapter_review",
    )
    return {
        "project_id": project_id,
        "chapter_id": chapter_id,
        "passed": passed,
        "summary": (
            "已完成章节审阅：一致性与反剧透通过，可直接定稿。"
            if review_report["next_action"] == "finalize-chapter"
            else _review_failure_summary(length_report, meta_blocking_issue_count, ai_style["issue_count"])
        ),
    }


def _chapter_diagnostics(
    chunks: list[dict[str, Any]],
    draft_metrics: dict[str, Any],
    ai_style: dict[str, Any],
) -> dict[str, Any]:
    chunk_count = max(len(chunks), 1)
    repetition_score = max(
        0.0,
        1.0
        - draft_metrics.get("repeated_opening_rate", 0.0)
        - draft_metrics.get("approx_duplicate_paragraph_rate", 0.0)
        - min(ai_style.get("issue_count", 0) * 0.08, 0.3),
    )
    pressure_score = _average_chunk_metric(chunks, "pressure_score", fallback=draft_metrics.get("conflict_paragraph_ratio", 0.0))
    dialogue_effectiveness = _average_chunk_metric(
        chunks,
        "dialogue_effectiveness",
        fallback=draft_metrics.get("dialogue_paragraph_ratio", 0.0),
    )
    information_density = _average_chunk_metric(
        chunks,
        "information_density",
        fallback=draft_metrics.get("information_release_paragraph_ratio", 0.0),
    )
    exposition_heaviness = _average_chunk_metric(chunks, "exposition_heaviness", fallback=0.0)
    pacing_efficiency = _average_chunk_metric(chunks, "pacing_efficiency", fallback=0.0)
    ending_hook = draft_metrics.get("ending_hook_strength", {"score": 0, "label": "weak"})
    problem_type_counts: dict[str, int] = {}
    for chunk in chunks:
        for problem_type in chunk.get("problem_types", []):
            problem_type_counts[problem_type] = problem_type_counts.get(problem_type, 0) + 1
    meta_leak_chunk_count = sum(
        1
        for chunk in chunks
        if any(problem_type in META_BLOCKING_PROBLEM_TYPES for problem_type in chunk.get("problem_types", []))
    )
    return {
        "repetition_score": round(repetition_score, 2),
        "pressure_score": round(pressure_score, 2),
        "dialogue_effectiveness": round(dialogue_effectiveness, 2),
        "information_density": round(information_density, 2),
        "pacing_efficiency": round(pacing_efficiency, 2),
        "ending_hook_strength": ending_hook,
        "exposition_heaviness": round(exposition_heaviness, 2),
        "meta_leak_chunk_count": meta_leak_chunk_count,
        "contract_leak_count": problem_type_counts.get("contract_leak", 0),
        "problem_type_counts": problem_type_counts,
        "rewrite_problem_map": {
            "repeated_opening": "重写首句动作或句法，避免同一压迫起手。",
            "flat_exposition": "把说明句改成动作、对话或可见代价。",
            "weak_transition": "补一个承接上段结果的过渡动作。",
            "blunt_emotion": "用身体反应或微动作替代直说情绪。",
            "missing_hook": "把章尾或段尾改成更具体的未解危机。",
            "dialogue_same_voice": "改出说话对象差异，避免同句式对白重复。",
            "over_summary": "删总结腔，用现场推进替代归纳说明。",
            "planning_leak": "把规划层术语改写成现场动作、关系变化或可见风险。",
            "contract_leak": "删掉合同出口句，改成真正落地的危机或关系后果。",
            "meta_instruction_leak": "去掉说明式提示语，保留角色当下的动作和压力。",
            "beat_state_leak": "把 beat 状态描述改写成人物能感到的关系或局势变化。",
        },
        "chunk_count": chunk_count,
    }


def _average_chunk_metric(chunks: list[dict[str, Any]], metric_name: str, fallback: float) -> float:
    if not chunks:
        return float(fallback)
    values = [
        float(chunk.get("diagnostics", {}).get(metric_name, fallback))
        for chunk in chunks
    ]
    return sum(values) / len(values)


def _ai_style_meta_issue_count(ai_style: dict[str, Any]) -> int:
    return sum(
        1
        for issue in ai_style.get("issues", [])
        if issue.get("type") in {
            "scene_contract_exit",
            "planning_label",
            "english_planning_label",
            "instructional_meta",
            "planning_jargon",
            "beat_state_leak",
            "writer_card_leak",
            "role_placeholder",
        }
    )


def _failure_mode_review(text: str, failure_mode_policy: dict[str, Any], stage: str) -> dict[str, Any]:
    final_blacklist = failure_mode_policy.get("final_review_blacklist", [])
    hard_patterns = failure_mode_policy.get("hard_banned_patterns", [])
    allowlist = failure_mode_policy.get("allowlist_exceptions", [])
    issues: list[dict[str, Any]] = []
    for pattern in [*hard_patterns, *final_blacklist]:
        needle = str(pattern or "").strip()
        if needle and needle in text:
            issues.append(
                {
                    "type": "failure_mode_policy",
                    "stage": stage,
                    "pattern": needle,
                    "route": failure_mode_policy.get("review_routes", {}).get("hard", "block_and_rewrite"),
                    "message": f"命中 failure_mode_policy：{needle}",
                }
            )
    return {
        "passed": not issues,
        "blocking_issue_count": len(issues),
        "issues": issues,
        "rewrite_not_rephrase_rules": failure_mode_policy.get("rewrite_not_rephrase_rules", []),
        "allowlist_exceptions": allowlist,
    }


def _review_failure_summary(length_report: dict[str, Any], meta_blocking_issue_count: int, style_issue_count: int) -> str:
    if meta_blocking_issue_count:
        return f"已完成章节审阅：检测到 {meta_blocking_issue_count} 处规划层/合同层泄漏，当前禁止进入 finalize，建议先 build-rewrite-plan。"
    if not length_report["passed"]:
        return f"已完成章节审阅：当前需先修正文长度或风格问题（{length_report['summary']}），建议进入 build-rewrite-plan。"
    return f"已完成章节审阅：当前仍有 {style_issue_count} 项风格风险，建议进入 build-rewrite-plan。"
