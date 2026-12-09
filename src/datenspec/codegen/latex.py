"""
Generate the field and topic reference as a LaTeX fragment for the thesis appendix.

Same rows as the README reference (codegen.reference). The fragment starts at
\\section level and has no preamble: the thesis wraps it in its own appendix chapter and
\\input{}s it. Headings and column titles are German; descriptions come from the models
and stay English, so the appendix cannot drift from the spec.

Packages the thesis needs: xltabular, booktabs (and T1 fontenc for underscores and
braces in typewriter text).
"""

import re
from collections.abc import Iterable
from importlib.metadata import version

from datenspec.models import SCHEMA_VERSION
from datenspec.topics import TOPICS

from . import reference
from .reference import Kind, Row, Table

OUTPUT = "latex/datenspec-referenz.tex"

_ESCAPE = {
    "\\": r"\textbackslash{}",
    "{": r"\{",
    "}": r"\}",
    "$": r"\$",
    "&": r"\&",
    "#": r"\#",
    "%": r"\%",
    "_": r"\_",
    "^": r"\textasciicircum{}",
    "~": r"\textasciitilde{}",
    "|": r"\textbar{}",
    "<": r"\textless{}",
    ">": r"\textgreater{}",
    '"': r"\textquotedbl{}",
    "≥": r"$\geq$",
    "≤": r"$\leq$",
    "…": r"\dots{}",
    "→": r"$\rightarrow$",
    "°": r"\textdegree{}",
    "µ": r"\textmu{}",
    "\u00d7": r"$\times$",
    "\u2212": r"$-$",
}
_CODE = re.compile(r"`([^`]*)`")
# Break points inside typewriter text, so long paths and patterns wrap in narrow cells.
_BREAK_AFTER = (".", "]", "/", "|")


def _escape(text: str) -> str:
    return "".join(_ESCAPE.get(ch, ch) for ch in text)


def _code(text: str) -> str:
    out = []
    for ch in text:
        out.append(_ESCAPE.get(ch, ch))
        if ch in _BREAK_AFTER:
            out.append(r"\allowbreak{}")
    return r"\texttt{" + "".join(out) + "}"


def tex(text: str) -> str:
    """Escape prose; Markdown `code` becomes \\texttt."""
    text = " ".join(text.split())
    parts = _CODE.split(text)
    # Odd indices are the contents of backtick pairs.
    return "".join(_code(p) if i % 2 else _escape(p) for i, p in enumerate(parts))


_LITERAL = re.compile(r'"[^"`]*"')


def _type(text: str) -> str:
    # String literals (const, enum values) in typewriter, like the field names.
    text = _LITERAL.sub(lambda m: f"`{m.group(0)}`", text)
    # Spaces around | so the cell can wrap between alternatives.
    return tex(text).replace(r" \textbar{} ", r" \textbar{}\allowbreak{} ")


# Four columns fit a portrait page; optional fields are marked in the type cell, and the
# version that introduced a field (README: "Since v") is left out of the thesis.
FIELD_COLUMNS = (
    r">{\raggedright\arraybackslash}p{0.25\linewidth}"
    r">{\raggedright\arraybackslash}p{0.22\linewidth}"
    r">{\raggedright\arraybackslash}p{0.085\linewidth}"
    r">{\raggedright\arraybackslash}X"
)
FIELD_HEAD = r"Feld & Typ & Einheit & Beschreibung \\"

TOPIC_COLUMNS = (
    r">{\raggedright\arraybackslash}p{0.29\linewidth}"
    r">{\raggedright\arraybackslash}p{0.12\linewidth}"
    r"cc"
    r">{\raggedright\arraybackslash}X"
)
TOPIC_HEAD = r"Topic & Richtung & QoS & Retain & Beschreibung \\"


def _table(columns: str, head: str, ncols: int, body: Iterable[str]) -> list[str]:
    return [
        r"{\footnotesize",
        rf"\begin{{xltabular}}{{\linewidth}}{{@{{}}{columns}@{{}}}}",
        r"\toprule",
        head,
        r"\midrule",
        r"\endfirsthead",
        r"\toprule",
        head,
        r"\midrule",
        r"\endhead",
        rf"\midrule \multicolumn{{{ncols}}}{{r}}{{\emph{{Fortsetzung auf der nächsten Seite}}}} \\",
        r"\endfoot",
        r"\bottomrule",
        r"\endlastfoot",
        *body,
        r"\end{xltabular}",
        r"}",
    ]


def _field_row(row: Row) -> str:
    optional = "" if row.required else r" \newline \emph{optional}"
    cells = [
        _code(row.path),
        _type(row.type) + optional,
        _escape(row.unit),
        tex(row.description),
    ]
    return " & ".join(cells) + r" \\"


def _field_table(rows: Iterable[Row]) -> list[str]:
    return _table(FIELD_COLUMNS, FIELD_HEAD, 4, (_field_row(r) for r in rows))


SENDER = {"pico": "von der Messstation", "laptop": "vom Laptop"}


def _variant(key: str, value: str, table: Table) -> list[str]:
    out = [
        "",
        rf"\paragraph{{Variante {_code(f'"{key}": "{value}"')}}}",
    ]
    if table.description:
        out.append(tex(table.description))
    return out


def _kind_section(kind: Kind) -> list[str]:
    out = [
        "",
        rf"\subsection{{{_code(kind.name)} ({SENDER[kind.sender]})}}",
        rf"\label{{sec:ds-{kind.name}}}",
        "",
        rf"Kennung im Feld {_code('k')}: {_code(f'"{kind.name}"')}.",
    ]
    for table in kind.tables:
        if table.variant is not None:
            out += _variant(*table.variant, table)
        out += ["", *_field_table(table.rows)]
    return out


def _topic_table() -> list[str]:
    body = []
    for t in TOPICS:
        # The payload kind is named in the description; status is plain text.
        payload = "Text" if t.payload == "status" else _code(t.payload)
        body.append(
            " & ".join(
                [
                    _code(t.template),
                    _escape(f"{t.sender} → {t.receiver}"),
                    str(t.qos),
                    "ja" if t.retain else "nein",
                    f"{payload}: {tex(t.description)}",
                ]
            )
            + r" \\"
        )
    return _table(TOPIC_COLUMNS, TOPIC_HEAD, 5, body)


def render() -> str:
    lines = [
        f"% Generated by python -m datenspec.codegen from datenspec {version('datenspec')},",
        f"% schema version {SCHEMA_VERSION}. Do not edit: change the models and regenerate.",
        r"% Needs \usepackage{xltabular,booktabs} and \usepackage[T1]{fontenc}.",
        "",
        r"\section{MQTT-Topics}",
        r"\label{sec:ds-topics}",
        "",
        *_topic_table(),
        "",
        r"\section{Feldreferenz}",
        r"\label{sec:ds-felder}",
        "",
        (
            r"Verschachtelte Felder stehen mit Punkt-Pfad, \texttt{[]} markiert "
            r"Listenelemente. Felder ohne den Vermerk \emph{optional} müssen im "
            r"Datensatz vorhanden sein, gegebenenfalls mit dem Wert \texttt{null}. "
            r"Einheiten stehen nur im Schema, nie im Datensatz. Die Beschreibungen "
            r"stammen unverändert aus den Pydantic-Modellen."
        ),
        "",
        r"\subsection{Header (jeder Datensatz der Messstation)}",
        r"\label{sec:ds-header}",
        "",
        *_field_table(reference.header_rows()),
    ]
    laptop_intro = False
    for kind in reference.kinds():
        if kind.sender == "laptop" and not laptop_intro:
            laptop_intro = True
            lines += [
                "",
                (
                    rf"Nachrichten vom Laptop tragen als Header nur {_code('v')} und "
                    rf"{_code('k')}, kein {_code('dev')}, {_code('boot')} oder "
                    rf"{_code('up')}; {_code('v')} wie im Header der Messstation."
                ),
            ]
        lines += _kind_section(kind)
    return "\n".join(lines) + "\n"
