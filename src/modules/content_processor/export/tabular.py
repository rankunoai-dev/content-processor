"""Tables to CSV and XLSX without silent loss (STAGE4 §2, report R1 and friends).

Two spreadsheet limits shape every report:

* An XLSX cell holds at most 32,767 characters, counted the way Excel counts
  them (UTF-16 code units, so an emoji is two). `split_cell` cuts long text
  into parts that concatenate back exactly, and `expand_split_column` turns
  one long column into `name`, `name_part_2`, … plus a part count and a flag.
  The XLSX writer refuses any cell over the limit instead of truncating it.
* XML 1.0 cannot carry most C0 control characters. The XLSX writer replaces
  them with U+FFFD and reports how many it replaced; CSV and JSONL keep the
  text verbatim.

CSV is written as UTF-8 with a BOM so Excel detects the encoding. Text cells
that a spreadsheet would run as a formula (`=`, `+`, `-`, `@`, tab, CR first)
get a leading apostrophe in CSV, because the content comes from third-party
pages; XLSX cells are typed as strings and are never formulas, so they stay
verbatim. JSONL is the verbatim, programmatic copy.

The XLSX writer uses only the standard library (inline strings, one sheet per
table, a bold header row, frozen header pane).
"""

from __future__ import annotations

import csv
import json
import math
import time
import zipfile
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from itertools import islice
from pathlib import Path
from xml.sax.saxutils import escape

__all__ = [
    "XLSX_CELL_LIMIT",
    "XLSX_MAX_ROWS",
    "Cell",
    "StreamTable",
    "Table",
    "expand_split_column",
    "split_cell",
    "split_columns",
    "split_row",
    "url_list",
    "utf16_len",
    "write_csv",
    "write_jsonl",
    "write_xlsx",
    "xml_safe",
]

URLS_IN_CELL = 25
"""Addresses shown in one cell when another sheet lists them all."""
XLSX_CELL_LIMIT = 32_767
XLSX_MAX_ROWS = 1_048_576
"""Rows in one Excel sheet, header included; longer tables continue on "Name (2)"."""
"""Maximum characters (UTF-16 code units) in one spreadsheet cell."""

Cell = str | int | float | bool | None
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")
_SHEET_FORBIDDEN = set("[]:*?/\\")


@dataclass
class Table:
    """A named sheet: ordered columns and rows keyed by column name."""

    name: str
    columns: list[str]
    rows: list[dict[str, Cell]] = field(default_factory=list)
    wrap_columns: frozenset[str] = frozenset()
    """XLSX only: cells of these columns wrap text, so line breaks show in Excel."""
    widths: Mapping[str, float] = field(default_factory=dict)
    """XLSX only: column widths in characters."""
    guide: tuple[str, ...] = ()
    """XLSX only: lines above the headers (what to review and why). The headers then get a
    colour and filter arrows."""
    marks: Mapping[str, Mapping[str, str]] = field(default_factory=dict)
    """XLSX only: column -> {cell text: "good" / "check" / "bad"}, shown as a cell colour."""
    notes: Mapping[str, str] = field(default_factory=dict)
    """XLSX only: column -> comment on its header cell (what it means, where it comes from)."""


@dataclass
class StreamTable:
    """A sheet whose rows are made while it is written: they are never all in memory.

    `rows` gives a fresh iterator of exactly `count` rows each time it is called; the
    caller has worked out `columns` (split text columns included) in an earlier pass.
    `write_xlsx` takes it wherever it takes a `Table`.
    """

    name: str
    columns: list[str]
    rows: Callable[[], Iterable[dict[str, Cell]]]
    count: int
    wrap_columns: frozenset[str] = frozenset()
    widths: Mapping[str, float] = field(default_factory=dict)


def url_list(urls: Iterable[str], sheet: str = "") -> str:
    """The addresses behind a count, one per line, each once.

    With `sheet` (where every address has its own row) a long list shows its first
    `URLS_IN_CELL` and says where the rest are; without it, as many as a cell holds.
    """
    every = [u for u in dict.fromkeys(urls) if u]
    shown: list[str] = []
    size = 0
    for url in every:
        size += utf16_len(url) + 1
        if size > XLSX_CELL_LIMIT - 200 or (sheet and len(shown) == URLS_IN_CELL):
            break
        shown.append(url)
    if len(shown) < len(every):
        where = f": see the {sheet} sheet" if sheet else ""
        shown.append(f"... and {len(every) - len(shown):,} more{where}")
    return "\n".join(shown)


def utf16_len(text: str) -> int:
    """Length as Excel counts it (UTF-16 code units)."""
    return sum(2 if ord(ch) > 0xFFFF else 1 for ch in text)


def split_cell(text: str, limit: int = XLSX_CELL_LIMIT) -> list[str]:
    """Split `text` into parts of at most `limit` UTF-16 units; `"".join` restores it.

    A surrogate pair is never cut in half. Empty text yields one empty part.
    """
    if limit < 2:
        msg = "limit must be at least 2 (one astral character)"
        raise ValueError(msg)
    parts: list[str] = []
    start = 0
    units = 0
    for index, ch in enumerate(text):
        width = 2 if ord(ch) > 0xFFFF else 1
        if units + width > limit:
            parts.append(text[start:index])
            start = index
            units = 0
        units += width
    parts.append(text[start:])
    return parts


def split_row(row: dict[str, Cell], column: str, *, limit: int = XLSX_CELL_LIMIT) -> int:
    """Split one row's text column in place (see `expand_split_column`); return its parts."""
    value = row.get(column)
    parts = split_cell(value if isinstance(value, str) else "", limit)
    row[column] = parts[0]
    for n, part in enumerate(parts[1:], start=2):
        row[f"{column}_part_{n}"] = part
    row[f"{column}_parts"] = len(parts)
    row[f"{column}_split"] = len(parts) > 1
    return len(parts)


def split_columns(columns: Sequence[str], column: str, most: int) -> list[str]:
    """The column order once `column` is split into at most `most` parts."""
    extra = [f"{column}_part_{n}" for n in range(2, most + 1)]
    position = list(columns).index(column) + 1
    ordered = list(columns[:position]) + extra + list(columns[position:])
    return [*ordered, f"{column}_parts", f"{column}_split"]


def expand_split_column(
    rows: Sequence[dict[str, Cell]],
    columns: Sequence[str],
    column: str,
    *,
    limit: int = XLSX_CELL_LIMIT,
) -> list[str]:
    """Split one text column in place; return the new column order.

    `column` keeps part 1, `column_part_2` … `column_part_N` hold the rest
    (N is the most parts any row needed), `column_parts` holds the count and
    `column_split` flags rows whose text did not fit in one cell.
    """
    most = 1
    for row in rows:
        most = max(most, split_row(row, column, limit=limit))
    return split_columns(columns, column, most)


def _legal_xml_char(ch: str) -> bool:
    cp = ord(ch)
    return (
        cp in (0x9, 0xA, 0xD)
        or 0x20 <= cp <= 0xD7FF
        or 0xE000 <= cp <= 0xFFFD
        or 0x10000 <= cp <= 0x10FFFF
    )


def xml_safe(text: str) -> tuple[str, int]:
    """Replace characters XML 1.0 cannot carry with U+FFFD; return (text, replaced)."""
    if all(_legal_xml_char(ch) for ch in text):
        return text, 0
    out: list[str] = []
    replaced = 0
    for ch in text:
        if _legal_xml_char(ch):
            out.append(ch)
        else:
            out.append("�")
            replaced += 1
    return "".join(out), replaced


def _csv_value(value: Cell, formula_guard: bool) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        if formula_guard and value.startswith(_FORMULA_PREFIXES):
            return "'" + value
        return value
    return str(value)


def write_csv(path: Path, table: Table, *, formula_guard: bool = True) -> int:
    """Write one table as CSV (UTF-8 with BOM). Returns the row count."""
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(table.columns)
        for row in table.rows:
            writer.writerow([_csv_value(row.get(c), formula_guard) for c in table.columns])
    return len(table.rows)


def write_jsonl(path: Path, rows: Iterable[Mapping[str, object]]) -> int:
    """Write rows verbatim as JSON lines. Returns the row count."""
    count = 0
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")
            count += 1
    return count


def _column_letter(index: int) -> str:
    letters = ""
    n = index + 1
    while n:
        n, rem = divmod(n - 1, 26)
        letters = chr(65 + rem) + letters
    return letters


def _sheet_name(name: str, taken: set[str]) -> str:
    clean = "".join("_" if ch in _SHEET_FORBIDDEN else ch for ch in name).strip("'") or "Sheet"
    clean = clean[:31]
    candidate = clean
    n = 2
    while candidate.lower() in taken:
        suffix = f" ({n})"
        candidate = clean[: 31 - len(suffix)] + suffix
        n += 1
    taken.add(candidate.lower())
    return candidate


class _Sheet:
    def __init__(self) -> None:
        self.replaced = 0

    def cell(self, ref: str, value: Cell, style: int = 0) -> str:
        style_attr = f' s="{style}"' if style else ""
        if value is None:
            return ""
        if isinstance(value, bool):
            return f'<c r="{ref}" t="b"{style_attr}><v>{int(value)}</v></c>'
        if isinstance(value, int | float):
            if isinstance(value, float) and not math.isfinite(value):
                value = str(value)  # NaN/inf have no XLSX number form
            else:
                return f'<c r="{ref}"{style_attr}><v>{value!r}</v></c>'
        if utf16_len(value) > XLSX_CELL_LIMIT:
            msg = f"cell {ref} exceeds {XLSX_CELL_LIMIT} characters; split it first"
            raise ValueError(msg)
        safe, replaced = xml_safe(value)
        self.replaced += replaced
        return (
            f'<c r="{ref}" t="inlineStr"{style_attr}>'
            f'<is><t xml:space="preserve">{escape(safe)}</t></is></c>'
        )

    def xml(self, table: Table) -> str:
        """The whole sheet as one string (small sheets, tests); `pieces` streams it."""
        return "".join(self.pieces(table))

    def pieces(
        self, table: Table | StreamTable, rows: Iterable[dict[str, Cell]] | None = None
    ) -> Iterator[str]:
        """The sheet's XML one row at a time: a huge sheet is never one string in memory.

        `rows` (default: the table's own rows) are the rows of this sheet.
        """
        if rows is None:
            rows = table.rows if isinstance(table, Table) else table.rows()
        cols = "".join(
            f'<col min="{i + 1}" max="{i + 1}" width="{table.widths[name]}" customWidth="1"/>'
            for i, name in enumerate(table.columns)
            if name in table.widths
        )
        guide = table.guide if isinstance(table, Table) else ()
        marks = table.marks if isinstance(table, Table) else {}
        top = len(guide) + 1
        header = "".join(
            self.cell(f"{_column_letter(i)}{top}", name, style=_HEAD_STYLE if guide else 1)
            for i, name in enumerate(table.columns)
        )
        lines = "".join(
            f'<row r="{r}">{self.cell(f"A{r}", text, style=_GUIDE_STYLE)}</row>'
            for r, text in enumerate(guide, start=1)
        )
        yield (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            '<sheetViews><sheetView workbookViewId="0">'
            f'<pane ySplit="{top}" topLeftCell="A{top + 1}" '
            'activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>'
            + (f"<cols>{cols}</cols>" if cols else "")
            + f'<sheetData>{lines}<row r="{top}">{header}</row>'
        )
        r = top
        for r, row in enumerate(rows, start=top + 1):
            cells = "".join(
                self.cell(
                    f"{_column_letter(i)}{r}",
                    row.get(name),
                    style=_MARK_STYLES.get(marks[name].get(str(row.get(name)), ""), 0)
                    if name in marks
                    else _WRAP_STYLE
                    if name in table.wrap_columns
                    else 0,
                )
                for i, name in enumerate(table.columns)
            )
            yield f'<row r="{r}">{cells}</row>'
        last = _column_letter(max(0, len(table.columns) - 1))
        filters = f'<autoFilter ref="A{top}:{last}{r}"/>' if guide and r > top else ""
        drawing = '<legacyDrawing r:id="rId1"/>' if _header_notes(table) else ""
        yield f"</sheetData>{filters}{drawing}</worksheet>"


def _header_notes(table: Table | StreamTable) -> list[tuple[int, str]]:
    """(column index, comment) for the headers that have one."""
    if not isinstance(table, Table):
        return []
    return [(i, table.notes[c]) for i, c in enumerate(table.columns) if table.notes.get(c)]


def _comments_xml(notes: Sequence[tuple[int, str]], row: int) -> str:
    items = "".join(
        f'<comment ref="{_column_letter(i)}{row}" authorId="0"><text><r><rPr><sz val="9"/>'
        f'</rPr><t xml:space="preserve">{escape(xml_safe(text)[0])}</t></r></text></comment>'
        for i, text in notes
    )
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<comments xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f"<authors><author>RankUno</author></authors><commentList>{items}</commentList></comments>"
    )


def _comments_vml(notes: Sequence[tuple[int, str]], row: int) -> str:
    """The boxes Excel draws the comments in, tall enough for their text."""
    shapes = "".join(
        f'<v:shape id="_x0000_s{1025 + n}" type="#_x0000_t202" style="position:absolute;'
        f"width:300pt;height:{30 + 13 * sum(len(x) // 58 + 1 for x in text.splitlines())}pt;"
        'visibility:hidden" fillcolor="#ffffe1" o:insetmode="auto"><v:fill color2="#ffffe1"/>'
        '<v:textbox style="mso-direction-alt:auto"/><x:ClientData ObjectType="Note">'
        f"<x:MoveWithCells/><x:AutoFill>False</x:AutoFill><x:Row>{row - 1}</x:Row>"
        f"<x:Column>{i}</x:Column></x:ClientData></v:shape>"
        for n, (i, text) in enumerate(notes)
    )
    return (
        '<xml xmlns:v="urn:schemas-microsoft-com:vml" '
        'xmlns:o="urn:schemas-microsoft-com:office:office" '
        'xmlns:x="urn:schemas-microsoft-com:office:excel">'
        '<v:shapetype id="_x0000_t202" coordsize="21600,21600" o:spt="202" '
        'path="m,l,21600r21600,l21600,xe"><v:stroke joinstyle="miter"/>'
        f'<v:path gradientshapeok="t" o:connecttype="rect"/></v:shapetype>{shapes}</xml>'
    )


def _comments_rels(sheet: int) -> str:
    base = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f'<Relationship Id="rId1" Type="{base}/vmlDrawing" '
        f'Target="../drawings/vmlDrawing{sheet}.vml"/>'
        f'<Relationship Id="rId2" Type="{base}/comments" Target="../comments{sheet}.xml"/>'
        "</Relationships>"
    )


_CONTENT_TYPES_HEAD = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="rels" '
    'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
    '<Default Extension="xml" ContentType="application/xml"/>'
    '<Default Extension="vml" '
    'ContentType="application/vnd.openxmlformats-officedocument.vmlDrawing"/>'
    '<Override PartName="/xl/workbook.xml" '
    'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
    '<Override PartName="/xl/styles.xml" '
    'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
)
_ROOT_RELS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" '
    'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
    'Target="xl/workbook.xml"/></Relationships>'
)
_WRAP_STYLE = 2
_HEAD_STYLE = 3
_GUIDE_STYLE = 4
_MARK_STYLES = {"good": 5, "check": 6, "bad": 7}

_STYLES = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
    '<fonts count="4"><font><sz val="11"/><name val="Calibri"/></font>'
    '<font><b/><sz val="11"/><name val="Calibri"/></font>'
    '<font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>'
    '<font><sz val="11"/><color rgb="FF404040"/><name val="Calibri"/></font></fonts>'
    '<fills count="6"><fill><patternFill patternType="none"/></fill>'
    '<fill><patternFill patternType="gray125"/></fill>'
    + "".join(
        f'<fill><patternFill patternType="solid"><fgColor rgb="FF{c}"/></patternFill></fill>'
        for c in ("1F4E78", "C6EFCE", "FFEB9C", "FFC7CE")
    )
    + "</fills>"
    '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
    '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
    '<cellXfs count="8"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
    '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/>'
    '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1">'
    '<alignment wrapText="1" vertical="top"/></xf>'
    '<xf numFmtId="0" fontId="2" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1" '
    'applyAlignment="1"><alignment wrapText="1" vertical="center"/></xf>'
    '<xf numFmtId="0" fontId="3" fillId="0" borderId="0" xfId="0" applyFont="1"/>'
    + "".join(
        f'<xf numFmtId="0" fontId="0" fillId="{i}" borderId="0" xfId="0" applyFill="1" '
        'applyAlignment="1"><alignment vertical="top"/></xf>'
        for i in (3, 4, 5)
    )
    + "</cellXfs>"
    '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
    "</styleSheet>"
)


def _sheet_parts(
    table: Table | StreamTable, max_rows: int
) -> list[tuple[Table | StreamTable, int]]:
    """(table, rows on this sheet) for each sheet the table needs, header included."""
    per_sheet = max(1, max_rows - 1 - len(table.guide if isinstance(table, Table) else ()))
    total = len(table.rows) if isinstance(table, Table) else table.count
    if total <= per_sheet:
        return [(table, total)]
    return [(table, min(per_sheet, total - start)) for start in range(0, total, per_sheet)]


def write_xlsx(
    path: Path, tables: Sequence[Table | StreamTable], *, max_rows: int = XLSX_MAX_ROWS
) -> int:
    """Write tables as sheets of one workbook. Returns characters replaced for XML.

    A table with more rows than one Excel sheet holds continues on further sheets
    named "Name (2)", "Name (3)", each with the header row: nothing is dropped.

    Raises:
        ValueError: A text cell is longer than `XLSX_CELL_LIMIT`; split it with
            `expand_split_column` first. Nothing is ever truncated.
    """
    if not tables:
        msg = "an XLSX workbook needs at least one table"
        raise ValueError(msg)
    # one row iterator per table, shared by its sheets (written one after the other)
    sources: dict[int, Iterator[dict[str, Cell]]] = {}
    taken: set[str] = set()
    # names first (cheap); each sheet's XML is then written into the archive row by row,
    # so a sheet of hundreds of thousands of rows is never one string in memory
    sheets: list[tuple[str, Table | StreamTable, int]] = [
        (_sheet_name(table.name, taken), table, count)
        for table in tables
        for _table, count in _sheet_parts(table, max_rows)
    ]
    replaced = 0
    overrides = "".join(
        f'<Override PartName="/xl/worksheets/sheet{i}.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        for i in range(1, len(sheets) + 1)
    ) + "".join(
        f'<Override PartName="/xl/comments{i}.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.comments+xml"/>'
        for i, (_name, table, _count) in enumerate(sheets, start=1)
        if _header_notes(table)
    )
    workbook_sheets = "".join(
        f'<sheet name="{escape(name, {chr(34): "&quot;"})}" sheetId="{i}" r:id="rId{i}"/>'
        for i, (name, _table, _count) in enumerate(sheets, start=1)
    )
    workbook = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f"<sheets>{workbook_sheets}</sheets></workbook>"
    )
    sheet_rels = "".join(
        f'<Relationship Id="rId{i}" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
        f'Target="worksheets/sheet{i}.xml"/>'
        for i in range(1, len(sheets) + 1)
    )
    styles_rel = (
        f'<Relationship Id="rId{len(sheets) + 1}" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" '
        'Target="styles.xml"/>'
    )
    workbook_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f"{sheet_rels}{styles_rel}</Relationships>"
    )
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", _CONTENT_TYPES_HEAD + overrides + "</Types>")
        archive.writestr("_rels/.rels", _ROOT_RELS)
        archive.writestr("xl/workbook.xml", workbook)
        archive.writestr("xl/_rels/workbook.xml.rels", workbook_rels)
        archive.writestr("xl/styles.xml", _STYLES)
        for i, (_name, table, count) in enumerate(sheets, start=1):
            if id(table) not in sources:
                sources[id(table)] = iter(table.rows if isinstance(table, Table) else table.rows())
            sheet = _Sheet()
            info = zipfile.ZipInfo(f"xl/worksheets/sheet{i}.xml", date_time=time.localtime()[:6])
            info.compress_type = zipfile.ZIP_DEFLATED
            with archive.open(info, "w", force_zip64=True) as out:
                for piece in sheet.pieces(table, islice(sources[id(table)], count)):
                    out.write(piece.encode("utf-8"))
            replaced += sheet.replaced
            if notes := _header_notes(table):
                top = len(table.guide) + 1 if isinstance(table, Table) else 1
                archive.writestr(f"xl/worksheets/_rels/sheet{i}.xml.rels", _comments_rels(i))
                archive.writestr(f"xl/comments{i}.xml", _comments_xml(notes, top))
                archive.writestr(f"xl/drawings/vmlDrawing{i}.vml", _comments_vml(notes, top))
    for table in tables:  # a stream must give exactly the rows it promised
        if isinstance(table, StreamTable) and next(sources[id(table)], None) is not None:
            msg = f"sheet {table.name!r} gave more rows than its count {table.count}"
            raise ValueError(msg)
    return replaced
