"""Write a report as Excel, CSV, Word, PDF or JSON, and turn Markdown into a Word or PDF document.

A **report** is a title, a line saying what it is and when its data was made, a few
summary lines, and tables (the same tables the module's workbook has).

- **Excel** (`.xlsx`): one sheet per table, nothing cut (long text is split into parts,
  very long tables into several sheets, by the shared writer).
- **CSV**: one table gives one `.csv` file; several give a `.zip` with one `.csv` per
  table. UTF-8 with a BOM so Excel reads it; cells that would run as formulas are
  guarded.
- **Word** (`.docx`): the title, summary and every table, for reading and sharing.
  Word is not a data format, so a long table shows its first `WORD_ROWS` rows and a
  long cell its first `WORD_CELL` characters, each time with a line saying so and
  pointing to the Excel file, which has everything. Internal id columns are left
  out of Word (they stay in Excel and CSV). Wide tables turn the page landscape.
  Needs `python-docx` (the `office` extra); without it Word is not offered.
- **PDF** (`.pdf`): the same document as Word, for people who only need to read it:
  the same row and cell limits with the same notes, landscape for wide tables, the
  header row repeated on every page, page numbers. Tables are laid out row by row.
  Needs `reportlab` (the `pdf` extra); without it PDF is not offered. The built-in
  font covers Latin scripts only; a character it lacks is shown as "?" and a note
  says how many were replaced. `CP_PDF_FONT` (and `CP_PDF_FONT_BOLD`) name a
  TrueType file with wider coverage, for example a Noto or DejaVu font.
- **JSON** (`.json`): every table with every row and nothing shortened, plus the
  module's own raw record when the report has one (`data`), for other tools.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import zipfile
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final, Literal
from xml.sax.saxutils import escape

from src.modules.content_processor.export.tabular import Cell, Table, write_csv
from src.modules.report_core import write_workbook

__all__ = [
    "FORMATS",
    "PDF_FONT_SETTING",
    "WORD_CELL",
    "WORD_ROWS",
    "Format",
    "Report",
    "file_slug",
    "markdown_to_docx",
    "markdown_to_pdf",
    "pdf_available",
    "word_available",
    "write_report",
]

Format = Literal["xlsx", "csv", "docx", "pdf", "json"]
FORMATS: Final[tuple[Format, ...]] = ("xlsx", "csv", "docx", "pdf", "json")
WORD_ROWS: Final = 300
WORD_CELL: Final = 600
_WIDE: Final = 6
PDF_FONT_SETTING: Final = "CP_PDF_FONT"
"""Environment variable: a TrueType font file for PDFs (`CP_PDF_FONT_BOLD` its bold face)."""


@dataclass
class Report:
    """What a download holds."""

    key: str
    title: str
    subtitle: str
    summary: list[str] = field(default_factory=list)
    tables: list[Table] = field(default_factory=list)
    data: Any = None
    """The module's own record (JSON-ready), added to the JSON download as `data`."""
    documents: list[tuple[str, str]] = field(default_factory=list)
    """(heading, Markdown) texts written out in full in the Word file only."""


def word_available() -> bool:
    """True when python-docx is installed."""
    try:
        import docx  # noqa: F401
    except ImportError:
        return False
    return True


def pdf_available() -> bool:
    """True when reportlab is installed."""
    try:
        import reportlab.platypus  # noqa: F401
    except ImportError:
        return False
    return True


def file_slug(text: str) -> str:
    """A safe part of a file name."""
    return re.sub(r"[^A-Za-z0-9]+", "_", text).strip("_")[:60] or "report"


def _text(value: Cell) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, float):
        return f"{value:,.2f}".rstrip("0").rstrip(".") if value % 1 else f"{int(value):,}"
    if isinstance(value, int):
        return f"{value:,}"
    return str(value)


def _rows_note(table: Table) -> str:
    return (
        f"Showing the first {WORD_ROWS:,} of {len(table.rows):,} rows; the Excel "
        "download has every row."
    )


def _clipped_note(clipped: int) -> str:
    return f"{clipped:,} long cell(s) shortened here; the Excel download has the full text."


def _clip(text: str) -> tuple[str, bool]:
    if len(text) > WORD_CELL:
        return text[:WORD_CELL].rstrip() + " …", True
    return text, False


def _write_csv(report: Report, path: Path) -> Path:
    tables = [t for t in report.tables if t.columns]
    if len(tables) == 1:
        target = path.with_suffix(".csv")
        write_csv(target, tables[0])
        return target
    target = path.with_suffix(".zip")
    folder = path.parent / f"{path.stem}_csv"
    folder.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for n, table in enumerate(tables, start=1):
            name = f"{n:02d}_{file_slug(table.name)}.csv"
            write_csv(folder / name, table)
            archive.write(folder / name, name)
    return target


def _document(title: str) -> Any:
    from docx import Document
    from docx.shared import Pt

    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(10)
    doc.core_properties.title = title
    return doc


def _landscape(doc: Any) -> None:
    from docx.enum.section import WD_ORIENT

    section = doc.sections[-1]
    if section.orientation != WD_ORIENT.LANDSCAPE:
        section.orientation = WD_ORIENT.LANDSCAPE
        section.page_width, section.page_height = section.page_height, section.page_width


def _note(doc: Any, text: str) -> None:
    para = doc.add_paragraph()
    run = para.add_run(text)
    run.italic = True


def _readable_columns(table: Table) -> list[str]:
    """Internal ids help in a spreadsheet, not in a document people read."""
    kept = [c for c in table.columns if not c.casefold().endswith(" id")]
    return kept or list(table.columns)


def _word_table(doc: Any, table: Table) -> None:
    from docx.shared import Pt

    columns = _readable_columns(table)
    rows = table.rows[:WORD_ROWS]
    grid = doc.add_table(rows=1, cols=len(columns))
    grid.style = "Table Grid"
    for cell, name in zip(grid.rows[0].cells, columns, strict=True):
        cell.text = ""
        run = cell.paragraphs[0].add_run(name)
        run.bold = True
        run.font.size = Pt(9)
    clipped = 0
    for row in rows:
        cells = grid.add_row().cells
        for cell, name in zip(cells, columns, strict=True):
            text, cut = _clip(_text(row.get(name)))
            clipped += cut
            cell.text = ""
            cell.paragraphs[0].add_run(text).font.size = Pt(8)
    if len(table.rows) > WORD_ROWS:
        _note(doc, _rows_note(table))
    if clipped:
        _note(doc, _clipped_note(clipped))


def _write_docx(report: Report, path: Path) -> Path:
    target = path.with_suffix(".docx")
    doc = _document(report.title)
    if any(len(_readable_columns(t)) > _WIDE for t in report.tables) or any(
        _wide_markdown(markdown) for _, markdown in report.documents
    ):
        _landscape(doc)
    doc.add_heading(report.title, level=0)
    _note(doc, report.subtitle)
    for line in report.summary:
        doc.add_paragraph(line, style="List Bullet")
    for table in report.tables:
        if not table.columns:
            continue
        doc.add_heading(table.name, level=1)
        if not table.rows:
            _note(doc, "Nothing to list.")
            continue
        _word_table(doc, table)
    for heading, markdown in report.documents:
        doc.add_page_break()
        doc.add_heading(heading, level=1)
        _markdown_into(doc, markdown, shift=1)
    doc.save(str(target))
    return target


def _write_json(report: Report, path: Path) -> Path:
    target = path.with_suffix(".json")
    body: dict[str, Any] = {
        "report": report.key,
        "title": report.title,
        "subtitle": report.subtitle,
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "summary": list(report.summary),
        "tables": [
            {
                "name": t.name,
                "columns": list(t.columns),
                "rows": [{c: row.get(c) for c in t.columns} for row in t.rows],
            }
            for t in report.tables
            if t.columns
        ],
    }
    if report.data is not None:
        body["data"] = report.data
    target.write_text(json.dumps(body, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    return target


def write_report(report: Report, fmt: Format, folder: Path, name: str) -> Path:
    """Write the report in one format into `folder`; returns the file (its suffix by format)."""
    folder.mkdir(parents=True, exist_ok=True)
    base = folder / name
    if fmt == "xlsx":
        target = base.with_suffix(".xlsx")
        write_workbook(target, report.key, report.tables)
        return target
    if fmt == "csv":
        return _write_csv(report, base)
    if fmt == "pdf":
        return _write_pdf(report, base)
    if fmt == "json":
        return _write_json(report, base)
    return _write_docx(report, base)


# -- PDF (reportlab) -------------------------------------------------------------------------


@dataclass(frozen=True)
class _PdfFont:
    """The registered font names a PDF uses, and whether a character has a glyph."""

    regular: str
    bold: str
    italic: str
    fits: Callable[[str], bool]


def _latin(ch: str) -> bool:
    try:
        ch.encode("cp1252")
    except UnicodeEncodeError:
        return False
    return True


def _pdf_font() -> _PdfFont:
    """The font: the TrueType file `CP_PDF_FONT` names, else the built-in Helvetica (Latin)."""
    path = os.environ.get(PDF_FONT_SETTING, "").strip()
    if not path or not Path(path).is_file():
        return _PdfFont("Helvetica", "Helvetica-Bold", "Helvetica-Oblique", _latin)
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    name = "CPReport-" + hashlib.sha256(path.encode("utf-8")).hexdigest()[:10]
    bold = name
    bold_path = os.environ.get(PDF_FONT_SETTING + "_BOLD", "").strip()
    if bold_path and Path(bold_path).is_file():
        bold = name + "-Bold"
    if name not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(name, path))
        if bold != name:
            pdfmetrics.registerFont(TTFont(bold, bold_path))
        pdfmetrics.registerFontFamily(name, normal=name, bold=bold, italic=name, boldItalic=bold)
    glyphs = pdfmetrics.getFont(name).face.charToGlyph
    return _PdfFont(name, bold, name, lambda ch: ord(ch) in glyphs)


_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def _pdf_text(text: str, font: _PdfFont) -> tuple[str, int]:
    """Text safe for a reportlab paragraph: escaped, line breaks kept, missing glyphs as "?"."""
    text = _CONTROL.sub("", text.replace("\t", "    "))
    replaced = 0
    out: list[str] = []
    for ch in text:
        if ch == "\n" or font.fits(ch):
            out.append(ch)
        else:
            out.append("?")
            replaced += 1
    return escape("".join(out)).replace("\n", "<br/>"), replaced


def _glyph_note(replaced: int, full: str) -> str:
    return (
        f"{replaced:,} character(s) in a script this PDF's font does not include are shown "
        f'as "?"; the {full} download has the full text.'
    )


def _pdf_styles(font: _PdfFont) -> dict[str, Any]:
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle

    body = ParagraphStyle("body", fontName=font.regular, fontSize=9.5, leading=12.5, spaceAfter=4)
    grey = colors.HexColor("#555555")

    def heading(name: str, size: float, before: float) -> Any:
        return ParagraphStyle(
            name,
            parent=body,
            fontName=font.bold,
            fontSize=size,
            leading=size * 1.25,
            spaceBefore=before,
            spaceAfter=size / 3,
        )

    return {
        "title": heading("title", 18, 0),
        "h1": heading("h1", 14, 12),
        "h2": heading("h2", 12, 10),
        "h3": heading("h3", 10.5, 8),
        "h4": heading("h4", 9.5, 6),
        "body": body,
        "note": ParagraphStyle("note", parent=body, fontName=font.italic, textColor=grey),
        "bullet": ParagraphStyle("bullet", parent=body, leftIndent=14, bulletIndent=2),
        "quote": ParagraphStyle(
            "quote", parent=body, fontName=font.italic, leftIndent=16, textColor=grey
        ),
        "code": ParagraphStyle(
            "code",
            parent=body,
            fontName="Courier",
            fontSize=8.5,
            leading=10.5,
            backColor=colors.HexColor("#f4f4f4"),
            borderPadding=4,
            spaceBefore=4,
            spaceAfter=8,
        ),
        "cell": ParagraphStyle("cell", parent=body, fontSize=8, leading=9.8, spaceAfter=0),
        "head": ParagraphStyle(
            "head", parent=body, fontName=font.bold, fontSize=8, leading=9.8, spaceAfter=0
        ),
    }


def _pdf_document(path: Path, title: str, font: _PdfFont, *, wide: bool) -> Any:
    """A page template with margins and a footer: the title left, the page number right."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.units import mm
    from reportlab.platypus import SimpleDocTemplate

    size = landscape(A4) if wide else A4
    footer_title = "".join(ch if font.fits(ch) else "?" for ch in title[:120])

    def footer(canvas: Any, doc: Any) -> None:
        canvas.saveState()
        canvas.setFont(font.regular, 8)
        canvas.setFillColor(colors.HexColor("#777777"))
        canvas.drawString(doc.leftMargin, 10 * mm, footer_title)
        canvas.drawRightString(size[0] - doc.rightMargin, 10 * mm, f"Page {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(
        str(path),
        pagesize=size,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=15 * mm,
        bottomMargin=18 * mm,
        title=title,
        author="Content Processor",
    )
    doc.cp_footer = footer
    return doc


def _column_widths(
    columns: Sequence[str], rows: Sequence[Sequence[str]], width: float
) -> list[float]:
    """Share the page width by how long each column's text runs (sampled), within limits."""
    longest = [len(c) for c in columns]
    for row in rows[:100]:
        for i, text in enumerate(row):
            longest[i] = max(longest[i], min(len(text), 80))
    weights = [max(6.0, min(float(n), 48.0)) for n in longest]
    total = sum(weights)
    return [width * w / total for w in weights]


def _grid_style() -> Any:
    from reportlab.lib import colors
    from reportlab.platypus import TableStyle

    return TableStyle(
        [
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#999999")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 3),
            ("RIGHTPADDING", (0, 0), (-1, -1), 3),
            ("TOPPADDING", (0, 0), (-1, -1), 2),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8e8e8")),
        ]
    )


def _pdf_grid(
    header: Sequence[str],
    rows: Sequence[Sequence[str]],
    font: _PdfFont,
    styles: dict[str, Any],
    width: float,
    *,
    cells_are_markup: bool = False,
    measure: Sequence[Sequence[str]] | None = None,
) -> tuple[Any, int]:
    """A table that splits over pages with its header row repeated; and the glyphs replaced.

    Rows are laid out one by one: each cell becomes its own small paragraph, so the
    document is never built as one string. `measure` is the cells' plain text when the
    cells are markup, so the column widths follow what a reader sees.
    """
    from reportlab.platypus import LongTable, Paragraph

    replaced = 0

    def cell(text: str, style: Any) -> Any:
        nonlocal replaced
        if cells_are_markup:
            return Paragraph(text, style)
        safe, missing = _pdf_text(text, font)
        replaced += missing
        return Paragraph(safe, style)

    data: list[list[Any]] = [[cell(name, styles["head"]) for name in header]]
    for row in rows:
        data.append([cell(text, styles["cell"]) for text in row])
    if measure:
        widths = _column_widths(measure[0], measure[1:], width)
    else:
        widths = _column_widths(header, rows, width)
    grid = LongTable(data, colWidths=widths, repeatRows=1)
    grid.setStyle(_grid_style())
    return grid, replaced


def _pdf_table(table: Table, font: _PdfFont, styles: dict[str, Any], width: float) -> Iterator[Any]:
    from reportlab.platypus import Paragraph

    columns = _readable_columns(table)
    clipped = 0
    rows: list[list[str]] = []
    for row in table.rows[:WORD_ROWS]:
        cells = []
        for name in columns:
            text, cut = _clip(_text(row.get(name)))
            clipped += cut
            cells.append(text)
        rows.append(cells)
    grid, replaced = _pdf_grid(columns, rows, font, styles, width)
    yield grid
    if len(table.rows) > WORD_ROWS:
        yield Paragraph(_pdf_text(_rows_note(table), font)[0], styles["note"])
    if clipped:
        yield Paragraph(_pdf_text(_clipped_note(clipped), font)[0], styles["note"])
    if replaced:
        yield Paragraph(_glyph_note(replaced, "Excel"), styles["note"])


def _write_pdf(report: Report, path: Path) -> Path:
    from reportlab.platypus import Paragraph, Spacer

    target = path.with_suffix(".pdf")
    font = _pdf_font()
    styles = _pdf_styles(font)
    wide = any(len(_readable_columns(t)) > _WIDE for t in report.tables)
    doc = _pdf_document(target, report.title, font, wide=wide)
    replaced = 0

    def para(text: str, style: str, bullet: str | None = None) -> Any:
        nonlocal replaced
        safe, missing = _pdf_text(text, font)
        replaced += missing
        return Paragraph(safe, styles[style], bulletText=bullet)

    story: list[Any] = [para(report.title, "title"), para(report.subtitle, "note")]
    story += [para(line, "bullet", "•") for line in report.summary]
    for table in report.tables:
        if not table.columns:
            continue
        story.append(para(table.name, "h1"))
        if not table.rows:
            story.append(para("Nothing to list.", "note"))
            continue
        story.extend(_pdf_table(table, font, styles, doc.width))
        story.append(Spacer(1, 6))
    if replaced:
        story.append(Paragraph(_glyph_note(replaced, "Excel"), styles["note"]))
    doc.build(story, onFirstPage=doc.cp_footer, onLaterPages=doc.cp_footer)
    return target


# -- Markdown to Word and PDF (analyst card results) ---------------------------------------
#
# One parser for both writers: blocks (headings, paragraphs, nested lists, tables, quotes,
# code) and inline spans (bold, italic, strike, code, links, bare addresses, backslash
# escapes). Word gets real hyperlinks, tables sized by their content with a shaded header
# row repeated on every page, and lists whose numbering restarts for each list. PDF gets
# the same spans as reportlab markup; its links also print their address. `__` makes bold
# only around several words, so names such as __init__ or card__title stay as written.

_HEADING = re.compile(r"^(#{1,6})\s+(.*?)(?:\s+#+)?\s*$")
_BULLET = re.compile(r"^(?P<indent>\s*)[-*+]\s+(?P<text>.*)$")
_NUMBERED = re.compile(r"^(?P<indent>\s*)(?P<number>\d{1,6})[.)]\s+(?P<text>.*)$")
_RULE = re.compile(r"^\s*\|?\s*:?-{2,}")
_PIPE = re.compile(r"(?<!\\)\|")
_BREAK = re.compile(r"<br\s*/?>", re.IGNORECASE)
_TOKEN = re.compile(
    r"""
    (?P<code>`+)(?P<code_text>.+?)(?P=code)
  | \[(?P<link_text>(?:\\.|[^\]\\\n])+)\]\((?P<link_url>(?:[^()\s]|\([^()\s]*\))+)(?:\s+"[^"]*")?\)
  | <(?P<auto>https?://[^>\s]+)>
  | (?P<bare>https?://(?:[^\s<>()\[\]|]|\([^()\s]*\)|\[[^\[\]\s]*\])+(?<![.,;:!?'"]))
  | \*\*\*(?P<both>[^*\n]+?)\*\*\*
  | \*\*(?P<strong_text>.+?)\*\*(?![*_])
  | (?<![\w\\])__(?P<strong_u>[^\s_][^\n]*?\s[^\n]*?[^\s_])__(?!\w)
  | (?<![\w*\\])\*(?P<em>[^*\s](?:[^*\n]*?[^*\s])?)\*(?![\w*])
  | (?<![\w_\\])_(?P<em_u>[^_\s](?:[^_\n]*?[^_\s])?)_(?![\w_])
  | ~~(?P<strike>.+?)~~
  | \\(?P<escape>[\\`*_{}\[\]()\#+\-.!|<>~])
    """,
    re.VERBOSE,
)
_SAFE_URL = re.compile(r"^(?:https?://|mailto:)", re.IGNORECASE)
_MD_WIDE: Final = 5
"""A Markdown table with more columns than this turns the page landscape."""
_LIST_LEVELS: Final = 3
_HEADER_FILL: Final = "1F4E78"
_CODE_FILL: Final = "F2F2F2"
_LINK_COLOUR: Final = "0563C1"
_HEADER_TEXT: Final = "FFFFFF"

BlockKind = Literal["heading", "bullet", "numbered", "quote", "paragraph", "code", "table"]


@dataclass(frozen=True)
class _Block:
    """One piece of a Markdown document, as both writers see it.

    `level` is the heading level for headings and the nesting depth (0, 1, 2) for list items.
    `number` is the number written before a numbered item: a list starts from its first.
    """

    kind: BlockKind
    text: str = ""
    level: int = 0
    number: int = 1
    rows: tuple[tuple[str, ...], ...] = ()


@dataclass(frozen=True)
class _Span:
    """A run of inline text with its marks."""

    text: str
    bold: bool = False
    italic: bool = False
    code: bool = False
    strike: bool = False
    url: str = ""


def _cells(line: str) -> list[str]:
    r"""A table row's cells; an escaped pipe (`\|`) stays inside its cell."""
    body = line.strip()
    if body.startswith("|"):
        body = body[1:]
    if body.endswith("|") and not body.endswith("\\|"):
        body = body[:-1]
    return [c.strip().replace("\\|", "|") for c in _PIPE.split(body)]


def _table_rows(lines: Sequence[str]) -> tuple[tuple[str, ...], ...]:
    rows = [_cells(line) for line in lines if not _RULE.match(line)]
    if not rows:
        return ()
    width = max(len(r) for r in rows)
    return tuple(tuple(r[j] if j < len(r) else "" for j in range(width)) for r in rows)


def _markdown_blocks(markdown: str) -> Iterator[_Block]:
    """Headings, paragraphs, nested lists, tables, quotes and code, in order.

    An indented line right under a list item continues that item. A list's depth follows
    its indentation (any consistent indent), up to three levels.
    """
    lines = markdown.replace("\r\n", "\n").splitlines()
    i = 0
    paragraph: list[str] = []
    item: list[_Block] = []
    indents: list[int] = []

    def flush() -> Iterator[_Block]:
        yield from item
        item.clear()
        if paragraph:
            yield _Block("paragraph", " ".join(p.strip() for p in paragraph))
            paragraph.clear()

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if stripped.startswith("|"):
            yield from flush()
            indents.clear()
            block = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                block.append(lines[i])
                i += 1
            if rows := _table_rows(block):
                yield _Block("table", rows=rows)
            continue
        if stripped.startswith("```"):
            yield from flush()
            indents.clear()
            i += 1
            code = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code.append(lines[i])
                i += 1
            yield _Block("code", "\n".join(code))
            i += 1
            continue
        marker = _BULLET.match(line) or _NUMBERED.match(line)
        if heading := _HEADING.match(line):
            yield from flush()
            indents.clear()
            yield _Block("heading", heading.group(2).strip(), min(len(heading.group(1)), 4))
        elif marker and stripped not in ("---", "***", "___"):
            yield from flush()
            depth = len(marker.group("indent").expandtabs(4))
            while indents and depth < indents[-1]:
                indents.pop()
            if not indents or depth > indents[-1]:
                indents.append(depth)
            kind: BlockKind = "bullet" if marker.re is _BULLET else "numbered"
            level = min(len(indents) - 1, _LIST_LEVELS - 1)
            number = int(marker.group("number")) if kind == "numbered" else 1
            item.append(_Block(kind, marker.group("text").strip(), level, number=number))
        elif line.startswith(">"):
            yield from flush()
            indents.clear()
            yield _Block("quote", line.lstrip("> ").strip())
        elif not stripped:
            yield from flush()
        elif stripped in ("---", "***", "___"):
            yield from flush()
            indents.clear()
        elif item and line[:1] in (" ", "\t"):
            last = item[-1]
            item[-1] = _Block(last.kind, f"{last.text} {stripped}", last.level, number=last.number)
        else:
            if item:
                yield from flush()
            indents.clear()
            paragraph.append(line)
        i += 1
    yield from flush()


def _spans(
    text: str, *, bold: bool = False, italic: bool = False, strike: bool = False, url: str = ""
) -> list[_Span]:
    """Inline Markdown as spans; `<br>` becomes a line break, except inside code.

    Marks are found first, so bold text or a link that holds a `<br>` keeps its mark.
    """
    out: list[_Span] = []
    pos = 0

    def plain(chunk: str) -> None:
        if chunk:
            out.append(_Span(_BREAK.sub("\n", chunk), bold, italic, False, strike, url))

    for m in _TOKEN.finditer(text):
        plain(text[pos : m.start()])
        pos = m.end()
        if m.group("code_text") is not None:
            out.append(_Span(m.group("code_text").strip(), bold, italic, True, strike, url))
        elif m.group("link_text") is not None:
            out += _spans(
                m.group("link_text"),
                bold=bold,
                italic=italic,
                strike=strike,
                url=m.group("link_url"),
            )
        elif address := (m.group("auto") or m.group("bare")):
            # Inside a link, an address in its words stays part of that link.
            out.append(_Span(address, bold, italic, False, strike, url or address))
        elif m.group("both") is not None:
            out += _spans(m.group("both"), bold=True, italic=True, strike=strike, url=url)
        elif (strong := m.group("strong_text") or m.group("strong_u")) is not None:
            out += _spans(strong, bold=True, italic=italic, strike=strike, url=url)
        elif (emphasis := m.group("em") or m.group("em_u")) is not None:
            out += _spans(emphasis, bold=bold, italic=True, strike=strike, url=url)
        elif m.group("strike") is not None:
            out += _spans(m.group("strike"), bold=bold, italic=italic, strike=True, url=url)
        else:
            plain(m.group("escape"))
    plain(text[pos:])
    return out


def _plain(text: str, *, addresses: bool = False) -> str:
    """Inline Markdown without its marks (what a reader sees).

    With `addresses`, a link also shows " (address)" after its words, as the PDF prints it.
    """
    spans = _spans(text)
    parts = []
    for span, address in zip(spans, _link_ends(spans), strict=True):
        parts.append(span.text)
        if address and (addresses or not _SAFE_URL.match(address)):
            parts.append(f" ({address})")
    return "".join(parts).replace("\n", " ")


def _link_ends(spans: Sequence[_Span], *, clickable: bool = True) -> list[str]:
    """For each span, the address to print after it (or "").

    Only after the last span of a link, and only when the link's words are not the address.
    A target that cannot be a clickable link (`/pricing`, `#faq`) is always printed, so the
    reader still sees where it points; with `clickable=False` only those are.
    """
    ends: list[str] = []
    for i, span in enumerate(spans):
        last = i + 1 == len(spans) or spans[i + 1].url != span.url
        safe = bool(_SAFE_URL.match(span.url))
        if not (span.url and last and (clickable or not safe)):
            ends.append("")
            continue
        start = i
        while start and spans[start - 1].url == span.url:
            start -= 1
        words = "".join(s.text for s in spans[start : i + 1])
        ends.append("" if words == span.url else span.url)
    return ends


def _wide_markdown(markdown: str) -> bool:
    return any(b.kind == "table" and len(b.rows[0]) > _MD_WIDE for b in _markdown_blocks(markdown))


# -- Word


def _shade(properties: Any, fill: str) -> None:
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    shading = OxmlElement("w:shd")
    shading.set(qn("w:val"), "clear")
    shading.set(qn("w:color"), "auto")
    shading.set(qn("w:fill"), fill)
    properties.append(shading)


def _word_text(run: Any, text: str) -> None:
    for n, part in enumerate(text.split("\n")):
        if n:
            run.add_break()
        if part:
            run.add_text(part)


def _word_hyperlink(
    para: Any, span: _Span, text: str, size: Any, colour_hex: str = _LINK_COLOUR
) -> None:
    from docx.opc.constants import RELATIONSHIP_TYPE
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), para.part.relate_to(span.url, RELATIONSHIP_TYPE.HYPERLINK, True))
    run = OxmlElement("w:r")
    props = OxmlElement("w:rPr")
    for tag, on in (("w:b", span.bold), ("w:i", span.italic), ("w:strike", span.strike)):
        if on:
            props.append(OxmlElement(tag))
    colour = OxmlElement("w:color")
    colour.set(qn("w:val"), colour_hex)
    underline = OxmlElement("w:u")
    underline.set(qn("w:val"), "single")
    props.extend([colour, underline])
    if size is not None:
        half_points = OxmlElement("w:sz")
        half_points.set(qn("w:val"), str(round(size.pt * 2)))
        props.append(half_points)
    run.append(props)
    words = OxmlElement("w:t")
    words.set(qn("xml:space"), "preserve")
    words.text = text.replace("\n", " ")
    run.append(words)
    link.append(run)
    para._p.append(link)


def _word_runs(para: Any, text: str, *, size: Any = None, header: bool = False) -> None:
    """Inline Markdown into a Word paragraph; text is written as it is, with no hidden marks.

    Long addresses wrap at the cell edge, since table columns have fixed widths. In a
    `header` cell (white on dark blue) links are white and code gets no grey shading.
    """
    spans = _spans(text)
    for span, target in zip(spans, _link_ends(spans, clickable=False), strict=True):
        shown = span.text + (f" ({target})" if target else "")
        if span.url and _SAFE_URL.match(span.url):
            _word_hyperlink(para, span, shown, size, _HEADER_TEXT if header else _LINK_COLOUR)
            continue
        run = para.add_run()
        _word_text(run, shown)
        run.bold = span.bold or None
        run.italic = span.italic or None
        if span.strike:
            run.font.strike = True
        if size is not None:
            run.font.size = size
        if span.code:
            run.font.name = "Consolas"
            if not header:
                _shade(run._r.get_or_add_rPr(), _CODE_FILL)


class _WordLists:
    """List styles by depth, and numbering that restarts for each numbered list."""

    def __init__(self, doc: Any) -> None:
        self.doc = doc
        self.numbers: dict[int, int] = {}
        self.counts: dict[int, int] = {}

    def end(self) -> None:
        """A block that is not a list item ends every open list."""
        self.numbers.clear()
        self.counts.clear()

    def add(self, block: _Block) -> Any:
        depth = block.level
        for level in [lv for lv in self.numbers if lv > depth]:
            del self.numbers[level]
            self.counts.pop(level, None)
        suffix = f" {depth + 1}" if depth else ""
        if block.kind == "bullet":
            self.numbers.pop(depth, None)
            self.counts.pop(depth, None)
            return self.doc.add_paragraph(style=f"List Bullet{suffix}")
        para = self.doc.add_paragraph(style=f"List Number{suffix}")
        count = self.counts.get(depth, 0) + 1
        if depth not in self.numbers or block.number > count:
            # A new list, or a written number that jumps ("1., 3."): numbering from it.
            self.numbers[depth] = self._restart(para.style, block.number)
            count = block.number
        self.counts[depth] = count
        num_pr = para._p.get_or_add_pPr().get_or_add_numPr()
        num_pr.get_or_add_ilvl().val = 0
        num_pr.get_or_add_numId().val = self.numbers[depth]
        return para

    def _restart(self, style: Any, start: int) -> int:
        numbering = self.doc.part.numbering_part.element
        style_num = style.element.pPr.numPr.numId.val
        abstract = numbering.num_having_numId(style_num).abstractNumId.val
        num = numbering.add_num(abstract)
        num.add_lvlOverride(ilvl=0).add_startOverride(start)
        return int(num.numId)


def _md_table(doc: Any, rows: Sequence[Sequence[str]]) -> None:
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Emu, Pt, RGBColor

    section = doc.sections[-1]
    usable = section.page_width - section.left_margin - section.right_margin
    plain = [[_plain(text) for text in row] for row in rows]
    widths = [Emu(int(w)) for w in _column_widths(plain[0], plain[1:], float(usable))]
    grid = doc.add_table(rows=0, cols=len(rows[0]))
    grid.style = "Table Grid"
    grid.autofit = False
    for i, row in enumerate(rows):
        line = grid.add_row()
        if i == 0:
            repeat = OxmlElement("w:tblHeader")
            repeat.set(qn("w:val"), "true")
            line._tr.get_or_add_trPr().append(repeat)
        for cell, text, width in zip(line.cells, row, widths, strict=True):
            cell.width = width
            para = cell.paragraphs[0]
            para.paragraph_format.space_after = Pt(0)
            _word_runs(para, text, size=Pt(9), header=i == 0)
            if i == 0:
                _shade(cell._tc.get_or_add_tcPr(), _HEADER_FILL)
                for run in para.runs:
                    run.bold = True
                    run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    for column, width in zip(grid.columns, widths, strict=True):
        column.width = width
    doc.add_paragraph()


def markdown_to_docx(markdown: str, path: Path, title: str) -> Path:
    """A Word document from Markdown: headings, paragraphs, lists, tables, quotes, links."""
    doc = _document(title)
    if _wide_markdown(markdown):
        _landscape(doc)
    _markdown_into(doc, markdown)
    target = path.with_suffix(".docx")
    target.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(target))
    return target


def _markdown_into(doc: Any, markdown: str, *, shift: int = 0) -> None:
    """Append Markdown to an open document; `shift` moves every heading down that many levels."""
    from docx.shared import Pt

    lists = _WordLists(doc)
    for block in _markdown_blocks(markdown):
        if block.kind in ("bullet", "numbered"):
            _word_runs(lists.add(block), block.text)
            continue
        lists.end()
        if block.kind == "table":
            _md_table(doc, block.rows)
        elif block.kind == "code":
            para = doc.add_paragraph()
            _shade(para._p.get_or_add_pPr(), _CODE_FILL)
            run = para.add_run()
            _word_text(run, block.text)
            run.font.name = "Consolas"
            run.font.size = Pt(9)
        elif block.kind == "heading":
            _word_runs(doc.add_heading("", level=min(block.level + shift, 4)), block.text)
        elif block.kind == "quote":
            _word_runs(doc.add_paragraph(style="Intense Quote"), block.text)
        else:
            _word_runs(doc.add_paragraph(), block.text)


# -- PDF


def _pdf_inline(text: str, font: _PdfFont) -> tuple[str, int]:
    """Inline Markdown as reportlab paragraph markup; and the glyphs replaced.

    A link shows its words and its address, so a printed page keeps where it points.
    """
    out: list[str] = []
    replaced = 0
    spans = _spans(text)
    for span, address_after in zip(spans, _link_ends(spans), strict=True):
        safe, missing = _pdf_text(span.text, font)
        replaced += missing
        if span.code:
            safe = f'<font face="Courier">{safe}</font>'
        if span.url and _SAFE_URL.match(span.url):
            href = escape(span.url, {'"': "&quot;"})
            safe = f'<link href="{href}" color="#{_LINK_COLOUR}">{safe}</link>'
        if address_after:
            address, missing = _pdf_text(address_after, font)
            replaced += missing
            safe += f" ({address})"
        if span.strike:
            safe = f"<strike>{safe}</strike>"
        if span.italic:
            safe = f"<i>{safe}</i>"
        if span.bold:
            safe = f"<b>{safe}</b>"
        out.append(safe)
    return "".join(out), replaced


def markdown_to_pdf(markdown: str, path: Path, title: str) -> Path:
    """A PDF from Markdown, laid out like `markdown_to_docx` (needs reportlab)."""
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import Paragraph, Spacer, XPreformatted

    font = _pdf_font()
    styles = _pdf_styles(font)
    target = path.with_suffix(".pdf")
    target.parent.mkdir(parents=True, exist_ok=True)
    doc = _pdf_document(target, title, font, wide=_wide_markdown(markdown))
    story: list[Any] = []
    replaced = 0
    numbers: dict[int, int] = {}
    indent = [
        ParagraphStyle(
            f"bullet{depth}",
            parent=styles["bullet"],
            leftIndent=14 + 14 * depth,
            bulletIndent=2 + 14 * depth,
        )
        for depth in range(_LIST_LEVELS)
    ]
    for block in _markdown_blocks(markdown):
        if block.kind not in ("numbered", "bullet"):
            numbers.clear()
        if block.kind == "table":
            cells: list[list[str]] = []
            for row in block.rows:
                marked = []
                for text in row:
                    safe, missing = _pdf_inline(text, font)
                    replaced += missing
                    marked.append(safe)
                cells.append(marked)
            plain = [[_plain(text, addresses=True) for text in row] for row in block.rows]
            grid, _ = _pdf_grid(
                cells[0], cells[1:], font, styles, doc.width, cells_are_markup=True, measure=plain
            )
            story += [grid, Spacer(1, 6)]
            continue
        if block.kind == "code":
            safe, missing = _pdf_text(block.text, font)
            replaced += missing
            story.append(XPreformatted(safe.replace("<br/>", "\n"), styles["code"]))
            continue
        safe, missing = _pdf_inline(block.text, font)
        replaced += missing
        if block.kind == "heading":
            story.append(Paragraph(safe, styles[f"h{block.level}"]))
        elif block.kind in ("bullet", "numbered"):
            for level in [lv for lv in numbers if lv > block.level]:
                del numbers[level]
            if block.kind == "bullet":
                numbers.pop(block.level, None)
                story.append(Paragraph(safe, indent[block.level], bulletText="•"))
            else:
                following = numbers.get(block.level, block.number - 1) + 1
                numbers[block.level] = max(following, block.number)  # "1., 3." keeps its 3
                label = f"{numbers[block.level]}."
                story.append(Paragraph(safe, indent[block.level], bulletText=label))
        elif block.kind == "quote":
            story.append(Paragraph(safe, styles["quote"]))
        else:
            story.append(Paragraph(safe, styles["body"]))
    if replaced:
        story.append(Paragraph(_glyph_note(replaced, "Markdown"), styles["note"]))
    if not story:
        story.append(Paragraph("", styles["body"]))
    doc.build(story, onFirstPage=doc.cp_footer, onLaterPages=doc.cp_footer)
    return target
