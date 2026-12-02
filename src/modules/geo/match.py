"""Step 2 (RFC 0008): each prompt matched to the client's own pages and rankings.

For every prompt, the client's knowledge base is searched (the same retriever as the
analyst's search: meaning plus keywords, the reranker's relevance check, dates). The
best page is the one whose passage answers it best; whether that passage sits in the
first 30% of the page is noted (44% of ChatGPT's citations come from there).

The prompt's searches are the client's Semrush keywords and Search Console queries that
share most of its words; their positions say whether the client ranks for what the
engines search when they answer (C-SEO Bench: ranking in the retrieved results matters
more than rewriting). The best page's own figures come from the page report (keywords,
links, health), GA4 (conversions, AI-assistant visits) and the theme map (buying stage).
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any, Final

from pydantic import Field

from src.core.schemas import StrictModel
from src.modules.geo.classify import domain_matches
from src.modules.geo.models import GeoSetup

__all__ = [
    "EARLY_SHARE",
    "PageFacts",
    "PageMatch",
    "PromptMatch",
    "QueryRank",
    "SiteContext",
    "content_words",
    "match_prompts",
    "query_overlap",
]

EARLY_SHARE: Final = 0.3
MIN_VECTOR_SCORE: Final = 0.5
MIN_QUERY_OVERLAP: Final = 0.6
_STOP: Final = frozenset(
    [
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "best",
        "by",
        "can",
        "do",
        "does",
        "for",
        "from",
        "get",
        "go",
        "good",
        "how",
        "i",
        "if",
        "in",
        "is",
        "it",
        "its",
        "me",
        "my",
        "of",
        "on",
        "or",
        "should",
        "that",
        "the",
        "their",
        "them",
        "there",
        "these",
        "they",
        "this",
        "to",
        "top",
        "vs",
        "was",
        "what",
        "when",
        "where",
        "which",
        "who",
        "why",
        "will",
        "with",
        "you",
        "your",
        "hong",
        "kong",
    ]
)  # place names of the market are removed by the setup's market words too
_WORD = re.compile(r"[^\W_]+", re.UNICODE)


def content_words(text: str, extra_stop: Iterable[str] = ()) -> frozenset[str]:
    """Lower-case content words (stop words and the market's name removed; plurals folded)."""
    stop = _STOP | {w.lower() for w in extra_stop}
    out = set()
    for w in _WORD.findall(text.lower()):
        if w in stop or len(w) < 2:
            continue
        out.add(w[:-1] if len(w) > 4 and w.endswith("s") and not w.endswith("ss") else w)
    return frozenset(out)


def query_overlap(query: frozenset[str], prompt: frozenset[str]) -> float:
    """Share of the query's content words found in the prompt (a query is shorter).

    0 unless the two share at least two content words (all of a one-word query): one
    generic word ('insurance') never makes a search part of a prompt.
    """
    if not query:
        return 0.0
    shared = len(query & prompt)
    if shared < min(2, len(query)):
        return 0.0
    return shared / len(query)


class QueryRank(StrictModel):
    """A search behind the prompt, and where the client ranks for it."""

    query: str
    source: str = Field(description="semrush or search_console")
    demand: int = Field(default=0, description="Monthly volume (Semrush) or impressions (GSC)")
    position: float | None = None
    url: str | None = None
    overlap: float = 0.0


class PageFacts(StrictModel):
    """What the app knows about the matched page."""

    title: str = ""
    indexable: bool = True
    canonical_elsewhere: str = ""
    noindex: bool = False
    words: int | None = None
    funnel_stage: str = ""
    keywords: int | None = None
    best_position: int | None = None
    inbound_links: int | None = None
    flags: list[str] = Field(default_factory=list)
    ga_conversions: float | None = None
    ga_ai_sessions: int | None = None
    gsc_clicks: int | None = None
    gsc_impressions: int | None = None


class PageMatch(StrictModel):
    """A client page whose passage answers the prompt."""

    url: str
    score: float
    relevance: float | None = None
    passage: str = ""
    headings: list[str] = Field(default_factory=list)
    passage_order: int | None = None
    page_chunks: int | None = None
    early: bool | None = Field(default=None, description="The passage is in the first 30%")


class PromptMatch(StrictModel):
    """One prompt read against the client's site and rankings."""

    prompt: str
    topic: str = ""
    answered: bool = False
    best: PageMatch | None = None
    others: list[PageMatch] = Field(default_factory=list)
    facts: PageFacts | None = None
    queries: list[QueryRank] = Field(default_factory=list)
    best_position: float | None = Field(
        default=None, description="The client's best position over the prompt's searches"
    )
    ranking_page_matches: bool | None = Field(
        default=None, description="The page that ranks for those searches is the matched page"
    )
    demand: int = 0
    note: str = ""


@dataclass
class SiteContext:
    """The project's data the matching reads (each part optional)."""

    search: Any = None
    """callable(query) -> list of (url, passage, headings, order, page_chunks, relevance, score)"""
    keywords: list[tuple[str, int, int, str]] = field(default_factory=list)
    """Client Semrush rows: (keyword, volume, position, url)."""
    gsc: list[tuple[str, str, int, float]] = field(default_factory=list)
    """Client Search Console query-page pairs: (query, page, impressions, position)."""
    pages: dict[str, PageFacts] = field(default_factory=dict)
    """join key -> facts."""
    market_words: frozenset[str] = frozenset()


def _key(url: str) -> str:
    from src.modules.content_processor.analysis.semantic_report import join_key

    return join_key(url)


def _queries(prompt_words: frozenset[str], ctx: SiteContext) -> list[QueryRank]:
    out: list[QueryRank] = []
    for keyword, volume, position, url in ctx.keywords:
        overlap = query_overlap(content_words(keyword, ctx.market_words), prompt_words)
        if overlap >= MIN_QUERY_OVERLAP:
            out.append(
                QueryRank(
                    query=keyword,
                    source="semrush",
                    demand=volume,
                    position=position,
                    url=url,
                    overlap=round(overlap, 2),
                )
            )
    best_gsc: dict[str, QueryRank] = {}
    for query, page, impressions, gsc_position in ctx.gsc:
        overlap = query_overlap(content_words(query, ctx.market_words), prompt_words)
        if overlap < MIN_QUERY_OVERLAP:
            continue
        seen = best_gsc.get(query)
        if seen is None or (seen.position or 999) > gsc_position:
            best_gsc[query] = QueryRank(
                query=query,
                source="search_console",
                demand=impressions,
                position=round(gsc_position, 1),
                url=page,
                overlap=round(overlap, 2),
            )
    out += best_gsc.values()
    return sorted(out, key=lambda q: (-q.overlap, -q.demand))[:12]


def match_prompts(
    prompts: Sequence[tuple[str, str]], setup: GeoSetup, ctx: SiteContext
) -> dict[str, PromptMatch]:
    """`prompts` as (prompt, topic); the match of each, keyed by the prompt text."""
    out: dict[str, PromptMatch] = {}
    for prompt, topic in prompts:
        if prompt in out:
            continue
        words = content_words(prompt, ctx.market_words)
        found: list[PageMatch] = []
        note = ""
        if ctx.search is None:
            note = "the client has no searchable scrape: the page match is missing"
        else:
            by_url: dict[str, PageMatch] = {}
            for url, passage, headings, order, chunks, relevance, score in ctx.search(prompt):
                if not domain_matches(_host(url), setup.owned_domains):
                    continue
                if relevance is None and score < MIN_VECTOR_SCORE:
                    continue
                if url in by_url:
                    continue
                early = (
                    None if order is None or not chunks else order < max(1.0, EARLY_SHARE * chunks)
                )
                by_url[url] = PageMatch(
                    url=url,
                    score=round(score, 3),
                    relevance=None if relevance is None else round(relevance, 3),
                    passage=passage[:600],
                    headings=list(headings)[:6],
                    passage_order=order,
                    page_chunks=chunks,
                    early=early,
                )
            found = list(by_url.values())
        best = found[0] if found else None
        queries = _queries(words, ctx)
        ranked = [q for q in queries if q.position is not None]
        best_q = min(ranked, key=lambda q: q.position or 999.0) if ranked else None
        facts = ctx.pages.get(_key(best.url)) if best else None
        out[prompt] = PromptMatch(
            prompt=prompt,
            topic=topic,
            answered=best is not None,
            best=best,
            others=found[1:3],
            facts=facts,
            queries=queries,
            best_position=best_q.position if best_q else None,
            ranking_page_matches=(
                None
                if best_q is None or best is None or not best_q.url
                else _key(best_q.url) == _key(best.url)
            ),
            demand=sum(q.demand for q in queries),
            note=note,
        )
    return out


def _host(url: str) -> str:
    from urllib.parse import urlsplit

    return (urlsplit(url).hostname or "").lower().removeprefix("www.")
