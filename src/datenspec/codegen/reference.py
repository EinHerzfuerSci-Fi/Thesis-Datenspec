"""
Field reference as data: one table per record kind (or variant), rows from the JSON
Schemas, so every rendering (README, LaTeX) shows what consumers see.

Type strings use Markdown backticks around regex patterns and map keys; each renderer
turns those into its own code markup.
"""

import json
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

from datenspec.models import LAPTOP_KINDS, RECORD_KINDS, RecordHeader
from datenspec.models._base import SEMVER_PATTERN, UUID_PATTERN

from . import schemas

type Schema = dict[str, Any]


@dataclass(frozen=True)
class Row:
    path: str
    type: str
    unit: str
    required: bool
    description: str
    since: str


@dataclass(frozen=True)
class Table:
    """
    Rows of one kind, or of one variant of a discriminated union (variant is set then).
    """

    rows: tuple[Row, ...]
    variant: tuple[str, str] | None = None
    """Discriminator key and value, e.g. ("ev", "start")."""
    description: str = ""


@dataclass(frozen=True)
class Kind:
    name: str
    sender: str
    """"pico" or "laptop"."""
    tables: tuple[Table, ...]


def _resolve(node: Schema, defs: Schema) -> Schema:
    ref = node.get("$ref")
    return defs[ref.removeprefix("#/$defs/")] if ref else node


def _range(node: Schema) -> str:
    lo, hi = node.get("minimum"), node.get("maximum")
    if lo is not None and hi is not None:
        return f" ({lo}…{hi})"
    if lo is not None:
        return f" (≥ {lo})"
    if node.get("exclusiveMinimum") is not None:
        return f" (> {node['exclusiveMinimum']})"
    return ""


def type_str(node: Schema) -> str:
    if "$ref" in node:
        return "object"
    if "anyOf" in node:
        return " | ".join(type_str(n) for n in node["anyOf"])
    if "const" in node:
        return json.dumps(node["const"])
    if "enum" in node:
        return " | ".join(json.dumps(v) for v in node["enum"])
    kind = node.get("type", "any")
    if kind == "array":
        return f"array of {type_str(node['items'])}"
    if kind == "object" and "patternProperties" in node:
        ((pattern, value),) = node["patternProperties"].items()
        inner = type_str(value)
        # Parenthesised so a nullable value is not confused with a nullable map.
        return (
            f"map `{pattern}` → ({inner})"
            if "|" in inner
            else f"map `{pattern}` → {inner}"
        )
    if kind == "string" and "pattern" in node:
        named = {SEMVER_PATTERN: "SemVer", UUID_PATTERN: "UUID"}
        if node["pattern"] in named:
            return f"string ({named[node['pattern']]})"
        return f"string `{node['pattern']}`"
    return kind + _range(node)


def _nested(node: Schema, defs: Schema) -> tuple[Schema, str] | None:
    """The model a field contains, and the path suffix to reach its fields."""
    for option in node.get("anyOf", [node]):
        if "$ref" in option:
            return _resolve(option, defs), "."
        if option.get("type") == "array" and "$ref" in option["items"]:
            return _resolve(option["items"], defs), "[]."
    return None


def rows(
    model: Schema, defs: Schema, prefix: str = "", skip: Schema | None = None
) -> Iterator[Row]:
    """skip: properties not to list, e.g. the header's; only skipped where identical."""
    skip = skip or {}
    required = set(model.get("required", []))
    for name, prop in model["properties"].items():
        # In a kind's table k is const and already in the section title.
        if (skip and name == "k") or skip.get(name) == prop:
            continue
        nested = _nested(prop, defs)
        description = prop.get("description") or (
            nested[0].get("description", "") if nested else ""
        )
        yield Row(
            path=f"{prefix}{name}",
            type=type_str(prop),
            unit=prop.get("x-unit", ""),
            required=name in required,
            description=description,
            since=str(prop.get("x-since", "")),
        )
        if nested:
            yield from rows(nested[0], defs, f"{prefix}{name}{nested[1]}")


def _tables(target: Any, skip: Schema) -> tuple[Table, ...]:
    schema = schemas.json_schema(target)
    defs = schema.get("$defs", {})
    if "oneOf" not in schema:
        return (Table(tuple(rows(schema, defs, "", skip))),)
    # Discriminated union: one table per variant, headed by its discriminator value.
    key = schema["discriminator"]["propertyName"]
    out = []
    for option in schema["oneOf"]:
        variant = _resolve(option, defs)
        value = variant["properties"][key]["const"]
        out.append(
            Table(
                tuple(rows(variant, defs, "", skip)),
                variant=(key, value),
                description=variant.get("description", ""),
            )
        )
    return tuple(out)


def header_schema() -> Schema:
    return schemas.json_schema(RecordHeader)


def header_rows() -> tuple[Row, ...]:
    header = header_schema()
    return tuple(rows(header, header.get("$defs", {})))


def kinds() -> Iterator[Kind]:
    """Pico kinds first (without the header fields), then the laptop kinds (without v)."""
    header = header_schema()["properties"]
    for name, target in RECORD_KINDS.items():
        yield Kind(name, "pico", _tables(target, header))
    version = {"v": header["v"]}
    for name, target in LAPTOP_KINDS.items():
        yield Kind(name, "laptop", _tables(target, version))
