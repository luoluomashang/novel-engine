from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from scripts.bridge.compiled_pack import compiled_pack_paths
from scripts.common import get_project_root, published_effective_views_root, read_json, read_json_if_exists, read_text, write_json


def validate_spoiler(
    project_id: str,
    chapter_id: str = "ch001",
    text_file: str | None = None,
) -> dict[str, Any]:
    project_root = get_project_root(project_id)
    text_path = Path(text_file) if text_file else project_root / f"chapters/{chapter_id}/draft.md"
    text = read_text(text_path).strip()

    permission_pack = read_json_if_exists(compiled_pack_paths(project_root, chapter_id)["permission_pack"], {})
    if not permission_pack:
        permission_pack = read_json_if_exists(project_root / "compiled/current_permission_pack.json", {})
    if not permission_pack:
        permission_pack = read_json_if_exists(project_root / f"chapters/{chapter_id}/context_permission_source.json", {})
    if not permission_pack:
        permission_pack = read_json(project_root / f"chapters/{chapter_id}/context_permission.json")

    effective_root = published_effective_views_root(project_root)
    thread_view = read_json_if_exists(effective_root / "thread_view.json", {})
    character_view = read_json_if_exists(effective_root / "character_view.json", {})
    foreshadows = thread_view.get("foreshadows", [])
    hidden_characters = [
        {
            "hidden_truth": item.get("hidden_profile", {}).get("truth", ""),
        }
        for item in character_view.get("characters", [])
        if isinstance(item, dict)
    ]

    issues = []
    for permission in permission_pack.get("thread_permissions", []):
        for item in permission.get("cannot_reveal", []):
            if item and _likely_revealed(item, text):
                issues.append(
                    {
                        "type": "cannot_reveal",
                        "message": f"正文直接写出了禁止揭示内容：{item}。",
                    }
                )
    for topic in permission_pack.get("forbidden_topics", []):
        if topic and _likely_revealed(topic, text):
            issues.append(
                {
                    "type": "forbidden_topic",
                    "message": f"正文触碰了本章禁止展开的话题：{topic}。",
                }
            )
    for item in permission_pack.get("character_knowledge_limits", []):
        character = item.get("character", "")
        for hidden in item.get("cannot_know", []):
            if hidden and character in text and _likely_revealed(hidden, text) and any(word in text for word in ["知道", "明白", "看穿"]):
                issues.append(
                    {
                        "type": "knowledge_leak",
                        "message": f"{character}在正文中越权知道了不应知道的信息。",
                    }
                )
    for foreshadow in foreshadows:
        hidden_truth = foreshadow.get("hidden_truth")
        if hidden_truth and not foreshadow.get("touchable_in_current_chapter", False) and _likely_revealed(hidden_truth, text):
            issues.append(
                {
                    "type": "foreshadow_leak",
                    "message": f"正文提前揭示了伏笔真相：{hidden_truth}。",
                }
            )
    for item in hidden_characters:
        hidden_truth = item.get("hidden_truth")
        if hidden_truth and _likely_revealed(hidden_truth, text):
            issues.append(
                {
                    "type": "character_hidden_leak",
                    "message": f"正文暴露了隐藏人物信息：{hidden_truth}。",
                }
            )

    passed = not issues
    result = {
        "chapter_id": chapter_id,
        "passed": passed,
        "issue_count": len(issues),
        "issues": issues,
        "summary": "剧透权限检查通过。" if passed else f"剧透权限检查未通过，共发现 {len(issues)} 项问题。",
    }
    write_json(project_root / f"logs/validate_spoiler_{chapter_id}.json", result)
    return result


def _likely_revealed(secret: str, text: str) -> bool:
    if secret in text:
        return True
    parts = _extract_secret_parts(secret)
    if not parts:
        return False
    hits = [part for part in parts if part in text]
    if any(len(part) >= 4 for part in hits):
        return True
    return len(hits) >= 2 and len(parts) >= 2


def _extract_secret_parts(secret: str) -> list[str]:
    cleaned = re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]", "", secret)
    for connector in ["并非", "而是", "存在", "来自", "有关", "以及", "由于", "因为", "所以", "与", "和", "被", "的", "了"]:
        cleaned = cleaned.replace(connector, " ")
    parts = []
    for part in re.split(r"\s+", cleaned):
        part = part.strip()
        if len(part) < 2:
            continue
        if part in {"主角", "角色", "事件", "系统", "异常物", "异常"}:
            continue
        parts.append(part)
    return list(dict.fromkeys(parts))
