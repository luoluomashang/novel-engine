from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.validators import RefResolver


@dataclass(frozen=True)
class LoadedSchema:
    schema_id: str
    group: str
    path: Path
    relative_path: str
    schema: dict[str, Any]


@dataclass(frozen=True)
class V2SchemaRegistry:
    schema_root: Path
    schemas: dict[str, LoadedSchema]
    runtime_mapping: dict[str, str]
    store: dict[str, Any]


def load_v2_schema_registry(schema_root: Path) -> V2SchemaRegistry:
    schema_manifest = _read_json(schema_root / "schema_registry.manifest.json")
    runtime_manifest = _read_json(schema_root / "runtime_mapping.manifest.json")

    schema_entries: dict[str, LoadedSchema] = {}
    store: dict[str, Any] = {}
    for schema_id, metadata in schema_manifest.get("schemas", {}).items():
        relative_path = str(metadata["path"]).replace("\\", "/")
        schema_path = schema_root / relative_path
        schema = _read_json(schema_path)
        loaded = LoadedSchema(
            schema_id=schema_id,
            group=str(metadata.get("group", "")),
            path=schema_path,
            relative_path=relative_path,
            schema=schema,
        )
        schema_entries[schema_id] = loaded
        store[schema_path.as_uri()] = schema
        if "$id" in schema:
            store[str(schema["$id"])] = schema

    return V2SchemaRegistry(
        schema_root=schema_root,
        schemas=schema_entries,
        runtime_mapping={
            key: str(value)
            for key, value in runtime_manifest.get("runtime_mapping", {}).items()
        },
        store=store,
    )


def validate_instance_against_schema(
    instance: Any,
    schema_entry: LoadedSchema,
    schema_store: dict[str, Any],
) -> list[str]:
    resolver = RefResolver(
        base_uri=schema_entry.path.as_uri(),
        referrer=schema_entry.schema,
        store=schema_store,
    )
    validator = Draft202012Validator(schema_entry.schema, resolver=resolver)
    errors = sorted(validator.iter_errors(instance), key=_error_sort_key)
    return [_format_validation_error(error) for error in errors]


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _error_sort_key(error: Any) -> tuple[str, str]:
    location = ".".join(str(part) for part in error.absolute_path)
    return (location, error.message)


def _format_validation_error(error: Any) -> str:
    location = "$"
    if error.absolute_path:
        location = "$." + ".".join(str(part) for part in error.absolute_path)
    return f"{location}: {error.message}"