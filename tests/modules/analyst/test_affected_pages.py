"""A finding that counts pages comes with the pages: in the workbook, Word, PDF and Markdown."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from openpyxl import load_workbook

from src.modules.analyst.affected import Page, Problem, affected_pages, read_affected
from src.modules.analyst.playground import LedgerEntry
from src.modules.analyst.workbook import AFFECTED, card_workbook, url_appendix
from src.modules.content_processor.export.tabular import URLS_IN_CELL, url_list
from src.modules.content_processor.knowledge.inventory import late_issues

H1 = "fact:issue-aaaaaaaaaaaa"
PAGE = "fact:page-bbbbbbbbbbbb"
SITE = "https://www.acme.com"
TEXT = f"""# Fixes

## Summary

- **Headings.** 12 pages have no H1 [{H1}].
  - the careers template
```mermaid
graph TD
```

## Fix checklist

Order: worst first.

| # | Root cause | Pages affected | Evidence |
|---|---|---|---|
| 1 | No H1 | 12 pages | [{H1}] [{PAGE}] |
| 2 | Contact page: use `a \\| b` | /contact | [{PAGE}] |

## Sources

| Ref | Website |
|---|---|
"""


def ledger() -> dict[str, LedgerEntry]:
    issue = LedgerEntry(ref=H1, kind="issue", website="acme.com", title="h1_missing: No H1.")
    page = LedgerEntry(ref=PAGE, kind="page", website="acme.com", url=f"{SITE}/contact")
    return {H1: issue, PAGE: page}


def problem(n: int = 12) -> Problem:
    return Problem(H1, "acme.com", "No H1.", [Page(f"{SITE}/{i}", f"Page {i}") for i in range(n)])


def test_every_row_shows_its_addresses_and_one_sheet_lists_them_all(tmp_path: Path) -> None:
    book = load_workbook(card_workbook(TEXT, ledger(), {H1: problem()}, tmp_path / "c.xlsx"))
    assert book.sheetnames == ["Summary", "Fix checklist", "Notes", AFFECTED]
    sheet = book["Fix checklist"]
    head = [c.value for c in sheet[1]]
    assert head == ["#", "Root cause", "Pages affected", "Page URLs", "All affected pages"]
    urls = str(sheet["D2"].value).split("\n")
    assert urls[0] == f"{SITE}/0" and urls[-1].startswith("... and 2 more")
    assert sheet["E2"].hyperlink.location == f"'{AFFECTED}'!A2"
    assert sheet["B3"].value == "Contact page: use a | b" and sheet["D3"].value == f"{SITE}/contact"
    assert [r[1] for r in book[AFFECTED].iter_rows(min_row=2, values_only=True)] == [
        p.url for p in problem().pages
    ]
    summary = book["Summary"]
    assert summary.max_row == 2 and "careers template" in str(summary["B2"].value)


def test_word_and_pdf_list_the_addresses_too() -> None:
    text = url_appendix(TEXT, {H1: problem(30)})
    assert "### No H1. (30 pages)" in text and f"- {SITE}/24" in text
    assert "... and 5 more: the Excel download lists every page" in text
    assert url_appendix("nothing cited", {H1: problem()}) == ""


def test_pages_come_from_the_inventory_once_each_and_are_kept(tmp_path: Path) -> None:
    def line(path: str, codes: list[str]) -> str:
        issues = [{"code": c, "count": 2, "examples": ["x"]} for c in codes]
        return json.dumps({"url": SITE + path, "head": {"title": path}, "issues": issues})

    lines = [line("/a", ["h1_missing"]), line("/a", ["h1_missing"]), line("/b", ["noindex"])]
    inventory = tmp_path / "run.inventory.jsonl"
    inventory.write_text("\n".join(lines), encoding="utf-8")
    site = SimpleNamespace(file=lambda suffix: inventory if "inventory" in suffix else None)
    play: Any = SimpleNamespace(website=lambda w: w, site_data=lambda w: site, project_ids=[])
    found = affected_pages(ledger().values(), play)
    assert [p.url for p in found[H1].pages] == [f"{SITE}/a"], "an address listed twice counts once"
    first = read_affected(tmp_path, ledger().values(), play)
    version = read_affected(tmp_path, [ledger()[PAGE]], play, source="deliverable.v1.md")
    assert version == {} and (tmp_path / "affected.deliverable.v1.json").exists()
    inventory.unlink()
    assert read_affected(tmp_path, ledger().values(), play) == first
    assert read_affected(tmp_path, [], play, source="deliverable.v1.md") == {}, "its own pages"


def test_schema_dates_and_untranslated_descriptions_are_found_in_stored_inventories() -> None:
    page = {
        "head": {"lang": "de-de", "description": "The platform for your procurement team"},
        "structured_data": [
            {"data": {"datePublished": "Fri, 02/05/2021 - 22:14", "dateModified": "2026-03-24"}}
        ],
    }
    found = {i["code"]: i["examples"] for i in late_issues(page)}
    assert found["structured_data_dates"] == ["datePublished: Fri, 02/05/2021 - 22:14"]
    assert "description_other_language" in found
    german = {"lang": "de", "description": "Die Plattform für den Einkauf"}
    assert late_issues({"head": german}) == []


def test_url_list_says_what_it_leaves_out() -> None:
    urls = [f"{SITE}/{i}" for i in range(URLS_IN_CELL + 3)]
    assert url_list(urls, "Pages").split("\n")[-1] == "... and 3 more: see the Pages sheet"
    assert url_list([*urls, urls[0]]).split("\n") == urls
    assert len(url_list(f"{SITE}/{'x' * 200}{i}" for i in range(500))) < 32_767
