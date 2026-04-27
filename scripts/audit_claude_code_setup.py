from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from scripts.common import ENGINE_ROOT, write_json

CLAUDE_DIR = ENGINE_ROOT / ".claude"
CLAUDE_MD_PATH = ENGINE_ROOT / "CLAUDE.md"
SKILLS_DIR = CLAUDE_DIR / "skills"
AGENTS_DIR = CLAUDE_DIR / "agents"
SETTINGS_PATH = CLAUDE_DIR / "settings.json"

REQUIRED_SKILLS = {
    "init-project",
    "analyze-reference",
    "build-dna",
    "story-room",
    "authoring-room",
    "character-room",
    "worldbook-room",
    "chapter-room",
    "scene-room",
    "plan-revise",
    "compile-context",
    "draft-chapter",
    "review-chapter",
    "rewrite-chunk",
    "finalize-chapter",
    "update-canon",
}

REQUIRED_AGENTS = {
    "orchestrator",
    "style-miner",
    "requirement-analyst",
    "story-architect",
    "character-designer",
    "worldbook-designer",
    "playbook-architect",
    "input-policy-designer",
    "output-contract-designer",
    "failure-mode-policy-designer",
    "branch-mode-designer",
    "asset-reviser",
    "canon-librarian",
    "chapter-requirement-analyst",
    "chapter-architect",
    "scene-architect",
    "beat-designer",
    "plan-reviser",
    "chapter-planner",
    "scene-planner",
    "draft-writer",
    "guard-agent",
    "annotation-agent",
    "rewrite-agent",
}

EXPECTED_SKILL_DISABLE_MODEL_INVOCATION = {
    "chapter-room": False,
    "scene-room": False,
    "plan-revise": False,
}

EXPECTED_SKILL_SNIPPETS = {
    "init-project": [
        "python app.py bootstrap",
        "workflow/current_stage.json",
        "source_assets/story_setup/story_core_asset.json",
        "source_assets/story_setup/story_setup_brief.json",
        "runtime_facts/chapter_deltas/ch001.json",
    ],
    "analyze-reference": [
        "style-miner",
        "不要运行 `python app.py analyze-reference`",
        "source_assets/reference_analysis/reference_manifest.json",
        "source_assets/reference_analysis/reference_summary.json",
        "source_assets/reference_analysis/reports",
    ],
    "build-dna": [
        "style-miner",
        "不要运行 `python app.py build-dna`",
        "source_assets/reference_analysis/reference_summary.json",
        "source_assets/reference_analysis/reports",
        "source_assets/dna/dna_manifest.json",
        "source_assets/dna/style_dna.json",
    ],
    "story-room": [
        "python app.py story-room",
        "python app.py confirm-stage",
        "requirement-analyst",
        "story-architect",
        "character-designer",
        "worldbook-designer",
        "asset-reviser",
        "source_assets/story_setup/story_setup_brief.json",
        "source_assets/story_setup/story_core_asset.json",
        "character_cards/manifest.json",
        "worldbook_entries/manifest.json",
        "published/effective_views/story_view.json",
        "workflow/view_readiness_report.json",
        "--scope bundle",
        "--scope character-card",
        "--scope worldbook-entry",
    ],
    "authoring-room": [
        "python app.py authoring-room",
        "python app.py confirm-stage",
        "playbook-architect",
        "input-policy-designer",
        "output-contract-designer",
        "failure-mode-policy-designer",
        "branch-mode-designer",
        "asset-reviser",
        "source_assets/authoring_setup/project_playbook_asset.json",
        "source_assets/authoring_setup/input_interpretation_policy.json",
        "source_assets/authoring_setup/output_sidecar_contract.json",
        "source_assets/authoring_setup/failure_mode_policy.json",
        "source_assets/authoring_setup/planning_branch_registry.json",
        "published/effective_views/authoring_view.json",
        "--scope playbook",
        "--scope input-policy",
        "--scope output-policy",
        "--scope failure-mode-policy",
        "--scope branch-registry",
    ],
    "character-room": [
        "character-designer",
        "asset-reviser",
        "character_cards/manifest.json",
        "lifecycle_status",
        "--scope character-card",
    ],
    "worldbook-room": [
        "worldbook-designer",
        "asset-reviser",
        "worldbook_entries/manifest.json",
        "binding_scope",
        "enabled",
        "lifecycle_status",
        "--scope worldbook-entry",
    ],
    "chapter-room": [
        "python app.py chapter-room",
        "python app.py confirm-stage",
        "chapter-requirement-analyst",
        "chapter-architect",
        "plan-reviser",
        "--plan-source",
        "--proposal-scope",
        "planning_manifest.json",
        "chapter_plan_source.json",
        "chapter_alignment_card.json",
        "published/effective_views/story_view.json",
        "published/effective_views/progression_view.json",
        "published/effective_views/authoring_view.json",
    ],
    "scene-room": [
        "python app.py scene-room",
        "python app.py confirm-stage",
        "scene-architect",
        "beat-designer",
        "plan-reviser",
        "--plan-source",
        "--revision-mode",
        "planning_manifest.json",
        "scene_plan_source.json",
        "context_permission_source.json",
        "published/effective_views/story_view.json",
        "published/effective_views/thread_view.json",
        "published/effective_views/authoring_view.json",
    ],
    "plan-revise": [
        "plan-reviser",
        "field_patches",
        "target_plan_type",
        "trial_report.json",
        "review_report.json",
        "chapter_plan_source.json",
        "scene_plan_source.json",
        "python app.py chapter-room",
        "python app.py scene-room",
        "--discussion-ref",
        "不要直接 patch 正式 `chapter_goal.json`",
    ],
    "compile-context": ["canon-librarian", "python app.py compile-context", "published/compiled/chapters"],
    "draft-chapter": ["draft-writer", "published/compiled/chapters", "不要运行 `python app.py draft-chapter`"],
    "review-chapter": ["guard-agent", "annotation-agent", "review_report.json"],
    "rewrite-chunk": ["rewrite-agent", "fix-local-continuity", "不要运行 `python app.py rewrite-chunk`"],
    "finalize-chapter": ["runtime_facts/chapter_deltas", "view_change_evidence", "不要运行 `python app.py finalize-chapter`"],
    "update-canon": ["python app.py update-canon", "runtime_facts/apply_reports", "禁止行为：不要跳过 runtime facts"],
    "booming": ["python app.py booming", "planning_branches", "merge-planning-branch", "authoring_view.json"],
    "same-goal-amplifier": ["python app.py same-goal-amplifier", "planning_branches", "merge-planning-branch", "不要改变章末目标"],
}

FORBIDDEN_SKILL_SNIPPETS = {
    "init-project": [
        "projects/$0/canon/",
        "canon/story_promise.json",
    ],
    "analyze-reference": [
        "projects/$0/analysis/",
        "projects/$0/references/parsed/",
    ],
    "build-dna": [
        "projects/$0/analysis/",
    ],
    "story-room": [
        "projects/$0/analysis/",
        "projects/$0/canon/",
        "projects/$0/analysis/style_dna.json",
        "projects/$0/canon/story_promise.json",
        "写出 story_promise 与初始 canon",
        "character_cards.json",
        "worldbook_entries.json",
    ],
    "authoring-room": [
        "projects/$0/canon/",
        "projects/$0/analysis/",
        "published/effective_views/authoring_view.json` 直接写",
    ],
    "chapter-room": [
        "projects/$0/canon/story_promise.json",
        "规划必须只依赖 canon 热状态",
    ],
    "scene-room": [
        "projects/$0/canon/story_promise.json",
        "context_permission.json",
    ],
    "character-room": [
        "character_cards.json",
        "projects/$0/source_assets/story_setup/character_cards.json",
        "projects/$0/source_assets/story_setup/worldbook_entries.json",
    ],
    "worldbook-room": [
        "worldbook_entries.json",
        "projects/$0/source_assets/story_setup/character_cards.json",
        "projects/$0/source_assets/story_setup/worldbook_entries.json",
    ],
}

EXPECTED_AGENT_SNIPPETS = {
    "orchestrator": [
        "workflow/current_stage.json",
        "workflow/progress.json",
        "requirement-analyst",
        "story-architect",
        "character-designer",
        "worldbook-designer",
        "playbook-architect",
        "input-policy-designer",
        "output-contract-designer",
        "failure-mode-policy-designer",
        "branch-mode-designer",
        "asset-reviser",
        "chapter-requirement-analyst",
        "chapter-architect",
        "scene-architect",
        "beat-designer",
        "plan-reviser",
        "/plan-revise",
        "authoring-room",
        "confirm-stage authoring_setup",
        "trial_report.json",
        "confirm-stage",
        "proposal",
        "materialize",
        "回归脚本只用于验收和测试",
    ],
    "chapter-requirement-analyst": ["user_intent_summary", "must_hit_events", "open questions", "proposal-only"],
    "chapter-architect": ["chapter_plan_source", "candidate_scene_axes", "alignment_notes", "proposal-only"],
    "scene-architect": ["scene_plan_source", "beat_strategy", "permission_intent", "proposal-only"],
    "beat-designer": ["beat_candidates", "reveal_budget", "writer_pressure_notes", "proposal-only"],
    "plan-reviser": ["field_patches", "proposal_scope", "needs_reconfirm", "proposal-only"],
    "chapter-planner": ["published/effective_views/story_view.json", "published/effective_views/progression_view.json"],
    "scene-planner": ["published/effective_views/story_view.json", "published/effective_views/thread_view.json"],
    "requirement-analyst": ["title_candidates", "open_questions", "assumptions", "proposal-only"],
    "story-architect": ["platform_promise", "reader_payoff_cycle", "consumer_routes", "proposal-only"],
    "character-designer": ["lifecycle_status", "relationship_edges", "discussion_summary", "proposal-only"],
    "worldbook-designer": ["binding_scope", "reveal_policy", "lifecycle_status", "proposal-only"],
    "playbook-architect": ["reader_effect_baseline", "narrative_stance", "must_keep_constraints", "proposal-only"],
    "input-policy-designer": ["source_priority_rules", "ambiguity_handling", "assumption_policy", "proposal-only"],
    "output-contract-designer": ["writer_contract_sections", "audit_sidecar_fields", "rewrite_not_rephrase_rules", "proposal-only"],
    "failure-mode-policy-designer": ["planning_blacklist", "draft_blacklist", "review_checklist", "hard_banned_patterns", "proposal-only"],
    "branch-mode-designer": ["planning_branch_modes", "proposal_contract", "merge_constraints", "proposal-only"],
    "asset-reviser": ["field_patches", "change_reason", "needs_reconfirm", "proposal-only", "authoring_setup"],
}

FORBIDDEN_AGENT_SNIPPETS: dict[str, list[str]] = {}

CLAUDE_REQUIRED_SNIPPETS = [
    "/character-room",
    "/worldbook-room",
    "/authoring-room",
    "/plan-revise",
    "confirm-stage story_setup --scope bundle|character-card|worldbook-entry --asset-id ...",
    "confirm-stage authoring_setup --scope bundle|playbook|input-policy|output-policy|failure-mode-policy|branch-registry",
    "requirement-analyst",
    "story-architect",
    "playbook-architect",
    "input-policy-designer",
    "output-contract-designer",
    "failure-mode-policy-designer",
    "branch-mode-designer",
    "chapter-requirement-analyst",
    "chapter-architect",
    "scene-architect",
    "beat-designer",
    "plan-reviser",
    "discussion 型 subagent 只允许输出 proposal",
    "published/effective_views/story_view.json",
    "published/effective_views/authoring_view.json",
    "source_assets/authoring_setup",
    "chapter_plan_source.json",
    "scene_plan_source.json",
    "trial_report.json",
]


def audit_claude_code_setup(output_file: str | Path | None = None) -> dict[str, Any]:
    issues: list[dict[str, Any]] = []
    checks: list[dict[str, Any]] = []

    settings = _load_settings(issues)
    _audit_claude_md(issues, checks)
    default_agent = settings.get("agent") if isinstance(settings, dict) else None
    checks.append(
        {
            "id": "settings.default_agent",
            "description": "默认 agent 指向 orchestrator",
            "passed": default_agent == "orchestrator",
        }
    )
    if default_agent != "orchestrator":
        issues.append(
            {
                "type": "default_agent_mismatch",
                "severity": "high",
                "message": "`.claude/settings.json` 未把默认 agent 指向 orchestrator。",
                "details": {"actual": default_agent},
            }
        )

    skill_results = _audit_skills(issues, checks)
    agent_results = _audit_agents(issues, checks)

    passed = not issues and all(item["passed"] for item in checks)
    payload = {
        "passed": passed,
        "summary": (
            "Claude Code 配置审计通过：skills、agents 与默认 orchestrator wiring 已就绪。"
            if passed
            else "Claude Code 配置审计未通过，请查看 claude_code_audit.json 中的 issues。"
        ),
        "settings": settings,
        "skills": skill_results,
        "agents": agent_results,
        "checks": checks,
        "issues": issues,
    }

    if output_file is not None:
        write_json(Path(output_file), payload)
    return payload


def _audit_skills(
    issues: list[dict[str, Any]],
    checks: list[dict[str, Any]],
) -> dict[str, Any]:
    skill_payloads: list[dict[str, Any]] = []
    seen_names: set[str] = set()

    for skill_file in sorted(SKILLS_DIR.glob("*/SKILL.md")):
        folder_name = skill_file.parent.name
        frontmatter, body = _read_frontmatter(skill_file, issues, "skill")
        record = {
            "file": str(skill_file),
            "folder": folder_name,
            "name": frontmatter.get("name"),
            "description": frontmatter.get("description"),
            "disable_model_invocation": frontmatter.get("disable-model-invocation"),
        }
        skill_payloads.append(record)

        name_matches = frontmatter.get("name") == folder_name
        description_present = bool(frontmatter.get("description"))
        expected_disabled = EXPECTED_SKILL_DISABLE_MODEL_INVOCATION.get(folder_name, True)
        disabled_matches = frontmatter.get("disable-model-invocation") is expected_disabled

        checks.append(
            {
                "id": f"skill.{folder_name}.frontmatter",
                "description": f"skill {folder_name} 含有合法 frontmatter",
                "passed": name_matches and description_present and disabled_matches,
            }
        )
        if name_matches:
            seen_names.add(folder_name)
        else:
            issues.append(
                {
                    "type": "skill_name_mismatch",
                    "severity": "high",
                    "message": f"skill `{folder_name}` 的 frontmatter name 与目录名不一致。",
                    "details": {"actual": frontmatter.get("name")},
                }
            )
        if not description_present:
            issues.append(
                {
                    "type": "skill_missing_description",
                    "severity": "high",
                    "message": f"skill `{folder_name}` 缺少 description。",
                }
            )
        if not disabled_matches:
            issues.append(
                {
                    "type": "skill_disable_model_invocation_mismatch",
                    "severity": "medium",
                    "message": f"skill `{folder_name}` 的 disable-model-invocation 与预期不一致。",
                    "details": {"expected": expected_disabled, "actual": frontmatter.get("disable-model-invocation")},
                }
            )

        single_definition = not _has_embedded_definition(body)
        checks.append(
            {
                "id": f"skill.{folder_name}.single_definition",
                "description": f"skill {folder_name} 只保留一套正式定义",
                "passed": single_definition,
            }
        )
        if not single_definition:
            issues.append(
                {
                    "type": "skill_duplicate_definition",
                    "severity": "high",
                    "message": f"skill `{folder_name}` 文件内存在第二套 frontmatter 或嵌入式旧定义。",
                    "details": str(skill_file),
                }
            )

        expected_snippets = EXPECTED_SKILL_SNIPPETS.get(folder_name, [])
        snippet_passed = all(snippet in body for snippet in expected_snippets)
        checks.append(
            {
                "id": f"skill.{folder_name}.routing",
                "description": f"skill {folder_name} 包含预期的 Claude Code 路由约束",
                "passed": snippet_passed,
            }
        )
        if not snippet_passed:
            issues.append(
                {
                    "type": "skill_routing_gap",
                    "severity": "medium",
                    "message": f"skill `{folder_name}` 缺少关键的子代理或禁用脚本约束。",
                    "details": expected_snippets,
                }
            )

        forbidden_snippets = FORBIDDEN_SKILL_SNIPPETS.get(folder_name, [])
        v2_only = not any(snippet in body for snippet in forbidden_snippets)
        checks.append(
            {
                "id": f"skill.{folder_name}.v2_only",
                "description": f"skill {folder_name} 只包含 v2 正式路径与 contract",
                "passed": v2_only,
            }
        )
        if not v2_only:
            issues.append(
                {
                    "type": "skill_non_v2_contract_detected",
                    "severity": "high",
                    "message": f"skill `{folder_name}` 仍包含非 v2 正式路径或 contract。",
                    "details": forbidden_snippets,
                }
            )

        contract_passed = _contains_contract_sections(body, ["## 阶段产物契约", "输入文件", "输出文件", "禁止行为"])
        checks.append(
            {
                "id": f"skill.{folder_name}.contract",
                "description": f"skill {folder_name} 写明阶段产物契约",
                "passed": contract_passed,
            }
        )
        if not contract_passed:
            issues.append(
                {
                    "type": "skill_contract_gap",
                    "severity": "medium",
                    "message": f"skill `{folder_name}` 缺少阶段产物契约说明。",
                    "details": ["## 阶段产物契约", "输入文件", "输出文件", "禁止行为"],
                }
            )

    missing_skills = sorted(REQUIRED_SKILLS - seen_names)
    checks.append(
        {
            "id": "skills.required_set",
            "description": "14 个工作流 skills 全部存在",
            "passed": not missing_skills,
        }
    )
    if missing_skills:
        issues.append(
            {
                "type": "missing_skills",
                "severity": "high",
                "message": "存在缺失的工作流 skill。",
                "details": missing_skills,
            }
        )

    return {
        "count": len(skill_payloads),
        "required_count": len(REQUIRED_SKILLS),
        "items": skill_payloads,
    }


def _audit_agents(
    issues: list[dict[str, Any]],
    checks: list[dict[str, Any]],
) -> dict[str, Any]:
    agent_payloads: list[dict[str, Any]] = []
    seen_names: set[str] = set()

    for agent_file in sorted(AGENTS_DIR.glob("*.md")):
        file_stem = agent_file.stem
        frontmatter, body = _read_frontmatter(agent_file, issues, "agent")
        record = {
            "file": str(agent_file),
            "name": frontmatter.get("name"),
            "description": frontmatter.get("description"),
            "tools": frontmatter.get("tools"),
        }
        agent_payloads.append(record)

        name_matches = frontmatter.get("name") == file_stem
        description_present = bool(frontmatter.get("description"))
        checks.append(
            {
                "id": f"agent.{file_stem}.frontmatter",
                "description": f"agent {file_stem} 含有合法 frontmatter",
                "passed": name_matches and description_present,
            }
        )
        if name_matches:
            seen_names.add(file_stem)
        else:
            issues.append(
                {
                    "type": "agent_name_mismatch",
                    "severity": "high",
                    "message": f"agent `{file_stem}` 的 frontmatter name 与文件名不一致。",
                    "details": {"actual": frontmatter.get("name")},
                }
            )
        if not description_present:
            issues.append(
                {
                    "type": "agent_missing_description",
                    "severity": "high",
                    "message": f"agent `{file_stem}` 缺少 description。",
                }
            )

        single_definition = not _has_embedded_definition(body)
        checks.append(
            {
                "id": f"agent.{file_stem}.single_definition",
                "description": f"agent {file_stem} 只保留一套正式定义",
                "passed": single_definition,
            }
        )
        if not single_definition:
            issues.append(
                {
                    "type": "agent_duplicate_definition",
                    "severity": "high",
                    "message": f"agent `{file_stem}` 文件内存在第二套 frontmatter 或嵌入式旧定义。",
                    "details": str(agent_file),
                }
            )

        expected_snippets = EXPECTED_AGENT_SNIPPETS.get(file_stem, [])
        snippet_passed = all(snippet in body or snippet in str(frontmatter.get("tools", "")) for snippet in expected_snippets)
        checks.append(
            {
                "id": f"agent.{file_stem}.routing",
                "description": f"agent {file_stem} 包含预期职责或工具约束",
                "passed": snippet_passed,
            }
        )
        if not snippet_passed:
            issues.append(
                {
                    "type": "agent_routing_gap",
                    "severity": "medium",
                    "message": f"agent `{file_stem}` 缺少关键职责或工具声明。",
                    "details": expected_snippets,
                }
            )

        forbidden_snippets = FORBIDDEN_AGENT_SNIPPETS.get(file_stem, [])
        v2_only = not any(snippet in body for snippet in forbidden_snippets)
        checks.append(
            {
                "id": f"agent.{file_stem}.v2_only",
                "description": f"agent {file_stem} 不再引用旧 direct-read 或过时 contract",
                "passed": v2_only,
            }
        )
        if not v2_only:
            issues.append(
                {
                    "type": "agent_non_v2_contract_detected",
                    "severity": "high",
                    "message": f"agent `{file_stem}` 仍包含过时的 direct-read 或旧 contract。",
                    "details": forbidden_snippets,
                }
            )

        contract_passed = _contains_contract_sections(body, ["## 可读输入", "## 交付物", "## 严格限制"])
        checks.append(
            {
                "id": f"agent.{file_stem}.contract",
                "description": f"agent {file_stem} 写明输入输出与禁止行为",
                "passed": contract_passed,
            }
        )
        if not contract_passed:
            issues.append(
                {
                    "type": "agent_contract_gap",
                    "severity": "medium",
                    "message": f"agent `{file_stem}` 缺少输入/输出/禁止行为契约。",
                    "details": ["## 可读输入", "## 交付物", "## 严格限制"],
                }
            )

    missing_agents = sorted(REQUIRED_AGENTS - seen_names)
    checks.append(
        {
            "id": "agents.required_set",
            "description": "orchestrator 与 18 个 worker/discussion agents 全部存在",
            "passed": not missing_agents,
        }
    )
    if missing_agents:
        issues.append(
            {
                "type": "missing_agents",
                "severity": "high",
                "message": "存在缺失的 Claude Code agent。",
                "details": missing_agents,
            }
        )

    return {
        "count": len(agent_payloads),
        "required_count": len(REQUIRED_AGENTS),
        "items": agent_payloads,
    }


def _load_settings(issues: list[dict[str, Any]]) -> dict[str, Any]:
    if not SETTINGS_PATH.exists():
        issues.append(
            {
                "type": "missing_settings_file",
                "severity": "high",
                "message": "缺少 `.claude/settings.json`。",
            }
        )
        return {}
    try:
        return json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        issues.append(
            {
                "type": "invalid_settings_json",
                "severity": "high",
                "message": "`.claude/settings.json` 不是合法 JSON。",
                "details": str(exc),
            }
        )
        return {}


def _audit_claude_md(
    issues: list[dict[str, Any]],
    checks: list[dict[str, Any]],
) -> None:
    if not CLAUDE_MD_PATH.exists():
        checks.append(
            {
                "id": "claude_md.exists",
                "description": "根目录 CLAUDE.md 存在",
                "passed": False,
            }
        )
        issues.append(
            {
                "type": "missing_claude_md",
                "severity": "high",
                "message": "缺少根目录 `CLAUDE.md`。",
            }
        )
        return

    body = CLAUDE_MD_PATH.read_text(encoding="utf-8")
    boundary_passed = _contains_contract_sections(body, ["## 生产路径与回归路径边界", "生产路径", "回归路径"])
    checks.append(
        {
            "id": "claude_md.boundary",
            "description": "CLAUDE.md 写明生产路径与回归路径边界",
            "passed": boundary_passed,
        }
    )
    if not boundary_passed:
        issues.append(
            {
                "type": "claude_md_boundary_gap",
                "severity": "medium",
                "message": "CLAUDE.md 缺少生产路径与回归路径边界说明。",
            }
        )

    contract_passed = all(snippet in body for snippet in CLAUDE_REQUIRED_SNIPPETS)
    checks.append(
        {
            "id": "claude_md.v2_contract",
            "description": "CLAUDE.md 已声明 discussion agents、scoped publish 与 published-view contract",
            "passed": contract_passed,
        }
    )
    if not contract_passed:
        issues.append(
            {
                "type": "claude_md_v2_contract_gap",
                "severity": "medium",
                "message": "CLAUDE.md 尚未完整声明 discussion agents、scoped publish 或 published-view contract。",
                "details": CLAUDE_REQUIRED_SNIPPETS,
            }
        )


def _contains_contract_sections(body: str, sections: list[str]) -> bool:
    return all(section in body for section in sections)


def _has_embedded_definition(body: str) -> bool:
    trimmed = body.lstrip()
    return trimmed.startswith("---\nname:") or "\n---\nname:" in body


def _read_frontmatter(
    file_path: Path,
    issues: list[dict[str, Any]],
    kind: str,
) -> tuple[dict[str, Any], str]:
    text = file_path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        issues.append(
            {
                "type": f"{kind}_missing_frontmatter",
                "severity": "high",
                "message": f"{kind} 文件缺少 YAML frontmatter。",
                "details": str(file_path),
            }
        )
        return {}, text
    end = text.find("\n---\n", 4)
    if end == -1:
        issues.append(
            {
                "type": f"{kind}_unterminated_frontmatter",
                "severity": "high",
                "message": f"{kind} 文件的 YAML frontmatter 没有正确结束。",
                "details": str(file_path),
            }
        )
        return {}, text
    frontmatter_text = text[4:end]
    body = text[end + 5 :]
    return _parse_simple_frontmatter(frontmatter_text), body


def _parse_simple_frontmatter(frontmatter_text: str) -> dict[str, Any]:
    payload: dict[str, Any] = {}
    for raw_line in frontmatter_text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, value = line.split(":", 1)
        payload[key.strip()] = _parse_scalar(value.strip())
    return payload


def _parse_scalar(value: str) -> Any:
    if not value:
        return ""
    lowered = value.lower()
    if lowered == "true":
        return True
    if lowered == "false":
        return False
    if (value.startswith('"') and value.endswith('"')) or (
        value.startswith("'") and value.endswith("'")
    ):
        return value[1:-1]
    return value
