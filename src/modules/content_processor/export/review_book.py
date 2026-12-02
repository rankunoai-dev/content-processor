"""Finish a report workbook the way the analysts hand it to the client.

`write_xlsx` writes plain sheets (header on row 1). `finish_workbook` then adds, with
openpyxl:

- a **Summary** sheet first, in plain English, whose counts are live formulas over each
  data sheet's "Worth working?" column (change a verdict and the counts follow);
- a **Logic used** sheet: how the file was built, sheet by sheet, and the review rules in
  the order they apply;
- on every data sheet: a note on each column header, a grey description row under the
  headers, frozen headers, a filter, the verdict drop-down and row colours (green worth
  working, yellow needs analyst review, blue low priority, grey false positive) that
  follow the verdict cell.

The JSON and CSV copies of the same tables are written before this step, without the
description row.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from src.modules.content_processor.analysis.review import (
    FALSE,
    LOW,
    REVIEW,
    VERDICT_COLUMN,
    VERDICTS,
    WORTH,
    ReviewRule,
)

__all__ = ["BookGuide", "SheetGuide", "VERDICT_FILLS", "finish_workbook"]

VERDICT_FILLS: dict[str, str] = {
    WORTH: "C6EFCE",
    REVIEW: "FFEB9C",
    LOW: "DDEBF7",
    FALSE: "E7E6E6",
}
_HEADER_FILL = "1F4E78"
_DESC_FILL = "F2F2F2"
_MAX_FORMATTED_ROWS = 1_048_000


@dataclass(frozen=True)
class SheetGuide:
    """One data sheet: what a row is, and a description of each column."""

    sheet: str
    what: str
    row_means: str
    columns: Mapping[str, str] = field(default_factory=dict)
    logic: str = ""
    verdicts: bool = True


@dataclass(frozen=True)
class BookGuide:
    """Everything the Summary and Logic used sheets say."""

    title: str
    does: str
    point: str
    recommend: str
    sheets: Sequence[SheetGuide]
    method: Sequence[tuple[str, str]]
    rules: Sequence[ReviewRule]
    reference: Sequence[tuple[str, str]] = ()
    """(sheet, what it is) for sheets without verdicts (All pages, Standing text)."""
    facts: Sequence[tuple[str, object]] = ()
    """(item, value) lines for the Summary (pages read, model, dates)."""
    footer: str = ""


def _column_letter(index: int) -> str:
    from openpyxl.utils import get_column_letter  # type: ignore[import-untyped]

    return str(get_column_letter(index))


def _quote(sheet: str) -> str:
    return "'" + sheet.replace("'", "''") + "'"


def finish_workbook(path: Path, guide: BookGuide) -> None:
    """Add Summary and Logic used, and finish every data sheet named in `guide`."""
    import openpyxl  # type: ignore[import-untyped]
    from openpyxl.comments import Comment  # type: ignore[import-untyped]
    from openpyxl.formatting.rule import FormulaRule  # type: ignore[import-untyped]
    from openpyxl.styles import Alignment, Font, PatternFill  # type: ignore[import-untyped]
    from openpyxl.worksheet.datavalidation import DataValidation  # type: ignore[import-untyped]

    wb = openpyxl.load_workbook(path)
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill("solid", fgColor=_HEADER_FILL)
    desc_fill = PatternFill("solid", fgColor=_DESC_FILL)
    desc_font = Font(italic=True, color="595959", size=9)
    wrap_top = Alignment(wrap_text=True, vertical="top")
    verdict_cols: dict[str, str] = {}

    for sg in guide.sheets:
        if sg.sheet not in wb.sheetnames:
            continue
        ws = wb[sg.sheet]
        headers = [str(c.value or "") for c in ws[1]]
        last_col = _column_letter(max(1, len(headers)))
        last_row = ws.max_row
        ws.insert_rows(2)
        for index, name in enumerate(headers, start=1):
            head = ws.cell(row=1, column=index)
            head.font = header_font
            head.fill = header_fill
            head.alignment = Alignment(wrap_text=True, vertical="center")
            note = sg.columns.get(name, "")
            desc = ws.cell(row=2, column=index, value=note)
            desc.fill = desc_fill
            desc.font = desc_font
            desc.alignment = wrap_top
            if note:
                comment = Comment(note, "RankUno")
                comment.width, comment.height = 320, 120
                head.comment = comment
        first = ws.cell(row=1, column=1)
        what = Comment(f"What is this sheet?\n{sg.what}", "RankUno")
        what.width, what.height = 360, 160
        if first.comment is None:
            first.comment = what
        ws.row_dimensions[2].height = 60
        ws.freeze_panes = "B3" if len(headers) > 1 else "A3"
        last_row += 1
        ws.auto_filter.ref = f"A1:{last_col}{max(last_row, 2)}"
        if sg.verdicts and VERDICT_COLUMN in headers and last_row >= 3:
            col = _column_letter(headers.index(VERDICT_COLUMN) + 1)
            verdict_cols[sg.sheet] = col
            dv = DataValidation(
                type="list", formula1='"' + ",".join(VERDICTS) + '"', allow_blank=True
            )
            dv.error, dv.errorTitle = "Pick one of the four verdicts.", "Worth working?"
            ws.add_data_validation(dv)
            end = min(last_row, _MAX_FORMATTED_ROWS)
            dv.add(f"{col}3:{col}{end}")
            for verdict, colour in VERDICT_FILLS.items():
                ws.conditional_formatting.add(
                    f"A3:{last_col}{end}",
                    FormulaRule(
                        formula=[f'${col}3="{verdict}"'],
                        fill=PatternFill("solid", fgColor=colour, bgColor=colour),
                        stopIfTrue=True,
                    ),
                )

    # ---- Summary
    summary = wb.create_sheet("Summary", 0)
    bold = Font(bold=True)
    big = Font(bold=True, size=14)
    summary.column_dimensions["A"].width = 34
    summary.column_dimensions["B"].width = 62
    for letter in "CDEFG":
        summary.column_dimensions[letter].width = 15
    row = 1
    summary.cell(row=row, column=1, value=guide.title).font = big
    row += 2

    def para(heading: str, text: str) -> None:
        nonlocal row
        summary.cell(row=row, column=1, value=heading).font = bold
        row += 1
        cell = summary.cell(row=row, column=1, value=text)
        cell.alignment = wrap_top
        summary.merge_cells(start_row=row, start_column=1, end_row=row, end_column=7)
        summary.row_dimensions[row].height = max(30, 15 * (len(text) // 150 + 1))
        row += 2

    para("What this file does", guide.does)
    para("The important point", guide.point)
    summary.cell(row=row, column=1, value="Results at a glance").font = bold
    row += 1
    heads = ["Sheet", "What one row means", WORTH, REVIEW, LOW, FALSE, "All rows"]
    for index, text in enumerate(heads, start=1):
        cell = summary.cell(row=row, column=index, value=text)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(wrap_text=True)
    row += 1
    for sg in guide.sheets:
        if sg.sheet not in wb.sheetnames:
            continue
        summary.cell(row=row, column=1, value=sg.sheet)
        summary.cell(row=row, column=2, value=sg.row_means).alignment = wrap_top
        vcol = verdict_cols.get(sg.sheet)
        ref = _quote(sg.sheet)
        for index, verdict in enumerate((WORTH, REVIEW, LOW, FALSE), start=3):
            value: object = f'=COUNTIF({ref}!{vcol}:{vcol},"{verdict}")' if vcol else ""
            cell = summary.cell(row=row, column=index, value=value)
            cell.fill = PatternFill("solid", fgColor=VERDICT_FILLS[verdict])
        # rows below the header and the description row
        summary.cell(row=row, column=7, value=f"=MAX(0,COUNTA({ref}!A:A)-2)")
        row += 1
    summary.cell(
        row=row,
        column=1,
        value=(
            'The counts update by themselves when a "Worth working?" cell is changed. Every '
            "row is a pair of pages, so one issue can appear on several rows."
        ),
    ).font = Font(italic=True, size=9)
    row += 2
    para("What we recommend", guide.recommend)
    summary.cell(row=row, column=1, value="Where to look").font = bold
    row += 1
    for name, text in [
        ("Logic used", "How this file was built, sheet by sheet, and how each row was reviewed"),
        *((sg.sheet, sg.what) for sg in guide.sheets if sg.sheet in wb.sheetnames),
        *((n, t) for n, t in guide.reference if n in wb.sheetnames),
    ]:
        summary.cell(row=row, column=1, value=name)
        cell = summary.cell(row=row, column=2, value=text)
        cell.alignment = wrap_top
        summary.merge_cells(start_row=row, start_column=2, end_row=row, end_column=7)
        row += 1
    row += 1
    if guide.facts:
        summary.cell(row=row, column=1, value="Facts").font = bold
        row += 1
        for item, value in guide.facts:
            summary.cell(row=row, column=1, value=item)
            summary.cell(row=row, column=2, value=value).alignment = wrap_top
            row += 1
        row += 1
    key = (
        "Colour key: green = worth working, yellow = needs analyst review, blue = low priority, "
        "grey = false positive. The first review is made by rules from the two pages and "
        "their text: please validate on the live pages before acting. "
    ) + guide.footer
    cell = summary.cell(row=row, column=1, value=key)
    cell.alignment = wrap_top
    cell.font = Font(italic=True, size=9)
    summary.merge_cells(start_row=row, start_column=1, end_row=row, end_column=7)
    summary.row_dimensions[row].height = 45

    # ---- Logic used
    logic = wb.create_sheet("Logic used", 1)
    logic.column_dimensions["A"].width = 34
    logic.column_dimensions["B"].width = 70
    logic.column_dimensions["C"].width = 60
    logic.column_dimensions["D"].width = 22
    row = 1
    logic.cell(row=row, column=1, value="Logic used to build this file").font = big
    row += 2
    logic.cell(row=row, column=1, value="Part 1: the method, in order").font = bold
    row += 1
    for step, text in guide.method:
        logic.cell(row=row, column=1, value=step).alignment = wrap_top
        cell = logic.cell(row=row, column=2, value=text)
        cell.alignment = wrap_top
        logic.merge_cells(start_row=row, start_column=2, end_row=row, end_column=4)
        logic.row_dimensions[row].height = max(30, 15 * (len(text) // 120 + 1))
        row += 1
    row += 1
    logic.cell(row=row, column=1, value="Part 2: sheet by sheet").font = bold
    row += 1
    for index, text in enumerate(["Sheet", "What it shows", "Logic used"], start=1):
        cell = logic.cell(row=row, column=index, value=text)
        cell.font = header_font
        cell.fill = header_fill
    row += 1
    for sg in guide.sheets:
        logic.cell(row=row, column=1, value=sg.sheet)
        logic.cell(row=row, column=2, value=sg.what).alignment = wrap_top
        logic.cell(row=row, column=3, value=sg.logic).alignment = wrap_top
        row += 1
    for name, text in guide.reference:
        logic.cell(row=row, column=1, value=name)
        logic.cell(row=row, column=2, value=text).alignment = wrap_top
        logic.cell(row=row, column=3, value="Reference only.")
        row += 1
    row += 1
    logic.cell(
        row=row, column=1, value="Part 3: how each row was reviewed (rules in this order)"
    ).font = bold
    row += 1
    for index, text in enumerate(["Rule", "What it catches", "", "Result"], start=1):
        cell = logic.cell(row=row, column=index, value=text)
        cell.font = header_font
        cell.fill = header_fill
    row += 1
    for rule in guide.rules:
        logic.cell(row=row, column=1, value=rule.name)
        cell = logic.cell(row=row, column=2, value=rule.catches)
        cell.alignment = wrap_top
        logic.merge_cells(start_row=row, start_column=2, end_row=row, end_column=3)
        result = logic.cell(row=row, column=4, value=rule.verdict)
        result.fill = PatternFill("solid", fgColor=VERDICT_FILLS[rule.verdict])
        row += 1
    row += 1
    logic.cell(row=row, column=1, value="Part 4: how to change a result").font = bold
    row += 1
    for text in (
        'Click the "Worth working?" cell of any row and pick a verdict from the drop-down: the '
        "row colour and the Summary counts update on their own. The Reason column says why "
        "the row got its first verdict.",
        'To see only what to work on, use the filter arrow on "Worth working?". Yellow rows '
        "need a person: the rules could not decide alone.",
    ):
        cell = logic.cell(row=row, column=1, value=text)
        cell.alignment = wrap_top
        logic.merge_cells(start_row=row, start_column=1, end_row=row, end_column=4)
        logic.row_dimensions[row].height = 32
        row += 1
    wb.active = 0
    wb.save(path)
    wb.close()
