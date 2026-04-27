from __future__ import annotations

from pathlib import Path
from typing import Any

from scripts.audit_claude_code_setup import audit_claude_code_setup
from scripts.common import ENGINE_ROOT, read_text, write_json, write_text

WORKSPACE_ROOT = ENGINE_ROOT.parent
DEFAULT_OUTPUT_ROOT = WORKSPACE_ROOT / "test" / "v2.0.1-skill-contract-regression"
PLAN_DOC = WORKSPACE_ROOT / "Novel_Engine_v2.0.1_高分交互预设与工作流技能落地方案.md"


def run_v201_skill_contract_regression(output_root: Path | None = None) -> dict[str, Any]:
    root = output_root or DEFAULT_OUTPUT_ROOT
    root.mkdir(parents=True, exist_ok=True)

    audit = audit_claude_code_setup(root / "claude_code_audit.json")
    checks = [
        _check(
            "v201.audit",
            "Claude Code audit 覆盖 authoring_setup、branch skill 与 discussion agents",
            audit.get("passed", False)
            and _audit_check_passed(audit, "skill.authoring-room.contract")
            and _audit_check_passed(audit, "skill.booming.contract")
            and _audit_check_passed(audit, "skill.same-goal-amplifier.contract")
            and _audit_check_passed(audit, "agent.playbook-architect.contract")
            and _audit_check_passed(audit, "agent.branch-mode-designer.contract"),
            audit.get("summary", ""),
        ),
        _file_snippet_check(
            "v201.skill.authoring_room",
            ENGINE_ROOT / ".claude/skills/authoring-room/SKILL.md",
            [
                "workflow/pending_confirmations/authoring_setup.json",
                "confirm-stage",
                "published/effective_views/authoring_view.json",
                "playbook-architect",
                "failure-mode-policy-designer",
                "branch-mode-designer",
                "不要绕过 `confirm-stage`",
            ],
            "authoring-room skill 写明 scoped publish 与 proposal-only contract",
        ),
        _file_snippet_check(
            "v201.skill.branch",
            ENGINE_ROOT / ".claude/skills/booming/SKILL.md",
            [
                "planning_branches",
                "merge-planning-branch",
                "不要直接写正式 `chapter_goal.json`",
                "authoring_view.json",
            ],
            "booming skill 只产出 planning branch proposal",
        ),
        _file_snippet_check(
            "v201.skill.same_goal_branch",
            ENGINE_ROOT / ".claude/skills/same-goal-amplifier/SKILL.md",
            [
                "必须保持章末目标不变",
                "planning_branches",
                "merge-planning-branch",
                "不要改变章末目标",
            ],
            "same-goal-amplifier skill 保持同终点加戏 contract",
        ),
        _file_snippet_check(
            "v201.orchestrator.authoring_route",
            ENGINE_ROOT / ".claude/agents/orchestrator.md",
            [
                "authoring_setup",
                "playbook-architect",
                "input-policy-designer",
                "output-contract-designer",
                "failure-mode-policy-designer",
                "branch-mode-designer",
                "confirm-stage authoring_setup",
                "proposal-only field patch",
            ],
            "orchestrator 已路由 authoring proposal-only discussion 链",
        ),
        _multi_file_snippet_check(
            "v201.authoring_agents",
            [
                ENGINE_ROOT / ".claude/agents/playbook-architect.md",
                ENGINE_ROOT / ".claude/agents/input-policy-designer.md",
                ENGINE_ROOT / ".claude/agents/output-contract-designer.md",
                ENGINE_ROOT / ".claude/agents/failure-mode-policy-designer.md",
                ENGINE_ROOT / ".claude/agents/branch-mode-designer.md",
                ENGINE_ROOT / ".claude/agents/asset-reviser.md",
            ],
            ["proposal-only", "## 可读输入", "## 交付物", "## 严格限制"],
            "authoring discussion agents 均具备输入/输出/禁止行为契约",
        ),
        _file_snippet_check(
            "v201.prompt_trace.authoring",
            ENGINE_ROOT / "scripts/prompt_trace.py",
            [
                "elif step_name == \"authoring_room\"",
                "elif step_name == \"confirm_authoring_setup\"",
                "authoring_view_contract_complete",
                "Authoring Contract",
                "Rewrite Not Rephrase",
            ],
            "prompt trace 已观测 authoring_setup 与下游 authoring contract",
        ),
        _combined_file_snippet_check(
            "v201.consumer_cutover",
            {
                ENGINE_ROOT / "scripts/chapter_room.py": ["authoring_view"],
                ENGINE_ROOT / "scripts/scene_room.py": ["authoring_view"],
                ENGINE_ROOT / "scripts/compile_context.py": ["authoring_view", "authoring_contract"],
                ENGINE_ROOT / "scripts/export_prompt_pack.py": ["authoring_contract", "Authoring Contract"],
                ENGINE_ROOT / "scripts/review_chapter.py": ["authoring_view", "failure_mode_policy"],
                ENGINE_ROOT / "scripts/finalize_chapter.py": ["authoring_view", "failure_mode_policy"],
            },
            "核心 consumer 已显式消费 authoring_view",
        ),
        _combined_file_snippet_check(
            "v201.failure_mode_route",
            {
                ENGINE_ROOT / "scripts/review_chapter.py": ["failure_mode_policy", "failure_mode_review"],
                ENGINE_ROOT / "scripts/finalize_chapter.py": ["failure_mode_policy", "failure_mode_review", "hard_banned_patterns"],
                ENGINE_ROOT / "scripts/export_prompt_pack.py": ["failure_mode_policy", "Authoring Contract", "Rewrite Not Rephrase"],
            },
            "failure_mode_policy 已进入 prompt/review/finalize 门禁",
        ),
        _file_snippet_check(
            "v201.focused_regression_hooks",
            ENGINE_ROOT / "scripts/regression/run_v200_focused_regressions.py",
            [
                "skill_contract_regression",
                "authoring_prompt_trace_probe",
                "failure_mode_route_probe",
                "branch_skill_contract_probe",
            ],
            "focused regressions 已包含第三轮显式探针",
        ),
        _file_snippet_check(
            "v201.acceptance_hooks",
            ENGINE_ROOT / "scripts/regression/run_v200_acceptance_test.py",
            [
                "authoring_view readiness",
                "consumer cutover",
                "branch contract",
                "final failure-mode review",
            ],
            "acceptance 已输出 v2.0.1 显式结论项",
        ),
        _file_snippet_check(
            "v201.readme",
            ENGINE_ROOT / "README.md",
            [
                "/authoring-room",
                "authoring_setup",
                "booming",
                "same-goal-amplifier",
                "run-v201-skill-contract-regression",
            ],
            "README 已同步 authoring 与 branch skill 口径",
        ),
        _file_snippet_check(
            "v201.claude_md",
            ENGINE_ROOT / "CLAUDE.md",
            [
                "/authoring-room",
                "confirm-stage authoring_setup",
                "source_assets/authoring_setup",
                "published/effective_views/authoring_view.json",
            ],
            "CLAUDE.md 已同步 authoring contract",
        ),
        _file_snippet_check(
            "v201.plan_doc",
            PLAN_DOC,
            [
                "[x] 5.",
                "[x] 6.",
                "[x] E.",
                "run-v201-skill-contract-regression",
            ],
            "v2.0.1 方案文档已回填第三轮落地状态",
        ),
    ]

    passed = all(item["passed"] for item in checks)
    payload = {
        "passed": passed,
        "output_root": str(root),
        "audit": audit,
        "checks": checks,
        "blocking_checks": [item for item in checks if not item["passed"]],
    }
    write_json(root / "skill_contract_regression.json", payload)
    write_text(root / "skill_contract_regression.md", _render_report(payload))
    return {
        "passed": passed,
        "summary": (
            "已完成 v2.0.1 skill contract regression，第三轮 skill/audit/docs contract 全部通过。"
            if passed
            else f"v2.0.1 skill contract regression 未通过，请查看 {root / 'skill_contract_regression.md'}。"
        ),
        "report_file": str(root / "skill_contract_regression.json"),
        "output_root": str(root),
    }


def _check(check_id: str, description: str, passed: bool, evidence: str) -> dict[str, Any]:
    return {
        "id": check_id,
        "description": description,
        "passed": bool(passed),
        "evidence": evidence,
    }


def _file_snippet_check(check_id: str, path: Path, snippets: list[str], description: str) -> dict[str, Any]:
    if not path.exists():
        return _check(check_id, description, False, f"missing: {path}")
    body = read_text(path)
    missing = [snippet for snippet in snippets if snippet not in body]
    return _check(check_id, description, not missing, f"missing={missing}; file={path}")


def _multi_file_snippet_check(check_id: str, paths: list[Path], snippets: list[str], description: str) -> dict[str, Any]:
    missing: list[str] = []
    for path in paths:
        if not path.exists():
            missing.append(f"{path}:<missing file>")
            continue
        body = read_text(path)
        for snippet in snippets:
            if snippet not in body:
                missing.append(f"{path.name}:{snippet}")
    return _check(check_id, description, not missing, str(missing))


def _combined_file_snippet_check(check_id: str, path_snippets: dict[Path, list[str]], description: str) -> dict[str, Any]:
    missing: list[str] = []
    for path, snippets in path_snippets.items():
        if not path.exists():
            missing.append(f"{path}:<missing file>")
            continue
        body = read_text(path)
        for snippet in snippets:
            if snippet not in body:
                missing.append(f"{path.name}:{snippet}")
    return _check(check_id, description, not missing, str(missing))


def _audit_check_passed(audit: dict[str, Any], check_id: str) -> bool:
    return any(item.get("id") == check_id and item.get("passed") for item in audit.get("checks", []))


def _render_report(payload: dict[str, Any]) -> str:
    lines = [
        "# v2.0.1 Skill Contract Regression",
        "",
        f"- Overall: {'passed' if payload['passed'] else 'failed'}",
        f"- Blocking checks: {len(payload['blocking_checks'])}",
        "",
        "## Checks",
    ]
    for item in payload["checks"]:
        lines.append(f"- [{'x' if item['passed'] else ' '}] {item['id']}: {item['description']} ({item['evidence']})")
    lines.append("")
    return "\n".join(lines)
