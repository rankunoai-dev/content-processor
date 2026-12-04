"""Write any report workbook with its explanations.

A module builds its tables as before and calls `write_workbook(path, section, tables)`. From
the section's definitions (`sections/`) this adds:

- a **Start here** sheet: every sheet, its rows, what it is, its SEO use, its data source and
  whether data is missing;
- **lines above each sheet's headers** with the same facts;
- a **comment on each column header**: what it means, how it is worked out, its source;
- for an empty sheet, or a column no row fills, **why**: the caller names the sources the
  project does not have (`missing`).

Nothing is made up: a sheet or column without a definition is written as it is.
`tests/modules/report_core` fails when a covered report gains a column nobody explained.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Final

from src.modules.content_processor.export.tabular import Cell, StreamTable, Table, write_xlsx
from src.modules.report_core.rules import SOURCES, Column, Section, Sheet
from src.modules.report_core.sections import COMMON, SECTIONS

__all__ = ["HELPERS", "START", "column_rule", "explain", "write_workbook"]

START: Final = "Start here"
HELPERS: Final = frozenset({START, "How to read", "Notes"})
"""Sheets that explain the others: they need no explanation themselves."""


def column_rule(sheet: Sheet, name: str) -> Column | None:
    """The column's definition: the sheet's own, then the shared one."""
    if name in sheet.columns:
        return sheet.columns[name]
    for key, rule in sheet.columns.items():
        if key.endswith("*") and name.startswith(key[:-1]):
            return rule
    return COMMON.get(name)


def _names(sources: Sequence[str]) -> str:
    return " + ".join(SOURCES[s] for s in sources)


def _filled(table: Table, column: str) -> bool:
    return any(row.get(column) not in (None, "") for row in table.rows)


def _comment(name: str, rule: Column, reason: str) -> str:
    lines = [f"{name}: {rule.meaning}"]
    if rule.how:
        lines.append(f"How it is worked out: {rule.how}")
    lines.append(f"Source: {_names(rule.source)}")
    if reason:
        lines.append(f"EMPTY IN THIS REPORT: {reason}")
    return "\n".join(lines)


def _explained(table: Table, sheet: Sheet, missing: Mapping[str, str]) -> tuple[Table, str]:
    """The table with its lines and comments, and its state in a few words."""
    notes: dict[str, str] = {}
    blank: dict[str, list[str]] = {}
    for name in table.columns:
        rule = column_rule(sheet, name)
        if rule is None:
            continue
        reason = ""
        if not _filled(table, name):
            lacking = [s for s in rule.source if s in missing]
            if lacking:
                reason = missing[lacking[0]]
                blank.setdefault(reason, []).append(name)
        notes[name] = _comment(name, rule, reason)
    lines = [
        f"What this sheet is: {sheet.about}",
        f"How it helps SEO: {sheet.use}",
        f"Where the data comes from: {_names(sheet.source)}",
    ]
    state = "Ready"
    if not table.rows:
        lacking = [s for s in sheet.needs if s in missing]
        why = missing[lacking[0]] if lacking else sheet.empty
        lines.append(f"Why it is empty: {why}")
        state = f"Empty: {why}"
    elif blank:
        told = "; ".join(f"{', '.join(cols)}: {why}" for why, cols in blank.items())
        lines.append(f"Empty columns: {told}")
        state = f"Some columns are empty. {told}"
    return replace(table, guide=(*table.guide, *lines), notes={**notes, **table.notes}), state


def explain(
    section: str | Section,
    tables: Sequence[Table | StreamTable],
    missing: Mapping[str, str] | None = None,
) -> list[Table | StreamTable]:
    """The tables with their explanations and a Start here sheet in front.

    `missing` maps a source (`gsc`, `ga4`, ...) the project has no data from to the reason
    and what to do. A report without definitions comes back unchanged.
    """
    known = SECTIONS.get(section) if isinstance(section, str) else section
    if known is None:
        return list(tables)
    lacks = missing or {}
    out: list[Table | StreamTable] = []
    rows: list[dict[str, Cell]] = []
    for table in tables:
        sheet = known.sheets.get(table.name)
        if sheet is None or not isinstance(table, Table):
            out.append(table)
            continue
        done, state = _explained(table, sheet, lacks)
        out.append(done)
        rows.append(
            {
                "Sheet": table.name,
                "Rows": len(table.rows),
                "What it is": sheet.about,
                "How it helps SEO": sheet.use,
                "Where the data comes from": _names(sheet.source),
                "Data in this report": state,
            }
        )
    if not rows:
        return out
    columns = list(rows[0])
    widths = dict(zip(columns, (26, 8, 60, 60, 40, 60), strict=True))
    first = Table(
        START,
        columns,
        rows,
        wrap_columns=frozenset(columns),
        widths=widths,
        guide=(
            known.title,
            "Point at a column heading on any sheet to see how it is worked out.",
        ),
    )
    return [first, *out]


def write_workbook(
    path: Path,
    section: str | Section,
    tables: Sequence[Table | StreamTable],
    missing: Mapping[str, str] | None = None,
) -> int:
    """Write a report workbook with its explanations (see `explain`)."""
    return write_xlsx(path, explain(section, tables, missing))
