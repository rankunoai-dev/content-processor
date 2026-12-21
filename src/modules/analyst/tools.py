"""The tools a card run may call: Module 1 (content), its knowledge spaces and catalogs.

Each tool has a typed input (validated before it runs), reads only inside the
run's scope (`Playground`), enters everything it returns in the evidence ledger,
and returns JSON of bounded size. Tools of modules that are not built yet are
declared with `built=False`: a card that needs one cannot run, a card that only
uses one optionally runs without it and says so.

Tool results are data scraped from websites: they are wrapped as such, and the
shared rules tell Claude never to follow instructions found inside them.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING, Any, Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, Field, ValidationError

from src.core.schemas import StrictModel
from src.modules.analyst.playground import Playground, ScopeError, SiteData
from src.modules.content_processor.export.commands import load_records
from src.modules.content_processor.knowledge.catalog_models import Catalog
from src.modules.content_processor.knowledge.inventory import one_per_page
from src.modules.content_processor.knowledge.inventory_models import Issue, PageInventory
from src.modules.content_processor.knowledge.models import PageStamp
from src.modules.content_processor.knowledge.numeric import np

if TYPE_CHECKING:
    from src.modules.content_processor.knowledge.context import Stretch
    from src.modules.content_processor.knowledge.retrieve import RetrievedHit
    from src.modules.content_processor.knowledge.vector_store import ChunkRow

__all__ = [
    "MAX_RESULT_CHARS",
    "TOOLS",
    "ToolError",
    "ToolSpec",
    "anthropic_tools",
    "run_tool",
]

MAX_RESULT_CHARS = 40_000
_MAX_CHUNK_CHARS = 2_500
_MAX_PAGES = 300
_PAIR_POOL = 5_000
_MAX_PAIRS = 40
_MAX_CHANGED = 60


class ToolError(Exception):
    """A tool could not answer (bad input, outside the scope, data not built)."""


@dataclass(frozen=True)
class ToolSpec:
    """A tool: its module, description, input model and implementation."""

    name: str
    module: str
    description: str
    input_model: type[BaseModel]
    handler: Callable[[Playground, Any], dict[str, Any]] | None
    built: bool = True

    def schema(self) -> dict[str, Any]:
        """The JSON schema of the input, as Claude sees it."""
        schema = self.input_model.model_json_schema()
        schema.pop("title", None)
        schema.pop("description", None)
        return schema


# -- inputs --------------------------------------------------------------------------


class NoInput(StrictModel):
    """No input."""


class SearchInput(StrictModel):
    """Search the knowledge spaces."""

    query: str = Field(min_length=1, max_length=300, description="What to look for")
    websites: list[str] | None = Field(
        default=None, max_length=20, description="Domains to search; omit for the whole scope"
    )
    per_site: int | None = Field(
        default=None, ge=1, le=10, description="Best passages per website (side by side)"
    )
    top_k: int = Field(default=8, ge=1, le=25, description="Passages overall (without per_site)")
    role: str | None = Field(
        default=None,
        description="Only passages labelled with this role: claim, feature, pricing, "
        "proof_point, faq, cta, disclaimer",
    )
    context_tokens: int | None = Field(
        default=None,
        ge=0,
        le=20_000,
        description="Tokens of text returned in all (passages plus the text around them, "
        "about 4 characters each); default CP_SEARCH_CONTEXT_TOKENS; 0 = the passages alone",
    )


class GeoBriefInput(StrictModel):
    """One action of the latest GEO plan."""

    action: str = Field(pattern=r"^A\d{3,4}$", description="The action's id, for example A001")


class UrlInput(StrictModel):
    """One page."""

    url: str = Field(min_length=8, max_length=2000, description="The page's full address")


class WebsiteInput(StrictModel):
    """One website."""

    website: str = Field(min_length=3, max_length=300, description="Domain, e.g. example.com")


class IssuesInput(StrictModel):
    """A website's SEO/GEO issues: the summary, or every page of one issue."""

    website: str = Field(min_length=3, max_length=300, description="Domain, e.g. example.com")
    code: str | None = Field(
        default=None,
        max_length=80,
        description="One issue code from the summary (e.g. description_missing): lists every "
        "page with it instead of the summary",
    )
    offset: int = Field(default=0, ge=0, description="Skip this many pages (with code)")
    limit: int = Field(default=100, ge=1, le=300, description="Pages to return (with code)")


class LinkAuditInput(StrictModel):
    """A website's internal link audit (from its scrape; no search data needed)."""

    website: str = Field(min_length=3, max_length=300, description="Domain, e.g. example.com")
    limit: int = Field(default=25, ge=1, le=100, description="Pages to list by PageRank")


class VitalsInput(StrictModel):
    """The project's latest Core Web Vitals run (measured in the app)."""

    poor_only: bool = Field(default=False, description="Only pages with a poor metric")
    offset: int = Field(default=0, ge=0)
    limit: int = Field(default=50, ge=1, le=200)


class ListPagesInput(StrictModel):
    """A website's captured pages, filtered and paged."""

    website: str = Field(min_length=3, max_length=300, description="Domain, e.g. example.com")
    path_contains: str | None = Field(
        default=None, max_length=200, description="Only addresses containing this text"
    )
    title_contains: str | None = Field(
        default=None, max_length=200, description="Only titles or H1s containing this text"
    )
    page_type: str | None = Field(default=None, max_length=80, description="Only this page type")
    min_words: int | None = Field(default=None, ge=0, description="Main-content words, at least")
    max_words: int | None = Field(default=None, ge=0, description="Main-content words, at most")
    modified_before: date | None = Field(
        default=None, description="Last modified (or published) before this day, YYYY-MM-DD"
    )
    modified_after: date | None = Field(
        default=None, description="Last modified (or published) on or after this day"
    )
    noindex: bool | None = Field(
        default=None, description="true: only pages with noindex; false: only indexable pages"
    )
    in_knowledge_base: bool | None = Field(
        default=None, description="false: only pages left out of search (with why)"
    )
    with_query: bool | None = Field(
        default=None, description="true: only addresses with ?parameters"
    )
    sort: Literal["path", "words", "modified"] = Field(
        default="path", description="path, words (fewest first) or modified (oldest first)"
    )
    offset: int = Field(default=0, ge=0, description="Skip this many matching pages")
    limit: int = Field(default=100, ge=1, le=300, description="Pages to return")


class TechnicalInput(StrictModel):
    """Technical checks of a website: the summary, or every finding of one check."""

    website: str = Field(min_length=3, max_length=300, description="Domain, e.g. example.com")
    check: str | None = Field(
        default=None,
        max_length=40,
        description="One check (http_errors, soft_404, redirects, redirect_chains, "
        "duplicate_titles, title_equals_h1, parameter_urls, insecure_links, "
        "broken_internal_links, robots_meta, hreflang): every finding instead of the summary",
    )
    offset: int = Field(default=0, ge=0, description="Skip this many findings (with check)")
    limit: int = Field(default=100, ge=1, le=300, description="Findings to return (with check)")


class SchemaInput(StrictModel):
    """Structured data across a website: counts per type, or the pages of one type."""

    website: str = Field(min_length=3, max_length=300, description="Domain, e.g. example.com")
    type: str | None = Field(
        default=None,
        max_length=80,
        description="One schema.org type (e.g. BreadcrumbList, Organization, FAQPage): its "
        "pages with their properties and missing fields instead of the counts",
    )
    offset: int = Field(default=0, ge=0, description="Skip this many pages (with type)")
    limit: int = Field(default=100, ge=1, le=300, description="Pages to return (with type)")


class SimilarInput(StrictModel):
    """Near-duplicate page pairs of one website."""

    website: str = Field(min_length=3, max_length=300)
    min_similarity: float = Field(default=0.85, ge=0.5, le=0.99)
    offset: int = Field(default=0, ge=0, description="Skip this many pairs (next_offset)")


class ReadinessInput(StrictModel):
    """How ready a website's pages are to be quoted by AI answer engines."""

    website: str = Field(min_length=3, max_length=300, description="Domain, e.g. example.com")
    topic: str | None = Field(
        default=None, max_length=200, description="Only pages whose title or address has its words"
    )
    path_contains: str | None = Field(
        default=None, max_length=200, description="Only addresses containing this text"
    )
    failing: str | None = Field(
        default=None, max_length=40, description="Only pages that fail this check"
    )
    offset: int = Field(default=0, ge=0)
    limit: int = Field(default=40, ge=1, le=200)


class ThemeInput(StrictModel):
    """The project's theme map."""

    rebuild: bool = Field(default=False, description="Build it again from the latest scrapes")


class MonitorInput(StrictModel):
    """The project's latest monitoring check."""

    run_check: bool = Field(
        default=False, description="Run a new check first (compares the latest scrapes)"
    )


class KeywordInput(StrictModel):
    """One keyword."""

    keyword: str = Field(min_length=1, max_length=200)


class GapInput(StrictModel):
    """The project's gap findings."""

    kind: str | None = Field(
        default=None,
        description="Only this kind: theme_gap, theme_behind, pillar_gap, funnel_gap, "
        "keyword_gap (complete deficit: the client is not in the top 100, its data complete), "
        "keyword_unverified (probable gap: the client's data was cut short), keyword_behind "
        "(the client ranks 21-100), striking_distance (11-20), competitor_momentum, "
        "offering_gap, unwatched_competitor, link_intersect (websites linking to competitors "
        "and not to the client), authority_gap (a competitor's much stronger links)",
    )
    limit: int = Field(default=40, ge=1, le=200)
    rebuild: bool = Field(default=False, description="Build the gap analysis again first")


class PageReportInput(StrictModel):
    """One section of the client website's page report."""

    section: Literal[
        "summary",
        "pages",
        "cannibalisation",
        "stuck",
        "links",
        "search_console",
        "unlinked",
        "zero_traffic",
        "consolidation",
    ] = Field(
        default="summary",
        description="summary (counts and the top pages), pages (per-page rankings, links, "
        "health), cannibalisation, stuck (ranking 4-20 with on-page problems), links "
        "(internal link suggestions), search_console (CTR opportunities), unlinked (pages "
        "with no links from page text), zero_traffic (scraped pages that rank for nothing), "
        "consolidation (the cannibalisation plan: page alignment, competing pairs with their "
        "consolidation pattern and fix, link and technical changes)",
    )
    limit: int = Field(default=25, ge=1, le=200)


class AnalyticsInput(StrictModel):
    """One section of the project's GA4 report."""

    section: Literal[
        "summary",
        "themes",
        "funnel",
        "pages",
        "leaky",
        "decays",
        "ctas",
        "ai_referrals",
        "after_edits",
    ] = Field(
        default="summary",
        description="summary (totals, channels, counts), themes and funnel (sessions, "
        "conversions and revenue per theme or buying stage), pages (top landing pages), leaky "
        "(search traffic that does not convert), decays (organic visits or conversions down "
        "against the period before), ctas (forms or calls to action nobody completes), "
        "ai_referrals (visits from AI assistants), after_edits (pages changed between scrapes)",
    )
    limit: int = Field(default=25, ge=1, le=200)


class RankingsInput(StrictModel):
    """A website's rankings in the latest research snapshot."""

    website: str = Field(min_length=3, max_length=300)
    theme_id: str | None = Field(default=None, description="Only keywords of this theme")
    max_position: int = Field(default=100, ge=1, le=100)
    limit: int = Field(default=100, ge=1, le=500)


class BacklinksInput(StrictModel):
    """The project's backlink data (Ahrefs pull or export)."""

    website: str | None = Field(
        default=None,
        max_length=300,
        description="Also list this website's strongest referring domains",
    )
    limit: int = Field(default=25, ge=1, le=200, description="Rows per list")


# -- helpers -------------------------------------------------------------------------------


def _clip(text: str, limit: int = _MAX_CHUNK_CHARS) -> str:
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _data(play: Playground, website_text: str) -> SiteData:
    try:
        return play.require(play.website(website_text))
    except ScopeError as exc:
        raise ToolError(str(exc)) from exc


def _page_data(play: Playground, url: str) -> SiteData:
    try:
        return play.require(play.website_of_url(url))
    except ScopeError as exc:
        raise ToolError(str(exc)) from exc


def _stamp_for(play: Playground, data: SiteData, url: str) -> PageStamp | None:
    stamps = play.stamps(data)
    for candidate in (url, url.rstrip("/"), url.rstrip("/") + "/"):
        if candidate in stamps:
            return stamps[candidate]
    return None


_SCHEMA_VALUES = (
    "name",
    "url",
    "logo",
    "sameAs",
    "telephone",
    "address",
    "headline",
    "datePublished",
    "dateModified",
    "author",
    "publisher",
    "image",
)


def _inventory_by_url(play: Playground, data: SiteData) -> dict[str, PageInventory]:
    """The website's SEO inventory by address (read once per run of a tool session)."""
    cache: dict[str, dict[str, PageInventory]] = play.__dict__.setdefault("_inventory_cache", {})
    if data.run_name not in cache:
        found: dict[str, PageInventory] = {}
        try:
            pages = _inventory(play, data)
        except ToolError:
            pages = []
        for page in pages:
            found[page.url] = page
        cache[data.run_name] = found
    return cache[data.run_name]


def _schema_value(value: Any) -> Any:
    """A JSON-LD value, shortened: nested nodes become their @type and name or @id."""
    if isinstance(value, dict):
        kind = value.get("@type")
        label = value.get("name") or value.get("@id") or value.get("url")
        return {k: v for k, v in (("@type", kind), ("name", label)) if v}
    if isinstance(value, list):
        return [_schema_value(v) for v in value[:10]]
    if isinstance(value, str):
        return value[:300]
    return value


def _structured_items(page: PageInventory | None) -> list[dict[str, Any]]:
    """The page's structured data: types, properties, missing fields and key values."""
    if page is None:
        return []
    items = []
    for item in page.structured_data[:20]:
        node = item.data or {}
        values = {k: _schema_value(node[k]) for k in _SCHEMA_VALUES if k in node}
        if "itemListElement" in node and isinstance(node["itemListElement"], list):
            values["itemListElement"] = [
                _schema_value(e.get("item") or e) if isinstance(e, dict) else e
                for e in node["itemListElement"][:15]
            ]
        items.append(
            {
                "syntax": item.syntax,
                "types": item.types,
                "properties": item.properties[:40],
                "missing_required": item.missing_required,
                "missing_recommended": item.missing_recommended,
                "values": values,
            }
        )
    return items


def _page_fact(play: Playground, data: SiteData, stamp: PageStamp) -> dict[str, Any]:
    website = data.website
    ref = play.ledger.fact(
        stamp.url,
        kind="page",
        website=website.key,
        url=stamp.url,
        project=data.copy.project_name,
        title=stamp.title or stamp.h1 or stamp.url,
        text=stamp.meta_description or "",
    )
    return {
        "ref": ref,
        "url": stamp.url,
        "title": stamp.title,
        "meta_description": stamp.meta_description,
        "h1": stamp.h1,
        "canonical": stamp.canonical,
        "lang": stamp.lang,
        "breadcrumbs": stamp.breadcrumbs,
        "headings": stamp.headings[:40],
        "schema_types": stamp.schema_org.types,
        "structured_data": _structured_items(_inventory_by_url(play, data).get(stamp.url)),
        "faq_questions": stamp.schema_org.faq_questions[:20],
        "offers": stamp.schema_org.offers[:20],
        "ctas": [{"text": c.text, "url": c.url, "strength": c.strength} for c in stamp.ctas[:20]],
        "numbers": stamp.numbers[:30],
        "word_count": stamp.word_count,
        "main_word_count": stamp.main_word_count,
        "reading_ease": stamp.reading_ease,
        "components": stamp.components,
        "published_at": stamp.published_at.isoformat() if stamp.published_at else None,
        "modified_at": stamp.modified_at.isoformat() if stamp.modified_at else None,
        "page_format": stamp.page_format,
        "knowledge_eligible": stamp.knowledge_eligible,
        "exclusion_reason": stamp.exclusion_reason,
        "duplicate_of": stamp.duplicate_of,
        "near_duplicates": stamp.near_duplicates[:10],
        "verdict": stamp.badge,
    }


def _fit(payload: dict[str, Any]) -> str:
    """JSON of the payload, halving its longest list until it fits the size limit."""
    text = json.dumps(payload, ensure_ascii=False, default=str)
    notes: list[str] = []
    while len(text) > MAX_RESULT_CHARS:
        lists = [(k, v) for k, v in payload.get("data", {}).items() if isinstance(v, list) and v]
        if not lists:
            return text[:MAX_RESULT_CHARS]
        key, longest = max(lists, key=lambda kv: len(json.dumps(kv[1], default=str)))
        keep = max(1, len(longest) // 2)
        notes.append(f"{key}: showing {keep} of {len(longest)}; narrow the request for the rest")
        payload["data"][key] = longest[:keep]
        data = payload["data"]
        if isinstance(data.get("offset"), int) and "next_offset" in data:
            # a paged answer cut to fit: the next page starts after what is shown
            data["next_offset"] = data["offset"] + keep
        payload["notes"] = [*payload.get("notes", []), notes[-1]]
        text = json.dumps(payload, ensure_ascii=False, default=str)
    return text


# -- handlers ------------------------------------------------------------------------------


def _list_websites(play: Playground, _args: NoInput) -> dict[str, Any]:
    rows = []
    for website in play.websites():
        data = play.site_data(website)
        counts: dict[str, int] = {}
        model = None
        if data is not None:
            store = play.open_store(data)
            try:
                counts = store.counts()
                model = store.meta().get("model")
            finally:
                store.close()
        ref = play.ledger.fact(website.key, kind="website", website=website.key, title=website.name)
        rows.append(
            {
                "ref": ref,
                "website": website.key,
                "name": website.name,
                "role_in_this_run": play.role_in_run(website),
                "note": website.note,
                "tags": website.tags,
                "domains": sorted(website.domains),
                "competes_with": sorted(website.competitors),
                "same_client_as": sorted(w.key for w in play.graph.sisters_of(website)),
                "projects": sorted({c.project_name for c in website.copies}),
                "searchable": data is not None,
                "last_scrape": data.run.finished_at.isoformat()
                if data and data.run.finished_at
                else None,
                "pages": counts.get("page_vectors", 0),
                "passages": counts.get("chunk_vectors", 0),
                "embedding_model": model,
                "search_by_meaning": bool(model) and not str(model).startswith("hashing-"),
            }
        )
    return {"websites": rows}


def _search(play: Playground, args: SearchInput) -> dict[str, Any]:
    if args.websites:
        try:
            websites = [play.website(w) for w in args.websites]
        except ScopeError as exc:
            raise ToolError(str(exc)) from exc
    else:
        websites = play.websites()
    spaces = []
    skipped = []
    for website in websites:
        data = play.site_data(website)
        if data is None:
            skipped.append({"website": website.key, "reason": "not scraped or not indexed yet"})
        else:
            spaces.append(data.copy.space())
    from src.modules.content_processor.knowledge.reranker import get_reranker
    from src.modules.content_processor.knowledge.retrieve import Filters, retrieve

    # the role is a filter before scoring (a rare role still finds its best passages), and
    # the per-website quota is part of the selection: no over-fetching and cutting after
    result = retrieve(
        spaces,
        args.query,
        open_store=play.access.open_store,
        embedder_for=play.access.embedder_for,
        filters=Filters(roles=frozenset({args.role}) if args.role else None),
        k=args.top_k,
        per_site=args.per_site,
        reranker=get_reranker(),
    )
    if not args.per_site:
        result.hits = result.hits[: args.top_k]
    from src.modules.content_processor.knowledge.context import context_for

    # small-to-big (RFC 0005, L2): each passage with the text around it, within the budget
    around = context_for(result, play.access.open_store, budget=args.context_tokens)
    by_namespace = {d.copy.namespace: w for w in websites if (d := play.site_data(w)) is not None}
    shown: set[tuple[str, str]] = set()
    passages = []
    for found in result.hits:
        chunk = found.hit.chunk
        owner = by_namespace.get(found.space.namespace)
        key = owner.key if owner else found.space.site_name
        ref = _enter(play, found, key, chunk, shown)
        context = _surrounding(
            play, found, key, around.stretch_of(found.space, chunk.chunk_id), shown
        )
        passages.append(
            {
                "ref": ref,
                "website": key,
                "role_of_website": play.role_in_run(owner) if owner else found.space.role,
                "url": chunk.url,
                "headings": chunk.heading_path,
                "kind": chunk.kind,
                "chunk_role": chunk.chunk_role,
                "role_status": chunk.labels.get("role_status") if chunk.chunk_role else None,
                "offering": chunk.offering_id,
                "text": _clip(chunk.verbatim_text),
                **(
                    {"relevance": found.hit.rerank_score}
                    if found.hit.rerank_score is not None
                    else {}
                ),
                "found_by": [
                    name
                    for name, rank in (
                        ("meaning", found.hit.vector_rank),
                        ("keywords", found.hit.keyword_rank),
                    )
                    if rank
                ],
                **context,
            }
        )
    skipped += [{"website": s.site_name, "reason": why} for s, why in result.skipped]
    searched = sorted(w.key for w in websites if play.site_data(w) is not None)
    search_ref = play.ledger.fact(
        f"{args.query}\x1f{','.join(searched)}\x1f{args.role}",
        kind="search",
        website=",".join(searched),
        title=f'search "{args.query}"' + (f" (role {args.role})" if args.role else ""),
        text=f"{len(passages)} passages found in {', '.join(searched) or 'no website'}",
    )
    out: dict[str, Any] = {
        "search_ref": search_ref,
        "websites_searched": searched,
        "passages": passages,
        "skipped": skipped,
    }
    notes = [
        f"{s.site_name}: {why}; passages that say the same thing in other words may be "
        "missing (start the local model server for search by meaning)"
        for s, why in result.words_only
    ] + [
        f"{s.site_name}: {why}; paraphrases are found, but less reliably than with bge-m3"
        for s, why in result.lighter
    ]
    if around.cut:
        notes.append(
            f"{around.cut} passage(s) come with part of their section only (budget "
            f"{around.budget} tokens); get_page has the whole page"
        )
    if result.reranked_by:
        notes.append(
            f"passages checked for relevance by {result.reranked_by}; "
            f"{result.below_relevance} candidate(s) did not answer the question well enough "
            "and were left out"
            + (
                ": none of the websites seems to answer this; say so rather than guess"
                if not passages
                else ""
            )
        )
    if notes:
        out["notes"] = notes
    return out


def _enter(
    play: Playground, found: RetrievedHit, website: str, chunk: ChunkRow, shown: set[Any]
) -> str:
    shown.add((found.space.namespace, chunk.chunk_id))
    return play.ledger.chunk(
        chunk.chunk_id,
        website=website,
        url=chunk.url,
        project=found.space.project_name,
        headings=chunk.heading_path,
        text=chunk.verbatim_text,
        block_ids=chunk.block_ids,
        evidence_ids=chunk.evidence_ids,
    )


def _surrounding(
    play: Playground, found: RetrievedHit, website: str, stretch: Stretch | None, shown: set[Any]
) -> dict[str, Any]:
    """The text before and after one hit.

    Each passage is shown once, with the first hit it surrounds; another hit in the same
    stretch is a passage of its own.
    """
    if stretch is None:
        return {"section": "", "section_complete": False, "before": [], "after": []}
    before, after = stretch.around(found.hit.chunk.chunk_id)

    def parts(rows: list[ChunkRow]) -> list[dict[str, str]]:
        return [
            {"ref": _enter(play, found, website, c, shown), "text": _clip(c.verbatim_text)}
            for c in rows
            if c.chunk_id not in stretch.matched
            and (found.space.namespace, c.chunk_id) not in shown
        ]

    return {
        "section": stretch.section,
        "section_complete": stretch.complete,
        "before": parts(before),
        "after": parts(after),
    }


def _live_page(play: Playground, url: str, *, facts_only: bool = False) -> dict[str, Any] | None:
    """A live read of the page when its website is an unscraped competitor, else None.

    Raises `ToolError` when the page may not or could not be read (plain words). Pages
    downloaded count against the run's live-read cap; cached pages do not.
    """
    from src.core.config import get_settings
    from src.modules.content_processor.live import LiveRefusal, live_reader

    try:
        website = play.website_of_url(url)
    except ScopeError as exc:
        raise ToolError(str(exc)) from exc
    if play.site_data(website) is not None:
        return None
    if play.role_in_run(website) == "client":
        msg = f"{website.name} has no finished scrape with its knowledge space built yet"
        raise ToolError(msg)
    settings = get_settings()
    if not play.allow_live:
        msg = (
            f"{website.name} is not scraped, and this connection never contacts websites: "
            "start a focused scan of it in the app"
        )
        raise ToolError(msg)
    if not settings.cp_live_read_enabled:
        msg = (
            f"{website.name} is not scraped and live reads are switched off (CP_LIVE_READ_ENABLED)"
        )
        raise ToolError(msg)
    reader = play.live or live_reader()
    page = reader.cached(url)
    if page is None:
        cap = settings.cp_live_read_max_pages_per_run
        if play.live_reads >= cap:
            msg = (
                f"{website.name} is not scraped and this run already read {cap} pages live; "
                "start a focused scan of it for more"
            )
            raise ToolError(msg)
        play.live_reads += 1
        try:
            page = reader.read(url, use_cache=False)
        except LiveRefusal as exc:
            raise ToolError(f"{website.name} is not scraped and {exc}") from exc
    ref = play.ledger.fact(
        page.final_url,
        kind="live_page",
        website=website.key,
        title=page.title or page.final_url,
        url=page.final_url,
        text=page.text[:4_000],
    )
    when = page.fetched_at.strftime("%d %b %Y %H:%M UTC")
    out: dict[str, Any] = {
        "website": website.key,
        "not_scraped": True,
        "source": "live read (not scraped)",
        "ref": ref,
        "facts": {
            "url": page.final_url,
            "status": page.status,
            "title": page.title,
            "meta_description": page.meta_description,
            "h1": page.h1,
            "headings": page.headings,
            "word_count": page.word_count,
            "schema_types": page.schema_types,
            "ctas": [c.model_dump() for c in page.ctas[:12]],
        },
        "notes": [
            f"{website.name} is not scraped: this page was read live on {when}"
            + (" (from the live cache)" if page.from_cache else "")
            + "; the text is its main text only, with no scrape history, page facts or "
            "change tracking. Say 'not scraped' when you cite it."
        ],
    }
    if not facts_only:
        out["text"] = _clip(page.text, 8_000)
    return out


def _get_page(play: Playground, args: UrlInput) -> dict[str, Any]:
    live = _live_page(play, args.url)
    if live is not None:
        return live
    data = _page_data(play, args.url)
    store = play.open_store(data)
    try:
        rows = []
        for candidate in (args.url, args.url.rstrip("/"), args.url.rstrip("/") + "/"):
            rows = store.page_chunks(candidate)
            if rows:
                break
    finally:
        store.close()
    stamp = _stamp_for(play, data, args.url)
    if not rows and stamp is None:
        msg = f"{args.url} was not captured in {data.website.name}'s latest scrape"
        raise ToolError(msg)
    sections = []
    for row in rows:
        ref = play.ledger.chunk(
            row.chunk_id,
            website=data.website.key,
            url=row.url,
            project=data.copy.project_name,
            headings=row.heading_path,
            text=row.verbatim_text,
            block_ids=row.block_ids,
            evidence_ids=row.evidence_ids,
        )
        sections.append(
            {
                "ref": ref,
                "order": row.order,
                "kind": row.kind,
                "headings": row.heading_path,
                "chunk_role": row.chunk_role,
                "offering": row.offering_id,
                "text": _clip(row.verbatim_text, 4_000),
            }
        )
    out: dict[str, Any] = {"website": data.website.key, "sections": sections}
    if stamp is not None:
        out["facts"] = _page_fact(play, data, stamp)
    return out


def _page_facts(play: Playground, args: UrlInput) -> dict[str, Any]:
    live = _live_page(play, args.url, facts_only=True)
    if live is not None:
        return live
    data = _page_data(play, args.url)
    stamp = _stamp_for(play, data, args.url)
    if stamp is None:
        msg = f"{args.url} has no page facts in {data.website.name}'s latest scrape"
        raise ToolError(msg)
    return {"website": data.website.key, "facts": _page_fact(play, data, stamp)}


def _list_pages(play: Playground, args: ListPagesInput) -> dict[str, Any]:
    data = _data(play, args.website)
    store = play.open_store(data)
    try:
        page_rows = {p.url: p for p in store.pages()}
    finally:
        store.close()
    stamps = play.stamps(data)
    indexable: dict[str, bool] = {}
    if args.noindex is not None:
        indexable = {p.url: p.head.indexable for p in _inventory(play, data)}
    urls = sorted({s.url for s in stamps.values()} | set(page_rows))
    rows: list[dict[str, Any]] = []
    for url in urls:
        stamp = stamps.get(url)
        row = page_rows.get(url)
        title = (stamp.title if stamp else None) or (row.title if row else None)
        h1 = stamp.h1 if stamp else None
        words = stamp.main_word_count if stamp and not stamp.is_asset else None
        moment = (stamp.modified_at or stamp.published_at) if stamp else None
        page_type = row.page_type if row else None
        if args.path_contains and args.path_contains.casefold() not in url.casefold():
            continue
        if args.title_contains and args.title_contains.casefold() not in (
            f"{title or ''} {h1 or ''}".casefold()
        ):
            continue
        if args.page_type and (page_type or "").casefold() != args.page_type.casefold():
            continue
        if args.min_words is not None and (words is None or words < args.min_words):
            continue
        if args.max_words is not None and (words is None or words > args.max_words):
            continue
        if args.modified_before and (moment is None or moment.date() >= args.modified_before):
            continue
        if args.modified_after and (moment is None or moment.date() < args.modified_after):
            continue
        if args.noindex is not None and indexable.get(url, True) == args.noindex:
            continue
        if args.in_knowledge_base is not None and (row is not None) != args.in_knowledge_base:
            continue
        if args.with_query is not None and ("?" in url) != args.with_query:
            continue
        rows.append(
            {
                "url": url,
                "title": title,
                "h1": h1,
                "page_type": page_type,
                "offering": row.offering_id if row else None,
                "path": "/" + "/".join(stamp.path_segments) if stamp else None,
                "word_count": words,
                "published_at": stamp.published_at.isoformat()
                if stamp and stamp.published_at
                else None,
                "modified_at": stamp.modified_at.isoformat()
                if stamp and stamp.modified_at
                else None,
                "in_knowledge_base": row is not None,
                "excluded_because": stamp.exclusion_reason if stamp else None,
                "duplicate_of": stamp.duplicate_of if stamp else None,
                **({"indexable": indexable.get(url, True)} if indexable else {}),
                "_moment": moment,
            }
        )
    if args.sort == "words":
        rows.sort(key=lambda r: (r["word_count"] is None, r["word_count"] or 0, r["url"]))
    elif args.sort == "modified":
        rows.sort(key=lambda r: (r["_moment"] is None, str(r["_moment"] or ""), r["url"]))
    window = rows[args.offset : args.offset + args.limit]
    pages = []
    for r in window:
        r.pop("_moment")
        r["ref"] = play.ledger.fact(
            r["url"],
            kind="page",
            website=data.website.key,
            url=r["url"],
            project=data.copy.project_name,
            title=r["title"] or r["url"],
        )
        pages.append(r)
    after = args.offset + len(pages)
    return {
        "website": data.website.key,
        "total_pages": len(urls),
        "matching": len(rows),
        "offset": args.offset,
        "next_offset": after if after < len(rows) else None,
        "pages": pages,
    }


def _catalog(play: Playground, args: WebsiteInput) -> dict[str, Any]:
    data = _data(play, args.website)
    path = data.file(".catalog.json")
    if path is None:
        msg = f"{data.website.name} has no offering catalog in its latest scrape"
        raise ToolError(msg)
    catalog = Catalog.model_validate_json(path.read_text(encoding="utf-8"))
    offerings = []
    for o in catalog.offerings:
        ref = play.ledger.fact(
            f"{data.website.key}\x1f{o.offering_id}",
            kind="offering",
            website=data.website.key,
            url=o.href,
            project=data.copy.project_name,
            title=o.name,
            text="; ".join(e.detail for e in o.evidence if e.detail)[:500],
        )
        offerings.append(
            {
                "ref": ref,
                "offering_id": o.offering_id,
                "name": o.name,
                "level": o.level,
                "parent_id": o.parent_id,
                "family": o.family,
                "type": o.offering_type,
                "href": o.href,
                "aliases": o.aliases,
                "signals": o.signals,
                "pages": [p.url for p in o.pages][:20],
                "page_count": len(o.pages),
                "features": [a.value for a in o.features][:10],
                "audiences": [a.value for a in o.audiences][:10],
                "pricing": [a.value for a in o.pricing][:10],
                "ctas": [a.value for a in o.ctas][:10],
            }
        )
    sections = [
        {"label": e.label, "role": e.role, "pages": len(e.pages)}
        for e in catalog.other_entries
        if e.pages
    ]
    return {
        "website": data.website.key,
        "site_name": catalog.site_name,
        "offerings": offerings,
        "content_sections": sections[:50],
        "unmapped_pages": len(catalog.unmapped_pages),
        "stats": catalog.stats,
    }


def _inventory(play: Playground, data: SiteData) -> list[PageInventory]:
    path = data.file(".inventory.jsonl")
    if path is None:
        records_path = data.file(".records.jsonl")
        if records_path is None:
            msg = f"{data.website.name}'s latest scrape has no records to inventory"
            raise ToolError(msg)
        from src.core.config import get_settings
        from src.modules.content_processor.knowledge.commands import inventory_file
        from src.modules.content_processor.knowledge.inventory_report import write_inventory

        settings = get_settings()
        root = play.evidence_root if play.evidence_root is not None else settings.cp_evidence_root
        result = inventory_file(
            records_path,
            root=root,
            tenant=play.tenant,
            workers=max(1, settings.cp_stamp_workers),
        )
        if result is None:
            msg = f"{data.website.name}'s latest scrape has no records to inventory"
            raise ToolError(msg)
        write_inventory(result.pages, data.folder, data.run_name)
        path = data.file(".inventory.jsonl")
        if path is None:  # pragma: no cover - write_inventory always writes it
            raise ToolError("the inventory could not be written")
    with path.open(encoding="utf-8") as handle:
        pages = (PageInventory.model_validate_json(line) for line in handle if line.strip())
        return one_per_page(pages)  # inventories made before the writer did this


def _folder(url: str) -> str:
    """The address's folder, two levels deep: pages of one template usually share it."""
    parts = [p for p in urlsplit(url).path.split("/") if p]
    return "/" + "/".join(parts[:-1][:2]) + ("/" if len(parts) > 1 else "")


def _cause(hits: Sequence[tuple[PageInventory, Issue]]) -> dict[str, Any]:
    """What the pages with one issue have in common: their folders, and one repeated item."""
    folders = Counter(_folder(page.url) for page, _ in hits)
    items = Counter(x for _, issue in hits for x in set(issue.examples))
    out: dict[str, Any] = {
        "mostly_in": [{"folder": f, "pages": n} for f, n in folders.most_common(4)]
    }
    same = [(x, n) for x, n in items.most_common(3) if n >= max(5, len(hits) // 10)]
    if same:
        out["same_item_on_many_pages"] = [{"item": x[:300], "pages": n} for x, n in same]
    return out


def _seo_issues(play: Playground, args: IssuesInput) -> dict[str, Any]:
    data = _data(play, args.website)
    pages = _inventory(play, data)
    if args.code:
        hits = [(page, issue) for page in pages for issue in page.issues if issue.code == args.code]
        if not hits:
            codes = ", ".join(sorted({i.code for p in pages for i in p.issues}))
            msg = f"no page of {data.website.name} has issue {args.code!r}; codes: {codes}"
            raise ToolError(msg)
        first = hits[0][1]
        ref = play.ledger.fact(
            f"{data.website.key}\x1f{args.code}",
            kind="issue",
            website=data.website.key,
            title=f"{args.code}: {first.message}",
            text=f"{len(hits)} pages",
        )
        window = hits[args.offset : args.offset + args.limit]
        after = args.offset + len(window)
        return {
            "website": data.website.key,
            "code": args.code,
            "severity": first.severity,
            "message": first.message,
            "ref": ref,
            "pages_with_issue": len(hits),
            **_cause(hits),
            "offset": args.offset,
            "next_offset": after if after < len(hits) else None,
            "pages": [
                {
                    "url": page.url,
                    "title": page.head.title,
                    "items": issue.count,
                }
                for page, issue in window
            ],
        }
    by_code: dict[str, dict[str, Any]] = {}
    found: dict[str, list[tuple[PageInventory, Issue]]] = defaultdict(list)
    for page in pages:
        for issue in page.issues:
            found[issue.code].append((page, issue))
            entry = by_code.setdefault(
                issue.code,
                {
                    "code": issue.code,
                    "severity": issue.severity,
                    "message": issue.message,
                    "pages": 0,
                    "items": 0,
                    "example_urls": [],
                },
            )
            entry["pages"] += 1
            entry["items"] += issue.count
            if len(entry["example_urls"]) < 5:
                entry["example_urls"].append(page.url)
    order = {"error": 0, "warning": 1, "notice": 2}
    issues = []
    for entry in sorted(
        by_code.values(), key=lambda e: (order.get(str(e["severity"]), 9), -e["pages"])
    ):
        entry["ref"] = play.ledger.fact(
            f"{data.website.key}\x1f{entry['code']}",
            kind="issue",
            website=data.website.key,
            title=f"{entry['code']}: {entry['message']}",
            text=f"{entry['pages']} pages, {entry['items']} items",
        )
        entry.update(_cause(found[entry["code"]]))
        issues.append(entry)
    captured = sum(1 for p in pages if p.status == "inventoried")
    return {
        "website": data.website.key,
        "pages_inventoried": len(pages),
        "pages_captured": captured,
        "issues": issues,
        "notes": ["each issue shows 5 example pages; pass its code for every page with it"],
    }


def _robots(play: Playground, data: SiteData, urls: list[str]) -> dict[str, Any] | None:
    """Each host's robots.txt, read once per run (one request per host, public hosts only).

    None where websites may not be contacted: the check then says robots.txt was not read.
    """
    from src.core.config import get_settings

    if not play.allow_live or not get_settings().cp_live_read_enabled:
        return None
    from src.modules.content_processor.knowledge.indexability import robots_files
    from src.modules.geo.technical import fetch_text

    cache: dict[str, dict[str, Any]] = play.__dict__.setdefault("_robots_files", {})
    if data.website.key not in cache:
        cache[data.website.key] = robots_files(urls, fetch_text)
    return cache[data.website.key]


def _technical(play: Playground, args: TechnicalInput) -> dict[str, Any]:
    from src.modules.analyst.technical import CHECKS, technical_checks

    data = _data(play, args.website)
    path = data.file(".records.jsonl")
    if path is None:
        msg = f"{data.website.name}'s latest scrape has no records"
        raise ToolError(msg)
    records = load_records(path)
    report = technical_checks(
        records,
        list({s.url: s for s in play.stamps(data).values()}.values()),
        _inventory(play, data),
        _robots(
            play,
            data,
            # pages the scrape skipped for robots.txt count too; other skipped pages (out of
            # scope, private address) are not contacted
            [
                r.requested_url
                for r in records
                if str(r.badge) != "EXCLUDED"
                or (r.resource_status_reason or "").startswith("robots_disallow")
            ],
        ),
    )
    if args.check is not None:
        if args.check not in CHECKS:
            msg = f"unknown check {args.check!r}; checks: {', '.join(CHECKS)}"
            raise ToolError(msg)
        found = report.findings[args.check]
        window = found[args.offset : args.offset + args.limit]
        after = args.offset + len(window)
        ref = play.ledger.fact(
            f"{data.website.key}\x1ftechnical\x1f{args.check}",
            kind="issue",
            website=data.website.key,
            title=f"{args.check}: {CHECKS[args.check]}",
            text=f"{len(found)} findings",
        )
        return {
            "website": data.website.key,
            "check": args.check,
            "meaning": CHECKS[args.check],
            "ref": ref,
            "findings_total": len(found),
            "offset": args.offset,
            "next_offset": after if after < len(found) else None,
            "findings": [{"url": f.url, "detail": f.detail, **f.extra} for f in window],
            "notes": report.notes,
        }
    checks = []
    for name, meaning in CHECKS.items():
        found = report.findings[name]
        ref = play.ledger.fact(
            f"{data.website.key}\x1ftechnical\x1f{name}",
            kind="issue",
            website=data.website.key,
            title=f"{name}: {meaning}",
            text=f"{len(found)} findings",
        )
        checks.append(
            {
                "check": name,
                "meaning": meaning,
                "findings": len(found),
                "examples": [f"{f.url}: {f.detail}" for f in found[:3]],
                "ref": ref,
            }
        )
    return {
        "website": data.website.key,
        "pages_checked": report.pages,
        "checks": checks,
        "notes": [*report.notes, "pass a check name for every finding of it"],
    }


def _structured_data(play: Playground, args: SchemaInput) -> dict[str, Any]:
    data = _data(play, args.website)
    pages = [p for p in _inventory(play, data) if p.status == "inventoried"]
    if args.type:
        wanted = args.type.casefold()
        rows = []
        for page in pages:
            for item in page.structured_data:
                if any(t.casefold() == wanted for t in item.types):
                    node = item.data or {}
                    rows.append(
                        {
                            "url": page.url,
                            "syntax": item.syntax,
                            "properties": item.properties[:40],
                            "missing_required": item.missing_required,
                            "missing_recommended": item.missing_recommended,
                            "same_as": [v for v in node.get("sameAs", []) if isinstance(v, str)][
                                :20
                            ]
                            if isinstance(node.get("sameAs"), list)
                            else ([node["sameAs"]] if isinstance(node.get("sameAs"), str) else []),
                            "logo": _schema_value(node["logo"]) if "logo" in node else None,
                        }
                    )
        if not rows:
            msg = f"no page of {data.website.name} declares {args.type!r}"
            raise ToolError(msg)
        window = rows[args.offset : args.offset + args.limit]
        after = args.offset + len(window)
        return {
            "website": data.website.key,
            "type": args.type,
            "items_total": len(rows),
            "pages_with_type": len({r["url"] for r in rows}),
            "offset": args.offset,
            "next_offset": after if after < len(rows) else None,
            "items": window,
        }
    types: dict[str, dict[str, Any]] = {}
    for page in pages:
        seen: set[str] = set()
        for item in page.structured_data:
            for kind in item.types:
                entry = types.setdefault(
                    kind,
                    {"type": kind, "pages": 0, "items": 0, "syntax": set(), "missing": Counter()},
                )
                entry["items"] += 1
                entry["syntax"].add(item.syntax)
                entry["missing"].update(item.missing_required + item.missing_recommended)
                if kind not in seen:
                    entry["pages"] += 1
                    seen.add(kind)
    rows = []
    for entry in sorted(types.values(), key=lambda e: -int(e["pages"])):
        missing: Counter[str] = entry.pop("missing")
        entry["syntax"] = sorted(entry["syntax"])
        entry["often_missing"] = [f"{k} ({n})" for k, n in missing.most_common(8)]
        entry["ref"] = play.ledger.fact(
            f"{data.website.key}\x1fschema\x1f{entry['type']}",
            kind="issue",
            website=data.website.key,
            title=f"structured data: {entry['type']}",
            text=f"{entry['pages']} pages",
        )
        rows.append(entry)
    without = sum(1 for p in pages if not p.structured_data)
    return {
        "website": data.website.key,
        "pages_checked": len(pages),
        "pages_without_structured_data": without,
        "types": rows,
        "notes": ["pass a type for its pages, properties and missing fields"],
    }


def _link_audit(play: Playground, args: LinkAuditInput) -> dict[str, Any]:
    from src.modules.linkaudit.audit import audit_pages

    data = _data(play, args.website)
    audit = audit_pages(_inventory(play, data), data.website.key, top=args.limit)
    ref = play.ledger.fact(
        f"links{data.website.key}{audit.built_at.isoformat()}",
        kind="link_audit",
        website=data.website.key,
        title="Internal link audit",
        text=(
            f"{len(audit.orphans)} orphans, {len(audit.near_orphans)} near-orphans, "
            f"{audit.body_links} body links between {audit.pages_inventoried} pages"
        ),
    )
    return {"ref": ref, **audit.model_dump(mode="json")}


def _core_web_vitals(play: Playground, args: VitalsInput) -> dict[str, Any]:
    from src.modules.vitals.service import vitals_store

    run = vitals_store(play.store).latest(play.project_ids[0])
    if run is None:
        msg = (
            "no Core Web Vitals measured for this project yet: switch PageSpeed on "
            "(CP_PSI_ENABLED, PAGESPEED_API_KEY) and press Measure in the app"
        )
        raise ToolError(msg)
    rows = [p for p in run.pages if not args.poor_only or "poor" in p.ratings.values()]
    window = rows[args.offset : args.offset + args.limit]
    ref = play.ledger.fact(
        f"vitals\x1f{run.run_id}",
        kind="core_web_vitals",
        website=run.website,
        title=f"Core Web Vitals ({run.strategy})",
        text=f"{run.measured} of {run.requested} pages measured on {run.built_at:%Y-%m-%d}",
    )
    after = args.offset + len(window)
    return {
        "ref": ref,
        "website": run.website,
        "strategy": run.strategy,
        "measured_at": run.built_at.isoformat(),
        "source": run.source,
        "pages_total": len(rows),
        "next_offset": after if after < len(rows) else None,
        "notes": run.notes,
        "pages": [p.model_dump(mode="json") for p in window],
    }


def _day(stamp: PageStamp | None) -> str | None:
    moment = (stamp.modified_at or stamp.published_at) if stamp else None
    return moment.date().isoformat() if moment else None


def _answer_readiness(play: Playground, args: ReadinessInput) -> dict[str, Any]:
    from src.modules.geo.readiness import CHECKS, Readiness
    from src.modules.topical_map.learn import stems

    data = _data(play, args.website)
    pages: list[Readiness] = play.readiness(data)
    if args.failing and args.failing not in CHECKS:
        raise ToolError(f"no check {args.failing!r}; checks: {', '.join(CHECKS)}")
    wanted = set(stems(args.topic or ""))
    rows = [
        p
        for p in pages
        if (not args.path_contains or args.path_contains.casefold() in p.url.casefold())
        and (not wanted or wanted <= set(stems(f"{p.title} {p.url.replace('/', ' ')}")))
        and (not args.failing or p.passed[args.failing] is False)
    ]
    if not rows:
        msg = f"no page of {data.website.name} matches (of {len(pages)} scored)"
        raise ToolError(msg)
    rows.sort(key=lambda p: (-p.score, p.url))
    window = rows[args.offset : args.offset + args.limit]
    ref = play.ledger.fact(
        f"{data.website.key}\x1freadiness",
        kind="readiness",
        website=data.website.key,
        title="AI answer readiness of every page",
        text=f"{len(pages)} pages scored by code on {len(CHECKS)} checks",
    )
    after = args.offset + len(window)
    return {
        "ref": ref,
        "website": data.website.key,
        "pages_scored": len(pages),
        "pages_matching": len(rows),
        "average_score_out_of_5": round(sum(p.score for p in rows) / len(rows), 2),
        "checks": {
            name: {
                "means": means,
                "fix": fix,
                "pages_passing": sum(p.passed[name] is True for p in rows),
            }
            for name, (means, fix) in CHECKS.items()
        },
        "next_offset": after if after < len(rows) else None,
        "pages": [
            {
                "url": p.url,
                "title": p.title,
                "score": p.score,
                "words": p.words,
                "fails": [name for name, ok in p.passed.items() if ok is False],
                "opening": p.opening[:240],
            }
            for p in window
        ],
        "notes": [
            "scored by code on every searchable page; files, copies, pages hidden from search "
            "engines and pages with under 80 words are left out",
            "the score says how quotable a page is written, not how often it is quoted",
        ],
    }


def _similar_pages(play: Playground, args: SimilarInput) -> dict[str, Any]:
    data = _data(play, args.website)
    store = play.open_store(data)
    try:
        pages = store.pages()
        model = store.meta().get("model", "")
    finally:
        store.close()
    if len(pages) < 2:
        return {"website": data.website.key, "pairs": [], "notes": ["fewer than two pages"]}
    from src.modules.content_processor.analysis.semantic import _candidates

    stamps = play.stamps(data)
    # a page search engines may not show cannot compete with another page
    shown = []
    for p in pages:
        s = stamps.get(p.url)
        if s is None or "noindex" not in (s.robots_meta or "").casefold():
            shown.append(p)
    hidden, pages = len(pages) - len(shown), shown
    if len(pages) < 2:
        return {"website": data.website.key, "pairs": [], "notes": ["fewer than two pages"]}
    matrix = np.asarray([p.embedding for p in pages], dtype=np.float32)
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    unit = (matrix / np.where(norms == 0, 1, norms)).astype(np.float32)
    # compared 512 pages at a time (a 7,000-page website would need 200 MB at once)
    found, capped = _candidates(unit, args.min_similarity, _PAIR_POOL)

    def language(i: int) -> str:
        s = stamps.get(pages[i].url)
        return (s.lang or "").casefold().split("-")[0] if s else ""

    everything = len(found)
    found = [(i, j, v) for i, j, v in found if language(i) == language(j)]
    translations = everything - len(found)

    def titled(i: int, j: int) -> bool:
        sa, sb = stamps.get(pages[i].url), stamps.get(pages[j].url)
        return bool(sa and sb and sa.title and sa.title == sb.title)

    # copies first (different titles, same content: a re-published page, a near-identical
    # form), then pages that share a title (recurring notices, templated pages)
    copies = [(i, j, sim) for i, j, sim in found if not titled(i, j)]
    series = [(i, j, sim) for i, j, sim in found if titled(i, j)]
    pairs = []
    ordered = [*copies, *series]
    for i, j, similarity in ordered[args.offset :]:
        a, b = pages[i], pages[j]
        sa, sb = stamps.get(a.url), stamps.get(b.url)
        same_title = titled(i, j)
        ref = play.ledger.fact(
            f"{a.url}\x1f{b.url}",
            kind="pair",
            website=data.website.key,
            url=a.url,
            title=f"{a.url} ~ {b.url}",
            text=f"similarity {similarity:.3f}",
        )
        pairs.append(
            {
                "ref": ref,
                "url_a": a.url,
                "url_b": b.url,
                "similarity": round(similarity, 3),
                "title_a": sa.title if sa else a.title,
                "title_b": sb.title if sb else b.title,
                "same_title": same_title,
                "words_a": sa.main_word_count if sa else None,
                "words_b": sb.main_word_count if sb else None,
                "updated_a": _day(sa),
                "updated_b": _day(sb),
                "canonical_a": sa.canonical if sa else None,
                "canonical_b": sb.canonical if sb else None,
                "page_type_a": a.page_type,
                "page_type_b": b.page_type,
                "offering_a": a.offering_id,
                "offering_b": b.offering_id,
                "declared_duplicate": bool(
                    sa and (sa.duplicate_of == b.url or b.url in sa.near_duplicates)
                ),
            }
        )
        if len(pairs) >= _MAX_PAIRS:
            break
    after = len(ordered) - args.offset - len(pairs)
    notes = [
        f"{len(copies)} pair(s) with different titles (possible copies) listed first, then "
        f"{len(series)} pair(s) sharing a title (recurring or templated pages)"
        + (f"; only the strongest {_PAIR_POOL} pairs were kept" if capped else "")
        + (f"; {after} more: use next_offset" if after > 0 else "")
    ]
    if hidden:
        notes.append(f"{hidden} page(s) hidden from search engines (noindex) were left out")
    if translations:
        notes.append(f"{translations} pair(s) in two languages were left out: use hreflang")
    if str(model).startswith("hashing-"):
        notes.append(
            "similarity is word overlap (offline embedder), not meaning: confirm each pair "
            "with get_page before calling it cannibalization"
        )
    return {
        "website": data.website.key,
        "pages": len(pages),
        "next_offset": args.offset + len(pairs) if after > 0 else None,
        "pairs": pairs,
        "notes": notes,
    }


def _changes(play: Playground, args: WebsiteInput) -> dict[str, Any]:
    from src.modules.monitoring.diff import diff_runs, load_run_files

    data = _data(play, args.website)
    runs = play.ready_runs(data)
    if len(runs) < 2:
        msg = (
            f"{data.website.name} has {len(runs)} finished scrape(s) in this project copy; "
            "changes need two (scrape it again to compare)"
        )
        raise ToolError(msg)
    old_run, new_run = runs[-2], runs[-1]
    folder = play.store.run_dir
    old = load_run_files(
        folder(data.copy.project_id, data.copy.site_id, old_run.run_id), old_run.run_id
    )
    new = load_run_files(
        folder(data.copy.project_id, data.copy.site_id, new_run.run_id), new_run.run_id
    )
    result = diff_runs(old, new)
    added, removed, changed = result.added, result.removed, result.changed
    unchanged = result.unchanged
    key = data.website.key
    changed_out = []
    for c in changed[:_MAX_CHANGED]:
        ref = play.ledger.fact(
            f"{c.url}\x1f{old_run.run_id}\x1f{new_run.run_id}",
            kind="change",
            website=key,
            url=c.url,
            project=data.copy.project_name,
            title=f"changed: {c.title or c.url}",
            text=" | ".join(_clip(t, 300) for t in c.added_text[:3]),
        )
        changed_out.append(
            {
                "ref": ref,
                "url": c.url,
                "head_changes": c.head_changes,
                "new_numbers": c.new_numbers,
                "prices": [p.model_dump() for p in c.prices],
                "drift": c.drift,
                "added_text": c.added_text,
                "removed_text": c.removed_text,
                "sections_added": c.sections_added,
                "sections_removed": c.sections_removed,
            }
        )
    return {
        "website": key,
        "baseline": {"run": old_run.run_id, "finished": str(old_run.finished_at)},
        "latest": {"run": new_run.run_id, "finished": str(new_run.finished_at)},
        "new_pages": [
            {
                "ref": play.ledger.fact(
                    url, kind="new-page", website=key, url=url, title=new.stamps[url].title or url
                ),
                "url": url,
                "title": new.stamps[url].title,
                "h1": new.stamps[url].h1,
            }
            for url in added
        ],
        "removed_pages": removed,
        "changed_pages": changed_out,
        "unchanged_pages": unchanged,
        "template_changes": [t.model_dump() for t in result.template],
    }


def _monitoring(play: Playground, args: MonitorInput) -> dict[str, Any]:
    from src.modules.monitoring.service import monitor_store, run_project_check

    project_id = play.project_ids[0]
    check = None if args.run_check else monitor_store(play.store).latest(project_id)
    if check is None:
        check, _files = run_project_check(play.store, play.access, project_id)
    alerts = []
    for a in check.alerts:
        ref = play.ledger.fact(
            f"{check.check_id}\x1f{a.alert_id}",
            kind="alert",
            website=a.website,
            url=a.urls[0] if a.urls else None,
            project=project_id,
            title=a.title,
            text=a.detail,
        )
        alerts.append({"ref": ref, **a.model_dump(exclude={"alert_id"})})
    return {
        "check_id": check.check_id,
        "created_at": check.created_at.isoformat(),
        "stats": check.stats,
        "alerts": alerts,
        "websites": [
            {
                "website": d.website,
                "role": d.role,
                "compared": [d.baseline_run, d.latest_run],
                "note": d.note,
                "new_pages": len(d.new_pages),
                "removed_pages": len(d.removed_pages),
                "changed_pages": len(d.changed_pages),
                "drift": d.drift,
            }
            for d in check.websites
        ],
        "theme_drift": [
            t.model_dump()
            for t in check.theme_drift
            if t.new_pages or t.removed_pages or t.ownership_before != t.ownership_after
        ],
        "search_signals": check.signals.model_dump(exclude={"links"}) if check.signals else None,
        "link_signals": [
            {**x.model_dump(exclude={"lost"}), "lost": len(x.lost)} for x in check.signals.links
        ]
        if check.signals
        else [],
        "seo_changes": [
            {
                "website": d.website,
                "url": c.url,
                "regressions": c.seo_regressions,
                "schema_added": c.schema_added,
                "ctas_added": c.ctas_added,
            }
            for d in check.websites
            for c in d.changed_pages
            if c.seo_regressions or c.schema_added or c.ctas_added
        ][:60],
        "notes": check.notes,
    }


def _theme_map(play: Playground, args: ThemeInput) -> dict[str, Any]:
    from src.modules.research.service import theme_map_for

    project_id = play.project_ids[0]
    # The latest build is reused only while no scrape of the project finished after it.
    theme_map, rebuilt = theme_map_for(play.store, play.access, project_id, rebuild=args.rebuild)
    themes = []
    for t in theme_map.themes:
        pillar = next((c.pillar.url for c in t.coverage if c.pillar is not None), None)
        ref = play.ledger.fact(
            f"{theme_map.map_id}\x1f{t.theme_id}",
            kind="theme",
            website=",".join(c.website for c in t.coverage if c.pages),
            url=pillar,
            project=project_id,
            title=f"theme: {t.label}",
            text=f"{t.ownership}: {t.ownership_reason}",
        )
        themes.append(
            {
                "ref": ref,
                "theme_id": t.theme_id,
                "name": t.label,
                "keywords": t.terms[:8],
                "pages": t.pages,
                "ownership": t.ownership,
                "why": t.ownership_reason,
                "per_website": {
                    c.website: {
                        "pages": c.pages,
                        "words": c.words,
                        "pillar": c.pillar.url if c.pillar else None,
                    }
                    for c in t.coverage
                },
                "topics": [{"label": tp.label, "pages": len(tp.pages)} for tp in t.topics],
                "funnel": t.funnel,
                "offerings": t.offerings,
            }
        )
    return {
        "map_id": theme_map.map_id,
        "built_at": theme_map.built_at.isoformat(),
        "rebuilt_now": rebuilt,
        "websites": [
            {"website": w.website, "role": w.role, "pages": w.pages} for w in theme_map.websites
        ],
        "themes": themes,
        "unclustered_pages": theme_map.stats.get("unclustered", 0),
        "skipped": theme_map.skipped,
    }


def _snapshot(play: Playground) -> Any:
    from src.modules.research.service import research_store

    snapshot = research_store(play.store).latest(play.project_ids[0])
    if snapshot is None:
        msg = (
            "no research for this project yet: import a Semrush Organic Positions export or "
            "pull from Semrush in the Research tab"
        )
        raise ToolError(msg)
    return snapshot


def _rankings(play: Playground, args: RankingsInput) -> dict[str, Any]:
    from src.modules.research.build import estimated_visits

    snapshot = _snapshot(play)
    try:
        website = play.website(args.website)
    except ScopeError as exc:
        raise ToolError(str(exc)) from exc
    site = next((w for w in snapshot.websites if w.website == website.key), None)
    if site is None:
        msg = f"{website.name} is not in the latest research snapshot ({snapshot.snapshot_id})"
        raise ToolError(msg)
    rows = [
        r
        for r in site.keywords
        if r.position <= args.max_position
        and (args.theme_id is None or r.theme_id == args.theme_id)
    ]
    rows.sort(key=lambda r: (-r.volume, r.position))
    out = []
    for r in rows[: args.limit]:
        ref = play.ledger.fact(
            f"{snapshot.snapshot_id}\x1f{site.website}\x1f{r.keyword}",
            kind="ranking",
            website=site.website,
            url=r.url,
            title=f"{r.keyword}: #{r.position} ({r.volume}/month)",
            text=f"source {site.source}, snapshot {snapshot.snapshot_id}",
        )
        out.append(
            {
                "ref": ref,
                **r.model_dump(),
                "estimated_visits": estimated_visits(r.volume, r.position),
            }
        )
    return {
        "website": site.website,
        "source": site.source,
        "snapshot": snapshot.snapshot_id,
        "pulled_at": site.pulled_at.isoformat(),
        "total_keywords": len(site.keywords),
        "keywords": out,
    }


def _serp(play: Playground, args: KeywordInput) -> dict[str, Any]:
    snapshot = _snapshot(play)
    wanted = args.keyword.strip().casefold()
    metric = next((k for k in snapshot.keywords if k.keyword.casefold() == wanted), None)
    ref = play.ledger.fact(
        f"{snapshot.snapshot_id}\x1fserp\x1f{wanted}",
        kind="serp",
        website=",".join(w.website for w in snapshot.websites),
        title=f'search results for "{args.keyword}"',
        text=f"snapshot {snapshot.snapshot_id}",
    )
    project_ranks = [
        {"website": w.website, "role": w.role, "position": r.position, "url": r.url}
        for w in snapshot.websites
        for r in w.keywords
        if r.keyword.casefold() == wanted
    ]
    return {
        "ref": ref,
        "keyword": args.keyword,
        "pulled_results": [s.model_dump() for s in metric.serp] if metric else [],
        "project_websites": sorted(project_ranks, key=lambda x: x["position"]),
        "notes": []
        if metric
        else ["this keyword's full results were not pulled; only the project's websites are shown"],
    }


def _keyword_metrics(play: Playground, args: KeywordInput) -> dict[str, Any]:
    snapshot = _snapshot(play)
    wanted = args.keyword.strip().casefold()
    metric = next((k for k in snapshot.keywords if k.keyword.casefold() == wanted), None)
    rows = [r for w in snapshot.websites for r in w.keywords]
    exact = next((r for r in rows if r.keyword.casefold() == wanted), None)
    related: dict[str, int] = {}
    for r in rows:
        if wanted in r.keyword.casefold() and r.keyword.casefold() != wanted:
            related[r.keyword] = max(related.get(r.keyword, 0), r.volume)
    if metric is None and exact is None and not related:
        msg = f'"{args.keyword}" is not in the latest research snapshot ({snapshot.snapshot_id})'
        raise ToolError(msg)
    ref = play.ledger.fact(
        f"{snapshot.snapshot_id}\x1fmetrics\x1f{wanted}",
        kind="keyword",
        website=",".join(w.website for w in snapshot.websites),
        title=f'"{args.keyword}" demand',
        text=f"snapshot {snapshot.snapshot_id}",
    )
    return {
        "ref": ref,
        "keyword": args.keyword,
        "volume": metric.volume if metric else (exact.volume if exact else None),
        "cpc": metric.cpc if metric else (exact.cpc if exact else None),
        "competition": metric.competition if metric else (exact.competition if exact else None),
        "related": [
            {"keyword": k, "volume": v}
            for k, v in sorted(related.items(), key=lambda kv: -kv[1])[:30]
        ],
    }


def _demand(play: Playground, _args: NoInput) -> dict[str, Any]:
    snapshot = _snapshot(play)
    themes = []
    for d in snapshot.demand:
        ref = play.ledger.fact(
            f"{snapshot.snapshot_id}\x1fdemand\x1f{d.theme_id}",
            kind="demand",
            website=",".join(sorted(d.ranked)),
            title=f"demand: {d.label}",
            text=f"{d.keywords} keywords, {d.volume} searches/month",
        )
        themes.append({"ref": ref, **d.model_dump()})
    return {
        "snapshot": snapshot.snapshot_id,
        "database": snapshot.database,
        "websites": [
            {"website": w.website, "role": w.role, "source": w.source} for w in snapshot.websites
        ],
        "themes": themes,
    }


def _page_report(play: Playground, args: PageReportInput) -> dict[str, Any]:
    from src.modules.research.service import page_report

    report = page_report(play.store, play.access, play.project_ids[0])
    if report is None:
        msg = (
            "this project has no scraped client website and no search data yet: scrape the "
            "client website, or import a Semrush or Search Console export in the Research tab"
        )
        raise ToolError(msg)

    def ref(key: str, title: str, text: str, url: str | None = None) -> str:
        return play.ledger.fact(
            f"pages\x1f{report.built_at.isoformat()}\x1f{args.section}\x1f{key}",
            kind="page_report",
            website=report.website,
            title=title,
            url=url,
            text=text,
        )

    def page(r: Any) -> dict[str, Any]:
        text = (
            f"{r.keywords} keywords, {r.volume} searches/month, best position {r.best_position}, "
            f"{r.inbound_body_links} links from page text, flags: {', '.join(r.flags) or 'none'}"
        )
        return {"ref": ref(r.url, f"page: {r.url}", text, r.url), **r.model_dump()}

    by_url = {r.url: r for r in report.pages}
    out: dict[str, Any] = {
        "website": report.website,
        "built_at": report.built_at,
        "research_snapshot": report.research_snapshot_id,
        "search_console_period": report.gsc_period,
        "notes": report.notes,
    }
    n = args.limit
    if args.section == "summary":
        out["counts"] = {
            "pages": len(report.pages),
            "ranking_pages": sum(1 for r in report.pages if r.keywords),
            "cannibalised_keywords": len(report.cannibalisation),
            "stuck_pages": len(report.stuck),
            "no_links_from_page_text": len(report.orphans),
            "one_link_from_page_text": len(report.near_orphans),
            "rank_for_nothing": len(report.zero_traffic),
            "link_suggestions": len(report.link_suggestions),
            "ctr_opportunities": len(report.ctr_opportunities),
        }
        out["top_pages"] = [page(r) for r in report.pages[: min(n, 10)]]
    elif args.section == "pages":
        out["pages"] = [page(r) for r in report.pages[:n]]
    elif args.section == "cannibalisation":
        out["cannibalisation"] = [
            {
                "ref": ref(c.keyword, f"cannibalisation: {c.keyword}", c.note),
                **c.model_dump(),
            }
            for c in report.cannibalisation[:n]
        ]
    elif args.section == "stuck":
        out["stuck"] = [page(by_url[u]) for u in report.stuck[:n] if u in by_url]
    elif args.section == "links":
        out["link_suggestions"] = [
            {
                "ref": ref(
                    f"{s.source_url}>{s.target_url}",
                    f"link: {s.anchor}",
                    s.reason,
                    s.target_url,
                ),
                **s.model_dump(),
            }
            for s in report.link_suggestions[:n]
        ]
    elif args.section == "search_console":
        out["ctr_opportunities"] = [
            {
                "ref": ref(
                    f"{o.kind}:{o.label}",
                    f"CTR: {o.label}",
                    f"CTR {o.ctr} vs usual {o.expected_ctr} at {o.position}, "
                    f"{o.impressions} impressions",
                    o.label if o.kind == "page" else None,
                ),
                **o.model_dump(),
            }
            for o in report.ctr_opportunities[:n]
        ]
    elif args.section == "unlinked":
        out["no_links_from_page_text"] = [
            page(by_url[u]) if u in by_url else {"url": u} for u in report.orphans[:n]
        ]
        out["one_link_from_page_text"] = report.near_orphans[:n]
    elif args.section == "consolidation":
        plan = report.plan
        if plan is None:
            out["consolidation"] = None
            out["notes"] = [*report.notes, "no search data or Search Console pairs to plan from"]
            return out
        out["consolidation"] = {
            "source": plan.source,
            "set_aside": plan.set_aside,
            "template_paragraphs": plan.template_paragraphs,
            "pages_needing_work": [
                a.model_dump() for a in plan.alignment if a.status == "needs_work"
            ][:n],
            "pairs": [
                {
                    "ref": ref(
                        f"pair:{p.group}",
                        f"pair {p.group}: {p.pattern}",
                        f"{p.page} takes searches of {p.owner}: {p.fix}",
                        p.page,
                    ),
                    **p.model_dump(),
                }
                for p in plan.pairs[:n]
            ],
            "links": [x.model_dump() for x in plan.links[: n * 3]],
            "technical": [x.model_dump() for x in plan.technical],
        }
    else:
        out["rank_for_nothing"] = report.zero_traffic[:n]
    return out


def _analytics(play: Playground, args: AnalyticsInput) -> dict[str, Any]:
    from src.modules.analytics.service import analytics_store, build_analytics_report

    project_id = play.project_ids[0]
    built = build_analytics_report(play.store, play.access, project_id)
    if built is None:
        msg = (
            "this project has no GA4 data yet: import the GA4 landing page export or pull from "
            "the GA4 Data API in the Research tab first"
        )
        raise ToolError(msg)
    report, _files = built
    n = args.limit

    def ref(key: str, title: str, text: str, url: str | None = None) -> str:
        return play.ledger.fact(
            f"ga4\x1f{report.snapshot_id}\x1f{args.section}\x1f{key}",
            kind="analytics",
            website=report.website,
            title=title,
            url=url,
            text=text,
        )

    out: dict[str, Any] = {
        "website": report.website,
        "period": report.period,
        "source": "GA4 (real visits, not estimates)",
        "notes": report.notes,
    }
    if args.section == "summary":
        out |= {
            "ref": ref("totals", "GA4 totals", json.dumps(report.totals)),
            "totals": report.totals,
            "channels": report.channels,
            "counts": {
                "leaky_pages": len(report.leaky),
                "decays": len(report.decays),
                "ctas_without_conversions": len(report.cta_gaps),
                "ai_referral_pages": len(report.ai_referrals),
                "pages_changed_between_scrapes": len(report.post_edit),
            },
        }
    elif args.section in ("themes", "funnel"):
        groups = report.themes if args.section == "themes" else report.funnel
        out[args.section] = [
            {
                "ref": ref(g.key, f"GA4 {args.section}: {g.label}",
                           f"{g.sessions} sessions, {g.key_events} key events"),
                **g.model_dump(),
                "conversion_rate": round(g.conversion_rate, 4),
            }
            for g in groups[:n]
        ]  # fmt: skip
    elif args.section == "pages":
        snapshot = analytics_store(play.store).latest(project_id)
        rows = snapshot.rows[:n] if snapshot else []
        out["pages"] = [
            {
                "ref": ref(r.url, f"GA4 page: {r.url}",
                           f"{r.sessions} sessions, {r.key_events} key events", r.url),
                **r.model_dump(),
                "conversion_rate": round(r.conversion_rate, 4),
            }
            for r in rows
        ]  # fmt: skip
    else:
        items: list[Any] = {
            "leaky": report.leaky,
            "decays": report.decays,
            "ctas": report.cta_gaps,
            "ai_referrals": report.ai_referrals,
            "after_edits": report.post_edit,
        }[args.section]  # type: ignore[assignment]
        out[args.section] = [
            {"ref": ref(i.url, f"GA4 {args.section}: {i.url}", i.model_dump_json(), i.url),
             **i.model_dump()}
            for i in items[:n]
        ]  # fmt: skip
    return out


def _competitors(play: Playground, _args: NoInput) -> dict[str, Any]:
    from src.modules.research.competitors import SOURCE_LABELS
    from src.modules.research.service import competitor_book

    project_id = play.project_ids[0]
    book = competitor_book(play.store, project_id)
    rows = []
    for s in book.suggestions:
        if s.status == "dismissed":
            continue
        figures = [
            f"relevance {s.relevance:.0%}" if s.relevance is not None else "",
            f"{s.common_keywords:,} keywords in common" if s.common_keywords else "",
            f"in the top 10 for {s.search_results} pulled keyword(s)" if s.search_results else "",
        ]
        ref = play.ledger.fact(
            f"competitors\x1f{project_id}\x1f{s.domain}",
            kind="competitor",
            website=s.domain,
            url=f"https://{s.domain}/",
            project=project_id,
            title=f"suggested competitor: {s.domain}",
            text=", ".join(f for f in figures if f) or "seen in the search data",
        )
        rows.append(
            {
                "ref": ref,
                "domain": s.domain,
                "in_project": s.status == "added",
                "found_by": [SOURCE_LABELS[x] for x in s.sources],
                "relevance": s.relevance,
                "common_keywords": s.common_keywords,
                "organic_keywords": s.organic_keywords,
                "organic_traffic": s.organic_traffic,
                "top10_for_pulled_keywords": s.search_results,
                "example_keywords": s.example_keywords,
                "last_seen": s.last_seen.date().isoformat(),
            }
        )
    return {
        "client_domain": book.client_domain,
        "note": "Websites the search data shows competing with the client. in_project false "
        "means it is not scraped yet: say so, and do not claim facts about its pages.",
        "competitors": rows,
    }


def _gaps(play: Playground, args: GapInput) -> dict[str, Any]:
    from src.modules.gaps.service import build_project_gaps, gap_store

    project_id = play.project_ids[0]
    report = None if args.rebuild else gap_store(play.store).latest(project_id)
    if report is None:
        report, _files = build_project_gaps(play.store, play.access, project_id)
    findings = []
    for f in report.findings:
        if args.kind and f.kind != args.kind:
            continue
        if f.status == "dismissed":
            continue
        ref = play.ledger.fact(
            f"{report.report_id}\x1f{f.finding_id}",
            kind="gap",
            website=",".join(f.competitors),
            url=next((e.url for e in f.evidence if e.url), None),
            project=project_id,
            title=f.title,
            text=f.detail,
        )
        findings.append({"ref": ref, **f.model_dump(exclude={"note"})})
    return {
        "report_id": report.report_id,
        "created_at": report.created_at.isoformat(),
        "missing_inputs": report.missing_inputs,
        "findings": findings[: args.limit],
        "resolved_since_last_time": report.resolved,
    }


def _backlinks(play: Playground, args: BacklinksInput) -> dict[str, Any]:
    from src.modules.backlinks.insights import strongest
    from src.modules.backlinks.service import backlinks_store

    project_id = play.project_ids[0]
    snapshot = backlinks_store(play.store).latest(project_id)
    if snapshot is None:
        msg = (
            "no backlink data for this project yet: import an Ahrefs Referring domains export "
            "or pull from Ahrefs in the Research tab"
        )
        raise ToolError(msg)
    sid = snapshot.snapshot_id
    websites = []
    for w in snapshot.websites:
        ref = play.ledger.fact(
            f"{sid}{w.website}",
            kind="backlinks",
            website=w.website,
            url=f"https://{w.website}/",
            project=project_id,
            title=f"{w.website}: Domain Rating "
            + (f"{w.domain_rating:g}" if w.domain_rating is not None else "unknown"),
            text=f"source {w.source}, snapshot {sid}, {len(w.refdomains)} referring domains listed"
            + (f", {w.stats.live_refdomains} live" if w.stats else ""),
        )
        websites.append(
            {
                "ref": ref,
                "website": w.website,
                "role": w.role,
                "source": w.source,
                "domain_rating": w.domain_rating,
                "ahrefs_rank": w.ahrefs_rank,
                "stats": w.stats.model_dump() if w.stats else None,
                "refdomains_listed": len(w.refdomains),
                "list_cut_at": w.refdomains_asked or None,
                "lost_since_last": len(w.lost_domains) if w.new_domains is not None else None,
                "new_since_last": w.new_domains,
            }
        )
    intersect = []
    for i in snapshot.insights.link_intersect[: args.limit]:
        ref = play.ledger.fact(
            f"{sid}intersect{i.domain}",
            kind="backlinks",
            website=i.domain,
            url=f"https://{i.domain}/",
            project=project_id,
            title=f"{i.domain} links to {', '.join(i.competitors)} and not to the client",
            text=f"Domain Rating {i.domain_rating}, {i.links} links, snapshot {sid}",
        )
        intersect.append({"ref": ref, **i.model_dump()})
    pages = []
    client = snapshot.insights.client or ""
    for p in snapshot.insights.client_top_pages[: args.limit]:
        ref = play.ledger.fact(
            f"{sid}page{p.url}",
            kind="backlinks",
            website=client,
            url=p.url,
            project=project_id,
            title=f"{p.url}: {p.referring_domains} referring domains",
            text=f"{p.links} links, URL Rating {p.url_rating}, snapshot {sid}",
        )
        pages.append({"ref": ref, **p.model_dump()})
    out: dict[str, Any] = {
        "snapshot": sid,
        "created_at": snapshot.created_at.isoformat(),
        "websites": websites,
        "authority_gap": [g.model_dump() for g in snapshot.insights.authority],
        "link_intersect_total": len(snapshot.insights.link_intersect),
        "link_intersect_needs_competitors": snapshot.insights.min_competitors,
        "link_intersect": intersect,
        "client_top_pages": pages,
        "notes": [*snapshot.notes, *snapshot.insights.notes],
    }
    if args.website:
        try:
            key = play.website(args.website).key
        except ScopeError as exc:
            raise ToolError(str(exc)) from exc
        site = next((w for w in snapshot.websites if w.website == key), None)
        if site is None:
            msg = f"{key} is not in the latest backlink snapshot ({sid})"
            raise ToolError(msg)
        out["referring_domains"] = {
            "website": key,
            "rows": [r.model_dump() for r in strongest(site.refdomains, args.limit)],
        }
    return out


def _geo_brief(play: Playground, args: GeoBriefInput) -> dict[str, Any]:
    from src.modules.geo.service import geo_store

    store = geo_store(play.store)
    project = play.project_ids[0]
    import_id = store.latest_id(project)
    if import_id is None:
        msg = "this project has no prompt-tracker report yet (AI answers tab)"
        raise ToolError(msg)
    path = store.import_folder(project, import_id) / "briefs" / f"{args.action}.md"
    if not path.exists():
        msg = f"no brief {args.action} in the latest GEO build; build the full report first"
        raise ToolError(msg)
    ref = play.ledger.fact(
        f"{import_id}:{args.action}",
        kind="geo_brief",
        website=",".join(play.project_ids),
        title=f"GEO brief {args.action}",
        text=f"tracker import {import_id}",
    )
    return {
        "action": args.action,
        "import": import_id,
        "ref": ref,
        "brief": path.read_text(encoding="utf-8")[:40_000],
        "notes": [
            "the brief is the task, not evidence: cite the client's passages (search_knowledge, "
            "get_page) for every statement; never copy the winning pages it quotes"
        ],
    }


class TopicalMapInput(StrictModel):
    """Which part of the topical map to read."""

    theme: str = Field(default="", max_length=80, description="Only this theme (its name)")
    action: Literal["", "Build", "Improve", "Defend", "Fix"] = ""
    limit: int = Field(default=40, ge=1, le=150)


def _topical_map(play: Playground, args: TopicalMapInput) -> dict[str, Any]:
    from src.modules.topical_map.service import topical_store

    found = topical_store(play.store).latest(play.project_ids[0])
    if found is None:
        msg = "this project has no topical map yet (build it in the Themes tab)"
        raise ToolError(msg)
    pages = [
        p
        for p in found.pages
        if (not args.theme or args.theme.casefold() in p.theme.casefold())
        and (not args.action or p.action == args.action)
    ]
    ref = play.ledger.fact(
        found.map_id,
        kind="topical_map",
        website=",".join(found.client_domains),
        title="Topical map",
        text=f"built {found.built_at:%d %b %Y} for {found.database}",
    )
    return {
        "ref": ref,
        "built_at": found.built_at.date().isoformat(),
        "themes": [
            {
                "product_line": t.suite,
                "theme": t.name,
                "fit": t.fit,
                "pages": sum(p.theme_id == t.theme_id for p in found.pages),
                "monthly_searches": sum(p.demand for p in found.pages if p.theme_id == t.theme_id),
            }
            for t in found.themes.themes
        ],
        "themes_approved": found.themes.approved,
        "sub_themes": [
            r.model_dump(exclude={"suite", "theme_id"})
            for r in found.coverage
            if not args.theme or args.theme.casefold() in r.theme.casefold()
        ][:80],
        "matching_pages": len(pages),
        "pages": [
            {
                **p.model_dump(
                    exclude={
                        "also_targets",
                        "factors",
                        "theme_id",
                        "competitors_top10",
                        "rivals_top",
                        "url_read",
                    }
                ),
                "also_targets": p.also_targets[:12],
            }
            for p in pages[: args.limit]
        ],
        "missing_sources": [s.name for s in found.sources if s.state in ("missing", "refused")],
        "notes": [
            "a blank figure is unknown, not zero",
            "extra visits are estimates from search volume, difficulty and position",
            "competitor pages are those known to rank in Google: never say a competitor has none",
        ],
    }


TOOLS: dict[str, ToolSpec] = {
    spec.name: spec
    for spec in (
        ToolSpec(
            "list_websites",
            "content",
            "The websites this run may read (client and competitors), with whether each is "
            "searchable, page and passage counts, and the embedding model.",
            NoInput,
            _list_websites,
        ),
        ToolSpec(
            "search_knowledge",
            "content",
            "Hybrid search (meaning plus exact words) over the websites' captured text. Returns "
            "verbatim passages with a `ref` to cite, each with the text around it on its page "
            "(`before` / `after`, same section first, each part with its own `ref`). Use "
            "per_site for side-by-side comparisons and role to keep only claims, pricing, "
            "proof points, FAQs, CTAs or disclaimers.",
            SearchInput,
            _search,
        ),
        ToolSpec(
            "get_topical_map",
            "theming",
            "The project's topical map: themes of searches, the page that should answer each group "
            "(existing address or to build), monthly searches, difficulty, the client's and the "
            "closest competitor's position, and the work in priority order.",
            TopicalMapInput,
            _topical_map,
        ),
        ToolSpec(
            "get_geo_brief",
            "geo",
            "The brief of one action of the project's latest GEO plan (AI answers tab): the "
            "prompts and platforms it serves, why, the client's page and passages, what the "
            "winning pages do, the setup's rules (names, approved claims, claims never to make, "
            "compliance) and the shape the content must take.",
            GeoBriefInput,
            _geo_brief,
        ),
        ToolSpec(
            "get_page",
            "content",
            "Every captured section of one page in reading order (each with a `ref`), plus the "
            "page's facts: title, description, headings, structured data, CTAs, dates. For a "
            "competitor that is not scraped, the page is read live (main text and facts, "
            "marked `not_scraped`; a few pages per run).",
            UrlInput,
            _get_page,
        ),
        ToolSpec(
            "get_page_facts",
            "content",
            "One page's facts only (no text): title, meta description, H1, canonical, "
            "headings, schema types, FAQ questions, offers, CTAs, numbers, dates, word count.",
            UrlInput,
            _page_facts,
        ),
        ToolSpec(
            "list_pages",
            "content",
            "Captured pages of one website: title, H1, page type, offering, path, word count, "
            "dates and whether it is searchable. Filter by address or title text, page type, "
            "word count, last-modified date, noindex, left out of search, or ?parameters; sort "
            "by path, words or date; page through with offset (up to 300 per call).",
            ListPagesInput,
            _list_pages,
        ),
        ToolSpec(
            "get_offering_catalog",
            "theming",
            "The website's offering tree (families, offerings, sub-offerings) from its menus, "
            "addresses and structured data, with the pages mapped to each and card attributes.",
            WebsiteInput,
            _catalog,
        ),
        ToolSpec(
            "get_seo_issues",
            "content",
            "Technical SEO/GEO issues of a website's pages, grouped by issue with severity, page "
            "counts and example addresses (titles, descriptions, canonicals, headings, "
            "structured data, images, links). Pass an issue code for every page with that "
            "issue (paged with offset). The first call may take a minute.",
            IssuesInput,
            _seo_issues,
        ),
        ToolSpec(
            "get_technical_checks",
            "content",
            "Technical SEO checks from the stored scrape (no new requests): error pages (4xx/5xx, "
            "failed, blocked), soft 404s, redirects and redirect chains, duplicate titles, H1 "
            "equal to the title, ?parameter addresses, mixed content (http:// links and "
            "images), broken internal links, robots meta noindex/nofollow, hreflang and missing "
            "return links, and not_indexable: every page Google cannot index with the reason "
            "in Search Console's words (robots.txt read as Google reads it). Summary first; "
            "pass a check name for every finding (paged).",
            TechnicalInput,
            _technical,
        ),
        ToolSpec(
            "get_core_web_vitals",
            "content",
            "Core Web Vitals of the client website's most linked pages, from the latest "
            "PageSpeed run: real-visitor (field) LCP, INP and CLS when Google has them, lab "
            "figures (performance score, LCP, CLS, blocking time, page weight, image savings, "
            "mobile viewport), and Google's good / needs improvement / poor rating per metric.",
            VitalsInput,
            _core_web_vitals,
        ),
        ToolSpec(
            "get_internal_links",
            "content",
            "Internal link audit of a website from its scrape alone: orphan pages (no scraped "
            "page links to them), near-orphans (one link in), pages that link out to nothing, "
            "and the pages with the most internal authority (PageRank over body links, menus "
            "and footers counted apart). No search data needed.",
            LinkAuditInput,
            _link_audit,
        ),
        ToolSpec(
            "get_structured_data",
            "content",
            "Structured data (schema.org) across a website: per type the pages and items, "
            "syntax and the fields most often missing, and pages with none. Pass a type (e.g. "
            "Organization, BreadcrumbList, FAQPage) for its pages with properties, missing "
            "required/recommended fields, sameAs links and logo.",
            SchemaInput,
            _structured_data,
        ),
        ToolSpec(
            "find_similar_pages",
            "content",
            "Pairs of the website's pages whose content is nearly the same (cannibalization "
            "and duplicate candidates), with titles, page types and offerings.",
            SimilarInput,
            _similar_pages,
        ),
        ToolSpec(
            "get_answer_readiness",
            "geo",
            "How ready every page is to be quoted by AI answer engines: eight yes/no checks by "
            "code (direct answer, question headings, snippet allowed, figures, company "
            "named, fresh, content markup, scannable), totals, and pages by topic, folder "
            "or failed check.",
            ReadinessInput,
            _answer_readiness,
        ),
        ToolSpec(
            "get_changes",
            "monitoring",
            "What changed on a website between its last two scrapes: new and removed pages, "
            "title/H1/description rewrites, added and removed text, new numbers (prices, rates).",
            WebsiteInput,
            _changes,
        ),
        ToolSpec(
            "get_theme_map",
            "theming",
            "The project's theme map: themes (topic clusters) across the client and its "
            "competitors, each with its pages per website, pillar page per website, topics, "
            "funnel stages and ownership (client_owned, contested, competitor_led, client_gap, "
            "client_only). Built offline from the scrapes; reuses the latest build.",
            ThemeInput,
            _theme_map,
        ),
        ToolSpec(
            "get_monitoring_alerts",
            "monitoring",
            "The project's latest monitoring check: alerts ranked by severity (competitor pushes "
            "into client themes, new competitor themes, ownership shifts, price changes, removed "
            "pages, rewrites, pillar drift, client SEO regressions such as noindex or lost "
            "structured data, competitors adding rich data or calls to action, client ranking "
            "drops matched with page changes, competitor top-3 gains, lost backlinks and Domain "
            "Rating shifts), what changed on each website, theme drift, and the ranking and link "
            "changes between research and backlink snapshots. Runs a check when none exists.",
            MonitorInput,
            _monitoring,
        ),
        ToolSpec(
            "get_gap_findings",
            "gap",
            "The project's gap findings, highest priority first: themes the client misses or "
            "trails in, missing pillar pages and funnel stages, competitor keywords by the "
            "client's position (complete deficit, probable gap, far behind, page two), "
            "competitor momentum, offerings and competitors not in the project; each with "
            "evidence, "
            "a recommended action and its status (dismissed findings are left out).",
            GapInput,
            _gaps,
        ),
        ToolSpec(
            "get_keyword_rankings",
            "research",
            "Keywords a website ranks for in the latest research snapshot (Semrush pull or "
            "export): position, previous position, volume, CPC, ranking URL, theme and "
            "estimated visits. Filter by theme or position.",
            RankingsInput,
            _rankings,
        ),
        ToolSpec(
            "get_serp_overview",
            "research",
            "Who ranks for a keyword: from the snapshot's search results when the keyword was "
            "pulled, else every website of the project that ranks for it, with position and URL.",
            KeywordInput,
            _serp,
        ),
        ToolSpec(
            "get_keyword_metrics",
            "research",
            "Volume, CPC and competition of a keyword, and keywords of the snapshot that contain "
            "it (related demand), from the latest research snapshot.",
            KeywordInput,
            _keyword_metrics,
        ),
        ToolSpec(
            "get_search_demand",
            "research",
            "Search demand per theme of the project: keywords, monthly volume, and each "
            "website's keywords in the top 10 and estimated visits.",
            NoInput,
            _demand,
        ),
        ToolSpec(
            "get_page_report",
            "research",
            "The client website's page report: per page the keywords it ranks for, monthly "
            "searches, estimated visits, average position, links from other pages' text, "
            "internal PageRank, word count and on-page problems; plus cannibalisation (pages "
            "competing for one keyword), pages stuck at 4-20 with on-page problems, internal "
            "link suggestions, Search Console CTR opportunities, pages with no links from page "
            "text and pages that rank for nothing. Ask one section at a time.",
            PageReportInput,
            _page_report,
        ),
        ToolSpec(
            "get_analytics",
            "research",
            "What happens after the click, from GA4 (real visits, not estimates): totals and "
            "channels, sessions, conversions and revenue per theme and buying stage, top landing "
            "pages, leaky pages (search traffic that does not convert), organic visits or "
            "conversions falling against the period before, forms or calls to action nobody "
            "completes, visits from AI assistants, and pages changed between scrapes. Ask one "
            "section at a time.",
            AnalyticsInput,
            _analytics,
        ),
        ToolSpec(
            "get_competitor_suggestions",
            "research",
            "Competitors the search data reveals (Semrush organic competitors, competitors "
            "exports and the top 10 of pulled keywords): relevance, keywords in common, traffic, "
            "example keywords, and whether each is already a website of the project.",
            NoInput,
            _competitors,
        ),
        ToolSpec(
            "get_backlinks",
            "research",
            "The project's backlink data (Ahrefs pull or export): each website's Domain "
            "Rating, Ahrefs rank and backlink counts, the authority gap against each "
            "competitor, the link intersect (websites linking to competitors and not to the "
            "client, strongest first) and the client's most linked pages; give a website to "
            "list its strongest referring domains too.",
            BacklinksInput,
            _backlinks,
        ),
    )
}


def run_tool(play: Playground, name: str, raw_input: Any) -> tuple[str, bool]:
    """Run a tool on raw input; returns (JSON text, is_error). Never raises for tool errors."""
    spec = TOOLS.get(name)
    if spec is None or spec.handler is None or not spec.built:
        return json.dumps({"error": f"tool {name!r} is not available"}), True
    try:
        args = spec.input_model.model_validate(raw_input if raw_input is not None else {})
    except ValidationError as exc:
        problems = "; ".join(
            f"{'.'.join(str(p) for p in e['loc']) or 'input'}: {e['msg']}" for e in exc.errors()
        )
        return json.dumps({"error": f"invalid input: {problems}"}), True
    try:
        data = spec.handler(play, args)
    except ToolError as exc:
        return json.dumps({"error": str(exc)}), True
    notes = data.pop("notes", []) if isinstance(data.get("notes"), list) else []
    payload: dict[str, Any] = {
        "tool": name,
        "untrusted_website_content": True,
        "data": data,
    }
    if notes:
        payload["notes"] = notes
    return _fit(payload), False


def anthropic_tools(names: Sequence[str]) -> list[dict[str, Any]]:
    """Tool definitions for the Claude API, in a fixed order (keeps the prompt cache stable)."""
    return [
        {
            "name": TOOLS[n].name,
            "description": TOOLS[n].description,
            "input_schema": TOOLS[n].schema(),
            "eager_input_streaming": True,
        }
        for n in sorted(names)
        if n in TOOLS and TOOLS[n].built
    ]
