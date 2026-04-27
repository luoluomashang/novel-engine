from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from scripts.common import get_project_root, schemas_v2_root, write_json, write_text
from scripts.schema_loader import load_v2_schema_registry, validate_instance_against_schema
from scripts.stage_schema_registry_v2 import (
    contract_is_active,
    render_stage_schema_contracts_markdown,
    render_stage_schema_validation_markdown,
    resolve_contract_paths,
    stage_schema_contracts,
    validate_stage_schema_contracts,
)


def validate_stage_schemas(
    project_id: str,
    chapter_id: str = "ch001",
    output_file: str | None = None,
    active_stage_id: str | None = None,
) -> dict[str, Any]:
    project_root = get_project_root(project_id)
    semantic_validation = validate_stage_schema_contracts(
        project_root,
        chapter_id,
        active_stage_id=active_stage_id,
    )
    schema_validation = _validate_json_schema_contracts(
        project_root,
        chapter_id,
        active_stage_id=active_stage_id,
    )
    validation = {
        "passed": semantic_validation["passed"] and schema_validation["passed"],
        "schema_count": semantic_validation["schema_count"],
        "validated_file_count": max(
            semantic_validation["validated_file_count"],
            schema_validation["validated_file_count"],
        ),
        "schema_groups": schema_validation["groups"],
        "semantic_groups": semantic_validation["groups"],
        "groups": semantic_validation["groups"],
        "schema_violations": schema_validation["issues"],
        "semantic_violations": semantic_validation["issues"],
        "issues": [*schema_validation["issues"], *semantic_validation["issues"]],
    }
    validation.update(
        {
            "project_id": project_id,
            "chapter_id": chapter_id,
        }
    )

    default_json_path = project_root / f"logs/schema_validation_{chapter_id}.json"
    default_md_path = project_root / f"logs/schema_validation_{chapter_id}.md"
    default_contracts_path = project_root / f"logs/stage_schema_contracts_{chapter_id}.md"
    write_json(default_json_path, validation)
    write_text(default_md_path, render_stage_schema_validation_markdown(validation))
    write_text(default_contracts_path, render_stage_schema_contracts_markdown(chapter_id))

    if output_file:
        output_path = Path(output_file)
        write_json(output_path, validation)
        write_text(output_path.with_suffix(".md"), render_stage_schema_validation_markdown(validation))
        write_text(output_path.with_name(f"{output_path.stem}_contracts.md"), render_stage_schema_contracts_markdown(chapter_id))

    return {
        "passed": validation["passed"],
        "project_id": project_id,
        "chapter_id": chapter_id,
        "schema_count": validation["schema_count"],
        "validated_file_count": validation["validated_file_count"],
        "summary": (
            f"已完成阶段产物 schema 校验：{validation['schema_count']} 个 schema、{validation['validated_file_count']} 个文件全部通过。"
            if validation["passed"]
            else f"阶段产物 schema 校验未通过：请查看 {default_md_path}。"
        ),
        "report_file": str(default_json_path),
        "contract_doc": str(default_contracts_path),
    }


def _validate_json_schema_contracts(
    project_root: Path,
    chapter_id: str,
    active_stage_id: str | None = None,
) -> dict[str, Any]:
    schema_registry = load_v2_schema_registry(schemas_v2_root())
    group_results: list[dict[str, Any]] = []
    all_issues: list[str] = []
    validated_paths: set[Path] = set()

    for group in stage_schema_contracts(chapter_id):
        file_results: list[dict[str, Any]] = []
        for contract in group.files:
            if not contract_is_active(project_root, contract, active_stage_id=active_stage_id):
                file_results.append(
                    {
                        "label": contract.label,
                        "path": contract.path_template.format(chapter_id=chapter_id),
                        "schema_path": "skipped",
                        "passed": True,
                        "issues": [],
                        "summary": f"{contract.summary}（当前 workflow stage 未要求正式校验）",
                        "skipped": True,
                    }
                )
                continue
            resolved_paths = resolve_contract_paths(project_root, contract, chapter_id)
            mapped_template = schema_registry.runtime_mapping.get(contract.label, contract.path_template)
            display_path = ", ".join(str(path) for path in resolved_paths) if resolved_paths else mapped_template
            issues: list[str] = []
            schema_entry = schema_registry.schemas.get(contract.label)
            if schema_entry is None:
                issues.append(f"未在 schema_registry.manifest.json 中找到 `{contract.label}` 的 schema 映射")
            if contract.label not in schema_registry.runtime_mapping:
                issues.append(f"未在 runtime_mapping.manifest.json 中找到 `{contract.label}` 的运行路径映射")

            for resolved_path in resolved_paths:
                if resolved_path.exists():
                    validated_paths.add(resolved_path)
                if schema_entry is None:
                    continue
                path_issues = _validate_json_schema_file(resolved_path, schema_entry, schema_registry.store)
                issues.extend(f"{resolved_path.name}: {issue}" for issue in path_issues)

            file_results.append(
                {
                    "label": contract.label,
                    "path": display_path,
                    "schema_path": schema_entry.relative_path if schema_entry is not None else "missing",
                    "passed": not issues,
                    "issues": issues,
                    "summary": contract.summary,
                }
            )
            all_issues.extend(f"{contract.label}: {issue}" for issue in issues)

        group_results.append(
            {
                "group_id": group.group_id,
                "summary": group.summary,
                "passed": all(item["passed"] for item in file_results),
                "files": file_results,
            }
        )

    return {
        "passed": not all_issues,
        "validated_file_count": len(validated_paths),
        "groups": group_results,
        "issues": all_issues,
    }


def _validate_json_schema_file(path: Path, schema_entry: Any, schema_store: dict[str, Any]) -> list[str]:
    if not path.exists():
        return ["文件不存在"]
    try:
        instance = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return [f"JSON 解析失败: {exc.msg}"]
    return validate_instance_against_schema(instance, schema_entry, schema_store)