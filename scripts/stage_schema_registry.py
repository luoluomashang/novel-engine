from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable


Validator = Callable[[Any], list[str]]


@dataclass(frozen=True)
class FieldContract:
    path: str
    type_name: str


@dataclass(frozen=True)
class FileContract:
    label: str
    path_template: str
    required_fields: tuple[FieldContract, ...]
    optional_fields: tuple[FieldContract, ...] = ()
    sources: tuple[str, ...] = ()
    consumers: tuple[str, ...] = ()
    constraints: tuple[str, ...] = ()
    example: Any = None
    custom_validator: Validator | None = None


@dataclass(frozen=True)
class SchemaContract:
    schema_id: str
    summary: str
    files: tuple[FileContract, ...]


def stage_schema_contracts(chapter_id: str = "ch001") -> tuple[SchemaContract, ...]:
    return (
        SchemaContract(
            schema_id="canon/story_core.json",
            summary="当前运行路径使用 canon/story_promise.json 承载故事核心承诺。",
            files=(
                FileContract(
                    label="story_core",
                    path_template="canon/story_promise.json",
                    required_fields=(
                        FieldContract("title_working", "str"),
                        FieldContract("genre", "str"),
                        FieldContract("platform_target", "str"),
                        FieldContract("one_line_hook", "str"),
                        FieldContract("main_drive", "str"),
                        FieldContract("platform_promise", "dict"),
                        FieldContract("reader_payoff_cycle", "dict"),
                        FieldContract("long_arc_mystery", "dict"),
                        FieldContract("power_growth_track", "dict"),
                        FieldContract("relationship_mainline", "dict"),
                        FieldContract("world_rule_pressure", "dict"),
                        FieldContract("consumer_routes", "dict"),
                    ),
                    optional_fields=(
                        FieldContract("reader_emotion_target", "list"),
                        FieldContract("forbidden_drift", "list"),
                        FieldContract("summary_zh", "str"),
                    ),
                    sources=("scripts/story_room.py", "scripts/bootstrap_project.py"),
                    consumers=("scripts/chapter_room.py", "scripts/scene_room.py", "scripts/compile_context.py"),
                    constraints=(
                        "必须显式写出长期承诺字段与 consumer_routes。",
                        "consumer_routes.chapter_room / scene_room 不允许为空。",
                        "禁止把 hidden canon 混入 story_core。",
                    ),
                    example={
                        "title_working": "灰境回声",
                        "platform_promise": {"target": "番茄男频"},
                        "consumer_routes": {"chapter_room": ["platform_promise"], "scene_room": ["world_rule_pressure"]},
                    },
                    custom_validator=_validate_story_core,
                ),
            ),
        ),
        SchemaContract(
            schema_id="canon/characters.json",
            summary="当前运行路径拆分为公开层与隐藏层：character_public.json + character_hidden.json。",
            files=(
                FileContract(
                    label="character_public",
                    path_template="canon/character_public.json",
                    required_fields=(
                        FieldContract("characters", "list"),
                    ),
                    optional_fields=(
                        FieldContract("summary_zh", "str"),
                    ),
                    sources=("scripts/story_room.py", "scripts/update_canon.py"),
                    consumers=("scripts/scene_room.py", "scripts/retrieve_assets.py", "scripts/finalize_chapter.py"),
                    constraints=(
                        "每个公开角色都必须包含 id / name / role。",
                        "public_state 允许由 chapter_delta 回写补充。",
                    ),
                    example={"characters": [{"id": "char_protagonist", "name": "待定主角", "role": "主角"}]},
                    custom_validator=_validate_character_public,
                ),
                FileContract(
                    label="character_hidden",
                    path_template="canon/character_hidden.json",
                    required_fields=(
                        FieldContract("characters", "list"),
                    ),
                    optional_fields=(
                        FieldContract("summary_zh", "str"),
                    ),
                    sources=("scripts/story_room.py",),
                    consumers=("scripts/scene_room.py", "scripts/validate_spoiler.py"),
                    constraints=(
                        "隐藏层至少保留 id 与 hidden_truth。",
                        "禁止在公开层复制 hidden_truth。",
                    ),
                    example={"characters": [{"id": "char_protagonist", "hidden_truth": "异常主动识别主角。"}]},
                    custom_validator=_validate_character_hidden,
                ),
            ),
        ),
        SchemaContract(
            schema_id="chapters/chXXX/chapter_goal.json",
            summary="章节合同层，负责单章任务、关系推进和读者钩子目标。",
            files=(
                FileContract(
                    label="chapter_goal",
                    path_template="chapters/{chapter_id}/chapter_goal.json",
                    required_fields=(
                        FieldContract("chapter_id", "str"),
                        FieldContract("chapter_function", "str"),
                        FieldContract("plot_progress", "dict"),
                        FieldContract("relationship_progress", "dict"),
                        FieldContract("information_release", "dict"),
                        FieldContract("reader_hook_target", "dict"),
                        FieldContract("ending_question", "str"),
                        FieldContract("must_achieve", "list"),
                        FieldContract("forbidden", "list"),
                        FieldContract("target_reader_effect", "list"),
                        FieldContract("story_promise_inputs", "dict"),
                        FieldContract("summary", "str"),
                    ),
                    optional_fields=(
                        FieldContract("chapter_role", "str"),
                        FieldContract("stage_name", "str"),
                    ),
                    sources=("scripts/chapter_room.py",),
                    consumers=("scripts/scene_room.py", "scripts/prompt_trace.py"),
                    constraints=(
                        "plot_progress.chapter_task 与 arc_task 必须并存。",
                        "story_promise_inputs 必须只包含 chapter_room 消费侧字段。",
                    ),
                    example={"chapter_id": chapter_id, "chapter_function": "开篇立钩/立规则/立关系/给反压", "must_achieve": ["让主角在现实压力下被迫行动。"]},
                    custom_validator=_validate_chapter_goal,
                ),
            ),
        ),
        SchemaContract(
            schema_id="chapters/chXXX/chapter_outline.json",
            summary="正式章纲，承接 alignment card 的对齐结果。",
            files=(
                FileContract(
                    label="chapter_outline",
                    path_template="chapters/{chapter_id}/chapter_outline.json",
                    required_fields=(
                        FieldContract("chapter_id", "str"),
                        FieldContract("outline", "list"),
                        FieldContract("contract_validation", "dict"),
                        FieldContract("summary", "str"),
                    ),
                    optional_fields=(
                        FieldContract("stage_name", "str"),
                        FieldContract("arc_reference", "str"),
                    ),
                    sources=("scripts/chapter_room.py",),
                    consumers=("scripts/scene_room.py", "scripts/prompt_trace.py"),
                    constraints=(
                        "outline 每项至少包含 title / goal / conflict / turn / exit_hook。",
                        "contract_validation 不能静默缺失。",
                    ),
                    example={"chapter_id": chapter_id, "outline": [{"scene_id": 1, "title": "压迫起手", "goal": "用现实压力逼主角行动。"}]},
                    custom_validator=_validate_chapter_outline,
                ),
            ),
        ),
        SchemaContract(
            schema_id="chapters/chXXX/scene_beats.json",
            summary="场景合同层，beat 必须能够直接驱动 draft 消费。",
            files=(
                FileContract(
                    label="scene_beats",
                    path_template="chapters/{chapter_id}/scene_beats.json",
                    required_fields=(
                        FieldContract("chapter_id", "str"),
                        FieldContract("beats", "list"),
                        FieldContract("coverage_validation", "dict"),
                        FieldContract("draft_consumption_map", "list"),
                        FieldContract("story_promise_inputs", "dict"),
                        FieldContract("summary", "str"),
                    ),
                    optional_fields=(
                        FieldContract("climax_beat_id", "int"),
                    ),
                    sources=("scripts/scene_room.py",),
                    consumers=("scripts/draft_chapter.py", "scripts/compile_context.py", "scripts/finalize_chapter.py"),
                    constraints=(
                        "每个 beat 都必须包含 goal/conflict/action/info/emotion/hook/exit。",
                        "draft_consumption_map 数量必须与 beats 数量一致。",
                    ),
                    example={"chapter_id": chapter_id, "beats": [{"beat_id": 1, "beat_goal": "用现实压力逼主角行动。", "visible_action": "贴着墙角换向"}]},
                    custom_validator=_validate_scene_beats,
                ),
            ),
        ),
        SchemaContract(
            schema_id="compiled/current_context_pack.json",
            summary="上下文编译结果，必须同时表达来源优先级、停止边界和最小相关集。",
            files=(
                FileContract(
                    label="current_context_pack",
                    path_template="compiled/current_context_pack.json",
                    required_fields=(
                        FieldContract("chapter_id", "str"),
                        FieldContract("context_source_priority", "list"),
                        FieldContract("source_notes", "dict"),
                        FieldContract("retrieval_health", "dict"),
                        FieldContract("retrieval_boundary", "dict"),
                        FieldContract("story_core", "dict"),
                        FieldContract("relevant_characters", "list"),
                        FieldContract("relevant_world_info", "list"),
                        FieldContract("relevant_hooks", "list"),
                        FieldContract("voice_constraints", "dict"),
                        FieldContract("banned_patterns", "dict"),
                        FieldContract("payload_boundary", "dict"),
                    ),
                    optional_fields=(
                        FieldContract("stage_id", "str"),
                        FieldContract("stage_name", "str"),
                        FieldContract("status", "str"),
                        FieldContract("generated_at", "str"),
                        FieldContract("arc_summary", "dict"),
                        FieldContract("recent_summary", "str"),
                    ),
                    sources=("scripts/build_permission_pack.py", "scripts/retrieve_assets.py", "scripts/compile_context.py"),
                    consumers=("scripts/export_prompt_pack.py", "scripts/draft_chapter.py", "scripts/prompt_trace.py"),
                    constraints=(
                        "必须显式写出 context_source_priority 与 stop boundary。",
                        "story_core 只保留当前章正文消费者需要的摘要字段。",
                        "writer-facing pack 不得内联完整 style_dna / prose_constraints。",
                        "payload_boundary 必须说明 writer/audit 分层边界。",
                    ),
                    example={"chapter_id": chapter_id, "context_source_priority": [{"source": "story_core", "priority": 1}], "retrieval_boundary": {"minimal_relevant_set": {"character_limit": 3}}},
                    custom_validator=_validate_context_pack,
                ),
            ),
        ),
        SchemaContract(
            schema_id="compiled/current_permission_pack.json",
            summary="权限包必须把 thread 边界、角色认知边界和禁止话题写死。",
            files=(
                FileContract(
                    label="current_permission_pack",
                    path_template="compiled/current_permission_pack.json",
                    required_fields=(
                        FieldContract("chapter_id", "str"),
                        FieldContract("max_reveal_level", "int"),
                        FieldContract("thread_permissions", "list"),
                        FieldContract("character_knowledge_limits", "list"),
                        FieldContract("forbidden_topics", "list"),
                    ),
                    optional_fields=(
                        FieldContract("stage_id", "str"),
                        FieldContract("stage_name", "str"),
                        FieldContract("status", "str"),
                        FieldContract("generated_at", "str"),
                    ),
                    sources=("scripts/build_permission_pack.py", "scripts/scene_room.py"),
                    consumers=("scripts/compile_context.py", "scripts/review_chapter.py", "scripts/draft_chapter.py"),
                    constraints=(
                        "thread_permissions 必须给出 can_write / can_hint / cannot_reveal。",
                        "角色认知边界不能把 hidden truth 写成可知。",
                    ),
                    example={"chapter_id": chapter_id, "max_reveal_level": 1, "thread_permissions": [{"thread_id": "thread_core_mystery"}]},
                    custom_validator=_validate_permission_pack,
                ),
            ),
        ),
        SchemaContract(
            schema_id="chapters/chXXX/review_annotations.json",
            summary="chunk 标注必须能反向驱动 rewrite plan。",
            files=(
                FileContract(
                    label="review_annotations",
                    path_template="chapters/{chapter_id}/review_annotations.json",
                    required_fields=(
                        FieldContract("chapter_id", "str"),
                        FieldContract("chunks", "list"),
                    ),
                    sources=("scripts/annotate_chunks.py", "scripts/review_chapter.py"),
                    consumers=("scripts/build_rewrite_plan.py", "scripts/rewrite_chunk.py"),
                    constraints=(
                        "每个 chunk 都要保留 must_keep、diagnostics、problem_types。",
                        "problem_types 允许为空，但字段不能缺失。",
                    ),
                    example={"chapter_id": chapter_id, "chunks": [{"chunk_id": "ch001_chunk_01", "problem_types": [], "diagnostics": {"pressure_score": 1.0}}]},
                    custom_validator=_validate_review_annotations,
                ),
            ),
        ),
        SchemaContract(
            schema_id="chapters/chXXX/rewrite_plan.json",
            summary="rewrite plan 必须从审阅问题类型追溯而来。",
            files=(
                FileContract(
                    label="rewrite_plan",
                    path_template="chapters/{chapter_id}/rewrite_plan.json",
                    required_fields=(
                        FieldContract("chapter_id", "str"),
                        FieldContract("tasks", "list"),
                    ),
                    sources=("scripts/build_rewrite_plan.py",),
                    consumers=("scripts/rewrite_chunk.py", "scripts/prompt_trace.py"),
                    constraints=(
                        "每个 task 都必须有 task_type、problem_evidence、priority、must_keep。",
                        "task.chunk_id 必须能在 review_annotations 中找到来源。",
                    ),
                    example={"chapter_id": chapter_id, "tasks": [{"chunk_id": "ch001_chunk_06", "task_type": "repeated_opening", "priority": 3}]},
                    custom_validator=_validate_rewrite_plan,
                ),
            ),
        ),
        SchemaContract(
            schema_id="chapters/chXXX/chapter_delta.json",
            summary="章节 delta 必须能单独恢复本章对 canon/public 层造成的状态变化。",
            files=(
                FileContract(
                    label="chapter_delta",
                    path_template="chapters/{chapter_id}/chapter_delta.json",
                    required_fields=(
                        FieldContract("chapter_id", "str"),
                        FieldContract("new_world_info", "list"),
                        FieldContract("relationship_changes", "list"),
                        FieldContract("resolved_hooks", "list"),
                        FieldContract("new_hooks", "list"),
                        FieldContract("world_rule_updates", "list"),
                        FieldContract("character_state_updates", "list"),
                        FieldContract("summary_for_next_chapter", "str"),
                    ),
                    optional_fields=(
                        FieldContract("relation_changes", "list"),
                    ),
                    sources=("scripts/finalize_chapter.py", "scripts/common.py", "scripts/bootstrap_project.py"),
                    consumers=("scripts/update_canon.py", "scripts/prompt_trace.py"),
                    constraints=(
                        "new_hooks / world_rule_updates / character_state_updates 必须保持富语义结构。",
                        "update_canon 只能依赖 delta 回写公开层。",
                    ),
                    example={"chapter_id": chapter_id, "relationship_changes": [{"pair": "主角-关键配角", "after": "表面缓和，实际更警惕"}], "summary_for_next_chapter": "下一章必须立刻应对。"},
                    custom_validator=_validate_chapter_delta,
                ),
            ),
        ),
    )


def validate_stage_schema_contracts(project_root: Path, chapter_id: str = "ch001") -> dict[str, Any]:
    contracts = stage_schema_contracts(chapter_id)
    contract_results: list[dict[str, Any]] = []
    issues: list[dict[str, Any]] = []
    checks: list[dict[str, Any]] = []
    validated_files: list[str] = []

    for contract in contracts:
        file_results: list[dict[str, Any]] = []
        contract_passed = True
        for file_contract in contract.files:
            relative_path = file_contract.path_template.format(chapter_id=chapter_id)
            file_path = project_root / relative_path
            validated_files.append(relative_path)
            file_issues: list[str] = []
            if not file_path.exists():
                file_issues.append(f"缺少文件：{relative_path}")
            else:
                payload = json.loads(file_path.read_text(encoding="utf-8"))
                file_issues.extend(_validate_fields(payload, file_contract))
                if file_contract.custom_validator:
                    file_issues.extend(file_contract.custom_validator(payload))
            passed = not file_issues
            checks.append(
                {
                    "id": f"schema.{contract.schema_id}.{file_contract.label}",
                    "description": f"{contract.schema_id} -> {relative_path} 满足字段契约",
                    "passed": passed,
                }
            )
            if not passed:
                contract_passed = False
                issues.append(
                    {
                        "type": "schema_contract_gap",
                        "schema_id": contract.schema_id,
                        "file": relative_path,
                        "severity": "high",
                        "details": file_issues,
                    }
                )
            file_results.append({"label": file_contract.label, "path": relative_path, "passed": passed, "issues": file_issues})
        contract_results.append(
            {
                "schema_id": contract.schema_id,
                "summary": contract.summary,
                "passed": contract_passed,
                "files": file_results,
            }
        )

    checks.extend(_cross_file_checks(project_root, chapter_id, issues))
    passed = not issues and all(item["passed"] for item in checks)
    return {
        "passed": passed,
        "schema_count": len(contracts),
        "validated_file_count": len(validated_files),
        "validated_files": validated_files,
        "contracts": contract_results,
        "checks": checks,
        "issues": issues,
    }


def render_stage_schema_contracts_markdown(chapter_id: str = "ch001") -> str:
    lines = [
        "# Novel Engine v1.1.4 阶段产物 Schema 合同",
        "",
        f"- 示例章节：{chapter_id}",
        "- 说明：`canon/story_core.json` 与 `canon/characters.json` 是路线图逻辑名，当前运行路径分别映射到 `canon/story_promise.json` 与 `canon/character_public.json` + `canon/character_hidden.json`。",
        "",
    ]
    for contract in stage_schema_contracts(chapter_id):
        lines.append(f"## {contract.schema_id}")
        lines.append("")
        lines.append(f"- 概述：{contract.summary}")
        for file_contract in contract.files:
            path_text = file_contract.path_template.format(chapter_id=chapter_id)
            lines.append(f"- 当前运行文件：{path_text}")
            lines.append(f"- 来源：{', '.join(file_contract.sources) or '未注明'}")
            lines.append(f"- 消费者：{', '.join(file_contract.consumers) or '未注明'}")
            lines.append("- 必填字段：" + ", ".join(f"{field.path}<{field.type_name}>" for field in file_contract.required_fields))
            if file_contract.optional_fields:
                lines.append("- 可选字段：" + ", ".join(f"{field.path}<{field.type_name}>" for field in file_contract.optional_fields))
            else:
                lines.append("- 可选字段：无")
            lines.append("- 约束：" + "；".join(file_contract.constraints or ("无额外约束",)))
            lines.append("- 示例：")
            lines.append("```json")
            lines.append(json.dumps(file_contract.example, ensure_ascii=False, indent=2))
            lines.append("```")
        lines.append("")
    return "\n".join(lines)


def render_stage_schema_validation_markdown(result: dict[str, Any]) -> str:
    lines = [
        "# Novel Engine v1.1.4 阶段产物 Schema 校验报告",
        "",
        f"- 总体结论：{'通过' if result['passed'] else '未通过'}",
        f"- Schema 数量：{result['schema_count']}",
        f"- 校验文件数：{result['validated_file_count']}",
        "",
        "## 校验项",
    ]
    for item in result["checks"]:
        lines.append(f"- [{'x' if item['passed'] else ' '}] {item['description']}")
    lines.append("")
    lines.append("## 问题")
    if result["issues"]:
        for issue in result["issues"]:
            lines.append(f"- [{issue['severity']}] {issue.get('schema_id', issue.get('type', 'schema'))}: {'；'.join(issue['details'])}")
    else:
        lines.append("- 无额外问题。")
    lines.append("")
    lines.append("## 已校验文件")
    for path in result["validated_files"]:
        lines.append(f"- {path}")
    return "\n".join(lines)


def _validate_fields(payload: Any, file_contract: FileContract) -> list[str]:
    issues: list[str] = []
    for field in file_contract.required_fields:
        found, value = _resolve_field(payload, field.path)
        if not found:
            issues.append(f"缺少必填字段 {field.path}<{field.type_name}>。")
            continue
        if not _type_matches(value, field.type_name):
            issues.append(f"字段 {field.path} 类型错误，期望 {field.type_name}。")
    for field in file_contract.optional_fields:
        found, value = _resolve_field(payload, field.path)
        if found and not _type_matches(value, field.type_name):
            issues.append(f"字段 {field.path} 类型错误，期望 {field.type_name}。")
    return issues


def _resolve_field(payload: Any, path: str) -> tuple[bool, Any]:
    current = payload
    for part in path.split("."):
        if isinstance(current, list):
            if not current:
                return False, None
            current = current[0]
        if not isinstance(current, dict) or part not in current:
            return False, None
        current = current[part]
    return True, current


def _type_matches(value: Any, type_name: str) -> bool:
    type_map = {
        "str": str,
        "int": int,
        "dict": dict,
        "list": list,
        "bool": bool,
    }
    expected = type_map[type_name]
    if expected is int:
        return isinstance(value, int) and not isinstance(value, bool)
    return isinstance(value, expected)


def _cross_file_checks(project_root: Path, chapter_id: str, issues: list[dict[str, Any]]) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []
    outline_path = project_root / f"chapters/{chapter_id}/chapter_outline.json"
    beats_path = project_root / f"chapters/{chapter_id}/scene_beats.json"
    annotations_path = project_root / f"chapters/{chapter_id}/review_annotations.json"
    rewrite_plan_path = project_root / f"chapters/{chapter_id}/rewrite_plan.json"

    if outline_path.exists() and beats_path.exists():
        outline = json.loads(outline_path.read_text(encoding="utf-8"))
        scene_beats = json.loads(beats_path.read_text(encoding="utf-8"))
        outline_count = len(outline.get("outline", []))
        beat_count = len(scene_beats.get("beats", []))
        passed = outline_count > 0 and beat_count >= outline_count
        checks.append(
            {
                "id": "schema.cross.outline_beats_alignment",
                "description": "scene_beats 至少覆盖 chapter_outline 的场景项",
                "passed": passed,
            }
        )
        if not passed:
            issues.append(
                {
                    "type": "outline_beats_mismatch",
                    "schema_id": "chapters/chXXX/scene_beats.json",
                    "file": f"chapters/{chapter_id}/scene_beats.json",
                    "severity": "high",
                    "details": [f"outline 项数={outline_count}，beats 项数={beat_count}，存在覆盖不一致。"],
                }
            )

    if annotations_path.exists() and rewrite_plan_path.exists():
        annotations = json.loads(annotations_path.read_text(encoding="utf-8"))
        rewrite_plan = json.loads(rewrite_plan_path.read_text(encoding="utf-8"))
        chunk_ids = {item.get("chunk_id") for item in annotations.get("chunks", []) if isinstance(item, dict)}
        missing_task_sources = [
            task.get("chunk_id")
            for task in rewrite_plan.get("tasks", [])
            if isinstance(task, dict) and task.get("chunk_id") not in chunk_ids
        ]
        passed = not missing_task_sources
        checks.append(
            {
                "id": "schema.cross.rewrite_plan_sources",
                "description": "rewrite_plan 中的 task 都能回溯到 review_annotations chunk",
                "passed": passed,
            }
        )
        if not passed:
            issues.append(
                {
                    "type": "rewrite_plan_source_gap",
                    "schema_id": "chapters/chXXX/rewrite_plan.json",
                    "file": f"chapters/{chapter_id}/rewrite_plan.json",
                    "severity": "high",
                    "details": [f"以下 task 找不到 annotation 来源：{', '.join(str(item) for item in missing_task_sources)}"],
                }
            )
    return checks


def _validate_story_core(payload: Any) -> list[str]:
    issues: list[str] = []
    consumer_routes = payload.get("consumer_routes", {}) if isinstance(payload, dict) else {}
    if not consumer_routes.get("chapter_room") or not consumer_routes.get("scene_room"):
        issues.append("consumer_routes.chapter_room / scene_room 必须同时存在且非空。")
    platform_promise = payload.get("platform_promise", {}) if isinstance(payload, dict) else {}
    if not platform_promise.get("target"):
        issues.append("platform_promise.target 不能为空。")
    return issues


def _validate_character_public(payload: Any) -> list[str]:
    issues: list[str] = []
    for index, item in enumerate(payload.get("characters", [])):
        for key in ["id", "name", "role"]:
            if not item.get(key):
                issues.append(f"characters[{index}] 缺少 {key}。")
    return issues


def _validate_character_hidden(payload: Any) -> list[str]:
    issues: list[str] = []
    for index, item in enumerate(payload.get("characters", [])):
        for key in ["id", "hidden_truth"]:
            if not item.get(key):
                issues.append(f"hidden_characters[{index}] 缺少 {key}。")
    return issues


def _validate_chapter_goal(payload: Any) -> list[str]:
    issues: list[str] = []
    plot_progress = payload.get("plot_progress", {})
    if not plot_progress.get("chapter_task") or not plot_progress.get("arc_task"):
        issues.append("plot_progress.chapter_task 与 arc_task 必须同时存在。")
    story_inputs = payload.get("story_promise_inputs", {})
    if not story_inputs.get("platform_promise") or not story_inputs.get("long_arc_mystery"):
        issues.append("story_promise_inputs 至少需要包含 platform_promise 与 long_arc_mystery。")
    return issues


def _validate_chapter_outline(payload: Any) -> list[str]:
    issues: list[str] = []
    for index, item in enumerate(payload.get("outline", [])):
        for key in ["scene_id", "title", "goal", "conflict", "turn", "exit_hook"]:
            if key not in item or item.get(key) in {"", None}:
                issues.append(f"outline[{index}] 缺少 {key}。")
    return issues


def _validate_scene_beats(payload: Any) -> list[str]:
    issues: list[str] = []
    beats = payload.get("beats", [])
    for index, item in enumerate(beats):
        for key in [
            "beat_id",
            "beat_type",
            "beat_goal",
            "beat_conflict",
            "visible_action",
            "relationship_shift",
            "information_drop",
            "emotion_curve",
            "micro_hook",
            "exit_state",
        ]:
            if key not in item or _is_missing_value(item.get(key)):
                issues.append(f"beats[{index}] 缺少 {key}。")
    if len(payload.get("draft_consumption_map", [])) != len(beats):
        issues.append("draft_consumption_map 数量必须与 beats 数量一致。")
    return issues


def _validate_context_pack(payload: Any) -> list[str]:
    issues: list[str] = []
    source_notes = payload.get("source_notes", {})
    retrieval_boundary = payload.get("retrieval_boundary", {})
    payload_boundary = payload.get("payload_boundary", {})
    retrieval_health = payload.get("retrieval_health", {})
    voice_constraints = payload.get("voice_constraints", {})
    banned_patterns = payload.get("banned_patterns", {})
    if not source_notes.get("priority_order"):
        issues.append("source_notes.priority_order 不能为空。")
    if not retrieval_boundary.get("minimal_relevant_set"):
        issues.append("retrieval_boundary.minimal_relevant_set 不能为空。")
    if not payload_boundary.get("writer_only_rule"):
        issues.append("payload_boundary.writer_only_rule 不能为空。")
    if not payload_boundary.get("audit_pack_path"):
        issues.append("payload_boundary.audit_pack_path 不能为空。")
    if any(key in voice_constraints for key in ["style_dna", "prose_constraints"]):
        issues.append("voice_constraints 不应内联完整 style_dna / prose_constraints。")
    if any(key in banned_patterns for key in ["style_dna", "prose_constraints"]):
        issues.append("banned_patterns 不应内联完整分析原文。")
    requested_scopes = retrieval_health.get("requested_scopes", {})
    if requested_scopes.get("characters", 0) > 0 and not payload.get("relevant_characters"):
        issues.append("retrieval_health.characters 非空请求时，relevant_characters 不能为空。")
    if requested_scopes.get("world_info", 0) > 0 and not payload.get("relevant_world_info"):
        issues.append("retrieval_health.world_info 非空请求时，relevant_world_info 不能为空。")
    if requested_scopes.get("hooks", 0) > 0 and not payload.get("relevant_hooks"):
        issues.append("retrieval_health.hooks 非空请求时，relevant_hooks 不能为空。")
    if requested_scopes.get("characters", 0) > 0 and requested_scopes.get("world_info", 0) > 0:
        if payload_boundary.get("minimal_relevant_set_complete") is False:
            issues.append("payload_boundary.minimal_relevant_set_complete 为 false。")
    return issues


def _validate_permission_pack(payload: Any) -> list[str]:
    issues: list[str] = []
    for index, item in enumerate(payload.get("thread_permissions", [])):
        for key in ["thread_id", "can_write", "can_hint", "cannot_reveal"]:
            if key not in item:
                issues.append(f"thread_permissions[{index}] 缺少 {key}。")
    for index, item in enumerate(payload.get("character_knowledge_limits", [])):
        for key in ["character", "knows", "cannot_know"]:
            if key not in item:
                issues.append(f"character_knowledge_limits[{index}] 缺少 {key}。")
    return issues


def _validate_review_annotations(payload: Any) -> list[str]:
    issues: list[str] = []
    for index, item in enumerate(payload.get("chunks", [])):
        for key in ["chunk_id", "source_index", "source_text", "must_keep", "diagnostics", "problem_types"]:
            if key not in item:
                issues.append(f"chunks[{index}] 缺少 {key}。")
    return issues


def _validate_rewrite_plan(payload: Any) -> list[str]:
    issues: list[str] = []
    for index, item in enumerate(payload.get("tasks", [])):
        for key in ["chunk_id", "task_type", "source_problem_type", "instruction", "must_keep", "problem_evidence", "priority"]:
            if key not in item:
                issues.append(f"tasks[{index}] 缺少 {key}。")
    return issues


def _validate_chapter_delta(payload: Any) -> list[str]:
    issues: list[str] = []
    for index, item in enumerate(payload.get("new_hooks", [])):
        for key in ["id", "type", "content"]:
            if not item.get(key):
                issues.append(f"new_hooks[{index}] 缺少 {key}。")
    for index, item in enumerate(payload.get("world_rule_updates", [])):
        for key in ["rule", "visibility", "impact"]:
            if not item.get(key):
                issues.append(f"world_rule_updates[{index}] 缺少 {key}。")
    for index, item in enumerate(payload.get("character_state_updates", [])):
        for key in ["character_id", "public_state", "updated_in"]:
            if not item.get(key):
                issues.append(f"character_state_updates[{index}] 缺少 {key}。")
    return issues


def _is_missing_value(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return value == ""
    return False