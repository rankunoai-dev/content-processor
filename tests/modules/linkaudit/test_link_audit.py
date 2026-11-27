"""Internal link audit: orphans, near-orphans, no-outgoing pages, PageRank and chrome links."""

from __future__ import annotations

from datetime import UTC, datetime

from src.modules.content_processor.knowledge.inventory_models import (
    HeadFacts,
    LinkItem,
    PageInventory,
)
from src.modules.linkaudit.audit import SCOPE_NOTE, audit_pages

SITE = "https://www.example.com"
WHEN = datetime(2026, 11, 26, tzinfo=UTC)


def _link(url: str, region: str = "main_content", kind: str = "internal") -> LinkItem:
    return LinkItem(
        url=url,
        anchor_text="go",
        kind=kind,  # type: ignore[arg-type]
        ui_region=region,
        order=0,
        seen_in=["source"],
    )


def _page(path: str, links: list[LinkItem], *, indexable: bool = True) -> PageInventory:
    return PageInventory(
        run_id="run-1",
        url=SITE + path,
        page_key="pg-" + (path.strip("/") or "home"),
        inventoried_at=WHEN,
        status="inventoried",
        head=HeadFacts(indexable=indexable, title=f"Title {path}"),
        links=links,
    )


def _site() -> list[PageInventory]:
    return [
        # Home links to /hub (body) and to /about from the menu (chrome only).
        _page("/", [_link(SITE + "/hub"), _link(SITE + "/about", "nav_menu")]),
        # /hub links to /leaf and /deep; /deep is linked from /hub only (one body link in).
        _page("/hub", [_link(SITE + "/leaf"), _link(SITE + "/deep")]),
        # /leaf links to nothing in its body.
        _page("/leaf", []),
        # /deep links back to /hub.
        _page("/deep", [_link(SITE + "/hub")]),
        # /about links to /hub; nothing in the body links to /about.
        _page("/about", [_link(SITE + "/hub")]),
        # Indexable, nothing links to it at all.
        _page("/orphan", [_link(SITE + "/hub")]),
        # Not indexable: never reported as an orphan.
        _page("/private", [], indexable=False),
    ]


def test_orphans_near_orphans_and_no_outgoing_pages() -> None:
    audit = audit_pages(_site(), "example.com", now=WHEN)
    assert audit.pages_inventoried == 7
    # /about is reachable only from the menu, so no page's text links to it: an orphan.
    # /orphan has no links at all. The home page and the non-indexable page are never orphans.
    assert audit.orphans == [SITE + "/about", SITE + "/orphan"]
    # /deep and /leaf each have exactly one body link in (both from /hub).
    assert audit.near_orphans == [SITE + "/deep", SITE + "/leaf"]
    # /leaf's body text links to no other page.
    assert audit.no_outgoing == [SITE + "/leaf"]


def test_menu_links_are_counted_apart_from_body_links() -> None:
    audit = audit_pages(_site(), "example.com", now=WHEN)
    rows = {r.url: r for r in audit.top_by_pagerank}
    about = rows[SITE + "/about"]
    assert about.chrome_links_in == 1 and about.body_links_in == 0


def test_pagerank_ranks_the_most_linked_page_first() -> None:
    audit = audit_pages(_site(), "example.com", now=WHEN)
    assert audit.top_by_pagerank[0].url == SITE + "/hub"
    assert audit.top_by_pagerank[0].body_links_in >= 2
    assert all(r.pagerank >= 0 for r in audit.top_by_pagerank)


def test_the_scope_is_stated_and_counts_add_up() -> None:
    audit = audit_pages(_site(), "example.com", now=WHEN)
    assert audit.scope == SCOPE_NOTE
    assert (
        audit.body_links == 6
    )  # home->hub, hub->leaf, hub->deep, deep->hub, about->hub, orphan->hub
    assert audit.website == "example.com" and audit.built_at == WHEN


def test_only_inventoried_pages_count() -> None:
    pages = _site()
    pages.append(
        PageInventory(
            run_id="run-1",
            url=SITE + "/failed",
            page_key="pg-failed",
            inventoried_at=WHEN,
            status="not_captured",
        )
    )
    audit = audit_pages(pages, "example.com", now=WHEN)
    assert audit.pages_inventoried == 7
    assert SITE + "/failed" not in audit.orphans


def test_an_empty_scrape_gives_an_empty_audit() -> None:
    audit = audit_pages([], "example.com", now=WHEN)
    assert audit.pages_inventoried == 0 and audit.orphans == [] and audit.top_by_pagerank == []
