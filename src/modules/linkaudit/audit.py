"""Internal link audit from a website's scrape alone (no search data, no paid calls).

It answers the architecture questions an SEO analyst asks first: which indexable pages no
other page links to (orphans), which have only one link (near-orphans), which pages carry
the most internal authority (PageRank over body links) and which pages link out to nothing.
Links in the page's chrome (menus, footers) are counted apart, because they are the same on
every page and say little about where the content points.

Only links between scraped pages are known. A link from a page that was not scraped is not
seen, so an "orphan" here means "no scraped page links to it"; the audit says so.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import UTC, datetime

from pydantic import Field

from src.core.schemas import StrictModel
from src.modules.content_processor.knowledge.inventory_models import PageInventory
from src.modules.research.links import build_graph

__all__ = ["SCOPE_NOTE", "LinkAudit", "LinkAuditRow", "audit_pages"]

SCOPE_NOTE = (
    "Built from the scraped pages only. A link from a page that was not scraped is not "
    "counted, so an orphan means no scraped page links to it."
)


class LinkAuditRow(StrictModel):
    """One page's place in the internal link graph."""

    url: str
    title: str | None = None
    indexable: bool
    body_links_in: int = Field(ge=0, description="Scraped pages linking to it from body text")
    chrome_links_in: int = Field(ge=0, description="Scraped pages linking to it from menus/footers")
    body_links_out: int = Field(ge=0)
    pagerank: float = Field(ge=0)


class LinkAudit(StrictModel):
    """The whole website's internal link picture."""

    website: str
    built_at: datetime
    pages_inventoried: int = Field(ge=0)
    body_links: int = Field(ge=0, description="Distinct page-to-page body links")
    orphans: list[str] = Field(description="Indexable pages no scraped page links to")
    near_orphans: list[str] = Field(description="Indexable pages with exactly one body link in")
    no_outgoing: list[str] = Field(
        description="Indexable pages whose body text links to no other page"
    )
    top_by_pagerank: list[LinkAuditRow]
    scope: str = SCOPE_NOTE


def audit_pages(
    pages: Iterable[PageInventory], website: str, *, top: int = 25, now: datetime | None = None
) -> LinkAudit:
    """The link audit of one website's inventoried pages (`top` rows by PageRank)."""
    captured = [p for p in pages if p.status == "inventoried"]
    graph = build_graph(captured)
    rows: list[LinkAuditRow] = []
    for key, url in graph.urls.items():
        rows.append(
            LinkAuditRow(
                url=url,
                title=graph.titles.get(key),
                indexable=graph.indexable.get(key, False),
                body_links_in=len(graph.body_in.get(key, ())),
                chrome_links_in=len(graph.chrome_in.get(key, ())),
                body_links_out=len(graph.body_out.get(key, ())),
                pagerank=round(graph.rank.get(key, 0.0), 6),
            )
        )
    ranked = sorted(rows, key=lambda r: (-r.pagerank, r.url))
    return LinkAudit(
        website=website,
        built_at=now or datetime.now(UTC),
        pages_inventoried=len(graph.urls),
        body_links=sum(len(v) for v in graph.body_out.values()),
        orphans=graph.orphans(),
        near_orphans=graph.near_orphans(),
        no_outgoing=sorted(
            graph.urls[k]
            for k in graph.urls
            if graph.indexable.get(k) and not graph.body_out.get(k) and not graph.is_home(k)
        ),
        top_by_pagerank=ranked[:top],
    )
