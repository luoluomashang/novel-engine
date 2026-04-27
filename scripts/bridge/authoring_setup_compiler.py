from __future__ import annotations

from pathlib import Path
from typing import Any

from scripts.common import (
    V2_SCHEMA_VERSION,
    authoring_setup_root,
    current_timestamp,
    get_project_root,
    published_base_views_root,
    read_json,
    read_json_if_exists,
    relative_project_path,
    story_setup_root,
    write_json,
)
from scripts.source_assets.authoring_asset_builders import build_authoring_setup_assets
from scripts.source_assets.source_asset_manifest import build_asset_manifest, write_asset_manifest


AUTHORING_ASSET_FILENAMES = {
    "project_playbook": "project_playbook_asset.json",
    "input_policy": "input_interpretation_policy.json",
    "output_policy": "output_sidecar_contract.json",
    "failure_mode_policy": "failure_mode_policy.json",
    "planning_branch_registry": "planning_branch_registry.json",
}


def compile_authoring_setup(
    *,
    project_id: str | None = None,
    project_root: Path | None = None,
    build_id: str,
) -> dict[str, Any]:
    root = project_root or get_project_root(project_id or "")
    timestamp = current_timestamp()
    setup_root = authoring_setup_root(root)
    ensure_authoring_setup_assets(root)

    project_playbook = read_json(setup_root / "project_playbook_asset.json")
    input_policy = read_json(setup_root / "input_interpretation_policy.json")
    output_policy = read_json(setup_root / "output_sidecar_contract.json")
    failure_mode_policy = read_json(setup_root / "failure_mode_policy.json")
    planning_branch_registry = read_json(setup_root / "planning_branch_registry.json")

    authoring_view = {
        "schema_version": V2_SCHEMA_VERSION,
        "view_id": "authoring_view",
        "layer": "base",
        "build_id": build_id,
        "generated_at": timestamp,
        "consumer_ready": True,
        "project_playbook": _project_playbook_projection(project_playbook),
        "input_policy": _input_policy_projection(input_policy),
        "output_policy": _output_policy_projection(output_policy),
        "failure_mode_policy": _failure_mode_policy_projection(failure_mode_policy),
        "planning_branch_modes": _planning_branch_modes_projection(planning_branch_registry),
        "compile_hints": {
            "source_asset_lane": "source_assets/authoring_setup",
            "consumer_boundary": "published/effective_views/authoring_view.json",
            "raw_asset_read_for_consumers": "forbidden",
        },
        "summary_zh": "authoring setup 已投影为项目级写法基线、输入解释、sidecar、失败模式与 planning branch consumer contract。",
    }
    write_json(published_base_views_root(root) / "authoring_view.json", authoring_view)
    return {
        "build_id": build_id,
        "view_ids": ["authoring_view"],
        "source_asset_refs": _source_asset_refs(root, setup_root),
    }


def ensure_authoring_setup_assets(project_root: Path) -> None:
    setup_root = authoring_setup_root(project_root)
    story_root = story_setup_root(project_root)
    story_setup_brief = read_json_if_exists(story_root / "story_setup_brief.json", {})
    story_core_asset = read_json_if_exists(story_root / "story_core_asset.json", {})
    existing_assets = {
        key: read_json_if_exists(setup_root / filename, {})
        for key, filename in AUTHORING_ASSET_FILENAMES.items()
    }
    assets = build_authoring_setup_assets(
        project_id=project_root.name,
        story_setup_brief=story_setup_brief,
        story_core_asset=story_core_asset,
        existing_project_playbook=existing_assets["project_playbook"],
        existing_input_policy=existing_assets["input_policy"],
        existing_output_policy=existing_assets["output_policy"],
        existing_failure_mode_policy=existing_assets["failure_mode_policy"],
        existing_branch_registry=existing_assets["planning_branch_registry"],
    )
    for key, filename in AUTHORING_ASSET_FILENAMES.items():
        path = setup_root / filename
        if not path.exists():
            write_json(path, assets[key])

    output_files = [setup_root / filename for filename in AUTHORING_ASSET_FILENAMES.values()]
    manifest = build_asset_manifest(
        project_root,
        asset_bundle_id=f"authoring-setup:{project_root.name}",
        producer_stage="authoring_setup",
        source_files=[story_root / "story_setup_brief.json", story_root / "story_core_asset.json"],
        output_files=output_files,
        depends_on=["source_assets/story_setup/story_setup_brief.json", "source_assets/story_setup/story_core_asset.json"],
        status="ready",
        extra_fields={
            "projection_targets": ["authoring_view"],
            "published_view_targets": ["authoring_view"],
            "consumer_contracts": {
                "chapter_room": ["published/effective_views/authoring_view.json"],
                "scene_room": ["published/effective_views/authoring_view.json"],
                "compile_context": ["published/effective_views/authoring_view.json"],
                "export_prompt_pack": ["published/effective_views/authoring_view.json"],
                "review_chapter": ["published/effective_views/authoring_view.json"],
            },
            "compile_hints": {
                "compiler": "scripts/bridge/authoring_setup_compiler.py",
                "rebuild": "scripts/bridge/rebuild_published_views.py",
                "consumer_boundary": "published/effective_views/authoring_view.json",
                "source_asset_layout": list(AUTHORING_ASSET_FILENAMES.values()),
            },
        },
    )
    write_asset_manifest(setup_root / "authoring_setup_manifest.json", manifest)


def _project_playbook_projection(asset: dict[str, Any]) -> dict[str, Any]:
    return {
        key: asset.get(key)
        for key in [
            "platform_target",
            "target_reader_profile",
            "core_payoff_loop",
            "tone_baseline",
            "dialogue_density_target",
            "must_have",
            "must_avoid",
            "pruning_rules",
            "branch_mode_preferences",
            "consumer_routes",
        ]
    }


def _input_policy_projection(asset: dict[str, Any]) -> dict[str, Any]:
    return {
        key: asset.get(key)
        for key in [
            "user_agency_mode",
            "action_attempt_translation",
            "dialogue_integration_mode",
            "decision_boundary",
            "auto_action_forbidden_types",
            "implicit_expansion_rules",
            "ooc_filter_rules",
            "retry_when_ambiguous",
        ]
    }


def _output_policy_projection(asset: dict[str, Any]) -> dict[str, Any]:
    return {
        key: asset.get(key)
        for key in [
            "summary_policy",
            "state_delta_policy",
            "option_policy",
            "display_block_policy",
            "trigger_rules",
            "meta_leak_forbidden",
            "writer_visible_only_blocks",
            "chapter_end_policy",
        ]
    }


def _failure_mode_policy_projection(asset: dict[str, Any]) -> dict[str, Any]:
    return {
        key: asset.get(key)
        for key in [
            "planning_blacklist",
            "draft_blacklist",
            "final_review_blacklist",
            "hard_banned_patterns",
            "rewrite_not_rephrase_rules",
            "allowlist_exceptions",
            "stage_bindings",
            "review_routes",
        ]
    }


def _planning_branch_modes_projection(asset: dict[str, Any]) -> list[dict[str, Any]]:
    modes = asset.get("modes", [])
    if not isinstance(modes, list):
        return []
    return [
        {
            key: mode.get(key)
            for key in [
                "mode_id",
                "mode_name",
                "stage_scope",
                "target_effect",
                "can_change_end_goal",
                "requires_user_confirm",
                "forbidden_changes",
                "output_contract",
            ]
        }
        for mode in modes
        if isinstance(mode, dict)
    ]


def _source_asset_refs(root: Path, setup_root: Path) -> list[str]:
    refs = [relative_project_path(root, setup_root / "authoring_setup_manifest.json")]
    refs.extend(
        relative_project_path(root, setup_root / filename)
        for filename in AUTHORING_ASSET_FILENAMES.values()
    )
    return refs
