"""The report core: every column explained, empty sheets say why, comments open in Excel."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from src.modules.content_processor.export.tabular import Table
from src.modules.report_core import explain, write_workbook
from src.modules.report_core.core import HELPERS, START, column_rule
from src.modules.report_core.sections import SECTIONS
from src.modules.research.cannibal import _LIST_OR_FILE

ROOT = Path(__file__).resolve().parents[3]
BUILDERS = {
    "pages": ("research/store.py", ("plan_tables", "page_tables")),
    "research": ("research/store.py", ("research_tables",)),
    "themes": ("theming/store.py", ("theme_tables",)),
    "gaps": ("gaps/store.py", ("gap_tables",)),
    "backlinks": ("backlinks/store.py", ("backlink_tables",)),
    "analytics": ("analytics/store.py", ("analytics_tables",)),
    "monitoring": ("monitoring/store.py", ("check_tables",)),
}


def _literals(section: str) -> tuple[set[str], set[str]]:
    """(sheet names, column names) written in the section's table builders."""
    path, functions = BUILDERS[section]
    tree = ast.parse((ROOT / "src/modules" / path).read_text(encoding="utf-8"))
    sheets: set[str] = set()
    columns: set[str] = set()
    for fn in ast.walk(tree):
        if not isinstance(fn, ast.FunctionDef) or fn.name not in functions:
            continue
        for node in ast.walk(fn):
            if isinstance(node, ast.Dict):  # a row: {"Column": value, ...}
                keys = [k.value for k in node.keys if isinstance(k, ast.Constant)]
                columns |= {k for k in keys if isinstance(k, str)}
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "Table":
                name = node.args[0] if node.args else None
                if isinstance(name, ast.Constant):
                    sheets.add(str(name.value))
    return sheets - HELPERS, columns


@pytest.mark.parametrize("section", sorted(SECTIONS))
def test_every_sheet_and_column_is_explained(section: str) -> None:
    """A new sheet or column must be explained in `report_core/sections` to be shipped."""
    sheets, columns = _literals(section)
    known = SECTIONS[section].sheets
    assert sheets <= set(known), f"sheets without an explanation: {sheets - set(known)}"
    helper_columns = {"Column", "Meaning", "Note"}
    unexplained = {
        c
        for c in columns - helper_columns
        if not any(column_rule(sheet, c) is not None for sheet in known.values())
    }
    assert not unexplained, f"columns without an explanation: {sorted(unexplained)}"


def test_empty_sheet_and_columns_say_which_source_is_missing() -> None:
    tables = [
        Table("CTR opportunities", ["Page or query", "Clicks"], []),
        Table("Search detail", ["Search", "Clicks"], [{"Search": "po", "Clicks": None}]),
        Table("Notes", ["Note"], [{"Note": "x"}]),
    ]
    start, ctr, detail, notes = explain("pages", tables, {"gsc": "no Search Console data"})
    assert isinstance(ctr, Table) and isinstance(detail, Table) and isinstance(start, Table)
    assert "Why it is empty: no Search Console data" in ctr.guide
    assert "Empty columns: Clicks: no Search Console data" in detail.guide
    assert "EMPTY IN THIS REPORT: no Search Console data" in detail.notes["Clicks"]
    assert "EMPTY" not in detail.notes["Search"]
    assert start.name == START and [r["Sheet"] for r in start.rows] == [ctr.name, detail.name]
    assert notes is tables[2]
    # with the source there, an empty sheet says nothing was found instead
    found = explain("pages", tables[:1])[1]
    assert isinstance(found, Table) and "under 60%" in found.guide[-1]


def test_unknown_report_is_written_as_it_is() -> None:
    tables = [Table("Anything", ["A"], [{"A": 1}])]
    assert explain("no-such-report", tables) == tables


def test_workbook_opens_with_lines_headers_and_comments(tmp_path: Path) -> None:
    openpyxl = pytest.importorskip("openpyxl")
    path = tmp_path / "r.xlsx"
    rows = [{"Search": "po & <b>", "Position": 3}]
    write_workbook(path, "pages", [Table("Search detail", ["Search", "Position"], rows)])
    book = openpyxl.load_workbook(path)
    assert book.sheetnames == [START, "Search detail"]
    sheet = book["Search detail"]
    top = next(c.row for c in sheet["A"] if c.value == "Search")
    assert str(sheet["A1"].value).startswith("What this sheet is:")
    assert sheet.cell(top + 1, 1).value == "po & <b>" and sheet.cell(top + 1, 2).value == 3
    assert "Source: " in sheet.cell(top, 2).comment.text


@pytest.mark.parametrize(
    ("path", "unfit"),
    [
        ("/mind/blog/tag/ai", True),
        ("/blog/mind/category/agro", True),
        ("/prod/files/news-release_0.pdf", True),
        ("/category/running-shoes", False),
        ("/managed-services/procurement-outsourcing", False),
        ("/blog/strategy/supplier-enablement", False),
    ],
)
def test_list_pages_and_files_cannot_own_a_search(path: str, unfit: bool) -> None:
    assert bool(_LIST_OR_FILE.search(path)) is unfit
