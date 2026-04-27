from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable

from scripts.common import V2_SCHEMA_VERSION, current_timestamp, file_sha256, relative_project_path, write_json


def build_asset_manifest(
    project_root: Path,
    *,
    asset_bundle_id: str,
    producer_stage: str,
    source_files: Iterable[str | Path],
    output_files: Iterable[Path],
    depends_on: Iterable[str | Path],
    status: str,
    extra_fields: dict[str, Any] | None = None,
) -> dict[str, Any]:
    normalized_source_files = [_normalize_reference(project_root, item) for item in source_files]
    normalized_depends_on = [_normalize_reference(project_root, item) for item in depends_on]
    normalized_outputs = list(output_files)
    content_hashes = {
        relative_project_path(project_root, path): file_sha256(path)
        for path in normalized_outputs
        if path.exists()
    }
    manifest = {
        "schema_version": V2_SCHEMA_VERSION,
        "asset_bundle_id": asset_bundle_id,
        "generated_at": current_timestamp(),
        "producer_stage": producer_stage,
        "source_files": normalized_source_files,
        "content_hashes": content_hashes,
        "depends_on": normalized_depends_on,
        "status": status,
    }
    if extra_fields:
        manifest.update(extra_fields)
    return manifest


def write_asset_manifest(path: Path, manifest: dict[str, Any]) -> None:
    write_json(path, manifest)


def _normalize_reference(project_root: Path, reference: str | Path) -> str:
    if isinstance(reference, Path):
        return relative_project_path(project_root, reference)
    return reference.replace("\\", "/")
