from __future__ import annotations

from pathlib import Path
from typing import Any

from scripts.common import published_effective_views_root, read_json_if_exists


def load_authoring_view(project_root: Path) -> dict[str, Any]:
    return read_json_if_exists(
        published_effective_views_root(project_root) / "authoring_view.json",
        {},
    )


def authoring_section(authoring_view: dict[str, Any], section: str) -> dict[str, Any]:
    payload = authoring_view.get(section, {})
    return payload if isinstance(payload, dict) else {}


def authoring_modes(authoring_view: dict[str, Any]) -> list[dict[str, Any]]:
    modes = authoring_view.get("planning_branch_modes", [])
    return [item for item in modes if isinstance(item, dict)] if isinstance(modes, list) else []


def authoring_view_ready(authoring_view: dict[str, Any]) -> bool:
    return bool(
        authoring_view.get("view_id") == "authoring_view"
        and authoring_view.get("layer")
        and isinstance(authoring_view.get("project_playbook"), dict)
        and isinstance(authoring_view.get("input_policy"), dict)
        and isinstance(authoring_view.get("output_policy"), dict)
        and isinstance(authoring_view.get("failure_mode_policy"), dict)
        and isinstance(authoring_view.get("planning_branch_modes"), list)
    )
