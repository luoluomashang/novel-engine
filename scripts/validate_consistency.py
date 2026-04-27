from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from scripts.common import get_project_root, published_effective_views_root, read_json, read_json_if_exists, read_text, write_json


def validate_consistency(
    project_id: str,
    chapter_id: str = "ch001",
    text_file: str | None = None,
) -> dict[str, Any]:
    project_root = get_project_root(project_id)
    text_path = Path(text_file) if text_file else project_root / f"chapters/{chapter_id}/draft.md"
    text = read_text(text_path).strip()
    relations = _effective_relationships(project_root)

    issues = []
    explicit_days = sorted(set(re.findall(r"第(\d+)天", text)))
    if len(explicit_days) > 1:
        issues.append(
            {
                "type": "timeline_conflict",
                "message": f"文本同时出现多个明确日期：{', '.join(explicit_days)}。",
            }
        )
    placeholder_words = ["TODO", "待补充", "此处略", "之后再写"]
    for word in placeholder_words:
        if word in text:
            issues.append({"type": "placeholder", "message": f"文本中仍包含占位词：{word}。"})
    trust_phrases = ["完全信任", "毫无保留", "毫不设防", "把后背交给"]
    negative_markers = ["警惕", "敌意", "试探"]
    for relation in relations:
        pair = relation.get("pair", "")
        names = pair.split("-")
        relation_after = relation.get("after", "")
        if len(names) == 2 and any(marker in relation_after for marker in negative_markers):
            if all(name in text for name in names) and any(phrase in text for phrase in trust_phrases):
                issues.append(
                    {
                        "type": "relationship_conflict",
                        "message": f"当前关系是“{relation_after}”，但正文出现了明显的完全信任表达。",
                    }
                )

    passed = not issues
    result = {
        "chapter_id": chapter_id,
        "passed": passed,
        "issue_count": len(issues),
        "issues": issues,
        "summary": "一致性检查通过。" if passed else f"一致性检查未通过，共发现 {len(issues)} 项问题。",
    }
    write_json(project_root / f"logs/validate_consistency_{chapter_id}.json", result)
    return result


def _effective_relationships(project_root) -> list[dict[str, Any]]:
    effective_root = published_effective_views_root(project_root)
    relationship_view = read_json_if_exists(effective_root / "relationship_view.json", {})
    character_view = read_json_if_exists(effective_root / "character_view.json", {})
    name_map = {
        item.get("character_id", ""): item.get("name", item.get("character_id", "角色"))
        for item in character_view.get("characters", [])
        if isinstance(item, dict)
    }
    normalized: list[dict[str, Any]] = []
    for item in relationship_view.get("relationships", []):
        if not isinstance(item, dict):
            continue
        source_id = item.get("source_id", "")
        target_id = item.get("target_id", "")
        normalized.append(
            {
                "pair": f"{name_map.get(source_id, source_id)}-{name_map.get(target_id, target_id)}",
                "after": item.get("public_state", ""),
            }
        )
    return normalized
