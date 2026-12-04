"""A card's result as an Excel workbook a team can work from.

One sheet per section of the deliverable. Every row gets a **Page URLs** column with the full
addresses behind it: the pages with the problem when the row cites one, else the pages it cites
or names. A long list shows its first addresses there, with a link to the **Affected pages**
sheet, which has every address, one per row, with what is wrong on that page.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final
from urllib.parse import urlsplit

from src.modules.analyst.affected import Problem
from src.modules.analyst.playground import LedgerEntry
from src.modules.analyst.verify import REF

__all__ = ["AFFECTED", "card_workbook", "url_appendix"]

AFFECTED: Final = "Affected pages"
INLINE: Final = 10
"""Addresses shown in the row itself; the rest are on the Affected pages sheet."""
_APPENDIX: Final = 25
_CELL: Final = 32_000
_CUT: Final = re.compile(r"\n(?:---\n+)?## (?:Verification \(by code\)|Sources)\n")
_PATH: Final = re.compile(r"(?<![\w/.:])(?:…|\.\.\.)?/[\w\-./?=&%+]*[\w\-/%]")
_CELLS: Final = re.compile(r"(?<!\\)\|")
_RULE: Final = re.compile(r"^\|?\s*:?-{3,}")
_ITEM: Final = re.compile(r"^(?:[-*]|\d+[.)])\s+")
_LEAD: Final = re.compile(r"^\*\*(.+?)\*\*[:.]?\s*(.*)$", re.DOTALL)


@dataclass
class _Sheet:
    name: str
    columns: list[str] = field(default_factory=list)
    rows: list[list[str]] = field(default_factory=list)
    """The cells as written, references included."""


def _plain(text: str) -> str:
    text = REF.sub("", text).replace("\\|", "|").replace("<br>", "\n")
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = re.sub(r"(?<!`)`([^`]+)`(?!`)", r"\1", text)
    return re.sub(r"[ \t]+([.,;])", r"\1", re.sub(r"[ \t]{2,}", " ", text)).strip()


def _prose(lines: Sequence[str]) -> list[list[str]]:
    """Paragraphs and lists as (point, detail) rows; nested lines stay with their parent."""
    rows: list[list[str]] = []
    fenced = False
    for raw in lines:
        line = raw.strip()
        if line.startswith("```"):  # a diagram's code is not text
            fenced = not fenced
            continue
        if fenced or not line or line == "---":
            continue
        text = _ITEM.sub("", line).lstrip("> ")
        nested = raw.startswith((" ", "\t")) or line.startswith(">")
        # "Top 3 risks:" introduces the list under it
        opens = bool(rows) and rows[-1][0].rstrip("* ").endswith(":") and bool(_ITEM.match(line))
        if rows and (nested or (opens and not _LEAD.match(text))):
            rows[-1][1] = f"{rows[-1][1]}\n{text}".strip()
            continue
        lead = _LEAD.match(text)
        rows.append([lead.group(1), lead.group(2)] if lead else [text, ""])
    return rows


def _sections(text: str) -> list[_Sheet]:
    """The deliverable's sections: its tables as they are, lists as rows, remarks as Notes.

    A section with a table keeps only the table on its sheet; the text around it goes to one
    Notes sheet, so a sheet is always something to work through.
    """
    lines = _CUT.split(text.replace("\r\n", "\n"))[0].split("\n")
    sheets: list[_Sheet] = []
    notes = _Sheet("Notes", ["Section", "Note"])
    name = "Overview"
    loose: list[str] = []
    tables: list[_Sheet] = []

    def close() -> None:
        rows = _prose(loose)
        if tables:
            sheets.extend(tables)
            notes.rows.extend([[name, " ".join(r).strip()] for r in rows])
        elif rows:
            sheets.append(_Sheet(name, ["Point", "Detail"], rows))

    i = 0
    while i < len(lines):
        line = lines[i].strip()
        i += 1
        if line.startswith("## ") or line.startswith("# "):
            close()
            name, loose, tables = line.lstrip("# ").strip(), [], []
        elif line.startswith("|") and i < len(lines) and _RULE.match(lines[i].strip()):
            table = _Sheet(name, [_plain(c) for c in _CELLS.split(line.strip("|"))])
            i += 1
            while i < len(lines) and lines[i].strip().startswith("|"):
                row = lines[i].strip()
                cells = _CELLS.split(row[1:-1] if row.endswith("|") else row[1:])
                table.rows.append([c.strip() for c in cells[: len(table.columns)]])
                i += 1
            if table.rows:
                tables.append(table)
        else:
            loose.append(lines[i - 1].lstrip("#") if line.startswith("#") else lines[i - 1])
    close()
    return [*sheets, *([notes] if notes.rows else [])]


def _known(entries: Iterable[LedgerEntry]) -> dict[str, str]:
    """Path -> full address, for every page the run was shown."""
    out: dict[str, str] = {}
    for entry in entries:
        if entry.url and entry.url.startswith("http"):
            parts = urlsplit(entry.url)
            key = parts.path.rstrip("/") + (f"?{parts.query}" if parts.query else "")
            out.setdefault(key or "/", entry.url)
    return out


def _named(text: str, known: Mapping[str, str]) -> list[str]:
    """Full addresses of the paths a row names ("/info-guide/x", "…/category-management")."""
    out: list[str] = []
    for path in _PATH.findall(REF.sub("", text)):
        short = path.lstrip("….").rstrip("/") or "/"
        if path.startswith(("…", "...")):
            hits = [u for k, u in known.items() if k.endswith(short)]
            out += hits if len(hits) == 1 else []
        elif short in known:
            out.append(known[short])
    return out


def _urls(
    text: str, ledger: Mapping[str, LedgerEntry], problems: Mapping[str, Problem], known: Any
) -> tuple[list[Problem], list[str]]:
    """(problems the row cites, pages it cites or names)."""
    refs = list(dict.fromkeys(REF.findall(text)))
    cited = [problems[r] for r in refs if r in problems]
    pages = [e.url for r in refs if (e := ledger.get(r)) and e.url and r not in problems]
    return cited, list(dict.fromkeys([*pages, *_named(text, known)]))


def _listed(cited: Sequence[Problem], pages: Sequence[str]) -> str:
    """The row's addresses; the pages a row only samples are left out when it cites a problem."""
    if not cited:
        return "\n".join(pages)[:_CELL]
    blocks = []
    for problem in cited:
        shown = [p.url for p in problem.pages[:INLINE]]
        more = len(problem.pages) - len(shown)
        if more:
            shown.append(f"... and {more:,} more: see the {AFFECTED} sheet")
        head = f"{problem.label} ({len(problem.pages):,})" if len(cited) > 1 else ""
        blocks.append("\n".join([head, *shown] if head else shown))
    return "\n\n".join(blocks)[:_CELL]


def _sheet_name(name: str, taken: set[str]) -> str:
    base = re.sub(r"[\[\]:*?/\\]", " ", re.sub(r"\(.*?\)", "", name)).strip()[:28] or "Sheet"
    out, n = base, 2
    while out.casefold() in taken:
        out, n = f"{base} {n}", n + 1
    taken.add(out.casefold())
    return out


def card_workbook(
    text: str, ledger: Mapping[str, LedgerEntry], problems: Mapping[str, Problem], path: Path
) -> Path:
    """Write the workbook (needs openpyxl)."""
    from openpyxl import Workbook  # type: ignore[import-untyped]
    from openpyxl.cell import WriteOnlyCell  # type: ignore[import-untyped]
    from openpyxl.styles import Alignment, Font, PatternFill  # type: ignore[import-untyped]
    from openpyxl.utils import get_column_letter  # type: ignore[import-untyped]
    from openpyxl.worksheet.hyperlink import Hyperlink  # type: ignore[import-untyped]

    book = Workbook(write_only=True)
    top = Alignment(vertical="top", wrap_text=True)
    head_font, head_fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1F4E78")
    link = Font(color="0563C1", underline="single")

    def add(name: str, columns: Sequence[str], widths: Sequence[float]) -> Any:
        sheet = book.create_sheet(name)
        sheet.freeze_panes = "A2"
        for n, width in enumerate(widths, start=1):
            sheet.column_dimensions[get_column_letter(n)].width = width
        cells = []
        for column in columns:
            cell = WriteOnlyCell(sheet, value=column)
            cell.font, cell.fill, cell.alignment = head_font, head_fill, top
            cells.append(cell)
        sheet.append(cells)
        return sheet

    def put(sheet: Any, value: object, font: Any = None) -> Any:
        cell = WriteOnlyCell(sheet, value=value)
        # text that starts like a formula stays text; our own links are formulas
        if isinstance(value, str) and value.startswith("=") and font is None:
            cell.data_type = "s"
        cell.alignment = top
        if font is not None:
            cell.font = font
        return cell

    # where each problem's addresses start on the Affected pages sheet
    sections = _sections(text)
    cited = dict.fromkeys(r for s in sections for row in s.rows for r in REF.findall(" ".join(row)))
    listed = [problems[r] for r in cited if r in problems]
    start: dict[str, int] = {}
    line = 2
    for problem in listed:
        start[problem.ref] = line
        line += len(problem.pages)
    known = _known(ledger.values())
    taken: set[str] = {AFFECTED.casefold()}
    where: dict[str, list[str]] = {}
    for section in sections:
        name = _sheet_name(section.name, taken)
        evidence = [c.casefold() in ("evidence", "sources") for c in section.columns]
        shown = [c for c, skip in zip(section.columns, evidence, strict=True) if not skip]
        sheet = add(
            name,
            [*shown, "Page URLs", "All affected pages"],
            [*(8 if len(c) < 3 else 45 for c in shown), 80, 24],
        )
        for n, row in enumerate(section.rows, start=1):
            whole = " ".join(row)
            found, pages = _urls(whole, ledger, problems, known)
            for problem in found:
                where.setdefault(problem.ref, []).append(f"{name}, row {n}")
            row = [*row, *[""] * (len(section.columns) - len(row))]
            cells = [
                put(sheet, _plain(c)[:_CELL])
                for c, skip in zip(row, evidence, strict=True)
                if not skip
            ]
            cells.append(put(sheet, _listed(found, pages)))
            if found:
                total = len({p.url for x in found for p in x.pages})
                cell = put(sheet, f"Open the {total:,} pages", link)
                cell.hyperlink = Hyperlink(
                    ref=f"{get_column_letter(len(cells) + 1)}{n + 1}",
                    location=f"'{AFFECTED}'!A{start[found[0].ref]}",
                )
                cells.append(cell)
            sheet.append(cells)
        sheet.auto_filter.ref = f"A1:{get_column_letter(len(shown) + 2)}{len(section.rows) + 1}"
    if listed:
        sheet = add(
            AFFECTED,
            [
                "Problem",
                "Page URL",
                "Page title",
                "Times on page",
                "What on the page",
                "Used in",
            ],
            [48, 90, 50, 12, 70, 34],
        )
        for problem in listed:
            used = "; ".join(dict.fromkeys(where.get(problem.ref, [])))
            for page in problem.pages:
                sheet.append(
                    [
                        problem.label,
                        page.url,
                        page.title,
                        page.items,
                        put(sheet, page.detail[:_CELL]),
                        used,
                    ]
                )
        sheet.auto_filter.ref = f"A1:F{line - 1}"
    path.parent.mkdir(parents=True, exist_ok=True)
    book.save(path)
    return path


def url_appendix(text: str, problems: Mapping[str, Problem]) -> str:
    """The same addresses for the Word, PDF and Markdown copies (long lists cut, and said so)."""
    cited = dict.fromkeys(REF.findall(_CUT.split(text.replace("\r\n", "\n"))[0]))
    listed = [problems[r] for r in cited if r in problems]
    if not listed:
        return ""
    lines = ["", "## Affected pages", ""]
    for problem in listed:
        lines += [f"### {problem.label} ({len(problem.pages):,} pages)", ""]
        lines += [f"- {p.url}" for p in problem.pages[:_APPENDIX]]
        more = len(problem.pages) - _APPENDIX
        if more > 0:
            lines.append(f"- ... and {more:,} more: the Excel download lists every page")
        lines.append("")
    return "\n".join(lines)
