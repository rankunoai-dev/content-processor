"""False alarms found by the audit of 4 December 2026: each one stays fixed."""

from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import pytest

from src.modules.analyst.technical import _bad, _short_title
from src.modules.analyst.tools import _cause
from src.modules.content_auditor.coie.module1 import sentence_case
from src.modules.content_auditor.runs import _usual
from src.modules.content_processor.analysis.claims import quantities_in
from src.modules.content_processor.knowledge.inventory import inventory_page
from src.modules.research.build import _own_pages
from src.modules.research.intent import brand_terms, intent_of, names_brand
from src.modules.research.models import KeywordRow, WebsiteResearch
from src.modules.topical_map.models import ClientPage, Keyword, ThemeDef, ThemeList
from src.modules.topical_map.organise import Group, PageGroup
from src.modules.topical_map.plan import plan_pages

NOW = datetime(2026, 12, 4, tzinfo=UTC)
URL = "https://www.gep.com/software"


def _codes(source: str, rendered: str) -> dict[str, Any]:
    page = inventory_page(
        URL, source.encode(), [("rendered", rendered.encode())], run_id="r", now=NOW
    )
    return {i.code: i for i in page.issues}


def test_cookie_vendors_and_reworded_links_are_not_problems() -> None:
    footer = '<footer><a href="/cookie-policy">Cookie policy</a></footer>'
    banner = (
        '<div id="CybotCookiebotDialog"><a href="http://baidu.com">Baidu</a>'
        '<a href="/cookie-policy">Read more</a><img src="/pixel.gif"></div>'
    )
    found = _codes(
        f"<html><body>{footer}</body></html>", f"<html><body>{footer}{banner}</body></html>"
    )
    assert not {"links_insecure", "links_need_scripts", "images_alt_missing"} & set(found)
    real = _codes(
        "<html><body><p>x</p></body></html>",
        '<html><body><a href="/new">New</a><a href="http://old.example">Old</a></body></html>',
    )
    assert real["links_need_scripts"].examples == ["https://www.gep.com/new"]
    assert real["links_insecure"].examples == ["http://old.example"]


def test_the_cause_of_an_issue_comes_from_the_pages() -> None:
    issue = SimpleNamespace(examples=["https://gep.com/banner.jpg"])
    hits = [
        (SimpleNamespace(url=f"https://gep.com/knowledge-bank/topic/{i}"), issue) for i in range(9)
    ]
    cause = _cause(hits)  # type: ignore[arg-type]
    assert cause["mostly_in"][0] == {"folder": "/knowledge-bank/topic/", "pages": 9}
    assert cause["same_item_on_many_pages"][0]["pages"] == 9


@pytest.mark.parametrize(
    ("keyword", "intent"),
    [
        ("purchase order", "commercial"),
        ("what is a purchase requisition", "informational"),
        ("cost avoidance", "commercial"),
        ("roof repair cost", "transactional"),
    ],
)
def test_procurement_terms_are_not_purchases(keyword: str, intent: str) -> None:
    assert intent_of(keyword) == intent


def test_short_brands_are_whole_words() -> None:
    brands = brand_terms(["sap.com", "coupa.com"])
    assert names_brand("sap invoice", brands) and names_brand("coupa login", brands)
    assert not names_brand("saas app", brands)


def test_a_subdomain_keeps_only_its_own_searches() -> None:
    rows = [
        KeywordRow(keyword="po", position=3, volume=10, url="https://www.gep.com/po"),
        KeywordRow(keyword="login", position=1, volume=10, url="https://smart.gep.com/login"),
    ]
    site = WebsiteResearch(
        website="smart.gep.com", name="SMART", role="client", source="semrush_api",
        pulled_at=NOW, keywords=rows,
    )  # fmt: skip
    every = ["gep.com", "smart.gep.com"]
    assert [k.keyword for k in _own_pages(site, every).keywords] == ["login"]
    assert len(_own_pages(site.model_copy(update={"website": "gep.com"}), every).keywords) == 2


def test_a_login_page_that_answers_is_not_broken() -> None:
    def record(status: int | None, badge: str) -> Any:
        http = {} if status is None else {"status": status}
        return SimpleNamespace(summaries={"http": http}, badge=badge)

    assert _bad(record(200, "BLOCKED"), None) is None
    assert _bad(record(404, "VERIFIED"), None) == "HTTP 404"
    assert _bad(record(None, "FAILED"), None) == "failed"
    assert _short_title("Long-term care | John Hancock") == "long-term care"


def test_amounts_headings_and_messages_are_read_right() -> None:
    assert [q.value for q in quantities_in("$1 million for 18 customers 18")][:1] == [1_000_000]
    assert not [q for q in quantities_in("customers 18") if q.unit == "INR"]
    assert sentence_case("CONTACT OUR CLAIMS TEAM", [])[0] is False
    assert sentence_case("Contact our FAQ team", [])[0] is True
    assert "2 of 3 pages" in _usual(Counter({"missing": 2, "too long": 1}), 3)


def test_one_address_on_page_one_for_two_planned_pages_makes_one_page() -> None:
    url = "https://gep.com/ppv"

    def page(name: str, position: int) -> PageGroup:
        word = Keyword(
            name.casefold(), volume=100, difficulty=10, positions={"gep.com": (position, url)}
        )
        return PageGroup(
            name, "Guide", "High", "t1", [Group(name.casefold(), word, [word])], "Cost"
        )

    known = {"gep.com/ppv": ClientPage(url=url, key="gep.com/ppv", h1="Purchase price variance")}
    found = plan_pages(
        [page("Purchase price variance", 2), page("PPV calculation", 1)],
        ThemeList(themes=[ThemeDef(theme_id="t1", name="Spend")]),
        known, ["gep.com"], {}, None,
    )  # fmt: skip
    assert [p.url for p in found] == [url] and found[0].keywords == 2
