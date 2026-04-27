from __future__ import annotations

from typing import Any

from scripts.common import get_project_root, read_text, split_paragraphs, write_text

TRANSITIONS = [
    "他念头刚落，",
    "下一瞬，",
    "话音未散，",
    "紧跟着那点异样又往前顶了一寸，",
    "走廊里的冷意先一步压了下来，",
    "视线还没收回，",
    "脚边那一下轻响落地时，",
    "他还没来得及把呼吸压稳，",
]


def fix_local_continuity(
    project_id: str,
    chapter_id: str = "ch001",
    paragraph_indices: list[int] | None = None,
) -> dict[str, Any]:
    project_root = get_project_root(project_id)
    draft_path = project_root / f"chapters/{chapter_id}/draft.md"
    paragraphs = split_paragraphs(read_text(draft_path))
    changed = 0
    targets = set(paragraph_indices) if paragraph_indices is not None else set(range(len(paragraphs)))

    for index in range(1, len(paragraphs)):
        if index not in targets:
            continue
        paragraph = paragraphs[index]
        if paragraph.startswith("“") or any(paragraph.startswith(prefix) for prefix in TRANSITIONS):
            continue
        used_signatures = {
            _opening_signature(item)
            for paragraph_index, item in enumerate(paragraphs)
            if paragraph_index != index and item.strip()
        }
        paragraphs[index] = _apply_unique_transition(paragraph, used_signatures, index)
        changed += 1

    write_text(draft_path, "\n\n".join(paragraphs) + "\n")
    return {
        "project_id": project_id,
        "chapter_id": chapter_id,
        "summary": f"已完成局部连续性修补：共处理 {changed} 个段落。",
    }


def _apply_unique_transition(paragraph: str, used_signatures: set[str], index: int) -> str:
    for offset in range(len(TRANSITIONS)):
        transition = TRANSITIONS[(index - 1 + offset) % len(TRANSITIONS)]
        candidate = transition + paragraph
        if _opening_signature(candidate) not in used_signatures:
            return candidate
    return TRANSITIONS[(index - 1) % len(TRANSITIONS)] + paragraph


def _opening_signature(text: str) -> str:
    compact = "".join(text.split())
    return compact[:18]
