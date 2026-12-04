"""A first sheet that says what each sheet of a workbook is for.

Every analyst asks the same four questions of a new file: what is on this sheet, how is it
different from the others, what should I check, and why does it matter. `start_here` answers
them in one table, only for the sheets that the workbook really has.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from src.modules.content_processor.export.tabular import Cell, StreamTable, Table

__all__ = ["start_here"]

SheetNote = tuple[str, str, str]
"""(what it shows, what to review, why it matters)"""


def start_here(
    title: str, tables: Sequence[Table | StreamTable], notes: Mapping[str, SheetNote]
) -> list[Table | StreamTable]:
    """`tables` with a "Start here" sheet in front; sheets without a note are left out of it."""
    rows: list[dict[str, Cell]] = [
        {
            "Sheet": t.name,
            "Rows": len(t.rows) if isinstance(t, Table) else t.count,
            "What it shows": notes[t.name][0],
            "What to review": notes[t.name][1],
            "Why it matters": notes[t.name][2],
        }
        for t in tables
        if t.name in notes
    ]
    first = Table(
        name="Start here",
        columns=["Sheet", "Rows", "What it shows", "What to review", "Why it matters"],
        rows=rows,
        widths={
            "Sheet": 24,
            "Rows": 8,
            "What it shows": 60,
            "What to review": 60,
            "Why it matters": 60,
        },
        wrap_columns=frozenset({"Sheet", "What it shows", "What to review", "Why it matters"}),
        guide=(title,),
    )
    return [first, *tables]
