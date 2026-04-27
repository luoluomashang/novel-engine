from __future__ import annotations

from typing import Any

from scripts.common import V2_SCHEMA_VERSION


def build_view_change_evidence(
    *,
    chapter_id: str,
    final_text: str,
    delta: dict[str, Any],
) -> dict[str, Any]:
    evidence: list[dict[str, Any]] = []
    for item in delta.get("relationship_changes", []):
        evidence.append(
            {
                "evidence_id": f"{chapter_id}:relationship:{item.get('source_id', 'unknown')}:{item.get('target_id', 'unknown')}",
                "target_view": "relationship_view",
                "field": "relationships.public_state",
                "reason": item.get("reason", "关系变化已在正文落地。"),
                "before": item.get("before", ""),
                "after": item.get("after", ""),
                "anchor_excerpt": _anchor_excerpt(final_text, item.get("after", "")),
            }
        )
    for item in delta.get("world_rule_updates", []):
        evidence.append(
            {
                "evidence_id": f"{chapter_id}:world-rule:{_stable_fragment(item.get('rule', 'rule'))}",
                "target_view": "world_view",
                "field": "entries.content",
                "reason": item.get("impact", "新的公开世界规则已在正文出现。"),
                "before": "",
                "after": item.get("rule", ""),
                "anchor_excerpt": _anchor_excerpt(final_text, item.get("rule", "")),
            }
        )
    for item in delta.get("character_state_updates", []):
        evidence.append(
            {
                "evidence_id": f"{chapter_id}:character:{item.get('character_id', 'unknown')}",
                "target_view": "character_view",
                "field": "characters.public_profile.state",
                "reason": "本章结束时人物公开状态发生变化。",
                "before": item.get("before", ""),
                "after": item.get("public_state", ""),
                "anchor_excerpt": _anchor_excerpt(final_text, item.get("public_state", "")),
            }
        )
    for item in delta.get("new_hooks", []):
        evidence.append(
            {
                "evidence_id": f"{chapter_id}:hook:new:{item.get('id', 'unknown')}",
                "target_view": "thread_view",
                "field": "open_hooks",
                "reason": "本章新增开放钩子。",
                "before": "",
                "after": item.get("content", ""),
                "anchor_excerpt": _anchor_excerpt(final_text, item.get("content", "")),
            }
        )
    for hook_id in delta.get("resolved_hooks", []):
        evidence.append(
            {
                "evidence_id": f"{chapter_id}:hook:resolved:{hook_id}",
                "target_view": "thread_view",
                "field": "open_hooks.status",
                "reason": "本章已兑现或关闭一个既有开放钩子。",
                "before": hook_id,
                "after": "resolved",
                "anchor_excerpt": _anchor_excerpt(final_text, hook_id),
            }
        )
    return {
        "schema_version": V2_SCHEMA_VERSION,
        "chapter_id": chapter_id,
        "evidence": evidence,
        "status": "ready" if evidence else "empty",
        "summary_zh": "本章视图变更依据已生成。" if evidence else "当前未识别到可应用的视图变更依据。",
    }


def _anchor_excerpt(text: str, keyword: str) -> str:
    cleaned = str(keyword or "").strip()
    if not cleaned:
        return text[:80]
    index = text.find(cleaned)
    if index < 0:
        return text[:80]
    start = max(0, index - 24)
    end = min(len(text), index + len(cleaned) + 24)
    return text[start:end].strip()


def _stable_fragment(text: str) -> str:
    cleaned = "".join(char for char in str(text or "") if char.isalnum())
    return cleaned[:20] or "value"