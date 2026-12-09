"""
Generate the field and topic reference in README.md.

Only the block between the markers is generated; the prose around it is hand-written.
Rows come from codegen.reference, shared with the LaTeX appendix.
"""

from collections.abc import Iterable

from datenspec.topics import TOPICS

from . import reference
from .reference import Kind, Row

OUTPUT = "README.md"
BEGIN = "<!-- BEGIN GENERATED: reference (python -m datenspec.codegen) -->"
END = "<!-- END GENERATED: reference -->"


def _cell(text: str) -> str:
    # Pipes would split the Markdown table cell.
    return " ".join(text.split()).replace("|", "\\|")


def _row(row: Row) -> str:
    cells = [
        f"`{row.path}`",
        _cell(row.type),
        _cell(row.unit),
        "required" if row.required else "optional",
        _cell(row.description),
        row.since,
    ]
    return "| " + " | ".join(cells) + " |"


def _rows(rows: Iterable[Row]) -> list[str]:
    return [_row(r) for r in rows]


HEAD = (
    "| Field | Type | Unit | Required | Description | Since v |\n"
    "|---|---|---|---|---|---|"
)

SENDER = {"pico": "from the Pico", "laptop": "from the laptop"}


def _kind_section(kind: Kind) -> list[str]:
    out = ["", f'### `{kind.name}` (`"k": "{kind.name}"`, {SENDER[kind.sender]})']
    for table in kind.tables:
        if table.variant is None:
            out += ["", HEAD, *_rows(table.rows)]
            continue
        key, value = table.variant
        out += ["", f'#### `"{key}": "{value}"`', ""]
        if table.description:
            out += [_cell(table.description), ""]
        out += [HEAD, *_rows(table.rows)]
    return out


def _field_tables() -> list[str]:
    out = ["### Header (every record from the Pico)", "", HEAD]
    out += _rows(reference.header_rows())
    laptop_intro = False
    for kind in reference.kinds():
        if kind.sender == "laptop" and not laptop_intro:
            laptop_intro = True
            out += [
                "",
                "### Messages from the laptop",
                "",
                (
                    "They carry only `v` and `k` as header, no `dev`, `boot` or `up`. "
                    "`v` is as in the Pico header."
                ),
            ]
        out += _kind_section(kind)
    return out


def _topic_table() -> list[str]:
    out = [
        "| Topic | From → to | QoS | Retain | Payload | Description |",
        "|---|---|---|---|---|---|",
    ]
    for t in TOPICS:
        payload = "text/plain" if t.payload == "status" else f"`{t.payload}`"
        out.append(
            f"| `{t.template}` | {t.sender} → {t.receiver} | {t.qos} | {'yes' if t.retain else 'no'} | {payload} "
            f"| {_cell(t.description)} |"
        )
    return out


def render_block() -> str:
    lines = [
        BEGIN,
        "",
        "## MQTT topics",
        "",
        *_topic_table(),
        "",
        "## Field reference",
        "",
        (
            "Nested fields use dotted paths; `[]` marks list elements. `Since v` is "
            "the schema version that introduced the field."
        ),
        "",
        *_field_tables(),
        "",
        END,
    ]
    return "\n".join(lines)


def update(text: str) -> str:
    """Replace the generated block in the README text, leaving the prose untouched."""
    start, end = text.find(BEGIN), text.find(END)
    if start < 0 or end < start:
        raise ValueError(f"{OUTPUT} needs the markers {BEGIN!r} and {END!r}")
    return text[:start] + render_block() + text[end + len(END) :]
