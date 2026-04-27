from __future__ import annotations

from pathlib import Path
from typing import Any

from scripts.bridge.rebuild_published_views import rebuild_published_views
from scripts.common import (
    apply_pending_confirmation,
    canonical_stage_id,
    clear_failed_confirmation,
    current_timestamp,
    delete_file,
    dna_assets_root,
    get_project_root,
    record_failed_confirmation,
    read_json,
    read_json_if_exists,
    read_pending_confirmation,
    stage_name,
    story_setup_root,
    update_workflow_stage,
    write_json,
    write_pending_confirmation,
)
from scripts.source_assets.source_asset_manifest import build_asset_manifest, write_asset_manifest
from scripts.source_assets.story_asset_builders import (
    build_story_setup_assets,
    synthesize_character_manifest,
    synthesize_story_thread_pack,
    synthesize_worldbook_manifest,
)
from scripts.transactions import FileTransaction, use_file_transaction
from scripts.validate_stage_schemas import validate_stage_schemas


def story_room(
    project_id: str,
    title: str | None = None,
    genre: str | None = None,
    platform_target: str | None = None,
    one_line_hook: str | None = None,
    main_drive: str | None = None,
) -> dict[str, Any]:
    project_root = get_project_root(project_id)
    dna_root = dna_assets_root(project_root)
    setup_root = story_setup_root(project_root)
    style_dna = read_json_if_exists(dna_root / "style_dna.json", {})
    prose_constraints = read_json_if_exists(dna_root / "prose_constraints.json", {})
    existing_story_core = read_json_if_exists(setup_root / "story_core_asset.json", {})
    existing_story_brief = read_json_if_exists(setup_root / "story_setup_brief.json", {})
    existing_character_cards = _load_story_assets(setup_root / "character_cards")
    existing_worldbook_entries = _load_story_assets(setup_root / "worldbook_entries")
    existing_story_thread_pack = read_json_if_exists(setup_root / "story_thread_pack.json", {})
    assets = build_story_setup_assets(
        project_id=project_id,
        existing_story_core=existing_story_core,
        existing_story_brief=existing_story_brief,
        existing_character_cards=existing_character_cards,
        existing_worldbook_entries=existing_worldbook_entries,
        existing_story_thread_pack=existing_story_thread_pack,
        style_dna=style_dna,
        prose_constraints=prose_constraints,
        title=title,
        genre=genre,
        platform_target=platform_target,
        one_line_hook=one_line_hook,
        main_drive=main_drive,
    )
    proposal_summary = (
        f"故事立项提案已生成：已从用户意图整理出 story_setup_brief，题材为 {assets['preview']['genre']}，"
        f"核心卖点为“{assets['preview']['one_line_hook']}”，等待用户确认后再写入目录化 source assets、重建 published views 并推进到章节规划。"
    )
    proposed_files = _story_setup_bundle_proposed_files(assets)
    proposal_id = f"story_setup:{current_timestamp()}"
    asset_ids = _story_setup_asset_ids_from_assets(assets)
    proposal_path = write_pending_confirmation(
        project_root,
        stage_id="story_setup",
        summary=proposal_summary,
        proposed_files=proposed_files,
        preview=assets["preview"],
        proposal_id=proposal_id,
        proposal_scope="bundle",
        asset_type="story_setup",
        asset_ids=asset_ids,
        target_paths=[item["path"] for item in proposed_files],
        requires_thread_resynthesis=True,
        requires_view_rebuild=True,
        requires_schema_validation=True,
        requires_workflow_update=True,
    )
    update_workflow_stage(
        project_root,
        stage_id="story_setup",
        summary=proposal_summary,
        recommended_next=["confirm-stage"],
        status="pending_confirmation",
        pending_user_confirmation=True,
        confirmation_context={
            "stage_id": "story_setup",
            "proposal_id": proposal_id,
            "proposal_scope": "bundle",
            "asset_type": "story_setup",
            "asset_ids": asset_ids,
            "proposal_file": str(proposal_path.relative_to(project_root)),
        },
    )
    return {
        "project_id": project_id,
        "pending_confirmation": True,
        "summary": proposal_summary,
    }


def confirm_story_room(
    project_id: str,
    scope: str = "bundle",
    asset_ids: list[str] | None = None,
) -> dict[str, Any]:
    project_root = get_project_root(project_id)
    proposal_path = project_root / "workflow" / "pending_confirmations" / "story_setup.json"
    proposal_payload = read_pending_confirmation(project_root, stage_id="story_setup")
    if not proposal_payload:
        raise FileNotFoundError("未找到待确认提案：story_setup")

    requested_scope = scope or str(proposal_payload.get("proposal_scope", "bundle") or "bundle")
    requested_asset_ids = [str(item).strip() for item in (asset_ids or proposal_payload.get("asset_ids", [])) if str(item).strip()]
    _validate_story_setup_confirmation(proposal_payload, requested_scope, requested_asset_ids)

    transaction = FileTransaction()
    try:
        with use_file_transaction(transaction):
            apply_pending_confirmation(project_root, stage_id="story_setup")
            setup_root = story_setup_root(project_root)
            _rebuild_story_setup_directory_manifests(setup_root)
            if proposal_payload.get("requires_thread_resynthesis"):
                _resynthesize_story_thread_pack(setup_root)
            _remove_legacy_story_setup_files(setup_root)
            output_files = _story_setup_output_files(setup_root)
            manifest = build_asset_manifest(
                project_root,
                asset_bundle_id=f"story-setup:{project_id}",
                producer_stage="story_setup",
                source_files=[setup_root / "story_setup_brief.json"],
                output_files=output_files,
                depends_on=[],
                status="ready",
                extra_fields={
                    "projection_targets": [
                        "story_view",
                        "character_view",
                        "world_view",
                        "relationship_view",
                        "thread_view",
                        "progression_view",
                    ],
                    "published_view_targets": [
                        "story_view",
                        "character_view",
                        "world_view",
                        "relationship_view",
                        "thread_view",
                        "progression_view",
                    ],
                    "consumer_contracts": {
                        "chapter_room": ["published/effective_views/story_view.json", "published/effective_views/progression_view.json"],
                        "scene_room": [
                            "published/effective_views/story_view.json",
                            "published/effective_views/character_view.json",
                            "published/effective_views/world_view.json",
                            "published/effective_views/thread_view.json",
                        ],
                    },
                    "compile_hints": {
                        "compiler": "scripts/bridge/story_setup_compiler.py",
                        "rebuild": "scripts/bridge/rebuild_published_views.py",
                        "asset_layout": {
                            "character_cards": "directory_manifest",
                            "worldbook_entries": "directory_manifest",
                            "story_thread_pack": "synthesized_from_active_assets",
                        },
                        "last_publish": {
                            "scope": requested_scope,
                            "asset_type": proposal_payload.get("asset_type", "story_setup"),
                            "asset_ids": requested_asset_ids,
                        },
                    },
                },
            )
            write_asset_manifest(setup_root / "story_setup_manifest.json", manifest)
            rebuild_result = rebuild_published_views(project_id)
            validation_result = validate_stage_schemas(project_id, active_stage_id="story_setup")
            if not validation_result["passed"]:
                raise RuntimeError(f"story setup confirm 后的 schema 校验失败：{validation_result['report_file']}")

            next_stage_id, summary, recommended_next = _post_story_setup_publish_state(
                project_root,
                requested_scope,
                requested_asset_ids,
            )
            update_workflow_stage(
                project_root,
                stage_id=next_stage_id,
                summary=summary,
                recommended_next=recommended_next,
                completed_stage_id="story_setup",
                confirmation_context={
                    "stage_id": "story_setup",
                    "proposal_id": proposal_payload.get("proposal_id", ""),
                    "proposal_scope": requested_scope,
                    "asset_type": proposal_payload.get("asset_type", "story_setup"),
                    "asset_ids": requested_asset_ids,
                    "proposal_file": str(proposal_path.relative_to(project_root)),
                },
            )
    except Exception as exc:
        transaction.rollback()
        record_failed_confirmation(
            project_root,
            stage_id="story_setup",
            error=str(exc),
            proposal_payload=proposal_payload,
        )
        raise
    transaction.commit()
    clear_failed_confirmation(project_root)
    return {
        "project_id": project_id,
        "summary": (
            f"故事立项已确认：{requested_scope} 范围的 story setup 资产已正式生效，"
            f"并完成 published views 重建（build_id={rebuild_result['build_id']}）。"
        ),
    }


def _directory_asset_proposals(root: str, assets: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {"path": f"{root}/{asset_id}.json", "kind": "json", "content": payload}
        for asset_id, payload in assets.items()
    ]


def _story_setup_bundle_proposed_files(assets: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {"path": "source_assets/story_setup/story_setup_brief.json", "kind": "json", "content": assets["story_setup_brief"]},
        {"path": "source_assets/story_setup/story_core_asset.json", "kind": "json", "content": assets["story_core_asset"]},
        {"path": "source_assets/story_setup/character_cards/manifest.json", "kind": "json", "content": assets["character_manifest"]},
        *_directory_asset_proposals("source_assets/story_setup/character_cards", assets["character_cards"]),
        {"path": "source_assets/story_setup/worldbook_entries/manifest.json", "kind": "json", "content": assets["worldbook_manifest"]},
        *_directory_asset_proposals("source_assets/story_setup/worldbook_entries", assets["worldbook_entries"]),
        {"path": "source_assets/story_setup/story_thread_pack.json", "kind": "json", "content": assets["story_thread_pack"]},
    ]


def _story_setup_asset_ids_from_assets(assets: dict[str, Any]) -> list[str]:
    return sorted([*assets["character_cards"].keys(), *assets["worldbook_entries"].keys()])


def _validate_story_setup_confirmation(
    payload: dict[str, Any],
    requested_scope: str,
    requested_asset_ids: list[str],
) -> None:
    proposal_scope = str(payload.get("proposal_scope", "bundle") or "bundle")
    if proposal_scope != requested_scope:
        raise ValueError(f"当前待确认 proposal_scope={proposal_scope}，不能按 {requested_scope} 确认。")
    payload_asset_ids = [str(item).strip() for item in payload.get("asset_ids", []) if str(item).strip()]
    if requested_scope != "bundle":
        if not requested_asset_ids:
            raise ValueError(f"confirm-stage story_setup --scope {requested_scope} 需要提供 --asset-id。")
        missing_asset_ids = [item for item in requested_asset_ids if item not in payload_asset_ids]
        if missing_asset_ids:
            raise ValueError(f"待确认 proposal 不包含这些 asset_ids：{missing_asset_ids}")


def _post_story_setup_publish_state(
    project_root: Path,
    scope: str,
    asset_ids: list[str],
) -> tuple[str, str, list[str]]:
    current_stage = read_json_if_exists(project_root / "workflow/current_stage.json", {})
    current_stage_id = canonical_stage_id(str(current_stage.get("stage_id", "")))
    if scope == "bundle" or current_stage_id in {"", "story_setup"}:
        return (
            "chapter_planning",
            "故事立项已确认，下一步建议进入“章节规划”。",
            ["chapter-room"],
        )
    asset_label = ", ".join(asset_ids) if asset_ids else "当前资产"
    return (
        current_stage_id,
        f"故事立项 scoped publish 已完成：{asset_label} 已正式生效，当前阶段保持为“{stage_name(current_stage_id)}”。",
        current_stage.get("recommended_next", []),
    )


def _resynthesize_story_thread_pack(setup_root: Path) -> None:
    thread_pack = synthesize_story_thread_pack(
        story_setup_brief=read_json_if_exists(setup_root / "story_setup_brief.json", {}),
        story_core_asset=read_json_if_exists(setup_root / "story_core_asset.json", {}),
        character_cards=_load_active_assets(setup_root / "character_cards", "active_character_ids"),
        worldbook_entries=_load_active_assets(setup_root / "worldbook_entries", "active_entry_ids"),
        existing_story_thread_pack=read_json_if_exists(setup_root / "story_thread_pack.json", {}),
    )
    write_json(setup_root / "story_thread_pack.json", thread_pack)


def _load_active_assets(directory_root: Path, active_ids_key: str) -> list[dict[str, Any]]:
    manifest = read_json_if_exists(directory_root / "manifest.json", {})
    asset_id_key = "character_id" if active_ids_key == "active_character_ids" else "entry_id"
    assets: list[dict[str, Any]] = []
    for asset_id in manifest.get(active_ids_key, []):
        asset_path = directory_root / f"{asset_id}.json"
        if asset_path.exists():
            asset = read_json(asset_path)
            if asset.get(asset_id_key) == asset_id and asset.get("lifecycle_status") == "active":
                assets.append(asset)
    return assets


def _rebuild_story_setup_directory_manifests(setup_root: Path) -> None:
    timestamp = current_timestamp()
    character_cards = _load_story_assets(setup_root / "character_cards")
    worldbook_entries = _load_story_assets(setup_root / "worldbook_entries")
    write_json(
        setup_root / "character_cards" / "manifest.json",
        synthesize_character_manifest(character_cards, timestamp),
    )
    write_json(
        setup_root / "worldbook_entries" / "manifest.json",
        synthesize_worldbook_manifest(worldbook_entries, timestamp),
    )


def _load_story_assets(directory_root: Path) -> list[dict[str, Any]]:
    return [
        read_json(asset_path)
        for asset_path in sorted(directory_root.glob("*.json"))
        if asset_path.name != "manifest.json"
    ]


def _remove_legacy_story_setup_files(setup_root: Any) -> None:
    for relative_path in ["character_cards.json", "worldbook_entries.json"]:
        legacy_path = setup_root / relative_path
        delete_file(legacy_path)


def _story_setup_output_files(setup_root: Any) -> list[Any]:
    return sorted(
        path
        for path in setup_root.rglob("*.json")
        if path.name != "story_setup_manifest.json" and path.is_file()
    )
