"""Which pages the client and each competitor have on every sub-theme, and what is missing.

The logic is one-sided on purpose:

- The **client's** page list is complete (sitemap, scrape and Google rankings together), so
  "the client has no page" can be said.
- A **competitor's** page counts only when a source names its address: a page list (pages
  that rank in Google) or a ranking in the keyword lists. Such a page certainly exists, so
  "the competitor has a page" can be said without scraping the competitor's website. The
  opposite ("the competitor has none") is never claimed.
"""

from __future__ import annotations

import hashlib
import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Final, Literal
from urllib.parse import urlsplit

from src.modules.content_processor.analysis.semantic_report import join_key
from src.modules.content_processor.knowledge.numeric import np
from src.modules.topical_map.claude import ClaudeError, JsonClaude
from src.modules.topical_map.collect import Collected, path_words
from src.modules.topical_map.learn import Embed, stems, text_vectors
from src.modules.topical_map.models import (
    Confidence,
    CoverageRow,
    Keyword,
    PlannedPage,
    SitePage,
    ThemeList,
)
from src.modules.topical_map.organise import DATA_RULE, SELLS, PageGroup

__all__ = [
    "Subtheme",
    "coverage_rows",
    "nearest_pages",
    "page_kind",
    "page_confidence",
    "site_pages",
    "subthemes",
]

BATCH: Final = 150
WORKERS: Final = 4
COMPANY: Final = 901
OTHER: Final = 902
BY_WORDING: Final = 0.35
SELLING: Final = 0.34
"""Share of a sub-theme's pages that sell: from here on, articles alone are a gap."""
OVERLAP: Final = 0.6
RANKING: Final = 0.25
"""Share of a sub-theme's searches on page one that counts as covered."""
_COMPANY = re.compile(
    r"/(news(room)?|press[^/]*|events?|careers?|company|about[^/]*|legal[^/]*|login|contact[^/]*"
    r"|partners?|partner-[^/]*|investors?|privacy[^/]*|terms[^/]*|request-demo|demo-now"
    r"|community|executive-summits|licences?)(/|$)",
    re.I,
)
_HELP = re.compile(r"(support|help|docs|community|learning|login)\.", re.I)
_ARTICLE = re.compile(
    r"/(blogs?|articles?|insights?[^/]*|resources?|glossary|info-guides?|guides?|learn|learning"
    r"|knowledge[^/]*|webcasts?|webinars?|podcasts?|bulletins?|research-reports?|white-?papers?"
    r"|case-stud(y|ies)|customers?|success-stories|e?books?|videos?|downloads?"
    r"|t5)(/|$)",
    re.I,
)

_FORM: Final = frozenset(
    ("meaning", "definition", "what", "guide", "software", "platform", "system", "tool", "solution")
)
"""Words that say what kind of page it is, not what it is about."""
Subtheme = tuple[str, str]
"""(theme id, sub-theme name)"""


def subthemes(pages: Iterable[PlannedPage | PageGroup]) -> list[Subtheme]:
    """Every sub-theme of the plan, in the plan's theme order."""
    found = {(p.theme_id, p.subtheme) for p in pages}
    return sorted(found, key=lambda s: (int(s[0][1:]), s[1]))


def page_kind(url: str) -> Literal["main", "article", "company"]:
    """Whether an address sells or explains the offer, is an article, or is about the company."""
    parts = urlsplit(url)
    path = parts.path
    if _HELP.match(parts.hostname or ""):
        return "company"
    return "company" if _COMPANY.search(path) else "article" if _ARTICLE.search(path) else "main"


def _gather(found: Collected, keywords: Iterable[Keyword]) -> list[SitePage]:
    """Every known address: the client's from all sources, the competitors' as proven."""
    out: dict[str, SitePage] = {}
    for page in found.pages.values():
        if page.listing or (page.canonical_key in found.pages and page.canonical_key != page.key):
            continue  # tag pages, and addresses that only point to another page
        out[page.key] = SitePage(
            website="client",
            url=page.url,
            title=page.h1 or page.title,
            kind=page_kind(page.url),
            sources=list(page.sources),
        )
    for domain in found.competitors:
        export = found.site_lists.get(domain)
        for row in export.rows if export is not None else []:
            out[f"{domain}|{join_key(row.url)}"] = SitePage(
                website=domain,
                url=row.url,
                title=row.title,
                kind=page_kind(row.url),
                keywords=row.clicks or 0,
                sources=["page list"],
            )
    for word in keywords:
        for domain, (_position, url) in word.positions.items():
            if domain not in found.competitors or not url:
                continue
            key = f"{domain}|{join_key(url)}"
            page_ = out.get(key)
            if page_ is None:
                page_ = out[key] = SitePage(
                    website=domain,
                    url=url,
                    kind=page_kind(url),
                )
            if "ranks in Google" not in page_.sources:
                page_.sources.append("ranks in Google")
            if "page list" not in page_.sources:
                page_.keywords += 1
    for page_ in out.values():
        if not urlsplit(page_.url).path.strip("/"):
            page_.kind = "company"
    return list(out.values())


_SCHEMA: Final[dict[str, Any]] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["pages"],
    "properties": {
        "pages": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["n", "s"],
                "properties": {"n": {"type": "integer"}, "s": {"type": "integer"}},
            },
        }
    },
}


def _line(page: SitePage) -> str:
    path = urlsplit(page.url).path.strip("/")
    return f"{page.title[:110]} | {path[-110:]}"


def site_pages(
    found: Collected,
    keywords: Iterable[Keyword],
    subs: Sequence[Subtheme],
    themes: ThemeList,
    business: str,
    claude: JsonClaude | None,
    model: str,
    embed: Embed | None,
    cache: dict[str, dict[str, int]],
    notes: list[str],
) -> list[SitePage]:
    """Every address with its theme and sub-theme. `cache` keeps Claude's answers."""
    pages = _gather(found, keywords)
    names = {t.theme_id: t.name for t in themes.themes}
    listing = "\n".join(f"{i}. {names.get(t, '')}: {s}" for i, (t, s) in enumerate(subs, start=1))
    todo = [p for p in pages if p.kind != "company"]
    stamp = hashlib.sha256(listing.encode()).hexdigest()[:16]
    for old in [k for k in cache if k != stamp]:
        del cache[old]
    labels = cache.setdefault(stamp, {})
    if claude is not None and subs:
        new = [p for p in todo if p.url not in labels]
        batches = [new[i : i + BATCH] for i in range(0, len(new), BATCH)]
        failed: list[str] = []

        def one(batch: list[SitePage]) -> None:
            rows = "\n".join(f"{i}. {_line(p)}" for i, p in enumerate(batch))
            try:
                data = claude.ask(
                    model,
                    "You sort website pages into a company's subjects. "
                    f"{DATA_RULE}\n\n<business>\n{business}\n</business>\n"
                    f"<subjects>\n{listing}\n{COMPANY}. The company itself: news, events, jobs, "
                    f"legal, awards\n{OTHER}. Another subject that none of these covers\n"
                    "</subjects>",
                    f"<pages note='title | address'>\n{rows}\n</pages>\n\nGive every page (n) the "
                    "number of the one subject (s) it is mainly about. A page that only mentions "
                    f"a subject does not belong to it: use {OTHER}.",
                    _SCHEMA,
                    effort="low",
                )
            except ClaudeError as exc:
                failed.append(str(exc))
                return
            for item in data["pages"]:
                n, s = int(item["n"]), int(item["s"])
                if 0 <= n < len(batch) and (1 <= s <= len(subs) or s in (COMPANY, OTHER)):
                    labels[batch[n].url] = s

        with ThreadPoolExecutor(max_workers=WORKERS) as pool:
            list(pool.map(one, batches))
        if failed:
            notes.append(
                f"{len(failed)} of {len(batches)} batches of website pages were sorted by wording "
                f"only ({failed[0]})"
            )
    _by_wording([p for p in todo if p.url not in labels], subs, names, embed, labels, claude)
    for p in todo:
        s = labels.get(p.url, OTHER)
        if s == COMPANY:
            p.kind = "company"
        elif 1 <= s <= len(subs):
            p.theme_id, p.subtheme = subs[s - 1]
    return pages


def _by_wording(
    pages: list[SitePage],
    subs: Sequence[Subtheme],
    names: Mapping[str, str],
    embed: Embed | None,
    labels: dict[str, int],
    claude: JsonClaude | None,
) -> None:
    if not pages or not subs:
        return
    texts = [f"{names.get(t, '')} {s}" for t, s in subs]
    vectors = text_vectors([*texts, *(f"{p.title} {path_words(p.url)}" for p in pages)], embed)
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    vectors = vectors / np.where(norms == 0, 1, norms)
    scores = vectors[len(texts) :] @ vectors[: len(texts)].T
    for p, row in zip(pages, scores, strict=True):
        best = int(row.argmax())
        if row[best] >= BY_WORDING:
            # kept only when Claude is off for good: a failed batch is asked again next time
            p.theme_id, p.subtheme = subs[best]
            if claude is None:
                labels[p.url] = best + 1


def page_confidence(pages: Sequence[SitePage], out: Confidence) -> None:
    """How much of the client's own subject pages the themes hold, and what is left over."""
    mine = [p for p in pages if p.website == "client" and p.kind != "company"]
    if not mine:
        return
    out.pages_placed = round(sum(bool(p.theme_id) for p in mine) / len(mine), 3)
    words = Counter(
        " ".join(pair)
        for p in mine
        if not p.theme_id
        for pair in {tuple(x) for x in zip(*[stems(p.title)[i:] for i in range(2)], strict=False)}
    )
    out.leftovers = [f"{w} ({n} pages)" for w, n in words.most_common(12) if n >= 4]


def coverage_rows(
    pages: Sequence[SitePage],
    planned: Sequence[PlannedPage],
    themes: ThemeList,
    competitors: Mapping[str, str],
    embed: Embed | None,
) -> list[CoverageRow]:
    """One row per sub-theme with its status, the reason and the evidence."""
    held: dict[Subtheme, list[SitePage]] = defaultdict(list)
    for p in pages:
        if p.theme_id and p.kind != "company":
            held[p.theme_id, p.subtheme].append(p)
    plans: dict[Subtheme, list[PlannedPage]] = defaultdict(list)
    for q in planned:
        plans[q.theme_id, q.subtheme].append(q)
    theme = {t.theme_id: t for t in themes.themes}
    out: list[CoverageRow] = []
    for key in subthemes(planned):
        here, plan = held[key], plans[key]
        mine = [p for p in here if p.website == "client"]
        rivals: dict[str, tuple[int, int]] = {}
        proof: dict[str, str] = {}
        for domain, name in competitors.items():
            theirs = [p for p in here if p.website == domain]
            if theirs:
                main = [p for p in theirs if p.kind == "main"]
                rivals[name] = (len(main), len(theirs) - len(main))
                proof[name] = max(theirs, key=lambda p: (p.kind == "main", p.keywords)).url
        row = CoverageRow(
            suite=theme[key[0]].suite,
            theme_id=key[0],
            theme=theme[key[0]].name,
            subtheme=key[1],
            client_main=sum(p.kind == "main" for p in mine),
            client_articles=sum(p.kind == "article" for p in mine),
            rivals=rivals,
            proof=proof,
            client_top10=sum(q.client_top10 for q in plan),
            rivals_top10=max(
                (sum(q.rivals_top.get(n, 0) for q in plan) for n in rivals), default=0
            ),
            demand=sum(q.demand for q in plan),
            selling=SELLING * len(plan) <= sum(q.page_type in SELLS for q in plan),
            searches=sum(1 + len(q.also_targets) for q in plan),
        )
        _judge(row)
        out.append(row)
    _closest(out, plans, [p for p in pages if p.website == "client"], embed)
    return out


def nearest_pages(
    planned: Sequence[PlannedPage], pages: Sequence[SitePage], embed: Embed | None
) -> None:
    """For every page to build: the client's nearest page, and whether a competitor has one.

    A selling page is missing when a competitor has a selling page and the client has at most
    an article. Any other page is missing when a competitor has one and nothing of the client
    ranks or uses the same words.
    """
    todo = [p for p in planned if p.action == "Build"]
    mine = [p for p in pages if p.website == "client" and p.theme_id]
    if not todo or not mine:
        return
    texts = [f"{p.name} {p.primary_keyword}" for p in todo]
    vectors = text_vectors([*texts, *(f"{p.title} {path_words(p.url)}" for p in mine)], embed)
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    vectors = vectors / np.where(norms == 0, 1, norms)
    scores = vectors[: len(texts)] @ vectors[len(texts) :].T
    used = [set(stems(f"{q.title} {path_words(q.url)}")) for q in mine]
    for p, row in zip(todo, scores, strict=True):
        sells = p.page_type in SELLS
        words = set(stems(p.name)) - _FORM
        # any client page about exactly this, else the nearest one of the theme
        same = [
            i for i, q in enumerate(mine) if words <= used[i] and (q.kind == "main" or not sells)
        ]
        near = same or [i for i, q in enumerate(mine) if q.theme_id == p.theme_id]
        if not near:
            continue
        found = mine[max(near, key=lambda i: float(row[i]))]
        p.closest, p.closest_kind = found.url, found.kind
        if same and row[mine.index(found)] >= OVERLAP:
            p.overlap = True
            p.notes.insert(0, f"check first: {found.url} may already cover this")
        place = p.competitor_position or 99
        proof = page_kind(p.competitor_url) if p.competitor_url and place <= 20 else "company"
        if same or proof == "company" or (p.client_position or 99) <= 10:
            continue
        p.missing = proof == "main" if sells else p.client_position is None


def _judge(row: CoverageRow) -> None:
    mains = {n: m for n, (m, _a) in row.rivals.items() if m}
    total = sum(m + a for m, a in row.rivals.values())
    who = ", ".join(f"{n} {m} main + {a} articles" for n, (m, a) in row.rivals.items())
    client = f"client {row.client_main} main + {row.client_articles} articles"
    if not row.client_main and not row.client_articles:
        row.status = "Missing" if total else "No pages"
        row.why = f"The client has no page on this; {who}" if total else "Nobody has a page on this"
    elif not row.rivals:
        row.status, row.why = "Only the client", f"{client}; no competitor page was found"
        if row.client_top10 < RANKING * row.searches:
            row.status = "Ranks poorly"
            row.why += f", but only {row.client_top10} of {row.searches} searches are on page one"
    elif mains and not row.client_main and row.selling:
        row.status = "Articles only"
        row.why = f"The client only has articles, competitors have selling pages: {who}"
    elif row.rivals_top10 > max(3, 2 * row.client_top10):
        row.status = "Competitors stronger"
        row.why = (
            f"{client}, but on page one of Google for {row.client_top10} searches against "
            f"{row.rivals_top10} for the best competitor"
        )
    elif row.client_top10 < RANKING * row.searches:
        row.status = "Ranks poorly"
        row.why = (
            f"{client}, but only {row.client_top10} of {row.searches} searches are on page one "
            "of Google"
        )
    else:
        row.status, row.why = "Covered", f"{client}; {who}"
    if row.status in ("Missing", "Articles only", "Competitors stronger"):
        several = len(row.rivals) >= 2 or total >= 3
        row.confidence = "High" if several else "Medium"
    elif row.status in ("Only the client", "No pages"):
        row.confidence = "Medium"  # a competitor page nobody lists may exist
    else:
        row.confidence = "High"


def _closest(
    rows: Sequence[CoverageRow],
    plans: Mapping[Subtheme, Sequence[PlannedPage]],
    mine: Sequence[SitePage],
    embed: Embed | None,
) -> None:
    """Second look at every gap: the client page nearest to it, so a person can check."""
    gaps = [r for r in rows if r.status in ("Missing", "Articles only")]
    if not gaps or not mine:
        return
    texts = [
        " ".join([r.subtheme, *(q.primary_keyword for q in plans[r.theme_id, r.subtheme][:3])])
        for r in gaps
    ]
    names = [f"{p.title} {path_words(p.url)}" for p in mine]
    vectors = text_vectors([*texts, *names], embed)
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    vectors = vectors / np.where(norms == 0, 1, norms)
    scores = vectors[: len(texts)] @ vectors[len(texts) :].T
    for r, row in zip(gaps, scores, strict=True):
        wanted = set(stems(r.subtheme))
        best = int(row.argmax())
        r.closest = mine[best].url
        if r.status == "Missing" and wanted and wanted <= set(stems(names[best])):
            r.confidence = "Low"
            r.why += "; check the closest client page, which uses the same words"
