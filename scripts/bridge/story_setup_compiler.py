from __future__ import annotations

from pathlib import Path
from typing import Any

from scripts.common import (
    V2_SCHEMA_VERSION,
    current_timestamp,
    dna_assets_root,
    get_project_root,
    published_base_views_root,
    read_json,
    read_json_if_exists,
    relative_project_path,
    story_setup_root,
    write_json,
)

STORY_SETUP_VIEW_IDS = [
    "story_view",
    "character_view",
    "world_view",
    "relationship_view",
    "thread_view",
    "progression_view",
]


def compile_story_setup(
    *,
    project_id: str | None = None,
    project_root: Path | None = None,
    build_id: str,
) -> dict[str, Any]:
    root = project_root or get_project_root(project_id or "")
    timestamp = current_timestamp()
    setup_root = story_setup_root(root)
    dna_root = dna_assets_root(root)

    story_setup_brief = read_json_if_exists(setup_root / "story_setup_brief.json", {})
    story_core_asset = read_json(setup_root / "story_core_asset.json")
    character_manifest, character_cards = _load_directory_assets(
        setup_root / "character_cards",
        active_ids_key="active_character_ids",
        asset_id_key="character_id",
    )
    worldbook_manifest, worldbook_entries = _load_directory_assets(
        setup_root / "worldbook_entries",
        active_ids_key="active_entry_ids",
        asset_id_key="entry_id",
    )
    story_thread_pack = read_json(setup_root / "story_thread_pack.json")
    style_dna = read_json_if_exists(dna_root / "style_dna.json", {})
    prose_constraints = read_json_if_exists(dna_root / "prose_constraints.json", {})
    reader_hook_map = read_json_if_exists(dna_root / "reader_hook_map.json", {})

    base_views = {
        "story_view": _story_view(story_setup_brief, story_core_asset, style_dna, prose_constraints, build_id, timestamp),
        "character_view": _character_view(character_manifest, character_cards, build_id, timestamp),
        "world_view": _world_view(worldbook_manifest, worldbook_entries, build_id, timestamp),
        "relationship_view": _relationship_view(character_cards, story_thread_pack, build_id, timestamp),
        "thread_view": _thread_view(story_thread_pack, reader_hook_map, build_id, timestamp),
        "progression_view": _progression_view(story_setup_brief, story_core_asset, story_thread_pack, build_id, timestamp),
    }

    base_root = published_base_views_root(root)
    for view_id, payload in base_views.items():
        write_json(base_root / f"{view_id}.json", payload)

    manifest = {
        "schema_version": V2_SCHEMA_VERSION,
        "view_ids": STORY_SETUP_VIEW_IDS,
        "source_asset_refs": _source_asset_refs(root, setup_root, dna_root),
        "schema_refs": [f"published_views/{view_id}.schema.json" for view_id in STORY_SETUP_VIEW_IDS],
        "generated_at": timestamp,
        "build_id": build_id,
    }
    write_json(base_root / "base_view_manifest.json", manifest)
    return {
        "build_id": build_id,
        "view_ids": STORY_SETUP_VIEW_IDS,
        "source_asset_refs": manifest["source_asset_refs"],
    }


def _story_view(story_setup_brief: dict[str, Any], story_core_asset: dict[str, Any], style_dna: dict[str, Any], prose_constraints: dict[str, Any], build_id: str, timestamp: str) -> dict[str, Any]:
    return {
        "schema_version": V2_SCHEMA_VERSION,
        "view_id": "story_view",
        "layer": "base",
        "build_id": build_id,
        "generated_at": timestamp,
        "consumer_ready": True,
        "story_core": {
            key: story_core_asset.get(key)
            for key in [
                "title_working",
                "genre",
                "platform_target",
                "one_line_hook",
                "main_drive",
                "platform_promise",
                "reader_payoff_cycle",
                "long_arc_mystery",
                "power_growth_track",
                "relationship_mainline",
                "world_rule_pressure",
                "forbidden_drift",
                "reader_emotion_target",
                "consumer_routes",
            ]
        },
        "setup_brief": {
            key: story_setup_brief.get(key)
            for key in [
                "title_candidates",
                "target_platform",
                "must_have_elements",
                "must_avoid_elements",
                "tone_preferences",
                "discussion_summary",
            ]
        },
        "voice_constraints": {
            "style_directives": style_dna.get("style_directives", []),
            "prompt_constraint_bundle": style_dna.get("prompt_constraint_bundle", {}),
            "prose_constraints": prose_constraints,
        },
        "compile_hints": story_core_asset.get("compile_hints", {}),
        "summary_zh": story_core_asset.get("summary_zh", ""),
    }


def _character_view(character_manifest: dict[str, Any], character_cards: list[dict[str, Any]], build_id: str, timestamp: str) -> dict[str, Any]:
    return {
        "schema_version": V2_SCHEMA_VERSION,
        "view_id": "character_view",
        "layer": "base",
        "build_id": build_id,
        "generated_at": timestamp,
        "consumer_ready": True,
        "active_character_ids": character_manifest.get("active_character_ids", []),
        "characters": [
            {
                key: card.get(key)
                for key in [
                    "character_id",
                    "lifecycle_status",
                    "name",
                    "role",
                    "public_profile",
                    "hidden_profile",
                    "voice_profile",
                    "behavior_rules",
                    "relationship_edges",
                    "knowledge_boundary",
                    "world_bindings",
                    "thread_bindings",
                    "projection_targets",
                ]
            }
            for card in character_cards
        ],
        "summary_zh": f"当前共有 {len(character_cards)} 张 active 角色卡进入 published view。",
    }


def _world_view(worldbook_manifest: dict[str, Any], worldbook_entries: list[dict[str, Any]], build_id: str, timestamp: str) -> dict[str, Any]:
    return {
        "schema_version": V2_SCHEMA_VERSION,
        "view_id": "world_view",
        "layer": "base",
        "build_id": build_id,
        "generated_at": timestamp,
        "consumer_ready": True,
        "active_entry_ids": worldbook_manifest.get("active_entry_ids", []),
        "entries": [
            {
                key: entry.get(key)
                for key in [
                    "entry_id",
                    "lifecycle_status",
                    "title",
                    "entry_type",
                    "visibility",
                    "content",
                    "keys",
                    "secondary_keys",
                    "binding_scope",
                    "binding_targets",
                    "enabled",
                    "activation_terms",
                    "related_characters",
                    "related_threads",
                    "reveal_policy",
                    "retrieval_weight",
                    "projection_targets",
                ]
            }
            for entry in worldbook_entries
        ],
        "summary_zh": f"当前共有 {len(worldbook_entries)} 条 active 世界条目进入 published view。",
    }


def _relationship_view(character_cards: list[dict[str, Any]], story_thread_pack: dict[str, Any], build_id: str, timestamp: str) -> dict[str, Any]:
    relationships: list[dict[str, Any]] = []
    for card in character_cards:
        for edge in card.get("relationship_edges", []):
            relationships.append(
                {
                    "source_id": card.get("character_id"),
                    "target_id": edge.get("target_id"),
                    "public_state": edge.get("public_state", ""),
                    "hidden_state": edge.get("hidden_state", ""),
                }
            )
    relationships.extend(story_thread_pack.get("relationship_milestones", []))
    return {
        "schema_version": V2_SCHEMA_VERSION,
        "view_id": "relationship_view",
        "layer": "base",
        "build_id": build_id,
        "generated_at": timestamp,
        "consumer_ready": True,
        "relationships": relationships,
        "summary_zh": "关系边已从角色卡与线程包投影。",
    }


def _thread_view(story_thread_pack: dict[str, Any], reader_hook_map: dict[str, Any], build_id: str, timestamp: str) -> dict[str, Any]:
    return {
        "schema_version": V2_SCHEMA_VERSION,
        "view_id": "thread_view",
        "layer": "base",
        "build_id": build_id,
        "generated_at": timestamp,
        "consumer_ready": True,
        "threads": story_thread_pack.get("threads", []),
        "open_hooks": story_thread_pack.get("open_hooks", []),
        "foreshadows": story_thread_pack.get("foreshadows", []),
        "payoff_windows": story_thread_pack.get("payoff_windows", []),
        "reader_hooks": reader_hook_map.get("hooks", []),
        "summary_zh": story_thread_pack.get("summary_zh", ""),
    }


def _progression_view(story_setup_brief: dict[str, Any], story_core_asset: dict[str, Any], story_thread_pack: dict[str, Any], build_id: str, timestamp: str) -> dict[str, Any]:
    progression_baseline = story_thread_pack.get("progression_baseline", {})
    return {
        "schema_version": V2_SCHEMA_VERSION,
        "view_id": "progression_view",
        "layer": "base",
        "build_id": build_id,
        "generated_at": timestamp,
        "consumer_ready": True,
        "progression": {
            "current_arc": progression_baseline.get("current_arc", ""),
            "arc_goal": progression_baseline.get("arc_goal", story_core_asset.get("main_drive", "")),
            "progression_baseline": progression_baseline,
        },
        "payoff_windows": story_thread_pack.get("payoff_windows", []),
        "main_drive": story_core_asset.get("main_drive", ""),
        "summary_zh": story_setup_brief.get("discussion_summary", "推进基线已从故事资产投影。"),
    }


def _source_asset_refs(root: Path, setup_root: Path, dna_root: Path) -> list[str]:
    refs = [
        relative_project_path(root, setup_root / "story_setup_manifest.json"),
        relative_project_path(root, setup_root / "story_setup_brief.json"),
    ]
    dna_manifest = dna_root / "dna_manifest.json"
    if dna_manifest.exists():
        refs.append(relative_project_path(root, dna_manifest))
    return refs


def _load_directory_assets(directory_root: Path, *, active_ids_key: str, asset_id_key: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    manifest = read_json_if_exists(directory_root / "manifest.json", {})
    active_ids = [item for item in manifest.get(active_ids_key, []) if str(item).strip()]
    assets: list[dict[str, Any]] = []
    for asset_id in active_ids:
        asset_path = directory_root / f"{asset_id}.json"
        if asset_path.exists():
            asset = read_json(asset_path)
            if asset.get("lifecycle_status") == "active" and asset.get(asset_id_key) == asset_id:
                assets.append(asset)
    return manifest, assets
