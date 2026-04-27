from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from scripts.common import current_timestamp, get_project_root, relative_project_path, write_json, write_text

LEGACY_PATH_RULES = (
    {
        "kind": "legacy_dir",
        "severity": "high",
        "relative_path": "analysis",
        "message": "检测到旧版 analysis 目录。",
    },
    {
        "kind": "legacy_dir",
        "severity": "high",
        "relative_path": "canon",
        "message": "检测到旧版 canon 目录。",
    },
    {
        "kind": "legacy_story_setup_file",
        "severity": "high",
        "relative_path": "source_assets/story_setup/character_cards.json",
        "message": "检测到旧单文件角色卡产物，应迁移到 character_cards/manifest.json + 单卡文件。",
    },
    {
        "kind": "legacy_story_setup_file",
        "severity": "high",
        "relative_path": "source_assets/story_setup/worldbook_entries.json",
        "message": "检测到旧单文件世界书产物，应迁移到 worldbook_entries/manifest.json + 单条目文件。",
    },
)

LEGACY_MIRROR_RULES = (
    {
        "kind": "legacy_compiled_json",
        "relative_path": "compiled/current_context_pack.json",
        "canonical_path": "published/compiled/chapters/<chapter_id>/context_pack.json",
    },
    {
        "kind": "legacy_compiled_json",
        "relative_path": "compiled/current_permission_pack.json",
        "canonical_path": "published/compiled/chapters/<chapter_id>/permission_pack.json",
    },
)

PROMPT_PACK_PATTERN = re.compile(r"prompt_pack_(?P<chapter_id>[^_]+)_(?P<mode>[^.]+)\.md$")
RETRIEVAL_PATTERN = re.compile(r"(?P<chapter_id>[^_]+)_retrieval\.json$")


def audit_v2_paths(project_id: str, output_file: str | Path | None = None) -> dict[str, Any]:
    project_root = get_project_root(project_id)
    scan = scan_v2_paths(project_root)
    warnings = [item for item in scan["compat_mirrors"] if not item.get("metadata_ready", False)]
    issues = list(scan["legacy_paths"])
    passed = not issues

    payload = {
        "passed": passed,
        "project_id": project_id,
        "project_root": str(project_root),
        "generated_at": current_timestamp(),
        "legacy_paths": scan["legacy_paths"],
        "compat_mirrors": scan["compat_mirrors"],
        "backup_paths": scan["backup_paths"],
        "warnings": warnings,
        "issues": issues,
    }

    default_json_path = project_root / "logs/v2_path_audit.json"
    default_md_path = project_root / "logs/v2_path_audit.md"
    write_json(default_json_path, payload)
    write_text(default_md_path, _render_markdown(payload))

    if output_file:
        output_path = Path(output_file)
        write_json(output_path, payload)
        write_text(output_path.with_suffix(".md"), _render_markdown(payload))
        report_path = output_path
    else:
        report_path = default_json_path

    return {
        "passed": passed,
        "summary": (
            f"v2 路径审计通过：项目 `{project_id}` 未发现 active legacy path。"
            if passed
            else f"v2 路径审计未通过：项目 `{project_id}` 仍存在旧路径或未标注 legacy mirror。"
        ),
        "report_file": str(report_path),
        "issues": issues,
        "warnings": warnings,
    }


def scan_v2_paths(project_root: Path) -> dict[str, Any]:
    legacy_paths = _scan_legacy_paths(project_root)
    compat_mirrors = _scan_compat_mirrors(project_root)
    backup_paths = _scan_backup_paths(project_root)
    return {
        "legacy_paths": legacy_paths,
        "compat_mirrors": compat_mirrors,
        "backup_paths": backup_paths,
    }


def _scan_legacy_paths(project_root: Path) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    for rule in LEGACY_PATH_RULES:
        target = project_root / rule["relative_path"]
        if target.exists():
            findings.append(
                {
                    "kind": rule["kind"],
                    "severity": rule["severity"],
                    "path": relative_project_path(project_root, target),
                    "status": "active",
                    "message": rule["message"],
                }
            )
    return findings


def _scan_compat_mirrors(project_root: Path) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    for rule in LEGACY_MIRROR_RULES:
        target = project_root / rule["relative_path"]
        if target.exists():
            metadata_ready = _json_mirror_metadata_ready(target, rule["canonical_path"])
            findings.append(
                {
                    "kind": rule["kind"],
                    "severity": "medium" if not metadata_ready else "info",
                    "path": relative_project_path(project_root, target),
                    "status": "legacy_compat",
                    "canonical_path": rule["canonical_path"],
                    "metadata_ready": metadata_ready,
                    "message": "legacy compiled mirror 缺少 deprecated/canonical_path 元数据。"
                    if not metadata_ready
                    else "legacy compiled mirror 已带 canonical_path 元数据。",
                }
            )

    retrieval_root = project_root / "assets" / "retrieval_index"
    if retrieval_root.exists():
        for path in sorted(retrieval_root.glob("*_retrieval.json")):
            chapter_id = _match_group(RETRIEVAL_PATTERN, path.name, "chapter_id") or "<chapter_id>"
            canonical_path = f"published/compiled/chapters/{chapter_id}/retrieval_bundle.json"
            metadata_ready = _json_mirror_metadata_ready(path, canonical_path)
            findings.append(
                {
                    "kind": "legacy_retrieval_json",
                    "severity": "medium" if not metadata_ready else "info",
                    "path": relative_project_path(project_root, path),
                    "status": "legacy_compat",
                    "canonical_path": canonical_path,
                    "metadata_ready": metadata_ready,
                    "message": "legacy retrieval mirror 缺少 deprecated/canonical_path 元数据。"
                    if not metadata_ready
                    else "legacy retrieval mirror 已带 canonical_path 元数据。",
                }
            )

    compiled_root = project_root / "compiled"
    if compiled_root.exists():
        for path in sorted(compiled_root.glob("prompt_pack_*.md")):
            chapter_id = _match_group(PROMPT_PACK_PATTERN, path.name, "chapter_id") or "<chapter_id>"
            mode = _match_group(PROMPT_PACK_PATTERN, path.name, "mode") or "<mode>"
            findings.append(
                {
                    "kind": "legacy_prompt_pack_markdown",
                    "severity": "medium",
                    "path": relative_project_path(project_root, path),
                    "status": "legacy_compat",
                    "canonical_path": f"published/compiled/chapters/{chapter_id}/prompt_pack_{mode}.md",
                    "metadata_ready": False,
                    "message": "legacy prompt pack markdown 仍存在，需人工确认是否保留为兼容输出。",
                }
            )

    return findings


def _scan_backup_paths(project_root: Path) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    for path in sorted(project_root.rglob("*")):
        if not path.name:
            continue
        lowered = path.name.lower()
        if lowered.endswith(".bak") or lowered.endswith(".zip") or "backup" in lowered:
            findings.append(
                {
                    "kind": "backup_artifact",
                    "severity": "info",
                    "path": relative_project_path(project_root, path),
                    "status": "backup",
                    "message": "检测到备份/归档路径。",
                }
            )
    return findings


def _json_mirror_metadata_ready(path: Path, canonical_path: str) -> bool:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    if not isinstance(payload, dict):
        return False
    return payload.get("deprecated") is True and payload.get("canonical_path") == canonical_path


def _match_group(pattern: re.Pattern[str], value: str, group_name: str) -> str | None:
    match = pattern.match(value)
    if not match:
        return None
    return match.group(group_name)


def _render_markdown(payload: dict[str, Any]) -> str:
    lines = ["# v2 Path Audit", ""]
    lines.append(f"- Passed: {payload['passed']}")
    lines.append(f"- Project: {payload['project_id']}")
    lines.append(f"- Generated At: {payload['generated_at']}")
    lines.append("")

    lines.append("## Legacy Paths")
    if payload.get("legacy_paths"):
        for item in payload["legacy_paths"]:
            lines.append(f"- {item['path']} [{item['severity']}]: {item['message']}")
    else:
        lines.append("- none")
    lines.append("")

    lines.append("## Compatibility Mirrors")
    if payload.get("compat_mirrors"):
        for item in payload["compat_mirrors"]:
            lines.append(
                f"- {item['path']} -> {item['canonical_path']} [{item['severity']}]: {item['message']}"
            )
    else:
        lines.append("- none")
    lines.append("")

    lines.append("## Backup Paths")
    if payload.get("backup_paths"):
        for item in payload["backup_paths"]:
            lines.append(f"- {item['path']} [{item['severity']}]: {item['message']}")
    else:
        lines.append("- none")
    lines.append("")

    return "\n".join(lines).strip() + "\n"