from __future__ import annotations

from typing import Any

from scripts.bridge.rebuild_published_views import rebuild_published_views
from scripts.common import (
    apply_pending_confirmation,
    authoring_setup_root,
    canonical_stage_id,
    clear_failed_confirmation,
    current_timestamp,
    get_project_root,
    read_json_if_exists,
    read_pending_confirmation,
    record_failed_confirmation,
    stage_name,
    story_setup_root,
    update_workflow_stage,
    write_pending_confirmation,
)
from scripts.source_assets.authoring_asset_builders import build_authoring_setup_assets
from scripts.transactions import FileTransaction, use_file_transaction
from scripts.validate_stage_schemas import validate_stage_schemas


AUTHORING_SCOPES = {
    "bundle",
    "playbook",
    "input-policy",
    "output-policy",
    "failure-mode-policy",
    "branch-registry",
}

SCOPE_TO_ASSET = {
    "playbook": ("project_playbook", "source_assets/authoring_setup/project_playbook_asset.json"),
    "input-policy": ("input_policy", "source_assets/authoring_setup/input_interpretation_policy.json"),
    "output-policy": ("output_policy", "source_assets/authoring_setup/output_sidecar_contract.json"),
    "failure-mode-policy": ("failure_mode_policy", "source_assets/authoring_setup/failure_mode_policy.json"),
    "branch-registry": ("planning_branch_registry", "source_assets/authoring_setup/planning_branch_registry.json"),
}


def authoring_room(project_id: str, scope: str = "bundle") -> dict[str, Any]:
    project_root = get_project_root(project_id)
    requested_scope = _normalize_authoring_scope(scope)
    story_root = story_setup_root(project_root)
    setup_root = authoring_setup_root(project_root)
    assets = build_authoring_setup_assets(
        project_id=project_id,
        story_setup_brief=read_json_if_exists(story_root / "story_setup_brief.json", {}),
        story_core_asset=read_json_if_exists(story_root / "story_core_asset.json", {}),
        existing_project_playbook=read_json_if_exists(setup_root / "project_playbook_asset.json", {}),
        existing_input_policy=read_json_if_exists(setup_root / "input_interpretation_policy.json", {}),
        existing_output_policy=read_json_if_exists(setup_root / "output_sidecar_contract.json", {}),
        existing_failure_mode_policy=read_json_if_exists(setup_root / "failure_mode_policy.json", {}),
        existing_branch_registry=read_json_if_exists(setup_root / "planning_branch_registry.json", {}),
    )
    proposed_files = _authoring_proposed_files(assets, requested_scope)
    proposal_id = f"authoring_setup:{requested_scope}:{current_timestamp()}"
    proposal_summary = (
        f"authoring_setup 提案已生成（scope={requested_scope}），确认后会写入正式 authoring source assets，"
        "重建 authoring_view 并刷新 published views。"
    )
    proposal_path = write_pending_confirmation(
        project_root,
        stage_id="authoring_setup",
        summary=proposal_summary,
        proposed_files=proposed_files,
        proposal_id=proposal_id,
        proposal_scope=requested_scope,
        asset_type="authoring_setup",
        asset_ids=[requested_scope],
        target_paths=[item["path"] for item in proposed_files],
        requires_view_rebuild=True,
        requires_schema_validation=True,
        requires_workflow_update=True,
        preview={
            "scope": requested_scope,
            "target_paths": [item["path"] for item in proposed_files],
        },
    )
    update_workflow_stage(
        project_root,
        stage_id="authoring_setup",
        summary=proposal_summary,
        recommended_next=["confirm-stage"],
        status="pending_confirmation",
        pending_user_confirmation=True,
        confirmation_context={
            "stage_id": "authoring_setup",
            "proposal_id": proposal_id,
            "proposal_scope": requested_scope,
            "proposal_file": str(proposal_path.relative_to(project_root)),
        },
    )
    return {
        "project_id": project_id,
        "pending_confirmation": True,
        "summary": proposal_summary,
    }


def confirm_authoring_setup(project_id: str, scope: str = "bundle") -> dict[str, Any]:
    project_root = get_project_root(project_id)
    proposal_payload = read_pending_confirmation(project_root, "authoring_setup")
    if not proposal_payload:
        raise FileNotFoundError("未找到待确认提案：authoring_setup")
    requested_scope = _normalize_authoring_scope(scope)
    proposal_scope = _normalize_authoring_scope(str(proposal_payload.get("proposal_scope") or "bundle"))
    if proposal_scope != requested_scope:
        raise ValueError(f"当前待确认 proposal_scope={proposal_scope}，不能按 {requested_scope} 确认。")

    transaction = FileTransaction()
    try:
        with use_file_transaction(transaction):
            apply_pending_confirmation(project_root, "authoring_setup")
            rebuild_result = rebuild_published_views(project_id)
            validation_result = validate_stage_schemas(project_id, active_stage_id="authoring_setup")
            if not validation_result["passed"]:
                raise RuntimeError(f"authoring_setup confirm 后的 schema 校验失败：{validation_result['report_file']}")
            next_stage, summary, recommended_next = _post_authoring_publish_state(project_root, requested_scope)
            update_workflow_stage(
                project_root,
                stage_id=next_stage,
                summary=summary,
                recommended_next=recommended_next,
                completed_stage_id="authoring_setup",
                confirmation_context={
                    "stage_id": "authoring_setup",
                    "proposal_id": proposal_payload.get("proposal_id", ""),
                    "proposal_scope": requested_scope,
                    "build_id": rebuild_result.get("build_id", ""),
                },
            )
    except Exception as exc:
        transaction.rollback()
        record_failed_confirmation(
            project_root,
            stage_id="authoring_setup",
            error=str(exc),
            proposal_payload=proposal_payload,
        )
        raise
    transaction.commit()
    clear_failed_confirmation(project_root)
    return {
        "project_id": project_id,
        "summary": f"authoring_setup 已确认（scope={requested_scope}）：source assets 与 authoring_view 已正式刷新。",
    }


def _authoring_proposed_files(assets: dict[str, Any], scope: str) -> list[dict[str, Any]]:
    if scope == "bundle":
        return [
            {"path": path, "kind": "json", "content": assets[key]}
            for key, path in SCOPE_TO_ASSET.values()
        ]
    key, path = SCOPE_TO_ASSET[scope]
    return [{"path": path, "kind": "json", "content": assets[key]}]


def _post_authoring_publish_state(project_root, scope: str) -> tuple[str, str, list[str]]:
    current_stage = read_json_if_exists(project_root / "workflow/current_stage.json", {})
    current_stage_id = canonical_stage_id(str(current_stage.get("stage_id", "")))
    if not current_stage_id or current_stage_id == "authoring_setup":
        return (
            "chapter_planning",
            "authoring_setup 已确认，下一步建议进入“章节规划”。",
            ["chapter-room"],
        )
    return (
        current_stage_id,
        f"authoring_setup scoped publish 已完成（scope={scope}），当前阶段保持为“{stage_name(current_stage_id)}”。",
        current_stage.get("recommended_next", []),
    )


def _normalize_authoring_scope(scope: str | None) -> str:
    normalized = str(scope or "bundle").strip() or "bundle"
    if normalized not in AUTHORING_SCOPES:
        allowed = "|".join(sorted(AUTHORING_SCOPES))
        raise ValueError(f"authoring_setup 仅支持 --scope {allowed}。")
    return normalized
