"""Coverage against competitors, the certainty of the themes, and page lists."""

from __future__ import annotations

import io
from datetime import UTC, datetime
from pathlib import Path

import openpyxl  # type: ignore[import-untyped]

from src.modules.content_processor.export.start_here import start_here
from src.modules.content_processor.export.tabular import Table, write_xlsx
from src.modules.topical_map.collect import Collected
from src.modules.topical_map.confidence import matched
from src.modules.topical_map.coverage import coverage_rows, site_pages, subthemes
from src.modules.topical_map.importers import read_export
from src.modules.topical_map.models import ClientPage, Keyword, PlannedPage, ThemeDef, ThemeList
from src.modules.topical_map.organise import Group, PageGroup
from src.modules.topical_map.plan import plan_pages

NOW = datetime(2026, 12, 4, tzinfo=UTC)
THEMES = ThemeList(themes=[ThemeDef(theme_id="t1", name="Payables", suite="Source-to-Pay")])


def _planned(sub: str, top: int = 0, rivals: dict[str, int] | None = None) -> PlannedPage:
    return PlannedPage(
        page_id=sub,
        theme_id="t1",
        theme="Payables",
        subtheme=sub,
        name=sub,
        page_type="Product page",
        funnel="BOFU",
        fit="High",
        action="Build",
        primary_keyword=sub,
        client_top10=top,
        rivals_top=rivals or {},
    )


def test_a_competitor_page_counts_only_when_a_source_names_it() -> None:
    pages = b"URL,Title,Keywords\nhttps://www.coupa.com/products/virtual-cards,Virtual cards,9\n"
    found = Collected(client_domains=["gep.com"], competitors={"coupa.com": "Coupa"})
    found.site_lists["coupa.com"] = read_export("p.csv", pages, website="coupa.com", now=NOW)
    for path, title in (
        ("blog/invoice-matching", "Invoice matching"),
        ("software/fraud-detection", "Fraud detection"),
    ):
        url = f"https://www.gep.com/{path}"
        found.pages[path] = ClientPage(url=url, key=path, title=title)
    ranking = Keyword(
        "invoice matching",
        positions={"coupa.com": (3, "https://www.coupa.com/products/invoice-matching")},
    )
    planned = [
        _planned("Virtual cards"),
        _planned("Invoice matching"),
        _planned("Fraud detection", top=1),
    ]
    site = site_pages(
        found, [ranking], subthemes(planned), THEMES, "", None, "", None, {}, notes=[]
    )
    rows = {r.subtheme: r for r in coverage_rows(site, planned, THEMES, found.competitors, None)}
    assert rows["Virtual cards"].status == "Missing"
    assert rows["Virtual cards"].proof == {"Coupa": "https://www.coupa.com/products/virtual-cards"}
    assert rows["Invoice matching"].status == "Articles only"
    assert rows["Invoice matching"].closest.endswith("/blog/invoice-matching")
    assert rows["Fraud detection"].status == "Only the client"


def test_theme_lists_are_compared_one_to_one() -> None:
    ours = ["a"] * 4 + ["b"] * 4
    same, share, _ = matched(ours, ["x"] * 4 + ["y"] * 4)
    assert same == 1.0 and share == {"a": 1.0, "b": 1.0}
    one_bucket, share, most = matched(ours, ["x"] * 8)
    assert one_bucket == 0.5 and sorted(share.values()) == [0.0, 1.0] and most["b"] == "x"


def test_an_article_does_not_serve_a_buying_search_unless_it_ranks() -> None:
    word = Keyword("invoice software", volume=500, difficulty=20)
    group = Group(key="invoice software", head=word, members=[word])
    found = Collected()
    url = "https://gep.com/blog/invoice-software"
    found.pages["gep.com/blog/invoice-software"] = ClientPage(
        url=url, key="gep.com/blog/invoice-software", title="Invoice software", read=True
    )
    page = PageGroup("Invoice software", "Product page", "High", "t1", [group], "Invoices")
    site = site_pages(found, [], [("t1", "Invoices")], THEMES, "", None, "", None, {}, notes=[])
    topics = {"gep.com/blog/invoice-software": site[0]}

    def action() -> str:
        return plan_pages(
            [page], THEMES, found.pages, ["gep.com"], {}, None, topics=topics
        )[0].action  # fmt: skip

    assert action() == "Build"
    word.positions["gep.com"] = (6, url)
    assert action() == "Improve"


def test_a_ranking_list_sorted_by_volume_says_how_far_down_it_goes() -> None:
    rows = "".join(f"word {i},5,https://gep.com/{i},{2000 - i}\n" for i in range(600))
    data = ("Keyword,Position,URL,Search Volume\n" + rows).encode()
    assert read_export("r.csv", data, website="gep.com", now=NOW).floor == 1401
    assert read_export("r.csv", data[:2000], website="gep.com", now=NOW).floor is None


def test_sheets_explain_themselves(tmp_path: Path) -> None:
    table = Table(
        "Data",
        ["Name", "Status"],
        [{"Name": "a", "Status": "Missing"}],
        guide=("What to review: x.", "Why: y."),
        marks={"Status": {"Missing": "bad"}},
    )
    notes = {"Data": ("shows", "review", "why")}
    write_xlsx(tmp_path / "b.xlsx", start_here("Title", [table], notes))
    book = openpyxl.load_workbook(io.BytesIO((tmp_path / "b.xlsx").read_bytes()))
    assert book.sheetnames == ["Start here", "Data"]
    data = book["Data"]
    assert data["A1"].value == "What to review: x." and data["A3"].value == "Name"
    assert data.auto_filter.ref == "A3:B4" and data.freeze_panes == "A4"
    assert data["B4"].fill.fgColor.rgb == "FFFFC7CE"
    assert [c.value for c in book["Start here"][3]] == ["Data", 1, "shows", "review", "why"]
