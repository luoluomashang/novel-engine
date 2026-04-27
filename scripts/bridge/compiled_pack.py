from __future__ import annotations

from pathlib import Path
from typing import Any

from scripts.bridge.view_freshness import load_view_freshness, mark_compiled_pack_status, write_view_freshness
from scripts.bridge.view_report import build_view_readiness_report
from scripts.common import (
    V2_SCHEMA_VERSION,
    current_timestamp,
    published_compiled_chapter_root,
    read_json_if_exists,
    relative_project_path,
    workflow_root,
    write_json,
)

REQUIRED_COMPILED_ARTIFACTS = (
    "retrieval_bundle",
    "permission_pack",
    "context_pack",
    "prompt_pack",
)


def compiled_pack_paths(project_root: Path, chapter_id: str) -> dict[str, Path]:
    root = published_compiled_chapter_root(project_root, chapter_id)
    return {
        "root": root,
        "retrieval_bundle": root / "retrieval_bundle.json",
        "permission_pack": root / "permission_pack.json",
        "context_pack": root / "context_pack.json",
        "prompt_pack": root / "prompt_pack.json",
        "manifest": root / "compiled_pack_manifest.json",
    }


def register_compiled_artifact(
    project_root: Path,
    chapter_id: str,
    artifact_name: str,
    artifact_path: Path,
    *,
    summary_zh: str,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    timestamp = current_timestamp()
    paths = compiled_pack_paths(project_root, chapter_id)
    manifest = read_json_if_exists(paths["manifest"], _default_manifest(chapter_id, timestamp))
    manifest.setdefault("schema_version", V2_SCHEMA_VERSION)
    manifest.setdefault("chapter_id", chapter_id)
    manifest.setdefault("dependencies", _default_dependencies(chapter_id))
    manifest.setdefault("artifacts", {})
    manifest.setdefault("build_id", f"compiled-pack:{timestamp}")
    manifest["generated_at"] = timestamp
    manifest["artifacts"][artifact_name] = {
        "path": relative_project_path(project_root, artifact_path),
        "status": "ready",
        "generated_at": timestamp,
        "summary_zh": summary_zh,
        **(extra or {}),
    }

    ready = all(
        manifest["artifacts"].get(name, {}).get("status") == "ready"
        for name in REQUIRED_COMPILED_ARTIFACTS
    )
    manifest["status"] = "ready" if ready else "partial"
    manifest["consumer_ready"] = ready
    write_json(paths["manifest"], manifest)

    freshness = load_view_freshness(project_root)
    mark_compiled_pack_status(
        freshness,
        chapter_id,
        "ready" if ready else "partial",
        manifest["build_id"],
        "章节 compiled pack 已准备就绪。" if ready else "已生成部分 compiled pack 产物。",
    )
    write_view_freshness(project_root, freshness)
    write_json(workflow_root(project_root) / "view_readiness_report.json", build_view_readiness_report(freshness))
    return manifest


def _default_manifest(chapter_id: str, timestamp: str) -> dict[str, Any]:
    return {
        "schema_version": V2_SCHEMA_VERSION,
        "chapter_id": chapter_id,
        "generated_at": timestamp,
        "dependencies": _default_dependencies(chapter_id),
        "status": "missing",
        "consumer_ready": False,
        "artifacts": {},
        "build_id": f"compiled-pack:{timestamp}",
    }


def _default_dependencies(chapter_id: str) -> list[str]:
    return [
        f"chapters/{chapter_id}/scene_beats.json",
        f"chapters/{chapter_id}/context_query.json",
        f"chapters/{chapter_id}/context_permission_source.json",
        "published/effective_views/story_view.json",
        "published/effective_views/progression_view.json",
    ]