from __future__ import annotations

from typing import Any

from scripts.bridge.compiled_pack import compiled_pack_paths, register_compiled_artifact
from scripts.common import (
    V2_SCHEMA_VERSION,
    current_timestamp,
    get_project_root,
    read_json_if_exists,
    read_json,
    published_compiled_chapter_root,
    write_json,
)


def build_permission_pack(
    project_id: str,
    chapter_id: str = "ch001",
) -> dict[str, Any]:
    project_root = get_project_root(project_id)
    source_path = project_root / f"chapters/{chapter_id}/context_permission_source.json"
    if not source_path.exists():
        source_path = project_root / f"chapters/{chapter_id}/context_permission.json"
    if not source_path.exists():
        raise FileNotFoundError(f"未找到章节权限源文件: {source_path}")

    permission = read_json(source_path)
    compiled_paths = compiled_pack_paths(project_root, chapter_id)
    target_path = compiled_paths["permission_pack"]
    permission_pack = {
        "schema_version": V2_SCHEMA_VERSION,
        "chapter_id": chapter_id,
        "stage_id": "context_compile",
        "stage_name": "编译上下文",
        "status": "ready",
        "generated_at": current_timestamp(),
        "source_path": str(source_path.relative_to(project_root).as_posix()),
        "compiled_pack_root": str(published_compiled_chapter_root(project_root, chapter_id).relative_to(project_root).as_posix()),
        **permission,
    }
    write_json(target_path, permission_pack)
    write_json(project_root / "compiled/current_permission_pack.json", permission_pack)

    register_compiled_artifact(
        project_root,
        chapter_id,
        "permission_pack",
        target_path,
        summary_zh="章节权限包已按 v2 bridge compiled pack 语义落盘。",
        extra={
            "source_path": str(source_path.relative_to(project_root).as_posix()),
        },
    )

    manifest = read_json_if_exists(compiled_paths["manifest"], {})

    return {
        "project_id": project_id,
        "chapter_id": chapter_id,
        "target_path": str(target_path),
        "manifest_status": manifest.get("status", "partial"),
        "summary": (
            f"已生成 {chapter_id} 的权限包。"
            "当前 published/compiled 章节包已更新，并同步保留旧 current_permission_pack 兼容输出。"
        ),
    }
