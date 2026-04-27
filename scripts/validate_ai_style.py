from __future__ import annotations

import re
from collections import Counter
from pathlib import Path
from typing import Any

from scripts.common import get_project_root, read_text, split_paragraphs, write_json

RISK_PHRASES = [
    "总之",
    "可以说",
    "某种意义上",
    "不得不说",
    "也就是说",
    "不难看出",
    "这意味着",
    "与此同时",
]
META_RISK_PATTERNS = [
    (re.compile(r'完成[“"].+?[”"]后[，,、:： ]*场面停在'), "scene_contract_exit", "检测到场景合同出口句式泄漏。"),
    (re.compile(r'本章|本段|下一段|章纲|规划|合同|输出要求', re.IGNORECASE), "planning_label", "检测到规划层标签直接进入正文。"),
    (re.compile(r'beat|scene', re.IGNORECASE), "english_planning_label", "检测到 beat/scene 等规划术语直接进入正文。"),
    (re.compile(r'根据以上设定|根据上下文|按照要求'), "instructional_meta", "检测到说明式元话术。"),
    (re.compile(r'立钩|立规则|给反压|结构探测|节奏探测|风险暴露'), "planning_jargon", "检测到规划层术语直接进入正文。"),
    (re.compile(r'下一章必须立刻应对'), "instructional_meta", "检测到阶段推进式提示语直接进入正文。"),
    (re.compile(r'主角'), "role_placeholder", "检测到角色占位词直接进入正文。"),
    (
        re.compile(
            r'意识到自己已被盯上|必须回避真相，同时避免暴露|双方都没有说破，但警惕更深|真正的追索者已经逼到能看见(?:主角|他|[\u4e00-\u9fff]{1,4})的位置|周围人开始注意到(?:他|主角|[\u4e00-\u9fff]{1,4})|一句看似平淡的话逼近核心问题|敌意已经从暗处伸到明面|更近的危险已经贴到眼前|他不会突然变强，只会更早看见危险和代价|眼前这点默契还托不住更大的危险|异常一冒头，彼此之间那点警惕立刻更实了'
        ),
        "writer_card_leak",
        "检测到 writer scene card 原句或近原句直接进入正文。",
    ),
]


def validate_ai_style(
    project_id: str,
    chapter_id: str = "ch001",
    text_file: str | None = None,
) -> dict[str, Any]:
    project_root = get_project_root(project_id)
    text_path = Path(text_file) if text_file else project_root / f"chapters/{chapter_id}/draft.md"
    text = read_text(text_path).strip()

    issues = []
    for phrase in RISK_PHRASES:
        if phrase in text:
            issues.append({"type": "summary_tone", "message": f"检测到总结腔短语：{phrase}。"})
    paragraphs = split_paragraphs(text)
    long_paragraphs = [item for item in paragraphs if len(item) > 220 and "“" not in item]
    if long_paragraphs:
        issues.append({"type": "over_explaining", "message": "存在过长且缺少对话的说明段，解释腔偏重。"})
    normalized_counts = Counter(_normalize_for_compare(item) for item in paragraphs if item.strip())
    duplicate_count = sum(1 for count in normalized_counts.values() if count > 1)
    if duplicate_count:
        issues.append({"type": "duplicate_paragraph", "message": f"存在 {duplicate_count} 组重复或近重复段落。"})
    opening_counts = Counter(_opening_signature(item) for item in paragraphs if _opening_signature(item))
    repeated_openings = [opening for opening, count in opening_counts.items() if count > 1]
    if repeated_openings:
        issues.append({"type": "reused_opening", "message": f"存在 {len(repeated_openings)} 组重复起手句式。"})
    dialogue_counts = Counter(re.findall(r"“([^”]+)”", text))
    repeated_dialogues = [dialogue for dialogue, count in dialogue_counts.items() if count > 1]
    if repeated_dialogues:
        issues.append({"type": "reused_dialogue", "message": f"存在 {len(repeated_dialogues)} 句重复对白。"})
    for pattern, issue_type, message in META_RISK_PATTERNS:
        matches = pattern.findall(text)
        if matches:
            issues.append({"type": issue_type, "message": message})

    passed = not issues
    result = {
        "chapter_id": chapter_id,
        "passed": passed,
        "issue_count": len(issues),
        "issues": issues,
        "summary": "AI 风格检查通过。" if passed else f"AI 风格检查发现 {len(issues)} 项风险。",
    }
    write_json(project_root / f"logs/validate_ai_style_{chapter_id}.json", result)
    return result


def _normalize_for_compare(text: str) -> str:
    return re.sub(r"[\s，。！？、；：“”‘’\-]", "", text)


def _opening_signature(text: str) -> str:
    compact = re.sub(r"\s+", "", text)
    return compact[:18]
