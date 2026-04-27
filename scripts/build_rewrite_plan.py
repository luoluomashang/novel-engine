from __future__ import annotations

from typing import Any

from scripts.common import get_project_root, read_json, write_json

PROBLEM_TYPE_TO_TASK = {
    "planning_leak": {
        "task_type": "planning_leak",
        "instruction": "删掉规划层术语，把句子改写成现场动作、关系变化或可见危险。",
        "priority": 5,
    },
    "contract_leak": {
        "task_type": "contract_leak",
        "instruction": "删掉合同出口句或 beat 描述，改成真正发生在人物眼前的后果。",
        "priority": 5,
    },
    "meta_instruction_leak": {
        "task_type": "meta_instruction_leak",
        "instruction": "去掉说明式提示语，不要保留‘根据上下文/下一章必须’这类句子。",
        "priority": 5,
    },
    "beat_state_leak": {
        "task_type": "beat_state_leak",
        "instruction": "把 beat 状态句改写成人物能感到的关系变化或局势结果。",
        "priority": 4,
    },
    "repeated_opening": {
        "task_type": "repeated_opening",
        "instruction": "重写首句结构，避免沿用同一压迫起手。",
        "priority": 3,
    },
    "flat_exposition": {
        "task_type": "flat_exposition",
        "instruction": "删解释句，换成动作、对话或可见代价。",
        "priority": 3,
    },
    "weak_transition": {
        "task_type": "weak_transition",
        "instruction": "补一层承接上段结果的过渡动作，不要生硬跳段。",
        "priority": 2,
    },
    "blunt_emotion": {
        "task_type": "blunt_emotion",
        "instruction": "把直说情绪改成身体反应或微动作。",
        "priority": 2,
    },
    "missing_hook": {
        "task_type": "missing_hook",
        "instruction": "把结尾改成更具体的未解危机或追更问题。",
        "priority": 4,
    },
    "dialogue_same_voice": {
        "task_type": "dialogue_same_voice",
        "instruction": "换一轮对白内容和声口，不要复用同一句试探。",
        "priority": 4,
    },
    "over_summary": {
        "task_type": "over_summary",
        "instruction": "删总结腔，改成现场动作或对话推进。",
        "priority": 3,
    },
}
MAX_AUTO_TASKS = 12
BLOCKING_LEAK_PROBLEM_TYPES = {"planning_leak", "contract_leak", "meta_instruction_leak", "beat_state_leak"}


def build_rewrite_plan(
    project_id: str,
    chapter_id: str = "ch001",
    mode: str = "auto",
    chunk_id: str | None = None,
    action: str = "rewrite",
    instruction: str | None = None,
) -> dict[str, Any]:
    project_root = get_project_root(project_id)
    annotations = read_json(project_root / f"chapters/{chapter_id}/review_annotations.json").get("chunks", [])
    tasks = []
    if mode == "manual":
        if not chunk_id:
            raise ValueError("manual 模式必须提供 --chunk-id。")
        target = next((item for item in annotations if item.get("chunk_id") == chunk_id), None)
        if not target:
            raise ValueError(f"未找到 chunk_id: {chunk_id}")
        tasks.append(_task_from_chunk(target, action, instruction or "压低解释，保留原有冲突。", "manual_rewrite", "manual"))
    else:
        for item in annotations:
            chunk_tasks = _tasks_from_chunk(item)
            tasks.extend(chunk_tasks)
        if not tasks and annotations:
            target = annotations[min(len(annotations) - 1, 1)]
            tasks.append(_task_from_chunk(target, "tune", "微调句式，保留现有情绪推力。", "tune", "fallback"))

    tasks = _dedupe_tasks(tasks)

    payload = {"chapter_id": chapter_id, "tasks": tasks}
    write_json(project_root / f"chapters/{chapter_id}/rewrite_plan.json", payload)
    return {
        "project_id": project_id,
        "chapter_id": chapter_id,
        "task_count": len(tasks),
        "summary": f"已生成 rewrite plan：共 {len(tasks)} 个任务。",
    }


def _task_from_chunk(
    chunk: dict[str, Any],
    action: str,
    instruction: str,
    task_type: str,
    source_problem_type: str,
) -> dict[str, Any]:
    return {
        "chunk_id": chunk["chunk_id"],
        "action": action,
        "task_type": task_type,
        "source_problem_type": source_problem_type,
        "source_index": chunk.get("source_index", -1),
        "instruction": instruction,
        "must_keep": chunk.get("must_keep", []),
        "problem_evidence": {
            "problem_types": chunk.get("problem_types", []),
            "diagnostics": chunk.get("diagnostics", {}),
            "ai_risk": chunk.get("ai_risk", []),
        },
        "priority": PROBLEM_TYPE_TO_TASK.get(source_problem_type, {}).get("priority", 1),
        "neighbour_fix": True,
    }


def _instruction_from_chunk(chunk: dict[str, Any]) -> str:
    instructions = []
    ai_risk = chunk.get("ai_risk") or []
    problem_types = set(chunk.get("problem_types", []))
    if problem_types & {"planning_leak", "contract_leak", "meta_instruction_leak", "beat_state_leak"}:
        instructions.append("把规划/合同层语言改成角色动作、关系张力和危险落点。")
    if any("段落重复" in item for item in ai_risk):
        instructions.append("换一个信息落点和结果句，避免整段复述。")
    if any("起手重复" in item for item in ai_risk):
        instructions.append("重写首句结构，不要沿用同一开头动作。")
    if any("对白重复" in item for item in ai_risk):
        instructions.append("换一轮对白内容，不要复用同一句试探。")
    if any("泄漏" in item for item in ai_risk):
        instructions.append("删掉元话术，不要把规划提示或合同描述直接写进正文。")
    if ai_risk:
        instructions.append("删掉总结腔，改成动作或对话推进。")
    if chunk.get("rewrite_risk"):
        instructions.append("避免触碰禁止话题，不提前说破暗线。")
    if chunk.get("optional_adjust"):
        instructions.append(chunk["optional_adjust"][0])
    if not instructions:
        instructions.append("保持原意，略微压短句子。")
    return "".join(instructions)


def _tasks_from_chunk(chunk: dict[str, Any]) -> list[dict[str, Any]]:
    tasks: list[dict[str, Any]] = []
    for problem_type in chunk.get("problem_types", []):
        mapping = PROBLEM_TYPE_TO_TASK.get(problem_type)
        if not mapping:
            continue
        instruction = mapping["instruction"] + _instruction_from_chunk(chunk)
        tasks.append(
            _task_from_chunk(
                chunk,
                action="rewrite",
                instruction=instruction,
                task_type=mapping["task_type"],
                source_problem_type=problem_type,
            )
        )

    if not tasks and (chunk.get("ai_risk") or chunk.get("rewrite_risk")):
        tasks.append(
            _task_from_chunk(
                chunk,
                action="rewrite",
                instruction=_instruction_from_chunk(chunk),
                task_type="rewrite",
                source_problem_type="generic_risk",
            )
        )
    return tasks[:1]


def _dedupe_tasks(tasks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    deduped: list[dict[str, Any]] = []
    seen_chunks: set[str] = set()
    non_blocking_count = 0
    sorted_tasks = sorted(
        tasks,
        key=lambda item: (-int(item.get("priority", 0)), int(item.get("source_index", -1))),
    )
    for task in sorted_tasks:
        chunk_id = task.get("chunk_id", "")
        if chunk_id in seen_chunks:
            continue
        seen_chunks.add(chunk_id)
        deduped.append(task)
        if task.get("source_problem_type") not in BLOCKING_LEAK_PROBLEM_TYPES:
            non_blocking_count += 1
        if non_blocking_count >= MAX_AUTO_TASKS:
            break
    return deduped
