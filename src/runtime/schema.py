"""Canonical JSON-schema primitives shared by runtime semantic calls."""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class SchemaPreflightResult:
    ok: bool
    diagnostics: tuple[dict[str, Any], ...] = ()


def closed_object(
    properties: dict[str, dict[str, Any]],
    *,
    required: Iterable[str] | None = None,
) -> dict[str, Any]:
    """Build a model-owned object with a host-enforced field allowlist."""

    fields = dict(properties)
    return {
        "type": "object",
        "properties": fields,
        "required": list(fields) if required is None else list(required),
        "additionalProperties": False,
    }


def function_tool(name, description, properties, required=None):
    """Define a function with the same closed arguments across transports."""
    return {"type": "function", "function": {
        "name": name, "description": description,
        "parameters": closed_object(properties, required=required),
    }}


def array_of(
    item_schema: dict[str, Any],
    *,
    min_items: int | None = None,
    max_items: int | None = None,
) -> dict[str, Any]:
    schema: dict[str, Any] = {"type": "array", "items": item_schema}
    if min_items is not None:
        schema["minItems"] = int(min_items)
    if max_items is not None:
        schema["maxItems"] = int(max_items)
    return schema


STRING = {"type": "string"}
STRING_LIST = array_of(STRING)
BOOLEAN = {"type": "boolean"}
INTEGER = {"type": "integer"}


def open_object(properties: dict[str, dict[str, Any]] | None = None) -> dict[str, Any]:
    """Allow arbitrary evidence fields while validating any documented properties."""
    return {"type": "object", "properties": dict(properties or {}), "required": [], "additionalProperties": True}


def preflight_output_schema(schema: Any) -> SchemaPreflightResult:
    """Validate the local output contract before calling a model."""

    diagnostics: list[dict[str, Any]] = []
    try:
        json.dumps(schema, sort_keys=True, allow_nan=False)
    except (TypeError, ValueError) as exc:
        diagnostics.append(_schema_error("/", type(exc).__name__, "stably JSON-serializable schema"))
    _preflight_node(schema, "", diagnostics)
    return SchemaPreflightResult(ok=not diagnostics, diagnostics=tuple(diagnostics))


_TYPES = {
    "string": str, "integer": int, "number": (int, float), "boolean": bool,
    "null": type(None), "object": dict, "array": list,
}


def _matches_type(value: Any, expected: str) -> bool:
    # JSON booleans are distinct from numbers even though bool subclasses int.
    if expected in ("integer", "number") and isinstance(value, bool):
        return False
    return isinstance(value, _TYPES.get(expected, ()))


def validate_json_instance(
    value: Any, schema: dict[str, Any], *, pointer: str = "",
) -> list[dict[str, Any]]:
    """Validate the JSON-Schema subset used by model-owned contracts."""
    errors = []
    expected = schema.get("type")
    if expected and not _matches_type(value, str(expected)):
        return [_schema_error(pointer, value, f"type={expected}")]
    if "enum" in schema and value not in schema["enum"]:
        errors.append(_schema_error(pointer, value, f"enum={schema['enum']}"))

    if isinstance(value, dict):
        properties = schema.get("properties")
        if not isinstance(properties, dict):
            properties = {}
        for key in schema.get("required") or ():
            if key not in value:
                errors.append(_schema_error(f"{pointer}/{key}", None, "required"))
        if schema.get("additionalProperties") is not True:
            errors.extend(_schema_error(f"{pointer}/{key}", value[key], "declared semantic property")
                          for key in value if key not in properties)
        for key, child in value.items():
            child_schema = properties.get(key)
            if isinstance(child_schema, dict):
                errors.extend(validate_json_instance(child, child_schema, pointer=f"{pointer}/{key}"))
    elif isinstance(value, list):
        low, high = schema.get("minItems"), schema.get("maxItems")
        if isinstance(low, int) and len(value) < low:
            errors.append(_schema_error(pointer, len(value), f"minItems={low}"))
        if isinstance(high, int) and len(value) > high:
            errors.append(_schema_error(pointer, len(value), f"maxItems={high}"))
        items = schema.get("items")
        if isinstance(items, dict):
            for index, child in enumerate(value):
                errors.extend(validate_json_instance(child, items, pointer=f"{pointer}/{index}"))
    elif _matches_type(value, "number"):
        low, high = schema.get("minimum"), schema.get("maximum")
        if _matches_type(low, "number") and value < low:
            errors.append(_schema_error(pointer, value, f"minimum={low}"))
        if _matches_type(high, "number") and value > high:
            errors.append(_schema_error(pointer, value, f"maximum={high}"))
    return errors


def _preflight_node(node: Any, pointer: str, diagnostics: list[dict[str, Any]]) -> None:
    if not isinstance(node, dict):
        diagnostics.append(_schema_error(pointer, node, "schema object"))
        return

    kind = node.get("type")
    if "enum" in node:
        enum = node["enum"]
        if not isinstance(enum, list) or not enum:
            diagnostics.append(_schema_error(f"{pointer}/enum", enum, "non-empty enum array"))
        elif kind in _TYPES and kind not in ("object", "array"):
            invalid = [item for item in enum if not _matches_type(item, kind)]
            if invalid:
                diagnostics.append(_schema_error(f"{pointer}/enum", invalid, f"values of type {kind}"))

    for lower, upper, bound_type, allowed, description in (
        ("minItems", "maxItems", "integer", ("array",), "non-negative integer on array"),
        ("minimum", "maximum", "number", ("integer", "number"), "numeric bound on integer or number"),
    ):
        for key in (lower, upper):
            if key not in node:
                continue
            value = node[key]
            if kind not in allowed or not _matches_type(value, bound_type) or (
                bound_type == "integer" and value < 0
            ):
                diagnostics.append(_schema_error(f"{pointer}/{key}", value, description))
        low, high = node.get(lower), node.get(upper)
        if _matches_type(low, bound_type) and _matches_type(high, bound_type) and low > high:
            diagnostics.append(_schema_error(f"{pointer}/{lower}", low, f"not greater than {upper}={high}"))

    if kind == "object":
        properties = node.get("properties")
        required = node.get("required")
        if not isinstance(properties, dict):
            diagnostics.append(_schema_error(pointer, properties, "explicit object properties"))
            return
        policy = node.get("additionalProperties")
        if not isinstance(policy, bool):
            diagnostics.append(_schema_error(
                f"{pointer}/additionalProperties", policy, "explicit boolean for object field policy",
            ))
        if (
            not isinstance(required, list)
            or not all(isinstance(key, str) for key in required)
            or len(required) != len(set(required))
            or not set(required).issubset(properties)
        ):
            diagnostics.append(_schema_error(
                f"{pointer}/required", required, f"a unique subset of property names: {list(properties)}",
            ))
        for key, child in properties.items():
            _preflight_node(child, f"{pointer}/properties/{key}", diagnostics)
    elif kind == "array":
        items = node.get("items")
        if isinstance(items, dict):
            _preflight_node(items, f"{pointer}/items", diagnostics)
        else:
            diagnostics.append(_schema_error(f"{pointer}/items", items, "array item schema"))
    elif kind not in _TYPES:
        diagnostics.append(_schema_error(pointer, kind, "supported explicit type"))


def _schema_error(pointer: str, observed: Any, expected: str) -> dict[str, Any]:
    return {
        "stage": "schema_preflight",
        "json_pointer": pointer or "/",
        "observed": observed,
        "expected": expected,
    }


__all__ = [
    "BOOLEAN",
    "INTEGER",
    "STRING",
    "STRING_LIST",
    "SchemaPreflightResult",
    "array_of",
    "closed_object",
    "preflight_output_schema",
    "validate_json_instance",
]
