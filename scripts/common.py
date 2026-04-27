from __future__ import annotations

import hashlib
import json
import os
import re
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from scripts.transactions import active_file_transaction, safe_unlink

ENGINE_ROOT = Path(__file__).resolve().parents[1]
PROJECTS_ROOT = ENGINE_ROOT / "projects"
V2_SCHEMA_VERSION = "2.0.0"
MIN_TRIAL_CHAPTER_CJK = 800
MIN_FULL_CHAPTER_CJK = 2500

STAGE_NAME_MAP = {
    "project_init": "初始化项目",
    "reference_analysis": "拆解参考书",
    "dna_build": "编译创作DNA",
    "story_setup": "故事立项",
    "authoring_setup": "作者工作流设定",
    "chapter_planning": "章节规划",
    "plan_revise": "规划回修",
    "scene_planning": "场景规划",
    "context_compile": "编译上下文",
    "trial_draft": "试写正文",
    "full_draft": "生成正文",
    "chapter_review": "章节审阅",
    "chunk_rewrite": "定向重写",
    "chapter_finalize": "章节定稿",
    "canon_update": "回写真相层",
}

STAGE_ALIASES = {
    "analyze_reference": "reference_analysis",
    "dna_compilation": "dna_build",
    "story_room": "story_setup",
    "chapter_room": "chapter_planning",
    "scene_room": "scene_planning",
    "draft_chapter": "trial_draft",
    "review_chapter": "chapter_review",
    "rewrite_chunk": "chunk_rewrite",
    "finalize_chapter": "chapter_finalize",
    "update_canon": "canon_update",
}

STAGE_SEQUENCE = [
    "project_init",
    "reference_analysis",
    "dna_build",
    "story_setup",
    "authoring_setup",
    "chapter_planning",
    "plan_revise",
    "scene_planning",
    "context_compile",
    "trial_draft",
    "full_draft",
    "chapter_review",
    "chunk_rewrite",
    "chapter_finalize",
    "canon_update",
]

PROJECT_ID_PATTERN = re.compile(r"^[a-zA-Z0-9_-]+$")
TEXT_FILE_SUFFIXES = {".md", ".txt"}
STOPWORDS = {
    "我们",
    "他们",
    "自己",
    "一个",
    "没有",
    "不是",
    "这时",
    "时候",
    "因为",
    "所以",
    "可以",
    "已经",
    "还是",
    "然后",
    "如果",
    "但是",
    "就是",
    "起来",
    "下来",
    "什么",
}

REGRESSION_CONTENT_ENV_VAR = "NOVEL_ENGINE_ALLOW_CONTENT_SCRIPTS"
_REGRESSION_CONTENT_ALLOW_DEPTH = 0


def current_timestamp() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def ensure_regression_content_allowed(project_id: str, command_name: str) -> None:
    if _regression_content_allowed(project_id):
        return
    raise PermissionError(
        f"{command_name} 属于回归内容脚本，默认禁止在真实项目 {project_id} 上直接执行。"
        "请改用 Claude Code/skills 生成正文；如确需执行回归内容脚本，请传 --allow-regression-content，"
        f"或设置环境变量 {REGRESSION_CONTENT_ENV_VAR}=1。"
    )


@contextmanager
def allow_regression_content() -> Iterator[None]:
    global _REGRESSION_CONTENT_ALLOW_DEPTH
    _REGRESSION_CONTENT_ALLOW_DEPTH += 1
    try:
        yield
    finally:
        _REGRESSION_CONTENT_ALLOW_DEPTH = max(0, _REGRESSION_CONTENT_ALLOW_DEPTH - 1)


def _regression_content_allowed(project_id: str) -> bool:
    if _REGRESSION_CONTENT_ALLOW_DEPTH > 0:
        return True
    if os.getenv(REGRESSION_CONTENT_ENV_VAR, "").strip() in {"1", "true", "TRUE", "yes", "YES"}:
        return True
    project_key = project_id.lower()
    if project_key == "acceptance_novel":
        return True
    regression_markers = ("fixture", "probe", "regression", "acceptance", "prompt_trace", "test")
    return project_key.startswith("v") and any(marker in project_key for marker in regression_markers)


def ensure_directory(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def ensure_project_id(project_id: str) -> str:
    if not PROJECT_ID_PATTERN.match(project_id):
        raise ValueError("project_id 只能包含字母、数字、下划线和连字符")
    return project_id


def get_project_root(project_id: str) -> Path:
    return PROJECTS_ROOT / ensure_project_id(project_id)


def source_assets_root(project_root: Path) -> Path:
    return project_root / "source_assets"


def reference_analysis_root(project_root: Path) -> Path:
    return source_assets_root(project_root) / "reference_analysis"


def dna_assets_root(project_root: Path) -> Path:
    return source_assets_root(project_root) / "dna"


def story_setup_root(project_root: Path) -> Path:
    return source_assets_root(project_root) / "story_setup"


def authoring_setup_root(project_root: Path) -> Path:
    return source_assets_root(project_root) / "authoring_setup"


def published_root(project_root: Path) -> Path:
    return project_root / "published"


def published_build_reports_root(project_root: Path) -> Path:
    return published_root(project_root) / "build_reports"


def published_base_views_root(project_root: Path) -> Path:
    return published_root(project_root) / "base_views"


def published_effective_views_root(project_root: Path) -> Path:
    return published_root(project_root) / "effective_views"


def published_compiled_root(project_root: Path) -> Path:
    return published_root(project_root) / "compiled"


def published_compiled_chapters_root(project_root: Path) -> Path:
    return published_compiled_root(project_root) / "chapters"


def published_compiled_chapter_root(project_root: Path, chapter_id: str) -> Path:
    return published_compiled_chapters_root(project_root) / chapter_id


def runtime_facts_root(project_root: Path) -> Path:
    return project_root / "runtime_facts"


def workflow_root(project_root: Path) -> Path:
    return project_root / "workflow"


def workflow_freshness_report_path(project_root: Path) -> Path:
    return workflow_root(project_root) / "freshness_report.json"


def workflow_evidence_completeness_report_path(project_root: Path) -> Path:
    return workflow_root(project_root) / "evidence_completeness_report.json"


def workflow_runtime_conflict_report_path(project_root: Path) -> Path:
    return workflow_root(project_root) / "runtime_conflict_report.json"


def runtime_chapter_deltas_root(project_root: Path) -> Path:
    return runtime_facts_root(project_root) / "chapter_deltas"


def runtime_view_change_evidence_root(project_root: Path) -> Path:
    return runtime_facts_root(project_root) / "view_change_evidence"


def runtime_fact_log_root(project_root: Path) -> Path:
    return runtime_facts_root(project_root) / "runtime_fact_log"


def runtime_apply_reports_root(project_root: Path) -> Path:
    return runtime_facts_root(project_root) / "apply_reports"


def schemas_v2_root() -> Path:
    return ENGINE_ROOT / "schemas" / f"v{V2_SCHEMA_VERSION}"


def relative_project_path(project_root: Path, path: Path) -> str:
    return path.relative_to(project_root).as_posix()


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical_stage_id(stage_id: str) -> str:
    return STAGE_ALIASES.get(stage_id, stage_id)


def canonical_stage_ids(stage_ids: list[str]) -> list[str]:
    normalized: list[str] = []
    for stage_id in stage_ids:
        canonical = canonical_stage_id(stage_id)
        if canonical not in normalized:
            normalized.append(canonical)
    return normalized


def stage_index(stage_id: str) -> int:
    canonical = canonical_stage_id(stage_id)
    try:
        return STAGE_SEQUENCE.index(canonical)
    except ValueError:
        return len(STAGE_SEQUENCE)


def stage_is_after(stage_id: str, reference_stage_id: str) -> bool:
    return stage_index(stage_id) > stage_index(reference_stage_id)


def stage_name(stage_id: str) -> str:
    canonical = canonical_stage_id(stage_id)
    return STAGE_NAME_MAP.get(canonical, canonical)


def write_json(path: Path, data: Any) -> None:
    write_text(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def read_json_if_exists(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    return read_json(path)


def write_text(path: Path, content: str) -> None:
    ensure_directory(path.parent)
    transaction = active_file_transaction()
    if transaction:
        transaction.write_text(path, content)
        return
    path.write_text(content, encoding="utf-8")


def delete_file(path: Path) -> None:
    transaction = active_file_transaction()
    if transaction:
        transaction.delete_file(path)
        return
    if path.exists():
        safe_unlink(path)


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def is_non_empty_text(path: Path) -> bool:
    return path.exists() and bool(path.read_text(encoding="utf-8").strip())


def json_has_values(path: Path, required_keys: list[str]) -> bool:
    if not path.exists():
        return False
    data = read_json(path)
    for key in required_keys:
        value = data.get(key)
        if value is None:
            return False
        if isinstance(value, str) and not value.strip():
            return False
        if isinstance(value, list) and not value:
            return False
    return True


def json_has_keys(path: Path, required_keys: list[str]) -> bool:
    if not path.exists():
        return False
    data = read_json(path)
    return all(key in data for key in required_keys)


def next_chapter_goal_ready(path: Path) -> bool:
    if not path.exists():
        return False
    data = read_json(path)
    must_achieve = data.get("must_achieve", [])
    reader_effect = data.get("target_reader_effect", [])
    return bool(
        str(data.get("chapter_role", "")).strip()
        and isinstance(must_achieve, list)
        and any(str(item).strip() for item in must_achieve)
        and isinstance(reader_effect, list)
        and any(str(item).strip() for item in reader_effect)
    )


def next_chapter_outline_ready(path: Path) -> bool:
    if not path.exists():
        return False
    data = read_json(path)
    outline = data.get("outline", [])
    if not isinstance(outline, list) or not outline:
        return False
    first = outline[0] if isinstance(outline[0], dict) else {}
    return bool(
        str(first.get("title", "")).strip()
        and str(first.get("goal", "")).strip()
        and str(first.get("conflict", "")).strip()
    )


def next_chapter_scene_beats_ready(path: Path) -> bool:
    if not path.exists():
        return False
    data = read_json(path)
    beats = data.get("beats", [])
    if not isinstance(beats, list) or not beats:
        return False
    first = beats[0] if isinstance(beats[0], dict) else {}
    writer_view = first.get("writer_view", {}) if isinstance(first.get("writer_view"), dict) else {}
    objective = writer_view.get("objective") or first.get("goal_hint") or first.get("beat_goal")
    conflict = writer_view.get("conflict_pressure") or first.get("conflict_hint") or first.get("beat_conflict")
    return bool(first.get("beat_id") and str(objective or "").strip() and str(conflict or "").strip())


def next_chapter_skeleton_ready(chapter_dir: Path) -> bool:
    return (
        next_chapter_goal_ready(chapter_dir / "chapter_goal.json")
        and next_chapter_outline_ready(chapter_dir / "chapter_outline.json")
        and next_chapter_scene_beats_ready(chapter_dir / "scene_beats.json")
    )


def directory_has_files(path: Path) -> bool:
    return path.exists() and any(path.iterdir())


def list_text_files(path: Path) -> list[Path]:
    if not path.exists():
        return []
    return sorted(
        [item for item in path.iterdir() if item.is_file() and item.suffix.lower() in TEXT_FILE_SUFFIXES]
    )


def tokenize_text(text: str) -> list[str]:
    tokens = re.findall(r"[\u4e00-\u9fffA-Za-z0-9]{2,}", text)
    return [
        token
        for token in tokens
        if token not in STOPWORDS and not token.isdigit()
    ]


def top_keywords(text: str, limit: int = 8) -> list[str]:
    counter = Counter(tokenize_text(text))
    return [word for word, _ in counter.most_common(limit)]


def count_cjk_characters(text: str) -> int:
    return sum(1 for char in text if "\u4e00" <= char <= "\u9fff")


def split_paragraphs(text: str) -> list[str]:
    parts = [item.strip() for item in re.split(r"\n\s*\n", text) if item.strip()]
    return parts


def sentence_split(text: str) -> list[str]:
    parts = re.split(r"(?<=[。！？!?])", text)
    return [item.strip() for item in parts if item.strip()]


def chapter_root(project_root: Path, chapter_id: str) -> Path:
    return project_root / "chapters" / chapter_id


def next_chapter_id(chapter_id: str) -> str:
    digits = "".join(char for char in chapter_id if char.isdigit())
    number = int(digits or "0") + 1
    return f"ch{number:03d}"


def ensure_chapter_structure(project_root: Path, chapter_id: str) -> None:
    chapter_dir = chapter_root(project_root, chapter_id)
    ensure_directory(chapter_dir)
    json_defaults = {
        "chapter_alignment_card.json": {
            "chapter_id": chapter_id,
            "stage_name": "章节对齐",
            "micro_plot_points": [],
            "confirmation": {
                "status": "pending",
                "required_before_outline": True,
                "confirmed_points": [],
            },
        },
        "chapter_goal.json": {
            "chapter_id": chapter_id,
            "chapter_role": "",
            "must_achieve": [],
            "forbidden": [],
            "target_reader_effect": [],
        },
        "chapter_outline.json": {
            "chapter_id": chapter_id,
            "stage_name": "章节规划",
            "outline": [],
            "summary": "待在章节规划阶段补充。",
        },
        "scene_beats.json": {
            "chapter_id": chapter_id,
            "beats": [],
            "climax_beat_id": None,
        },
        "context_permission.json": {
            "chapter_id": chapter_id,
            "max_reveal_level": 0,
            "thread_permissions": [],
            "character_knowledge_limits": [],
            "forbidden_topics": [],
        },
        "context_query.json": {
            "chapter_id": chapter_id,
            "character_ids": [],
            "thread_ids": [],
            "keyword_queries": [],
        },
        "review_annotations.json": {
            "chapter_id": chapter_id,
            "chunks": [],
        },
        "rewrite_plan.json": {
            "chapter_id": chapter_id,
            "tasks": [],
        },
        "trial_report.json": {
            "chapter_id": chapter_id,
            "mode": "trial",
            "passed": False,
            "structure_breakpoints": [],
            "pacing_breakpoints": [],
            "revision_suggestions": [],
            "revision_route": {
                "next_stage": "plan_revise",
                "recommended_next": [],
            },
        },
        "chapter_delta.json": {
            "chapter_id": chapter_id,
            "new_world_info": [],
            "relation_changes": [],
            "relationship_changes": [],
            "resolved_hooks": [],
            "new_hooks": [],
            "world_rule_updates": [],
            "character_state_updates": [],
            "summary_for_next_chapter": "",
        },
    }
    text_defaults = {
        "trial.md": "",
        "draft.md": "",
        "final.md": "",
    }
    for name, payload in json_defaults.items():
        path = chapter_dir / name
        if not path.exists():
            write_json(path, payload)
    for name, payload in text_defaults.items():
        path = chapter_dir / name
        if not path.exists():
            write_text(path, payload)


def pending_confirmation_path(
    project_root: Path,
    stage_id: str,
    chapter_id: str | None = None,
) -> Path:
    canonical = canonical_stage_id(stage_id)
    suffix = f"_{chapter_id}" if chapter_id else ""
    return project_root / "workflow" / "pending_confirmations" / f"{canonical}{suffix}.json"


def write_pending_confirmation(
    project_root: Path,
    stage_id: str,
    summary: str,
    proposed_files: list[dict[str, Any]],
    chapter_id: str | None = None,
    preview: dict[str, Any] | None = None,
    proposal_id: str | None = None,
    proposal_scope: str = "bundle",
    asset_type: str | None = None,
    asset_ids: list[str] | None = None,
    target_paths: list[str] | None = None,
    lifecycle_transitions: list[dict[str, Any]] | None = None,
    requires_thread_resynthesis: bool = False,
    requires_view_rebuild: bool = False,
    requires_schema_validation: bool = False,
    requires_workflow_update: bool = False,
) -> Path:
    path = pending_confirmation_path(project_root, stage_id, chapter_id)
    normalized_stage_id = canonical_stage_id(stage_id)
    payload = {
        "proposal_id": proposal_id or f"{normalized_stage_id}:{current_timestamp()}",
        "proposal_scope": proposal_scope,
        "asset_type": asset_type or normalized_stage_id,
        "asset_ids": asset_ids or [],
        "target_paths": target_paths
        or [
            str(item.get("path", "")).strip()
            for item in proposed_files
            if str(item.get("path", "")).strip()
        ],
        "lifecycle_transitions": lifecycle_transitions or [],
        "requires_thread_resynthesis": requires_thread_resynthesis,
        "requires_view_rebuild": requires_view_rebuild,
        "requires_schema_validation": requires_schema_validation,
        "requires_workflow_update": requires_workflow_update,
        "stage_id": normalized_stage_id,
        "stage_name": stage_name(stage_id),
        "chapter_id": chapter_id,
        "summary": summary,
        "preview": preview or {},
        "proposed_files": proposed_files,
        "updated_at": current_timestamp(),
    }
    write_json(path, payload)
    return path


def read_pending_confirmation(
    project_root: Path,
    stage_id: str,
    chapter_id: str | None = None,
) -> dict[str, Any] | None:
    path = pending_confirmation_path(project_root, stage_id, chapter_id)
    if not path.exists():
        return None
    return read_json(path)


def clear_pending_confirmation(
    project_root: Path,
    stage_id: str,
    chapter_id: str | None = None,
) -> None:
    path = pending_confirmation_path(project_root, stage_id, chapter_id)
    delete_file(path)


def failed_confirmation_path(project_root: Path) -> Path:
    return workflow_root(project_root) / "last_failed_confirmation.json"


def record_failed_confirmation(
    project_root: Path,
    *,
    stage_id: str,
    error: str,
    chapter_id: str | None = None,
    proposal_payload: dict[str, Any] | None = None,
) -> None:
    payload = proposal_payload or {}
    write_json(
        failed_confirmation_path(project_root),
        {
            "stage_id": canonical_stage_id(stage_id),
            "stage_name": stage_name(stage_id),
            "chapter_id": chapter_id,
            "proposal_id": payload.get("proposal_id", ""),
            "proposal_scope": payload.get("proposal_scope", ""),
            "asset_type": payload.get("asset_type", ""),
            "asset_ids": payload.get("asset_ids", []),
            "error": error,
            "updated_at": current_timestamp(),
        },
    )


def clear_failed_confirmation(project_root: Path) -> None:
    delete_file(failed_confirmation_path(project_root))


def apply_pending_confirmation(
    project_root: Path,
    stage_id: str,
    chapter_id: str | None = None,
) -> dict[str, Any]:
    payload = read_pending_confirmation(project_root, stage_id, chapter_id)
    if not payload:
        suffix = f" / {chapter_id}" if chapter_id else ""
        raise FileNotFoundError(f"未找到待确认提案：{canonical_stage_id(stage_id)}{suffix}")
    for item in payload.get("proposed_files", []):
        target_path = project_root / item["path"]
        if item.get("kind") == "json":
            write_json(target_path, item.get("content", {}))
        elif item.get("kind") == "text":
            write_text(target_path, item.get("content", ""))
        else:
            raise ValueError(f"未知提案文件类型：{item.get('kind')}")
    clear_pending_confirmation(project_root, stage_id, chapter_id)
    return payload


def workflow_pending_confirmation(project_root: Path) -> dict[str, Any]:
    progress = read_json_if_exists(project_root / "workflow" / "progress.json", {})
    stage = read_json_if_exists(project_root / "workflow" / "current_stage.json", {})
    pending = bool(
        stage.get("pending_user_confirmation")
        or progress.get("pending_user_confirmation")
    )
    pending_stage_id = canonical_stage_id(
        str(stage.get("stage_id") or progress.get("current_stage_id") or "")
    )
    context = stage.get("confirmation_context") or progress.get("confirmation_context") or {}
    return {
        "pending": pending,
        "stage_id": pending_stage_id,
        "stage_name": stage_name(pending_stage_id) if pending_stage_id else "",
        "context": context,
    }


def workflow_contract_report(project_root: Path) -> dict[str, Any]:
    progress = read_json_if_exists(project_root / "workflow" / "progress.json", {})
    stage = read_json_if_exists(project_root / "workflow" / "current_stage.json", {})
    issues: list[str] = []

    progress_stage_id = canonical_stage_id(str(progress.get("current_stage_id") or ""))
    current_stage_id = canonical_stage_id(str(stage.get("stage_id") or ""))
    if progress_stage_id != current_stage_id:
        issues.append(
            f"workflow/progress.json.current_stage_id={progress.get('current_stage_id')} 与 workflow/current_stage.json.stage_id={stage.get('stage_id')} 不一致。"
        )
    if progress_stage_id and progress.get("current_stage_name") != stage_name(progress_stage_id):
        issues.append("workflow/progress.json.current_stage_name 与 canonical stage name 不一致。")
    if current_stage_id and stage.get("stage_name") != stage_name(current_stage_id):
        issues.append("workflow/current_stage.json.stage_name 与 canonical stage name 不一致。")

    completed = canonical_stage_ids(progress.get("completed_stages", []))
    if completed != progress.get("completed_stages", []):
        issues.append("workflow/progress.json.completed_stages 含有非 canonical stage id。")

    pending_progress = bool(progress.get("pending_user_confirmation"))
    pending_stage = bool(stage.get("pending_user_confirmation"))
    if pending_progress != pending_stage:
        issues.append("workflow/progress.json 与 workflow/current_stage.json 的 pending_user_confirmation 不一致。")

    return {
        "passed": not issues,
        "current_stage_id": current_stage_id,
        "completed_stages": completed,
        "pending_user_confirmation": pending_stage,
        "issues": issues,
    }


def context_pack_contract_report(project_root: Path, chapter_id: str = "ch001") -> dict[str, Any]:
    retrieval_path = project_root / f"assets/retrieval_index/{chapter_id}_retrieval.json"
    context_pack_path = project_root / "compiled/current_context_pack.json"
    retrieval = read_json_if_exists(retrieval_path, {})
    context_pack = read_json_if_exists(context_pack_path, {})

    retrieval_issues: list[str] = []
    retrieval_warnings: list[str] = []
    compact_issues: list[str] = []

    if not retrieval:
        retrieval_issues.append(f"缺少 retrieval_index: {retrieval_path}")
    if not context_pack:
        compact_issues.append(f"缺少 current_context_pack.json: {context_pack_path}")

    retrieval_health = {}
    requested_scopes: dict[str, int] = {}
    retrieval_status = "missing"
    if isinstance(retrieval, dict):
        retrieval_health = retrieval.get("retrieval_health", {})
        requested_scopes = retrieval_health.get("requested_scopes", {})
        retrieval_status = str(
            retrieval_health.get("status", "")
            or ("ready" if retrieval_health.get("passed", False) else "unknown")
        )
        if retrieval_health and not retrieval_health.get("passed", False):
            health_issues = retrieval_health.get("issues", [])
            if health_issues:
                retrieval_issues.extend(
                    [f"retrieval_health[{retrieval_status}]: {issue}" for issue in health_issues]
                )
            else:
                retrieval_issues.append(f"retrieval_health[{retrieval_status}] 未通过。")
        if requested_scopes.get("characters", 0) > 0 and not retrieval.get("relevant_characters"):
            retrieval_issues.append("character query 非空，但 relevant_characters 为空。")
        if requested_scopes.get("world_info", 0) > 0 and not retrieval.get("relevant_world_info"):
            retrieval_issues.append("world query 非空，但 relevant_world_info 为空。")
        if requested_scopes.get("hooks", 0) > 0 and not retrieval.get("relevant_hooks"):
            retrieval_issues.append("hook/thread query 非空，但 relevant_hooks 为空。")

    payload_boundary = context_pack.get("payload_boundary", {}) if isinstance(context_pack, dict) else {}
    voice_constraints = context_pack.get("voice_constraints", {}) if isinstance(context_pack, dict) else {}
    banned_patterns = context_pack.get("banned_patterns", {}) if isinstance(context_pack, dict) else {}
    if isinstance(context_pack, dict):
        pack_retrieval_health = context_pack.get("retrieval_health", {})
        if isinstance(pack_retrieval_health, dict):
            pack_retrieval_status = str(pack_retrieval_health.get("status", "")).strip()
            if pack_retrieval_status and retrieval_status != "missing" and pack_retrieval_status != retrieval_status:
                compact_issues.append("current_context_pack.retrieval_health.status 与 retrieval_index 不一致。")
            if retrieval_health and pack_retrieval_health.get("passed") != retrieval_health.get("passed"):
                compact_issues.append("current_context_pack.retrieval_health.passed 与 retrieval_index 不一致。")
        if not payload_boundary.get("writer_only_rule"):
            compact_issues.append("current_context_pack.payload_boundary.writer_only_rule 不能为空。")
        audit_pack_path = str(payload_boundary.get("audit_pack_path", "")).strip()
        if not audit_pack_path:
            compact_issues.append("current_context_pack.payload_boundary.audit_pack_path 不能为空。")
        elif not (project_root / audit_pack_path).exists():
            compact_issues.append(f"缺少 audit pack: {audit_pack_path}")
        if context_pack.get("audit_assets"):
            compact_issues.append("writer-facing current_context_pack 不应直接包含 audit_assets。")
        if any(key in voice_constraints for key in ["style_dna", "prose_constraints"]):
            compact_issues.append("writer-facing voice_constraints 不应内联 style_dna / prose_constraints。")
        if any(key in banned_patterns for key in ["style_dna", "prose_constraints"]):
            compact_issues.append("writer-facing banned_patterns 不应内联完整分析原文。")
        if requested_scopes.get("characters", 0) > 0 and requested_scopes.get("world_info", 0) > 0:
            if payload_boundary.get("minimal_relevant_set_complete") is False:
                compact_issues.append("payload_boundary.minimal_relevant_set_complete 为 false。")

    issues = retrieval_issues + compact_issues
    return {
        "passed": not issues,
        "retrieval_complete": not retrieval_issues,
        "writer_pack_compact": not compact_issues,
        "retrieval_issues": retrieval_issues,
        "retrieval_warnings": retrieval_warnings,
        "compact_issues": compact_issues,
        "issues": issues,
        "warnings": retrieval_warnings,
        "requested_scopes": requested_scopes,
        "retrieval_status": retrieval_status,
    }


def update_workflow_stage(
    project_root: Path,
    stage_id: str,
    summary: str,
    recommended_next: list[str],
    *,
    completed_stage_id: str | None = None,
    status: str = "ready",
    pending_user_confirmation: bool = False,
    confirmation_context: dict[str, Any] | None = None,
) -> None:
    canonical_current_stage = canonical_stage_id(stage_id)
    canonical_completed_stage = (
        canonical_stage_id(completed_stage_id) if completed_stage_id else None
    )
    confirmation_payload = confirmation_context or {}
    progress_path = project_root / "workflow/progress.json"
    progress = read_json(progress_path)
    progress["current_stage_id"] = canonical_current_stage
    progress["current_stage_name"] = stage_name(canonical_current_stage)
    completed = canonical_stage_ids(progress.setdefault("completed_stages", []))
    if canonical_completed_stage and canonical_completed_stage not in completed:
        completed.append(canonical_completed_stage)
    progress["completed_stages"] = completed
    progress["pending_user_confirmation"] = pending_user_confirmation
    progress["confirmation_context"] = confirmation_payload
    progress["updated_at"] = current_timestamp()
    write_json(progress_path, progress)

    stage_path = project_root / "workflow/current_stage.json"
    stage = read_json(stage_path)
    stage.update(
        {
            "stage_id": canonical_current_stage,
            "stage_name": stage_name(canonical_current_stage),
            "status": status,
            "summary": summary,
            "recommended_next": recommended_next,
            "pending_user_confirmation": pending_user_confirmation,
            "confirmation_context": confirmation_payload,
            "updated_at": current_timestamp(),
        }
    )
    write_json(stage_path, stage)


def excerpt(text: str, length: int = 90) -> str:
    compact = re.sub(r"\s+", " ", text).strip()
    if len(compact) <= length:
        return compact
    return compact[:length] + "..."

