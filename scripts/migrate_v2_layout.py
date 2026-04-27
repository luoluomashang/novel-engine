from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from scripts.audit_v2_paths import scan_v2_paths
from scripts.common import current_timestamp, ensure_directory, get_project_root, relative_project_path, write_json, write_text
from scripts.source_assets.story_asset_builders import (
    synthesize_character_manifest,
    synthesize_worldbook_manifest,
)


def migrate_v2_layout(
    project_id: str,
    apply: bool = False,
    output_file: str | Path | None = None,
) -> dict[str, Any]:
    project_root = get_project_root(project_id)
    actions: list[dict[str, Any]] = []
    blocked: list[dict[str, Any]] = []

    _migrate_story_asset_collection(
        project_root=project_root,
        legacy_file=project_root / "source_assets" / "story_setup" / "character_cards.json",
        target_dir=project_root / "source_assets" / "story_setup" / "character_cards",
        collection_key="characters",
        id_key="character_id",
        manifest_builder=synthesize_character_manifest,
        apply=apply,
        actions=actions,
        blocked=blocked,
    )
    _migrate_story_asset_collection(
        project_root=project_root,
        legacy_file=project_root / "source_assets" / "story_setup" / "worldbook_entries.json",
        target_dir=project_root / "source_assets" / "story_setup" / "worldbook_entries",
        collection_key="entries",
        id_key="entry_id",
        manifest_builder=synthesize_worldbook_manifest,
        apply=apply,
        actions=actions,
        blocked=blocked,
    )
    _annotate_legacy_json_mirrors(project_root, apply=apply, actions=actions, blocked=blocked)

    post_scan = scan_v2_paths(project_root)
    passed = not blocked
    payload = {
        "passed": passed,
        "project_id": project_id,
        "generated_at": current_timestamp(),
        "apply": apply,
        "actions": actions,
        "blocked": blocked,
        "post_scan": post_scan,
    }

    default_name = "v2_layout_migration_apply.json" if apply else "v2_layout_migration_dry_run.json"
    default_json_path = project_root / "logs" / default_name
    default_md_path = default_json_path.with_suffix(".md")
    write_json(default_json_path, payload)
    write_text(default_md_path, _render_markdown(payload))

    if output_file:
        output_path = Path(output_file)
        write_json(output_path, payload)
        write_text(output_path.with_suffix(".md"), _render_markdown(payload))
        report_path = output_path
    else:
        report_path = default_json_path

    if blocked:
        summary = f"v2 迁移未完成：项目 `{project_id}` 仍有阻塞项，请查看迁移报告。"
    elif apply:
        summary = f"v2 迁移已执行：项目 `{project_id}` 的可迁移 legacy 产物已更新。"
    else:
        summary = f"v2 迁移 dry-run 已完成：项目 `{project_id}` 的可迁移动作已生成，但尚未写文件。"

    return {
        "passed": passed,
        "summary": summary,
        "report_file": str(report_path),
    }


def _migrate_story_asset_collection(
    project_root: Path,
    legacy_file: Path,
    target_dir: Path,
    collection_key: str,
    id_key: str,
    manifest_builder: Any,
    apply: bool,
    actions: list[dict[str, Any]],
    blocked: list[dict[str, Any]],
) -> None:
    if not legacy_file.exists():
        return

    try:
        payload = json.loads(legacy_file.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        blocked.append(
            {
                "path": relative_project_path(project_root, legacy_file),
                "reason": f"JSON 解析失败: {exc.msg}",
            }
        )
        return

    collection = payload.get(collection_key)
    if not isinstance(collection, list):
        blocked.append(
            {
                "path": relative_project_path(project_root, legacy_file),
                "reason": f"旧文件缺少 `{collection_key}` 数组，无法自动迁移。",
            }
        )
        return

    existing_assets = [path for path in target_dir.glob("*.json") if path.name != "manifest.json"] if target_dir.exists() else []
    if existing_assets:
        blocked.append(
            {
                "path": relative_project_path(project_root, target_dir),
                "reason": "目标目录已存在资产文件，自动迁移为避免覆盖而停止。",
            }
        )
        return

    asset_map: dict[str, dict[str, Any]] = {}
    for item in collection:
        if not isinstance(item, dict) or not str(item.get(id_key, "")).strip():
            blocked.append(
                {
                    "path": relative_project_path(project_root, legacy_file),
                    "reason": f"存在缺少 `{id_key}` 的条目，无法自动拆分。",
                }
            )
            return
        asset_id = str(item[id_key]).strip()
        asset_map[asset_id] = item

    planned_files = [
        relative_project_path(project_root, target_dir / f"{asset_id}.json")
        for asset_id in sorted(asset_map)
    ]
    actions.append(
        {
            "kind": "story_asset_split",
            "source": relative_project_path(project_root, legacy_file),
            "target_dir": relative_project_path(project_root, target_dir),
            "planned_files": planned_files,
            "mode": "apply" if apply else "dry-run",
        }
    )

    if not apply:
        return

    ensure_directory(target_dir)
    for asset_id, item in asset_map.items():
        write_json(target_dir / f"{asset_id}.json", item)
    write_json(target_dir / "manifest.json", manifest_builder(list(asset_map.values()), current_timestamp()))
    legacy_file.unlink()


def _annotate_legacy_json_mirrors(
    project_root: Path,
    apply: bool,
    actions: list[dict[str, Any]],
    blocked: list[dict[str, Any]],
) -> None:
    mirror_map = {
        project_root / "compiled" / "current_context_pack.json": "published/compiled/chapters/<chapter_id>/context_pack.json",
        project_root / "compiled" / "current_permission_pack.json": "published/compiled/chapters/<chapter_id>/permission_pack.json",
    }
    retrieval_root = project_root / "assets" / "retrieval_index"
    if retrieval_root.exists():
        for path in sorted(retrieval_root.glob("*_retrieval.json")):
            chapter_id = path.stem.removesuffix("_retrieval")
            mirror_map[path] = f"published/compiled/chapters/{chapter_id}/retrieval_bundle.json"

    for path, canonical_path in mirror_map.items():
        if not path.exists():
            continue
        actions.append(
            {
                "kind": "legacy_json_mirror_annotation",
                "path": relative_project_path(project_root, path),
                "canonical_path": canonical_path,
                "mode": "apply" if apply else "dry-run",
            }
        )
        if not apply:
            continue
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            blocked.append(
                {
                    "path": relative_project_path(project_root, path),
                    "reason": f"legacy mirror JSON 解析失败: {exc.msg}",
                }
            )
            continue
        if not isinstance(payload, dict):
            blocked.append(
                {
                    "path": relative_project_path(project_root, path),
                    "reason": "legacy mirror 不是 object，无法自动写入 deprecated/canonical_path。",
                }
            )
            continue
        payload["deprecated"] = True
        payload["canonical_path"] = canonical_path
        payload["generated_from"] = relative_project_path(project_root, path)
        write_json(path, payload)


def _render_markdown(payload: dict[str, Any]) -> str:
    lines = ["# v2 Layout Migration", ""]
    lines.append(f"- Passed: {payload['passed']}")
    lines.append(f"- Project: {payload['project_id']}")
    lines.append(f"- Apply Mode: {payload['apply']}")
    lines.append(f"- Generated At: {payload['generated_at']}")
    lines.append("")

    lines.append("## Actions")
    if payload.get("actions"):
        for item in payload["actions"]:
            lines.append(f"- {item['kind']}: {item.get('source', item.get('path', ''))} -> {item.get('target_dir', item.get('canonical_path', ''))} [{item['mode']}]")
    else:
        lines.append("- none")
    lines.append("")

    lines.append("## Blocked")
    if payload.get("blocked"):
        for item in payload["blocked"]:
            lines.append(f"- {item['path']}: {item['reason']}")
    else:
        lines.append("- none")
    lines.append("")

    return "\n".join(lines).strip() + "\n"