from __future__ import annotations

from pathlib import Path
from typing import Any

from scripts.common import V2_SCHEMA_VERSION, current_timestamp, published_root, write_json


VIEW_CONTRACTS = {
    "story_view": {
        "schema": "published_views/story_view.schema.json",
        "producer": "scripts/bridge/story_setup_compiler.py",
        "consumers": ["chapter_room.py", "compile_context.py", "validate_consistency.py"],
    },
    "character_view": {
        "schema": "published_views/character_view.schema.json",
        "producer": "scripts/bridge/story_setup_compiler.py",
        "consumers": ["scene_room.py", "retrieve_assets.py", "validate_spoiler.py", "update_canon.py"],
    },
    "world_view": {
        "schema": "published_views/world_view.schema.json",
        "producer": "scripts/bridge/story_setup_compiler.py",
        "consumers": ["scene_room.py", "retrieve_assets.py", "validate_spoiler.py"],
    },
    "relationship_view": {
        "schema": "published_views/relationship_view.schema.json",
        "producer": "scripts/bridge/story_setup_compiler.py",
        "consumers": ["scene_room.py", "update_canon.py"],
    },
    "thread_view": {
        "schema": "published_views/thread_view.schema.json",
        "producer": "scripts/bridge/story_setup_compiler.py",
        "consumers": ["scene_room.py", "retrieve_assets.py", "update_canon.py"],
    },
    "progression_view": {
        "schema": "published_views/progression_view.schema.json",
        "producer": "scripts/bridge/story_setup_compiler.py",
        "consumers": ["chapter_room.py", "build_permission_pack.py", "compile_context.py", "update_canon.py"],
    },
    "authoring_view": {
        "schema": "published_views/authoring_view.schema.json",
        "producer": "scripts/bridge/authoring_setup_compiler.py",
        "consumers": [
            "chapter_room.py",
            "scene_room.py",
            "compile_context.py",
            "export_prompt_pack.py",
            "review_chapter.py",
            "finalize_chapter.py",
        ],
    },
}


def view_ids() -> list[str]:
    return list(VIEW_CONTRACTS)


def build_published_view_registry(chapter_ids: list[str]) -> dict[str, Any]:
    return {
        "schema_version": V2_SCHEMA_VERSION,
        "generated_at": current_timestamp(),
        "base_views": {
            view_id: {
                "path": f"published/base_views/{view_id}.json",
                "schema": contract["schema"],
                "producer": contract["producer"],
                "consumers": contract["consumers"],
            }
            for view_id, contract in VIEW_CONTRACTS.items()
        },
        "effective_views": {
            view_id: {
                "path": f"published/effective_views/{view_id}.json",
                "schema": contract["schema"],
                "producer": "scripts/bridge/merge_runtime_facts.py",
                "consumers": contract["consumers"],
            }
            for view_id, contract in VIEW_CONTRACTS.items()
        },
        "compiled_packs": {
            chapter_id: {
                "path": f"published/compiled/chapters/{chapter_id}",
                "schema": "published_views/compiled_pack_manifest.schema.json",
                "producer": "scripts/bridge/rebuild_published_views.py",
                "consumers": ["draft-chapter", "review_chapter.py", "export_prompt_pack.py"],
            }
            for chapter_id in chapter_ids
        },
    }


def write_published_view_registry(project_root: Path, chapter_ids: list[str]) -> dict[str, Any]:
    payload = build_published_view_registry(chapter_ids)
    write_json(published_root(project_root) / "published_view_registry.json", payload)
    return payload
