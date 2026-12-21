"""How ready each page is to be quoted by AI answer engines: eight checks, on every page.

A model can read a few pages; code reads them all. Each check is a yes or no that a person
can verify on the page, so two pages (or two websites) are compared on the same terms. The
checks say how a page is written, not how often it is quoted: that needs a prompt tracker.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Final

from src.modules.content_processor.knowledge.models import Chunk, PageStamp
from src.modules.topical_map.learn import stems

__all__ = ["CHECKS", "PageFacts", "Readiness", "check_page", "facts_of_site"]

CHECKS: Final[dict[str, tuple[str, str]]] = {
    "Direct answer": (
        "The first 100 words state what the subject is or does.",
        "Open with one or two sentences that answer the page's main question.",
    ),
    "Question headings": (
        "At least one heading is worded as a question.",
        "Word two or more headings the way people ask.",
    ),
    "Snippet allowed": (
        "Google may show a snippet of the page: no nosnippet or max-snippet:0 in its robots "
        "or googlebot meta tag. Google uses only pages it can show a snippet of in AI Overviews "
        "and AI Mode. An X-Robots-Tag response header is not checked: the scraper does not "
        "keep response headers.",
        "Remove nosnippet (or max-snippet:0) from the robots meta tag, or limit it with "
        "data-nosnippet on the passages that must not be quoted.",
    ),
    "Facts and figures": (
        "At least three figures in the text.",
        "Add figures with their source: results, sizes, dates, prices.",
    ),
    "Names the company": (
        "The company is named in the first 200 words, so a quote carries its name.",
        "Name the company and product in the opening answer.",
    ),
    "Fresh": (
        "Published or updated in the last 18 months, and the date is on the page.",
        "Review the page and show the date it was updated.",
    ),
    "Content markup": (
        "Structured data says what the page is (article, product, service...).",
        "Add structured data for the kind of page.",
    ),
    "Easy to scan": (
        "A heading at least every 300 words.",
        "Break long sections up with headings, lists or tables.",
    ),
}
"""check -> (what it means, what to do when it fails)"""
FRESH_DAYS: Final = 548
MIN_WORDS: Final = 80
"""Below this a page has too little text to be quoted or scored."""
_ASKS = re.compile(
    r"^(what|how|why|when|which|who|where|is|are|can|does|do|should)\b.{6,}|\?\s*$", re.I
)
_STATES = re.compile(
    r"\b(is|are|means?|refers? to|helps?|enables?|provides?|allows?|lets?|involves?|describes?|"
    r"offers?|gives?|combines?|automates?|connects?)\b",
    re.I,
)
_FIGURE = re.compile(
    r"(?<![\w.])[$€£]?\d[\d,.]*\s?(%|percent|million|billion|x\b|days?|hours?|k\b)?", re.I
)
_NO_SNIPPET: Final = frozenset({"nosnippet", "none", "max-snippet:0"})


def _snippet_blocked(robots_meta: str) -> bool:
    """True when a whole directive forbids text snippets (not `max-image-preview:none`)."""
    parts = (re.sub(r"\s*:\s*", ":", p.strip().lower()) for p in robots_meta.split(","))
    return any(p in _NO_SNIPPET for p in parts)


_YEAR = re.compile(r"^(19|20)\d\d$")
_PLAIN_TYPES: Final = frozenset(
    {
        "BreadcrumbList",
        "ListItem",
        "WebSite",
        "WebPage",
        "Organization",
        "SearchAction",
        "ImageObject",
    }
)
_SENTENCE = re.compile(r"(?<=[.!?])\s+")


@dataclass
class PageFacts:
    """What the checks need, from a scraped page or a live read."""

    url: str
    title: str = ""
    h1: str = ""
    text: str = ""
    words: int = 0
    headings: Sequence[str] = ()
    schema_types: Sequence[str] = ()
    questions_marked_up: int = 0
    robots_meta: str = ""
    """The page's robots and googlebot meta tags (nosnippet keeps it out of AI answers)."""
    updated: datetime | None = None
    updated_known: bool = True
    """False when the source cannot say (a live read): the check is then left out."""


@dataclass
class Readiness:
    """One page's result."""

    url: str
    title: str
    words: int
    passed: dict[str, bool | None] = field(default_factory=dict)
    opening: str = ""

    @property
    def score(self) -> float:
        """Out of 5, over the checks that could be made."""
        known = [v for v in self.passed.values() if v is not None]
        return round(5 * sum(known) / len(known), 1) if known else 0.0


def _first_words(text: str, count: int) -> str:
    return " ".join(text.split()[:count])


def check_page(page: PageFacts, names: Sequence[str], now: datetime | None = None) -> Readiness:
    """The eight checks of one page. `names`: the company's and its products' names."""
    moment = now or datetime.now(UTC)
    subject = set(stems(f"{page.h1 or page.title}"))
    opening = _first_words(page.text, 100)
    answer = next(
        (
            s
            for s in _SENTENCE.split(opening)
            if 7 <= len(s.split()) <= 50 and _STATES.search(s) and subject & set(stems(s))
        ),
        "",
    )
    found = [(m.group(0).strip().rstrip(".,"), m.group(1)) for m in _FIGURE.finditer(page.text)]
    # a year or a lone digit says little; a unit, a currency or a longer number is a fact
    figures = [v for v, unit in found if not _YEAR.match(v) and (unit or len(v) > 1)]
    start = _first_words(page.text, 200).casefold()
    updated = page.updated
    fresh: bool | None = None
    if page.updated_known:
        fresh = updated is not None and (moment - updated).days <= FRESH_DAYS
    return Readiness(
        url=page.url,
        title=page.h1 or page.title,
        words=page.words,
        passed={
            "Direct answer": bool(answer),
            "Question headings": any(_ASKS.search(h.strip()) for h in page.headings),
            "Snippet allowed": not _snippet_blocked(page.robots_meta),
            "Facts and figures": len(figures) >= 3,
            "Names the company": any(
                re.search(rf"\b{re.escape(n.casefold())}\b", start) for n in names if n
            ),
            "Fresh": fresh,
            "Content markup": any(t not in _PLAIN_TYPES for t in page.schema_types),
            "Easy to scan": len(page.headings) >= 2 and page.words / len(page.headings) <= 300,
        },
        opening=answer or _first_words(page.text, 30),
    )


def facts_of_site(stamps: Iterable[PageStamp], chunks: Iterable[Chunk]) -> Iterator[PageFacts]:
    """Every searchable web page of a scrape (files, copies and hidden pages are left out)."""
    texts: dict[str, list[str]] = {}
    for chunk in chunks:
        texts.setdefault(chunk.page_key, []).append(chunk.text)
    seen: set[str] = set()
    for s in stamps:
        if s.is_asset or not s.knowledge_eligible or s.page_format != "html" or s.url in seen:
            continue
        if "noindex" in (s.robots_meta or "").casefold():
            continue  # search engines, and the assistants built on them, do not read it
        text = "\n".join(texts.get(s.page_key, []))
        words = len(text.split())
        if words < MIN_WORDS:
            continue
        seen.add(s.url)
        yield PageFacts(
            url=s.url,
            title=s.title or "",
            h1=s.h1 or "",
            text=text,
            words=words,
            headings=s.headings,
            schema_types=s.schema_org.types,
            questions_marked_up=len(s.schema_org.faq_questions),
            robots_meta=s.robots_meta or "",
            updated=s.modified_at or s.published_at,
        )
