from __future__ import annotations

import re
from collections import Counter
from typing import Any

from scripts.bridge.compiled_pack import compiled_pack_paths
from scripts.common import (
    get_project_root,
    read_json,
    read_json_if_exists,
    read_text,
    sentence_split,
    split_paragraphs,
    top_keywords,
    write_json,
)
from scripts.validate_ai_style import META_RISK_PATTERNS, RISK_PHRASES

PRESSURE_WORDS = ["危险", "压迫", "逼近", "追索", "锁定", "发冷", "失控", "警报"]
INFO_WORDS = ["发现", "确认", "意识到", "看见", "听见", "线索", "迹象", "真相", "答案"]
TRANSITION_WORDS = ["下一瞬", "紧接着", "话音未散", "他念头刚落", "随即", "转眼"]
EMOTION_WORDS = ["发冷", "心跳", "呼吸", "背脊", "冷汗", "发麻", "一沉", "收紧"]
META_PROBLEM_LABELS = {
    "planning_leak": "规划层元话术泄漏",
    "contract_leak": "合同句泄漏",
    "meta_instruction_leak": "指令式元话术泄漏",
    "beat_state_leak": "beat 状态句泄漏",
}


def annotate_chunks(
    project_id: str,
    chapter_id: str = "ch001",
) -> dict[str, Any]:
    project_root = get_project_root(project_id)
    text = read_text(project_root / f"chapters/{chapter_id}/draft.md").strip()
    compiled_permission_path = compiled_pack_paths(project_root, chapter_id)["permission_pack"]
    permission = read_json_if_exists(compiled_permission_path, {})
    if not permission:
        permission = read_json_if_exists(project_root / f"chapters/{chapter_id}/context_permission_source.json", {})
    if not permission:
        permission = read_json(project_root / f"chapters/{chapter_id}/context_permission.json")
    paragraphs = _chunk_text(text)
    normalized_counts = Counter(_normalize_for_compare(item) for item in paragraphs)
    opening_counts = Counter(_opening_signature(item) for item in paragraphs if _opening_signature(item))
    dialogue_counts = Counter(re.findall(r"“([^”]+)”", text))

    chunks = []
    for index, paragraph in enumerate(paragraphs, start=1):
        keywords = _must_keep_keywords(paragraph)
        ai_risk = [phrase for phrase in RISK_PHRASES if phrase in paragraph]
        meta_findings = _meta_leak_findings(paragraph)
        ai_risk.extend(finding["label"] for finding in meta_findings)
        normalized = _normalize_for_compare(paragraph)
        opening = _opening_signature(paragraph)
        repeated_dialogues = [item for item in re.findall(r"“([^”]+)”", paragraph) if dialogue_counts[item] > 1]
        if normalized and normalized_counts[normalized] > 1:
            ai_risk.append("段落重复")
        if opening and opening_counts[opening] > 1:
            ai_risk.append("起手重复")
        if repeated_dialogues:
            ai_risk.append("对白重复")
        rewrite_risk = [
            item
            for item in permission.get("forbidden_topics", [])
            if item and item in paragraph
        ]
        diagnostics = _chunk_diagnostics(paragraph, repeated_dialogues, meta_findings)
        problem_types = _problem_types(
            paragraph=paragraph,
            ai_risk=ai_risk,
            diagnostics=diagnostics,
            source_index=index - 1,
            paragraph_count=len(paragraphs),
            meta_problem_types=[finding["problem_type"] for finding in meta_findings],
        )
        chunks.append(
            {
                "chunk_id": f"{chapter_id}_chunk_{index:02d}",
                "source_index": index - 1,
                "source_text": paragraph,
                "primary_function": _primary_function(paragraph),
                "secondary_function": _secondary_function(paragraph),
                "reader_effect": _reader_effect(paragraph),
                "must_keep": keywords[:2],
                "optional_adjust": _optional_adjust(paragraph),
                "style_strategy": _style_strategy(paragraph),
                "diagnostics": diagnostics,
                "problem_types": problem_types,
                "ai_risk": ai_risk,
                "rewrite_risk": rewrite_risk,
            }
        )
    payload = {"chapter_id": chapter_id, "chunks": chunks}
    write_json(project_root / f"chapters/{chapter_id}/review_annotations.json", payload)
    return {
        "project_id": project_id,
        "chapter_id": chapter_id,
        "chunk_count": len(chunks),
        "summary": f"已完成 chunk 标注：共切分 {len(chunks)} 个片段。",
    }


def _chunk_text(text: str) -> list[str]:
    chunks = []
    for paragraph in split_paragraphs(text):
        if len(paragraph) <= 250:
            chunks.append(paragraph)
            continue
        sentences = sentence_split(paragraph)
        current = ""
        for sentence in sentences:
            if len(current) + len(sentence) > 220 and current:
                chunks.append(current.strip())
                current = sentence
            else:
                current += sentence
        if current.strip():
            chunks.append(current.strip())
    return chunks


def _primary_function(text: str) -> str:
    if "“" in text:
        return "人物交锋"
    if any(word in text for word in ["冲", "按住", "转身", "逼近", "抬手"]):
        return "动作推进"
    return "信息铺垫"


def _secondary_function(text: str) -> list[str]:
    items = []
    if any(word in text for word in ["疑", "试探", "目光"]):
        items.append("关系试探")
    if any(word in text for word in ["异常", "发热", "戒指"]):
        items.append("暗线轻触")
    if not items:
        items.append("节奏推进")
    return items


def _reader_effect(text: str) -> list[str]:
    effects = []
    if any(word in text for word in ["冷汗", "压迫", "危险", "逼近"]):
        effects.append("制造紧张")
    if any(word in text for word in ["试探", "没说破", "目光"]):
        effects.append("提升期待")
    if not effects:
        effects.append("稳住节奏")
    return effects


def _optional_adjust(text: str) -> list[str]:
    adjust = []
    if len(text) > 200:
        adjust.append("可以再压短一点，减少解释。")
    if "“" not in text:
        adjust.append("可以补一点对话，让冲突更直接。")
    opening = _opening_signature(text)
    if opening:
        adjust.append("必要时重写首句，避免重复起手。")
    return adjust


def _style_strategy(text: str) -> list[str]:
    strategy = ["压低解释", "动作代替心理"]
    if "“" in text:
        strategy.append("用对话顶出试探感")
    return strategy


def _chunk_diagnostics(text: str, repeated_dialogues: list[str], meta_findings: list[dict[str, str]]) -> dict[str, float | str | list[str]]:
    length = max(len(text), 1)
    dialogue_ratio = min(text.count("“") / 2, 1)
    pressure_hits = sum(text.count(word) for word in PRESSURE_WORDS)
    info_hits = sum(text.count(word) for word in INFO_WORDS)
    emotion_hits = sum(text.count(word) for word in EMOTION_WORDS)
    explanation_hits = sum(text.count(phrase) for phrase in RISK_PHRASES)
    transition_present = any(word in text for word in TRANSITION_WORDS)
    repetition_penalty = 0.2 if repeated_dialogues else 0.0
    meta_penalty = min(len(meta_findings) * 0.34, 1.0)
    return {
        "pressure_score": round(min(1.0, pressure_hits / 3), 2),
        "dialogue_effectiveness": round(max(0.0, dialogue_ratio - repetition_penalty), 2),
        "information_density": round(min(1.0, info_hits / 3), 2),
        "pacing_efficiency": round(min(1.0, (pressure_hits + info_hits + (1 if transition_present else 0)) / 5), 2),
        "exposition_heaviness": round(min(1.0, (explanation_hits + (1 if "“" not in text and len(text) > 160 else 0)) / 3), 2),
        "emotion_presence": round(min(1.0, emotion_hits / 3), 2),
        "meta_leak_score": round(meta_penalty, 2),
        "meta_leak_types": [finding["problem_type"] for finding in meta_findings],
        "transition_present": "yes" if transition_present else "no",
    }


def _problem_types(
    paragraph: str,
    ai_risk: list[str],
    diagnostics: dict[str, float | str | list[str]],
    source_index: int,
    paragraph_count: int,
    meta_problem_types: list[str],
) -> list[str]:
    problems: list[str] = list(dict.fromkeys(meta_problem_types))
    long_plain_paragraph = len(paragraph) > 220 and "“" not in paragraph
    if any("起手重复" in item for item in ai_risk):
        problems.append("repeated_opening")
    if any("对白重复" in item for item in ai_risk):
        problems.append("dialogue_same_voice")
    if any(risk in paragraph for risk in RISK_PHRASES) or diagnostics["exposition_heaviness"] >= 0.67:
        problems.append("over_summary")
    if long_plain_paragraph or (diagnostics["exposition_heaviness"] >= 0.67 and diagnostics["dialogue_effectiveness"] == 0):
        problems.append("flat_exposition")
    if (
        diagnostics["emotion_presence"] < 0.34
        and diagnostics["pressure_score"] >= 0.67
        and diagnostics["dialogue_effectiveness"] == 0
        and len(paragraph) >= 80
    ):
        problems.append("blunt_emotion")
    if (
        source_index > 0
        and diagnostics["transition_present"] == "no"
        and "“" not in paragraph
        and len(paragraph) < 140
        and diagnostics["pacing_efficiency"] < 0.45
    ):
        problems.append("weak_transition")
    if source_index == paragraph_count - 1 and diagnostics["pressure_score"] < 0.34:
        problems.append("missing_hook")
    return list(dict.fromkeys(problems))


def _meta_leak_findings(text: str) -> list[dict[str, str]]:
    findings: list[dict[str, str]] = []
    for pattern, issue_type, _message in META_RISK_PATTERNS:
        if pattern.search(text):
            problem_type = _meta_problem_type(issue_type, text)
            findings.append(
                {
                    "issue_type": issue_type,
                    "problem_type": problem_type,
                    "label": META_PROBLEM_LABELS[problem_type],
                }
            )
    if any(
        pattern.search(text)
        for pattern in [
            re.compile(r"场面停在"),
            re.compile(r"从.+?推进到.+?"),
            re.compile(r"保持高压观察关系|不提前进入和解或信任"),
        ]
    ):
        findings.append(
            {
                "issue_type": "beat_state_leak",
                "problem_type": "beat_state_leak",
                "label": META_PROBLEM_LABELS["beat_state_leak"],
            }
        )
    return list({(item["issue_type"], item["problem_type"]): item for item in findings}.values())


def _meta_problem_type(issue_type: str, text: str) -> str:
    if issue_type == "scene_contract_exit":
        return "contract_leak"
    if issue_type == "instructional_meta" or "下一章必须立刻应对" in text:
        return "meta_instruction_leak"
    if issue_type == "writer_card_leak":
        return "beat_state_leak"
    if issue_type == "role_placeholder":
        return "planning_leak"
    if issue_type in {"planning_label", "english_planning_label", "planning_jargon"}:
        return "planning_leak"
    return "planning_leak"


def _must_keep_keywords(text: str) -> list[str]:
    cleaned = text
    for pattern, _issue_type, _message in META_RISK_PATTERNS:
        cleaned = pattern.sub(" ", cleaned)
    cleaned = re.sub(r"场面停在|立钩|立规则|给反压", " ", cleaned)
    keywords = []
    for item in top_keywords(cleaned, limit=6):
        token = str(item).strip()
        if len(token) <= 1:
            continue
        if token in {"本章", "完成", "根据上下文", "下一章", "立钩", "立规则", "给反压"}:
            continue
        if any(pattern.search(token) for pattern, _issue_type, _message in META_RISK_PATTERNS):
            continue
        keywords.append(token)
    return keywords or top_keywords(cleaned, limit=2)


def _normalize_for_compare(text: str) -> str:
    return re.sub(r"[\s，。！？、；：“”‘’\-]", "", text)


def _opening_signature(text: str) -> str:
    compact = re.sub(r"\s+", "", text)
    return compact[:18]
