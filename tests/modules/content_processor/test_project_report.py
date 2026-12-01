"""Project report: pages with extraction and confidence, and directional content matches."""

from __future__ import annotations

import zipfile
from pathlib import Path

from src.modules.content_processor.enums import EntityStatus, GapType, UrlBadge
from src.modules.content_processor.export.bundle import write_run_reports
from src.modules.content_processor.export.project_report import (
    NO_MATCH,
    PASSAGE_BREAK,
    match_rows,
    page_rows,
    project_report_tables,
    shared_line_rows,
)
from tests.modules.content_processor.l5_factory import block, gap, record, report_path, words


def _by_url(rows):
    return {r["URL"]: r for r in rows}


def _gap(rid: str, gap_type: GapType, reason: str):
    return gap(rid, gap_type, reason)


def test_pages_say_completeness_confidence_and_confirmed_share():
    full = record("https://x.example/full", ["One two three four.", "Five six."])
    rid = "res-partial"
    partial = record(
        "https://x.example/partial",
        badge=UrlBadge.PARTIAL,
        gaps=[
            _gap(rid, GapType.UNVISITED_STATE, "unvisited_tab:policy_disallows:hover_info:Pricing"),
            _gap(rid, GapType.DISCOVERY_OPEN, "discovery_open:unvisited_controls=1"),
        ],
        blocks=[
            block(rid, 0, "a b c d e f"),  # 6 words, confirmed
            block(rid, 1, "g h").model_copy(  # 2 words, not confirmed
                update={"status": EntityStatus.EXTRACTED_UNVERIFIED}
            ),
            block(rid, 2, "i j").model_copy(update={"confidence": 0.5}),  # OCR-like
        ],
    )
    image = record("https://x.example/logo.png", [], badge=UrlBadge.PARTIAL)
    rows = _by_url(page_rows([full, partial, image]))

    full = rows["https://x.example/full"]
    assert full | {"Content": None} == {
        "URL": "https://x.example/full",
        "Content": None,
        "Fully extracted": "Yes",
        "Extraction completeness": "Complete",
        "Confidence": "High",
        "Confirmed text %": 100.0,
        "Reading confidence %": 100.0,
        "Words": 6,
        "Status": "Fully captured",
        "Last scraped": "2026-10-16 09:00",
        "Site last modified": "",
        "Scrape action": "Scraped (not compared with earlier runs)",
        "What is missing": "",
    }

    p = rows["https://x.example/partial"]
    assert p["Fully extracted"] == "No"
    assert p["Extraction completeness"] == "Incomplete: 1 tab not opened (Pricing)"
    assert p["Confidence"] == "Low"
    assert p["Confirmed text %"] == 80.0  # 8 of 10 words confirmed
    assert p["Reading confidence %"] == 90.0  # (8 x 1.0 + 2 x 0.5) / 10

    img = rows["https://x.example/logo.png"]
    assert img["Confirmed text %"] is None and img["Confidence"] == "Low"


def test_volatile_placeholder_skipped_and_counted_controls():
    rid = "res-fund"
    volatile = record(
        "https://x.example/fund",
        ["The fund pays monthly."],
        badge=UrlBadge.NEEDS_REVIEW,
        gaps=[_gap(rid, GapType.VOLATILE, "settle_window_exhausted:polls=18")],
    )
    holder = record(
        "https://x.example/errors",
        ["Lorem ipsum dolor sit amet."],
        badge=UrlBadge.NEEDS_REVIEW,
        gaps=[_gap("res-errors", GapType.DEGRADED_VARIANT, "placeholder_content_suspected")],
    )
    skipped = record("https://x.example/skip", [], badge=UrlBadge.EXCLUDED)
    rid2 = "res-faq"
    faq = record(
        "https://x.example/faq",
        ["Questions."],
        badge=UrlBadge.PARTIAL,
        gaps=[
            _gap(rid2, GapType.UNVISITED_STATE, "unvisited_accordion:time_budget_exhausted:Region"),
            _gap(rid2, GapType.UNVISITED_STATE, "unvisited_accordion:click_failed:Sign in"),
            _gap(rid2, GapType.UNVISITED_STATE, "unvisited_dialog:time_budget_exhausted:Insights"),
            _gap(rid2, GapType.VOLATILE, "settle_window_exhausted:polls=9"),
        ],
    )
    rows = _by_url(page_rows([volatile, holder, skipped, faq]))
    v = rows["https://x.example/fund"]
    assert (v["Extraction completeness"], v["Confidence"], v["Confirmed text %"]) == (
        "Complete, but the page kept changing",
        "Medium",
        100.0,
    )
    h = rows["https://x.example/errors"]
    assert (h["Extraction completeness"], h["Confidence"]) == (
        "Placeholder page (Lorem ipsum)",
        "Low",
    )
    k = rows["https://x.example/skip"]
    assert (k["Extraction completeness"], k["Confidence"]) == ("Skipped by rule", "Not rated")
    assert rows["https://x.example/faq"]["Extraction completeness"] == (
        "Incomplete: 2 sections not opened (Region, Sign in); 1 pop-up not opened (Insights); "
        "the page also kept changing"
    )


def test_completeness_and_confidence_never_contradict_the_status():
    """Only a fully captured page can read 'Complete' or rate High."""
    for badge in UrlBadge:
        for gap_type in [None, *GapType]:
            rid = f"res-{badge.value}"
            gaps = [_gap(rid, gap_type, "x")] if gap_type is not None else []
            row = page_rows(
                [record(f"https://x.example/{badge.value}", ["Text here."], badge=badge, gaps=gaps)]
            )[0]
            if badge is not UrlBadge.VERIFIED_WITHIN_SCOPE:
                assert row["Extraction completeness"] != "Complete", (badge, gap_type)
                assert row["Confidence"] != "High", (badge, gap_type)
            if badge in (UrlBadge.PARTIAL, UrlBadge.BLOCKED, UrlBadge.FAILED):
                assert row["Confidence"] == "Low", (badge, gap_type)


def test_content_column_wraps_and_has_a_width(tmp_path: Path):
    recs = [record("https://x.example/one", ["Heading", "Paragraph under it."])]
    manifest = write_run_reports(recs, tmp_path / "demo_reports")
    path = report_path(tmp_path / "demo_reports", "project_report.xlsx")
    assert path.name in manifest["files"]
    with zipfile.ZipFile(path) as z:
        sheet = z.read("xl/worksheets/sheet1.xml").decode()
        styles = z.read("xl/styles.xml").decode()
    assert 'wrapText="1"' in styles
    assert '<c r="B2" t="inlineStr" s="2">' in sheet  # Content cell wraps
    assert '<c r="A2" t="inlineStr">' in sheet  # URL cell does not
    assert '<col min="2" max="2" width="100" customWidth="1"/>' in sheet
    assert "Heading\nParagraph under it." in sheet


def test_each_pair_is_listed_once_with_both_directions():
    short_text = words(1, 100)
    short = record("https://x.example/short", [short_text])
    long = record("https://x.example/long", [short_text, words(2, 300)])
    other = record("https://x.example/other", [words(3, 120)])
    rows = match_rows([short, long, other])
    pairs = [(r["URL (A)"], r["Matching URL (B)"]) for r in rows]
    # one row for the pair, under the URL that sorts first ("long" < "short")
    assert pairs.count(("https://x.example/long", "https://x.example/short")) == 1
    assert ("https://x.example/short", "https://x.example/long") not in pairs
    row = next(r for r in rows if r["Matching URL (B)"] == "https://x.example/short")
    assert 24.0 <= row["% of A in B"] <= 26.0  # long in short
    assert row["% of B in A"] == 100.0  # short in long
    # every shared passage, in full: the short page is entirely inside the long one
    assert row["Shared passages"] == 1
    assert row["Shared text"] == short_text
    assert "…" not in str(row["Shared text"])
    # a page in no pair still gets one row; a page that is in a pair gets none of its own
    assert ("https://x.example/other", NO_MATCH) in pairs
    assert not any(u == "https://x.example/short" for u, _ in pairs)


def test_three_pages_with_the_same_text_make_three_rows_not_six():
    shared = words(4, 120)
    recs = [record(f"https://x.example/{n}", [shared]) for n in ("a", "b", "c")]
    pairs = [
        (r["URL (A)"].rsplit("/", 1)[1], r["Matching URL (B)"].rsplit("/", 1)[1])
        for r in match_rows(recs)
    ]
    assert sorted(pairs) == [("a", "b"), ("a", "c"), ("b", "c")]


def test_text_shared_only_in_menus_and_footers_is_not_a_match():
    nav = words(9, 40)

    def page(url: str, seed: int):
        rid = "res-" + url.rsplit("/", 1)[-1]
        return record(
            url,
            blocks=[block(rid, 0, nav, role="nav"), block(rid, 1, words(seed, 80))],
        )

    rows = match_rows([page("https://x.example/a", 4), page("https://x.example/b", 5)])
    assert {r["Matching URL (B)"] for r in rows} == {NO_MATCH}


def test_small_overlaps_below_the_minimum_are_not_listed():
    a = record("https://x.example/a", [words(6, 200)])
    b = record("https://x.example/b", [words(6, 200)[:60] + " " + words(7, 300)])
    rows = match_rows([a, b], min_match_pct=10.0)
    # they share only a few words: under 10% both ways, so no pair; each says so
    assert {(r["URL (A)"], r["Matching URL (B)"]) for r in rows} == {
        ("https://x.example/a", NO_MATCH),
        ("https://x.example/b", NO_MATCH),
    }


def test_workbook_is_written_with_four_sheets(tmp_path: Path):
    recs = [record("https://x.example/one", [words(1, 50)])]
    assert [t.name for t in project_report_tables(recs)] == [
        "Pages",
        "Matching content",
        "Shared text by line",
        "How to read",
    ]
    manifest = write_run_reports(recs, tmp_path / "demo_reports")
    path = report_path(tmp_path / "demo_reports", "project_report.xlsx")
    assert path.name == "demo_project_report.xlsx"
    assert path.name in manifest["files"]
    with zipfile.ZipFile(path) as z:
        workbook = z.read("xl/workbook.xml").decode()
    for sheet in ("Pages", "Matching content", "Shared text by line", "How to read"):
        assert f'name="{sheet}"' in workbook


def test_shared_text_is_every_passage_in_full_and_split_for_excel():
    first, gap_a, second, gap_b = words(5, 400), words(6, 60), words(7, 80), words(8, 60)
    a = record("https://x.example/a", [first, gap_a, second])
    b = record("https://x.example/b", [first, gap_b, second])
    (row,) = [r for r in match_rows([a, b]) if r["Matching URL (B)"] == "https://x.example/b"]
    text = str(row["Shared text"])
    assert row["Shared passages"] == 2 and row["Pair"] == 1
    assert row["Shared words"] == len(first.split()) + len(second.split())
    assert text == first + PASSAGE_BREAK + second, "both passages, whole, in page order"
    assert len(first) > 300 and "…" not in text.replace(PASSAGE_BREAK, "")
    # a shared text longer than one Excel cell continues in extra columns
    huge = words(9, 7000)
    big = [record(f"https://x.example/{n}", [huge]) for n in ("c", "d")]
    tables = {t.name: t for t in project_report_tables(big)}
    matching = tables["Matching content"]
    assert "Shared text_part_2" in matching.columns and "Shared text_split" in matching.columns
    (pair,) = [r for r in matching.rows if r["Matching URL (B)"] == "https://x.example/d"]
    assert pair["Shared text_split"] is True
    assert str(pair["Shared text"]) + str(pair["Shared text_part_2"]) == huge
    assert "Shared text" in matching.wrap_columns


def test_shared_text_by_line_holds_every_line_of_every_pair():
    first = words(11, 40) + "\n" + words(12, 30)
    second = words(13, 50)
    a = record("https://x.example/a", [first, words(14, 60), second])
    b = record("https://x.example/b", [first, words(15, 60), second])
    alone = record("https://x.example/z", [words(16, 80)])
    matches = match_rows([a, b, alone])
    lines = shared_line_rows(matches)
    assert {r["Pair"] for r in lines} == {1}
    assert [(r["Passage"], r["Line"]) for r in lines] == [(1, 1), (1, 2), (2, 1)]
    rebuilt = "\n".join(str(r["Text"]) for r in lines if r["Passage"] == 1)
    assert rebuilt == first and lines[-1]["Text"] == second
    (pair,) = [m for m in matches if m["Pair"] == 1]
    assert pair["Shared words"] == len(first.split()) + len(second.split())


def test_streamed_project_report_is_the_same_workbook_as_the_lists(tmp_path: Path):
    """The matching sheets are made while written (memory); the sheets are unchanged."""
    from src.modules.content_processor.export.project_report import project_report_sheets
    from src.modules.content_processor.export.tabular import write_xlsx

    first, second, huge = words(21, 120), words(22, 90), words(23, 7000)
    recs = [
        record("https://x.example/a", [first, words(24, 60), second]),
        record("https://x.example/b", [first, words(25, 60), second]),
        record("https://x.example/c", [huge]),
        record("https://x.example/d", [huge]),
        record("https://x.example/z", [words(26, 80)]),
    ]
    lists, streamed = tmp_path / "lists.xlsx", tmp_path / "streamed.xlsx"
    write_xlsx(lists, project_report_tables(recs))
    write_xlsx(streamed, project_report_sheets(recs))
    with zipfile.ZipFile(lists) as a, zipfile.ZipFile(streamed) as b:
        assert sorted(a.namelist()) == sorted(b.namelist())
        for name in a.namelist():
            assert a.read(name) == b.read(name), name
    # more rows than one sheet holds: a streamed table continues on "(2)" sheets too
    small = tmp_path / "small.xlsx"
    write_xlsx(small, project_report_sheets(recs), max_rows=3)
    with zipfile.ZipFile(small) as z:
        assert 'name="Shared text by line (2)"' in z.read("xl/workbook.xml").decode()
