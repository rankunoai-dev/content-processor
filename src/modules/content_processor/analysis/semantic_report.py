"""The semantic similarity workbook: sheets, plain-language method, and a JSON sidecar.

The sidecar (`semantic_tables`, written as JSON next to the workbook) lets the Downloads
module offer the same tables as Excel, CSV or Word without running the analysis again.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from src.modules.content_processor.analysis.semantic import (
    SemanticPage,
    SemanticPair,
    SemanticResult,
    jaccard,
    overlap_reading,
    words_of,
)
from src.modules.content_processor.export.tabular import Cell, Table, expand_split_column

__all__ = [
    "ALL_PAGES_COMMENTS",
    "DUPLICATION_GROUPS_COMMENTS",
    "DUPLICATION_PAGES_COMMENTS",
    "METHOD_ROWS",
    "PageSeo",
    "SIMILAR_CONTENT_COMMENTS",
    "SeoContext",
    "add_header_comments",
    "join_key",
    "pair_seo",
    "read_tables",
    "semantic_tables",
    "write_tables",
]


def join_key(url: str) -> str:
    """The page key every module joins on (the same rule as `research.links.page_key`).

    Host without www, path without trailing slash, no query or anchor.
    """
    parts = urlsplit(url.strip())
    host = (parts.hostname or "").casefold().removeprefix("www.")
    return f"{host}{parts.path.rstrip('/') or '/'}"


@dataclass(frozen=True)
class PageSeo:
    """One page's search, analytics and link figures (None: not known)."""

    keywords: int | None = None
    best_position: int | None = None
    visits: float | None = None
    gsc_clicks: int | None = None
    gsc_impressions: int | None = None
    ga_conversions: float | None = None
    ga_sessions: int | None = None
    inbound_links: int | None = None
    pagerank: float | None = None


@dataclass(frozen=True)
class SeoContext:
    """What the project knows per page beyond its text, keyed by `join_key`."""

    pages: Mapping[str, PageSeo] = field(default_factory=dict)
    funnel: Mapping[str, str] = field(default_factory=dict)
    source: str = ""
    """Where the figures come from, in plain words ('' when there are none)."""

    def page(self, url: str) -> PageSeo | None:
        """The figures of one page, or None."""
        return self.pages.get(join_key(url))

    def stage(self, url: str) -> str:
        """The page's buying stage from the theme map ('' when unknown)."""
        stage = self.funnel.get(join_key(url), "")
        return "" if stage == "unknown" else stage


_BRAND_TAIL = re.compile(r"\s+[|–—-]\s+[^|–—-]{2,40}$")
_SURVIVOR_ORDER: tuple[tuple[str, str], ...] = (
    ("ga_conversions", "GA4 conversions"),
    ("gsc_clicks", "Search Console clicks"),
    ("visits", "estimated search visits"),
    ("keywords", "ranking keywords"),
    ("inbound_links", "internal links in page text"),
    ("pagerank", "internal PageRank"),
)


_ERROR_PAGE = re.compile(r"\b(?:error|404|page not found|not found|unavailable)\b", re.I)


def _broken(page: SemanticPage) -> bool:
    """An error or placeholder page: its 'duplicates' are a template, not content."""
    return (
        page.placeholder
        or bool(_ERROR_PAGE.search(page.title or ""))
        or bool(_ERROR_PAGE.search(page.h1 or ""))
        or "/error" in urlsplit(page.url).path.lower()
    )


def _same(a: str, b: str) -> bool:
    return a.rstrip("/").lower() == b.rstrip("/").lower()


def _plain(text: str) -> str:
    """Accents removed ('ŌURA' reads 'OURA')."""
    folded = unicodedata.normalize("NFKD", text or "")
    return "".join(c for c in folded if not unicodedata.combining(c))


def _title_words(title: str) -> frozenset[str]:
    return frozenset(words_of(_plain(_BRAND_TAIL.sub("", title or ""))))


def _letters(text: str) -> str:
    """The whole title as letters and digits only (brand suffix kept)."""
    return "".join(c for c in _plain(text).lower() if c.isalnum())


def _compact(title: str) -> str:
    """Letters and digits only, lower case: 'C O R R E C T I O N' equals 'CORRECTION'."""
    return re.sub(r"[^0-9a-z]", "", _plain(_BRAND_TAIL.sub("", title or "")).lower())


def _noindex(page: SemanticPage) -> bool:
    return "noindex" in page.robots_meta.lower()


def canonical_status(a: SemanticPage, b: SemanticPage) -> str:
    """Whether the pair is already consolidated by canonicals, or competing."""
    if a.canonical and _same(a.canonical, b.url):
        return "Canonicalised: A → B (already consolidated)"
    if b.canonical and _same(b.canonical, a.url):
        return "Canonicalised: B → A (already consolidated)"
    if a.canonical and b.canonical and _same(a.canonical, b.canonical):
        return f"Both point to {a.canonical}"

    def side(p: SemanticPage) -> str:
        if not p.canonical:
            return "no canonical"
        return "self-canonical" if _same(p.canonical, p.url) else f"canonical to {p.canonical}"

    sa, sb = side(a), side(b)
    if sa == sb == "self-canonical":
        return "Competing: both self-canonical"
    return f"Competing: A {sa}, B {sb}"


def _indexable(a: SemanticPage, b: SemanticPage) -> str:
    na, nb = _noindex(a), _noindex(b)
    if na and nb:
        return "both noindex"
    if na:
        return "A noindex"
    if nb:
        return "B noindex"
    return "both indexable"


# an address spelled letter by letter ("c-o-r-r-e-c-t-i-o-n"), or an HTML entity left in a
# slug ("collaboration-with-and-x14c-ura" for "ŌURA", "-amp-" for "&")
_MANGLED = re.compile(
    r"(?:^|[/-])(?:[a-z0-9]-){3,}[a-z0-9](?=$|[/-])|-and-x[0-9a-f]{2,5}-|-amp-|&#|&amp;",
    re.IGNORECASE,
)
_REISSUE = re.compile(r"^(correction|corrected|clarification|update|updated|revised|reissued)")


def _mangled(url: str) -> bool:
    """An address spelled letter by letter, with an HTML entity left in it, or escaped."""
    path = urlsplit(url).path
    return bool(_MANGLED.search(path)) or "%" in path


def _reissue(a: SemanticPage, b: SemanticPage) -> bool:
    """One page re-issues the other: exactly one of them is a correction or update."""
    marked = [
        bool(_REISSUE.match(_compact(p.title)) or _REISSUE.match(_compact(p.h1))) for p in (a, b)
    ]
    return marked.count(True) == 1


def _same_target(a: SemanticPage, b: SemanticPage) -> tuple[bool, float]:
    """(both target the same title or H1, title overlap)."""
    title_overlap = round(jaccard(_title_words(a.title), _title_words(b.title)), 2)
    same_title = bool(_compact(a.title)) and (
        _compact(a.title) == _compact(b.title) or _letters(a.title) == _letters(b.title)
    )
    same_h1 = bool(_compact(a.h1)) and _compact(a.h1) == _compact(b.h1)
    if same_title:
        title_overlap = 1.0
    # A shared H1 alone ('How to use eSignature' on every form page) is a template, not a
    # shared target: it counts only when the titles largely agree too.
    return same_title or title_overlap >= 0.8 or (same_h1 and title_overlap >= 0.5), title_overlap


def _rank(page: SemanticPage, seo: SeoContext | None) -> tuple[object, ...]:
    """Survivor order over a whole group (higher first).

    Search figures, open to search, self-canonical, a clean address, more own content, the
    shorter address.
    """
    figures: tuple[float, ...] = ()
    if seo is not None:
        found = seo.page(page.url)
        figures = tuple(
            float(getattr(found, attr) or 0) if found is not None else 0.0
            for attr, _name in _SURVIVOR_ORDER
        )
    return (
        figures,
        not _noindex(page),
        page.canonical is None or _same(page.canonical, page.url),
        not _mangled(page.url),
        page.own_words,
        -len(urlsplit(page.url).path),
        page.url,
    )


def survivor_groups(
    pairs: Sequence[SemanticPair], by_url: dict[str, SemanticPage], seo: SeoContext | None
) -> dict[str, SemanticPage]:
    """Page URL -> the survivor of its group of copies.

    A group joins Identical or Copy pairs that share a target or re-issue one release, so a
    group of three copies never gets three different answers.
    """
    parent: dict[str, str] = {}

    def find(x: str) -> str:
        while parent.setdefault(x, x) != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for pair in pairs:
        a, b = by_url[pair.a], by_url[pair.b]
        if pair.tier not in ("Identical", "Copy") or _broken(a) or _broken(b):
            continue
        if _same_target(a, b)[0] or _reissue(a, b):
            parent[find(pair.a)] = find(pair.b)
    members: dict[str, list[SemanticPage]] = {}
    for url in list(parent):
        members.setdefault(find(url), []).append(by_url[url])
    best: dict[str, SemanticPage] = {}
    for group in members.values():
        top = max(group, key=lambda p: _rank(p, seo))
        for page in group:
            best[page.url] = top
    return best


def _survivor(
    a: SemanticPage, b: SemanticPage, seo: SeoContext | None
) -> tuple[SemanticPage, SemanticPage, str]:
    """(keep, retire, why): by conversions, clicks, visits, keywords, links, else content."""
    if seo is not None:
        fa, fb = seo.page(a.url), seo.page(b.url)
        if fa is not None and fb is not None:
            for attr, name in _SURVIVOR_ORDER:
                va, vb = getattr(fa, attr), getattr(fb, attr)
                if va is None or vb is None or va == vb:
                    continue
                keep, drop = (a, b) if va > vb else (b, a)
                hi, lo = (va, vb) if va > vb else (vb, va)
                return keep, drop, f"more {name} ({_num(hi)} vs {_num(lo)})"
    if _mangled(a.url) != _mangled(b.url):
        keep, drop = (b, a) if _mangled(a.url) else (a, b)
        return (
            keep,
            drop,
            "no search figures: the clean address (the other is spelled letter by letter)",
        )
    if a.own_words != b.own_words:
        keep, drop = (a, b) if a.own_words > b.own_words else (b, a)
        return (
            keep,
            drop,
            (
                f"no search figures: the page with more own content ({keep.own_words:,} vs "
                f"{drop.own_words:,} words)"
            ),
        )
    keep, drop = sorted((a, b), key=lambda p: (len(urlsplit(p.url).path), p.url))
    return keep, drop, "no search figures and equal content: the shorter address"


def _num(value: float) -> str:
    return f"{value:,.0f}" if float(value).is_integer() or value >= 100 else f"{value:,.1f}"


def pair_seo(
    pair: SemanticPair,
    a: SemanticPage,
    b: SemanticPage,
    seo: SeoContext | None,
    group_best: SemanticPage | None = None,
) -> dict[str, Cell]:
    """The SEO and cannibalisation columns of one pair, ending in an action.

    `group_best` is the survivor of the pair's whole group of copies (`survivor_groups`):
    every pair of the group then points at the same page.
    """
    same_target, title_overlap = _same_target(a, b)
    stage_a = seo.stage(a.url) if seo else ""
    stage_b = seo.stage(b.url) if seo else ""
    intent = (
        f"Different intent ({stage_a} | {stage_b}): differentiate, do not merge"
        if stage_a and stage_b and stage_a != stage_b
        else ("Same intent" if stage_a and stage_a == stage_b else "")
    )
    status = canonical_status(a, b)
    index = _indexable(a, b)
    keep, drop, why = _survivor(a, b, seo)
    if group_best is not None and group_best.url in (a.url, b.url):
        if keep.url != group_best.url:
            keep, drop = drop, keep
        why = (
            "the survivor of the whole group of copies (search figures, open to search, "
            "clean address, content)"
        )
    urgent = "Urgent: both target the same title or H1. " if same_target else ""
    survivor: str = keep.url
    if status.startswith("Canonicalised"):
        target = b if status.startswith("Canonicalised: A") else a
        survivor, why = target.url, "the canonical already chosen"
        action = (
            "Keep: already consolidated by the canonical. Check the canonical target covers the "
            "other page's content; 301 the other page if it has no reason to exist."
        )
    elif _broken(a) or _broken(b):
        bad = [p.url for p in (a, b) if _broken(p)]
        survivor, why = "", "an error or placeholder page"
        action = (
            "Not a content duplicate: "
            + " and ".join(bad)
            + (" shows" if len(bad) == 1 else " show")
            + " an error or placeholder page. Fix the page (or return a real 404/410); do not "
            "redirect a working page to it."
        )
    elif pair.tier == "Moderate":
        survivor, why = "", "same topic, different content"
        hidden_urls = [p.url for p in (a, b) if _noindex(p)]
        verb = "is" if len(hidden_urls) == 1 else "are"
        action = f"{urgent}Link the two pages (or a hub page); do not merge or redirect." + (
            f" {' and '.join(hidden_urls)} {verb} hidden from search (noindex), so there is "
            "no search cannibalisation."
            if hidden_urls
            else ""
        )
    elif index == "both noindex":
        survivor, why = "", "both pages are hidden from search"
        action = "No search cannibalisation (both noindex); tidy up only if visitors are confused."
    elif index in ("A noindex", "B noindex"):
        hidden, shown = (a, b) if index == "A noindex" else (b, a)
        survivor, why = shown.url, "the only page open to search"
        action = (
            f"Keep {shown.url}; {hidden.url} is hidden from search (noindex). Check it is meant "
            "to exist (for example a print or app version), else 301 it."
        )
    elif intent.startswith("Different intent"):
        survivor, why = "", "different buying stages"
        action = (
            f"{urgent}Differentiate, do not merge: one page serves {stage_a}, the other "
            f"{stage_b}. Give each its own angle and title, and link them."
        )
    elif pair.tier in ("Identical", "Copy") and group_best is not None:
        # both pages belong to one group of copies (survivor_groups): copies, whatever the titles
        if group_best.url not in (a.url, b.url):
            survivor, why = group_best.url, "the survivor of the whole group of copies"
            action = (
                f"{urgent}Both are copies of {group_best.url}: 301 {a.url} and {b.url} to it "
                "(one survivor for the whole group)."
            )
        elif _reissue(a, b):
            action = (
                "A re-issued release (a correction or update of the same release): keep "
                f"{keep.url} and 301 {drop.url} to it, or keep both with a visible link to the "
                "correction."
            )
        else:
            action = f"{urgent}301 redirect {drop.url} to {keep.url} (the same content)."
    elif pair.tier in ("Identical", "Copy") and _reissue(a, b):
        action = (
            "A re-issued release (a correction or update of the same release): keep "
            f"{keep.url} and 301 {drop.url} to it, or keep both with a visible link to the "
            "correction."
        )
    elif pair.tier in ("Identical", "Copy") and not same_target:
        survivor, why = "", "different items on one template"
        action = (
            "Different items on one template (for example different funds or forms): keep "
            "both pages and do not redirect. If each should rank on its own, give each page "
            "its own content (what is specific to that item)."
        )
    elif pair.tier in ("Identical", "Copy"):
        action = f"{urgent}301 redirect {drop.url} to {keep.url} (the same content)."
    else:
        action = (
            f"{urgent}Merge {drop.url} into {keep.url} and 301 it, or rewrite it for a distinct "
            "search intent."
        )
    row: dict[str, Cell] = {
        "Canonical status": status,
        "Indexable": index,
        "H1 A": a.h1,
        "H1 B": b.h1,
        "Title overlap": title_overlap,
        "Same title or H1 target": "yes" if same_target else "no",
        "Page type A": a.page_type,
        "Page type B": b.page_type,
        "Funnel stage A": stage_a,
        "Funnel stage B": stage_b,
        "Intent check": intent,
    }
    if seo is not None and seo.pages:
        fa, fb = seo.page(a.url) or PageSeo(), seo.page(b.url) or PageSeo()
        for label, attr in (
            ("Keywords", "keywords"),
            ("Best position", "best_position"),
            ("Est. visits", "visits"),
            ("GSC clicks", "gsc_clicks"),
            ("GSC impressions", "gsc_impressions"),
            ("GA4 conversions", "ga_conversions"),
            ("Inbound links", "inbound_links"),
        ):
            for side, figures in (("A", fa), ("B", fb)):
                value = getattr(figures, attr)
                row[f"{label} {side}"] = "" if value is None else value
    row["Survivor URL"] = survivor
    row["Why this survivor"] = why
    row["SEO action"] = action
    return row


METHOD_ROWS: tuple[tuple[str, str], ...] = (
    (
        "What this is",
        "Pages that say the same thing, scored by meaning rather than by shared wording. "
        "Two pages can score high with none of the same sentences (a rewrite, or two pages "
        "on one topic), and two pages that only share a template do not.",
    ),
    (
        "Step 1: furniture removed",
        "A paragraph that appears on many pages (menus, footers, disclaimers, sign-up "
        "blocks) is site furniture and is dropped before any score. Whole-page scores "
        "would otherwise put two unrelated press releases at about 0.90. Repeated text that "
        "stays inside one section of the website is listed on the Repeated blocks sheet.",
    ),
    (
        "Step 2: three numbers per pair",
        "Meaning score: how close the two pages' own content is in meaning (0 to 1; the "
        "cosine of their mean paragraph vectors). Word overlap: the share of words the two "
        "pages have in common (Jaccard). Same-text ratio: how much of the text is literally "
        "the same (only computed where it can matter). Coverage: how much of each page's own "
        "content has a matching paragraph on the other page.",
    ),
    (
        "Matching passages (the evidence)",
        "For each pair, the paragraphs that say the same thing on both pages, matched by "
        "meaning (paragraph score 0.75 or more), each paragraph used once, best first. On "
        "Similar content, Passages on A and Passages on B list them in page order, separated "
        "by ' ... ' (at most 12; the count says how many matched). The Matching passages "
        "sheet has one row per paragraph pair with its score and Wording: same wording, "
        "partly reworded, or reworded (same meaning), the last being what word-matching "
        "tools miss. Identical pairs are the same text throughout and list no passages.",
    ),
    (
        "Step 3: recurring series set aside",
        "Pages with the same title once dates, numbers and amounts are replaced (monthly "
        "declarations, the same notice for several funds) are a recurring series. Their pairs "
        "are on the Recurring series sheet with the series' typical scores and never count as "
        "duplicate content, unless the text is literally the same on the same date.",
    ),
    (
        "Step 4: evidence for Copy and High",
        "A Copy or High pair is kept only when the pages share most of their words (overlap "
        "0.60 or more) or at least half of each page's own content has a matching paragraph "
        "on the other page (coverage 0.50). Pairs between two different recurring templates "
        "(a monthly declaration and a fund notice) are set aside: they share a subject by "
        "design, not content.",
    ),
    (
        "Tiers (meaning score on own content)",
        "Identical: the same text (same-text ratio 0.97 or more). Copy: 0.95 to 1.00, the same "
        "content with small changes. High: 0.85 to 0.95, the same content said again, with "
        "other words or other figures. Moderate: 0.70 to 0.85, the same topic with different "
        "content: pages that should point to each other or share a hub, not be merged. Below "
        "0.70 is not reported. A typical pair of unrelated editorial pages scores about 0.5.",
    ),
    (
        "Word overlap, read alongside",
        "0.80 or more: copy-level. 0.40 to 0.80: a shared template or heavy reuse. Below 0.25: "
        "normal for unrelated pages. A Moderate or High meaning score with low word overlap is "
        "the case word-matching tools miss.",
    ),
    (
        "SEO columns on each pair",
        "Canonical status: whether one page already names the other as its canonical "
        "(consolidated on purpose) or both stand on their own (competing). Indexable: a page "
        "marked noindex cannot compete in search. H1 A / B and Title overlap (shared words "
        "of the two titles without the brand suffix): 0.80 or more, or the same H1, means "
        "both pages target the same search. Page type and Funnel stage (learn, compare, "
        "decide ... from the theme map): a guide and a product page on one subject serve "
        "different searches and are differentiated, never merged. When search or GA4 data "
        "is in the project, each page's keywords, position, visits, clicks and conversions "
        "are shown.",
    ),
    (
        "Survivor and SEO action",
        "The page to keep: the canonical already chosen, else the page open to search, else "
        "the one with more GA4 conversions, Search Console clicks, estimated visits, ranking "
        "keywords or internal links (the first that differs), else the one with more own "
        "content. The action follows: keep (already canonicalised), 301 (Identical or Copy), "
        "merge or rewrite (High), link, do not merge (Moderate or different intent). "
        "'Urgent' marks pairs whose titles or H1s target the same search.",
    ),
    (
        "Caveats",
        "Scores are not percentages of shared text: 0.82 means the two pages' own content "
        "points in nearly the same direction, not that 82% is the same. The tiers hold only "
        "after furniture removal; whole-page scores inflate unrelated pages. Pages with fewer "
        "than 40 words of own content (tables, forms, short notices) are compared on their "
        "whole text only. The embedding model reads a limited window per paragraph, so very "
        "long paragraphs are judged by their start.",
    ),
)


PASSAGE_SEPARATOR = " ... "
"""Between two matching passages of one page in a single cell."""


def _passage_cells(pair: SemanticPair) -> dict[str, Cell]:
    """The matching passages of a pair: how many, and each side's text joined with ' ... '."""
    if pair.tier == "Identical":
        note = "the whole page is the same text"
        return {"Matching passages": None, "Passages on A": note, "Passages on B": note}
    if not pair.passages:
        return {"Matching passages": 0, "Passages on A": "", "Passages on B": ""}
    extra = pair.passages_total - len(pair.passages)
    more = f"{PASSAGE_SEPARATOR}(+{extra} weaker matches not listed)" if extra > 0 else ""
    return {
        "Matching passages": pair.passages_total,
        "Passages on A": PASSAGE_SEPARATOR.join(m.text_a for m in pair.passages) + more,
        "Passages on B": PASSAGE_SEPARATOR.join(m.text_b for m in pair.passages) + more,
    }


def _split_long(table: Table, *columns: str) -> Table:
    """Split list columns that can exceed one Excel cell (long series, big hubs)."""
    order = list(table.columns)
    for column in columns:
        if any(isinstance(r.get(column), str) and len(str(r[column])) > 30_000 for r in table.rows):
            order = expand_split_column(table.rows, order, column)
    table.columns = order
    return table


def _page_rows(pages: Sequence[SemanticPage], series_names: Mapping[str, str]) -> Table:
    rows: list[dict[str, Cell]] = []
    for p in sorted(pages, key=lambda p: p.url):
        rows.append(
            {
                "URL": p.url,
                "Website": p.website,
                "Title": p.title,
                "Page type": p.page_type,
                "Section": p.section,
                "Recurring series": series_names.get(p.series_id or "", ""),
                "Published": p.published,
                "Captured words": p.captured_words,
                "Own words": p.own_words,
                "Furniture words": p.furniture_words,
                "Thin (whole text only)": "yes" if p.thin else "no",
                "Robots meta": p.robots_meta,
                "Canonical is itself": ""
                if p.canonical_self is None
                else ("yes" if p.canonical_self else "no"),
                "Placeholder text": "yes" if p.placeholder else "no",
            }
        )
    return Table(
        name="All pages",
        columns=list(rows[0]) if rows else ["URL"],
        rows=rows,
        widths={"URL": 60, "Title": 50, "Website": 18, "Section": 16, "Recurring series": 40},
    )


def semantic_tables(result: SemanticResult, seo: SeoContext | None = None) -> list[Table]:
    """Every sheet of the workbook, Summary first.

    `seo` adds each page's funnel stage and search, analytics and link figures to the
    pairs, and chooses the survivor by them.
    """
    by_url = {p.url: p for p in result.pages}
    series_names = {s.series_id: s.name for s in result.series}
    counts = result.tier_counts()
    summary_rows: list[dict[str, Cell]] = [
        {"Item": "Pages read", "Value": len(result.pages)},
        {"Item": "Pages compared by meaning", "Value": sum(1 for p in result.pages if not p.thin)},
        {
            "Item": "Thin pages (compared on whole text only)",
            "Value": sum(1 for p in result.pages if p.thin),
        },
        {"Item": "Furniture paragraphs removed", "Value": len(result.furniture)},
        {"Item": "Identical pairs", "Value": counts["Identical"]},
        {"Item": "Copy pairs (0.95+)", "Value": counts["Copy"]},
        {"Item": "High pairs (0.85 to 0.95)", "Value": counts["High"]},
        {"Item": "Moderate pairs (0.70 to 0.85, topic hubs)", "Value": counts["Moderate"]},
        {"Item": "Topic hubs", "Value": len(result.hubs)},
        {"Item": "Recurring series", "Value": len(result.series)},
        {
            "Item": "Pages in a recurring series",
            "Value": sum(len(s.members) for s in result.series),
        },
        {"Item": "Series pairs set aside (not duplicates)", "Value": result.series_pairs},
        {
            "Item": "Pairs across two series or templates set aside",
            "Value": result.cross_series_pairs,
        },
        {
            "Item": "High-scoring pairs without paragraph evidence set aside",
            "Value": result.unsupported_pairs,
        },
        {"Item": "Repeated blocks", "Value": len(result.repeated_blocks)},
        {"Item": "Cut-off or ambiguous titles", "Value": len(result.flags.cut_off_titles)},
        {"Item": "Pages hidden from search (noindex)", "Value": len(result.flags.noindex)},
        {"Item": "Placeholder pages", "Value": len(result.flags.placeholders)},
        {"Item": "Duplicate addresses", "Value": len(result.flags.duplicate_addresses)},
        {"Item": "Embedding model", "Value": result.model},
        {
            "Item": "Paragraphs embedded this build / from cache",
            "Value": f"{result.embedded} / {result.cached}",
        },
        {"Item": "Pair list capped", "Value": "yes" if result.capped else "no"},
        {"Item": "Seconds", "Value": round(result.seconds, 1)},
    ]
    summary = Table(
        name="Summary",
        columns=["Item", "Value"],
        rows=summary_rows,
        widths={"Item": 48, "Value": 40},
    )

    dup_rows: list[dict[str, Cell]] = []
    group_best = survivor_groups(result.duplicates, by_url, seo)
    for pair in result.duplicates:
        a, b = by_url[pair.a], by_url[pair.b]
        dup_rows.append(
            {
                "Tier": pair.tier,
                "SEO action": "",
                "Survivor URL": "",
                "URL A": pair.a,
                "URL B": pair.b,
                "Title A": a.title,
                "Title B": b.title,
                "Meaning score": pair.meaning,
                "Word overlap": pair.overlap,
                "Overlap reading": overlap_reading(pair.overlap),
                "Same-text ratio": pair.same_text,
                "Coverage A": pair.coverage_a,
                "Coverage B": pair.coverage_b,
                **_passage_cells(pair),
                "Published A": a.published,
                "Published B": b.published,
                "Website A": a.website,
                "Website B": b.website,
                "Why": pair.why
                + (f" (group of {pair.group_size} pages)" if pair.group_size else ""),
                **pair_seo(
                    pair,
                    a,
                    b,
                    seo,
                    # only when both pages are in the same group of copies
                    group_best.get(pair.a)
                    if group_best.get(pair.a) is group_best.get(pair.b)
                    else None,
                ),
            }
        )
    duplicates = Table(
        name="Similar content",
        columns=list(dup_rows[0]) if dup_rows else ["Tier", "URL A", "URL B"],
        rows=dup_rows,
        wrap_columns=frozenset(
            {
                "SEO action",
                "Why this survivor",
                "Canonical status",
                "Passages on A",
                "Passages on B",
            }
        ),
        widths={
            "Passages on A": 80,
            "Passages on B": 80,
            "SEO action": 60,
            "URL A": 55,
            "URL B": 55,
            "Title A": 40,
            "Title B": 40,
            "Why": 50,
            "H1 A": 36,
            "H1 B": 36,
            "Canonical status": 36,
            "Intent check": 36,
            "Survivor URL": 55,
            "Why this survivor": 36,
        },
    )
    canonicalised = sum(
        1 for r in dup_rows if str(r.get("Canonical status", "")).startswith("Canonicalised")
    )
    competing = sum(
        1
        for r in dup_rows
        if str(r.get("Canonical status", "")).startswith("Competing")
        and r.get("Indexable") == "both indexable"
    )
    summary.rows.extend(
        [
            {"Item": "Pairs already canonicalised (consolidated)", "Value": canonicalised},
            {"Item": "Competing pairs (both indexable, not canonicalised)", "Value": competing},
            {
                "Item": "Pairs with the same title or H1 target",
                "Value": sum(1 for r in dup_rows if r.get("Same title or H1 target") == "yes"),
            },
            {
                "Item": "Pairs with different intent (differentiate, do not merge)",
                "Value": sum(
                    1 for r in dup_rows if str(r.get("Intent check", "")).startswith("Different")
                ),
            },
            {
                "Item": "Search and analytics figures used",
                "Value": (seo.source if seo and seo.source else "")
                or "none in the project: survivors chosen by canonical, indexing and content",
            },
        ]
    )

    hub_rows: list[dict[str, Cell]] = [
        {
            "Hub": h.label,
            "Pages": len(h.members),
            "Pairs": h.pairs,
            "Median meaning score": h.median_meaning,
            "Page URLs": "\n".join(h.members),
            "Page titles": "\n".join(by_url[u].title for u in h.members),
        }
        for h in result.hubs
    ]
    hubs = Table(
        name="Topic hubs",
        columns=["Hub", "Pages", "Pairs", "Median meaning score", "Page URLs", "Page titles"],
        rows=hub_rows,
        wrap_columns=frozenset({"Page URLs", "Page titles"}),
        widths={"Hub": 30, "Page URLs": 70, "Page titles": 60},
    )

    series_rows: list[dict[str, Cell]] = [
        {
            "Series": s.name,
            "Pages": len(s.members),
            "First published": s.first_published,
            "Last published": s.last_published,
            "Pairs": s.pairs,
            "Median meaning score": s.median_meaning,
            "Median word overlap": s.median_overlap,
            "Page URLs": "\n".join(s.members),
        }
        for s in result.series
    ]
    series = Table(
        name="Recurring series",
        columns=list(series_rows[0]) if series_rows else ["Series", "Pages"],
        rows=series_rows,
        wrap_columns=frozenset({"Page URLs"}),
        widths={"Series": 60, "Page URLs": 70},
    )

    block_rows: list[dict[str, Cell]] = [
        {
            "Text": r.text,
            "Words": r.words,
            "Pages": len(r.pages),
            "Confined to": r.confined_to,
            "Removed before scoring": "yes" if r.removed_from_scoring else "no",
            "Page URLs": "\n".join(r.pages),
        }
        for r in result.repeated_blocks
    ]
    blocks = Table(
        name="Repeated blocks",
        columns=["Text", "Words", "Pages", "Confined to", "Removed before scoring", "Page URLs"],
        rows=block_rows,
        wrap_columns=frozenset({"Text", "Page URLs"}),
        widths={"Text": 80, "Confined to": 24, "Page URLs": 70},
    )

    flag_rows: list[dict[str, Cell]] = []
    for url, reason in result.flags.cut_off_titles:
        flag_rows.append({"Flag": "Cut-off or ambiguous title", "URL": url, "Detail": reason})
    for url in result.flags.noindex:
        flag_rows.append(
            {"Flag": "Hidden from search (noindex)", "URL": url, "Detail": by_url[url].robots_meta}
        )
    for url in result.flags.placeholders:
        flag_rows.append({"Flag": "Placeholder text", "URL": url, "Detail": by_url[url].title})
    for a_url, b_url, ratio in result.flags.duplicate_addresses:
        flag_rows.append(
            {
                "Flag": "Duplicate address",
                "URL": a_url,
                "Detail": f"same text as {b_url} (same-text ratio {ratio})",
            }
        )
    flags = Table(
        name="Flags",
        columns=["Flag", "URL", "Detail"],
        rows=flag_rows,
        wrap_columns=frozenset({"Detail"}),
        widths={"Flag": 30, "URL": 60, "Detail": 90},
    )

    furniture = Table(
        name="Furniture removed",
        columns=["Paragraph", "On pages"],
        rows=[{"Paragraph": text, "On pages": count} for text, count in result.furniture],
        wrap_columns=frozenset({"Paragraph"}),
        widths={"Paragraph": 110},
    )
    method = Table(
        name="Method",
        columns=["Step", "Meaning"],
        rows=[{"Step": k, "Meaning": v} for k, v in METHOD_ROWS],
        wrap_columns=frozenset({"Meaning"}),
        widths={"Step": 36, "Meaning": 120},
    )
    passage_rows: list[dict[str, Cell]] = []
    for pair in result.duplicates:
        for number, m in enumerate(pair.passages, 1):
            passage_rows.append(
                {
                    "Tier": pair.tier,
                    "URL A": pair.a,
                    "URL B": pair.b,
                    "Passage": number,
                    "Text on A": m.text_a,
                    "Text on B": m.text_b,
                    "Passage meaning score": m.score,
                    "Wording": m.wording,
                    "Page meaning score": pair.meaning,
                }
            )
    passage_sheet = Table(
        name="Matching passages",
        columns=[
            "Tier",
            "URL A",
            "URL B",
            "Passage",
            "Text on A",
            "Text on B",
            "Passage meaning score",
            "Wording",
            "Page meaning score",
        ],
        rows=passage_rows,
        wrap_columns=frozenset({"Text on A", "Text on B"}),
        widths={"URL A": 50, "URL B": 50, "Text on A": 70, "Text on B": 70, "Wording": 22},
    )
    summary.rows.append(
        {"Item": "Matching passages listed (paragraph pairs)", "Value": len(passage_rows)}
    )
    return [
        summary,
        _page_rows(result.pages, series_names),
        duplicates,
        _split_long(passage_sheet, "Text on A", "Text on B"),
        _split_long(hubs, "Page URLs", "Page titles"),
        _split_long(series, "Page URLs"),
        _split_long(blocks, "Page URLs", "Text"),
        flags,
        furniture,
        method,
    ]


def write_tables(path: Path, tables: Sequence[Table]) -> None:
    """Save the sheets as JSON so the Downloads module can offer them in other formats."""
    data = [
        {
            "name": t.name,
            "columns": t.columns,
            "rows": t.rows,
            "wrap_columns": sorted(t.wrap_columns),
            "widths": dict(t.widths),
        }
        for t in tables
    ]
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


SIMILAR_CONTENT_COMMENTS: dict[str, str] = {
    "Tier": (
        "How close the two pages are.\n"
        "- Identical: word-for-word same text\n"
        "- Copy (0.95+): same article with minor edits\n"
        "- High (0.85-0.95): same content written differently\n"
        "- Moderate (0.70-0.85): same topic, different content\n"
        "Example: Apple Watch press release vs CORRECTION = Copy."
    ),
    "SEO action": (
        "Recommended fix in plain words (301 redirect, canonicalize, merge/rewrite, "
        "differentiate intent, internal link, template reuse, or fix error page).\n"
        "Example: '301 redirect the older duplicate to the Survivor URL'."
    ),
    "Survivor URL": (
        "Which of the two pages should stay live as the main page, chosen from canonicals, "
        "rankings, clicks, conversions, and internal links.\n"
        "Example: The original press release or higher-traffic guide."
    ),
    "URL A": "First page address in the pair.\nExample: .../2024/12/correction-john-hancock",
    "URL B": (
        "Second page address in the pair.\n"
        "Example: .../2024/11/john-hancock-adds-new-apple-watch..."
    ),
    "Title A": "HTML <title> tag of URL A.\nExample: 'CORRECTION - John Hancock | John Hancock'",
    "Title B": (
        "HTML <title> tag of URL B.\nExample: 'John Hancock Adds New Apple Watch Series 10...'"
    ),
    "Meaning score": (
        "How similar the two pages are in meaning/concepts (0 to 1, boilerplate removed).\n"
        "Example: 0.995 = virtually identical meaning; 0.837 = closely related podcasts."
    ),
    "Word overlap": (
        "Share of unique words both pages have in common (0 to 1, Jaccard).\n"
        "Example: 0.965 = almost same words (Copy); 0.144 = different words, same topic (Moderate)."
    ),
    "Overlap reading": (
        "Plain-English label for Word overlap: 'copy-level', 'some shared wording', "
        "or 'normal for unrelated pages'."
    ),
    "Same-text ratio": (
        "Share of text literally copied character-for-character (0 to 1; blank for Moderate).\n"
        "Example: 1.0 on /errors vs /jhvnewsletter; 0.968 on the Apple Watch correction."
    ),
    "Coverage A": (
        "Share of Page A's paragraphs that match a paragraph on Page B (0 to 1).\n"
        "Example: 0.64 means 64% of Page A's ideas appear on Page B."
    ),
    "Coverage B": (
        "Share of Page B's paragraphs that match a paragraph on Page A (0 to 1).\n"
        "Example: 0.38 means Page B is broader and only 38% is covered by Page A."
    ),
    "Published A": "Publication or updated date found on URL A.\nExample: 2024-12-02",
    "Published B": "Publication or updated date found on URL B.\nExample: 2024-11-21",
    "Website A": "Website name of URL A.\nExample: John Hancock",
    "Website B": "Website name of URL B.\nExample: John Hancock",
    "Why": (
        "Short reason the pair was grouped.\n"
        "Example: 'the same text at another address (group of 32 pages)' or 'hub candidate'."
    ),
    "Canonical status": (
        "Whether one page already points its canonical tag to the other ('Canonicalised') "
        "or both claim to be independent ('Competing').\n"
        "Example: Competing (both self-canonical) needs action; Canonicalised is consolidated."
    ),
    "Indexable": (
        "Whether Google can index both pages or one is blocked with noindex.\n"
        "Example: 'URL A is noindex' means it is already hidden from search."
    ),
    "H1 A": "Main <h1> heading on URL A.",
    "H1 B": "Main <h1> heading on URL B.",
    "Title overlap": (
        "Word overlap between Title A and Title B (0 to 1). High overlap + high meaning = "
        "strong cannibalisation risk."
    ),
    "Same title or H1 target": (
        "'yes' when both pages target essentially the same Title or H1 keyword."
    ),
    "Page type A": "Classified page type of URL A (e.g., product, guide, news, podcast, form).",
    "Page type B": "Classified page type of URL B (e.g., product, guide, news, podcast, form).",
    "Funnel stage A": "Customer journey stage of URL A (Learn, Compare, Decide, Onboard, Support).",
    "Funnel stage B": "Customer journey stage of URL B (Learn, Compare, Decide, Onboard, Support).",
    "Intent check": (
        "Warns if the two pages serve different funnel intents "
        "(e.g. Learn guide vs Decide product).\n"
        "Example: 'Different intent: do not merge'."
    ),
    "Why this survivor": (
        "Plain-English reason Survivor URL was chosen (higher traffic, more keywords, "
        "canonical target, or stronger internal links)."
    ),
}

ALL_PAGES_COMMENTS: dict[str, str] = {
    "URL": "Captured page address.",
    "Website": "Client website name (e.g., John Hancock).",
    "Title": "HTML <title> tag of the page.",
    "Page type": "Detected content type (e.g., news, podcast, form, product, guide).",
    "Section": "Top URL path folder (e.g., /about-us, /individual).",
    "Recurring series": (
        "Name of the recurring series if this page belongs to one "
        "(e.g., monthly fund distribution notices)."
    ),
    "Published": "Publication or updated date extracted from the page.",
    "Captured words": "Total words captured on the page (including menus and footers).",
    "Own words": "Unique content words left after stripping site-wide furniture.",
    "Furniture words": "Words in repeated menus, footers, and site-wide disclaimers.",
    "Thin (whole text only)": (
        "'yes' if the page had under 40 own words, so it was compared using whole text."
    ),
    "Robots meta": "Shows 'noindex' if the page is hidden from Google search.",
    "Canonical is itself": (
        "'yes' if the page declares itself as canonical; 'no' if it points to another URL."
    ),
    "Placeholder text": "'yes' if dummy/template text (like lorem ipsum) was detected.",
}

DUPLICATION_PAGES_COMMENTS: dict[str, str] = {
    "run_id": "Internal identifier for this duplication analysis run.",
    "url_a": (
        "First page URL in the 80%+ duplicate pair.\n"
        "Example: .../2026/06/john-hancock--governor-healey..."
    ),
    "url_b": (
        "Second page URL in the 80%+ duplicate pair.\n"
        "Example: .../2026/06/john-hancock-governor-healey..."
    ),
    "badge_a": "Verification status of URL A (e.g., VERIFIED_WITHIN_SCOPE).",
    "badge_b": "Verification status of URL B (e.g., VERIFIED_WITHIN_SCOPE).",
    "containment_a_in_b_pct": (
        "Percentage of URL A's 5-word phrases that also appear inside URL B.\n"
        "Example: 100.0 means every phrase on URL A is inside URL B."
    ),
    "containment_b_in_a_pct": (
        "Percentage of URL B's 5-word phrases that also appear inside URL A."
    ),
    "jaccard_pct": (
        "Overall wording similarity (0-100%): shared 5-word phrases divided by all phrases "
        "across both pages (boilerplate excluded).\n"
        "Example: 100.0 = exact word-for-word duplicate."
    ),
    "shared_shingles": "Exact count of 5-word phrases shared by both pages.",
    "shared_spans": "Matching text passages/spans shared between URL A and URL B.",
    "pair_basis": "How the pair was matched (e.g., exact_duplicate or lsh_verified).",
    "evidence_ids": "Internal evidence IDs pointing back to the captured page text.",
    "website_a": "Website name of URL A (e.g., John Hancock).",
    "website_b": "Website name of URL B (e.g., John Hancock).",
    "across_websites": (
        "'yes' if the duplicate spans two different client websites/brands; 'no' if same site."
    ),
}

DUPLICATION_GROUPS_COMMENTS: dict[str, str] = {
    "run_id": "Internal identifier for this duplication analysis run.",
    "group_id": "Cluster ID grouping all pages linked by 80%+ overlap (e.g., g-0001, g-0053).",
    "group_size": "Total number of pages in this duplicate cluster.\nExample: 33 pages in g-0001.",
    "url": "Page URL belonging to this duplicate group.",
    "badge": "Verification status of this URL (e.g., VERIFIED_WITHIN_SCOPE).",
    "overlap_to_group_pct": (
        "How much of this page's wording overlaps with the rest of the group (0-100%).\n"
        "Example: 92.74% overlap."
    ),
    "shared_block_count": "Number of content blocks this page shares with the group.",
    "shared_block_hashes": "Internal IDs of the shared content blocks.",
    "mode": "Matching mode used (e.g., normal or strict).",
    "metric": "Similarity metric used to form the group (jaccard).",
    "threshold": "Minimum overlap threshold required to enter a group (0.8 = 80%).",
    "evidence_ids": "Internal evidence IDs pointing back to the captured page text.",
    "website": "Website name of this URL (e.g., John Hancock).",
}


def add_header_comments(xlsx_path: Path, sheet_comments: Mapping[str, Mapping[str, str]]) -> None:
    """Attach hover comments to column headers in an existing XLSX workbook."""
    try:
        import openpyxl  # type: ignore[import-untyped]
        from openpyxl.comments import Comment  # type: ignore[import-untyped]
    except ImportError:
        return
    wb = openpyxl.load_workbook(xlsx_path)
    changed = False
    for sheet_name, comments in sheet_comments.items():
        if sheet_name not in wb.sheetnames:
            continue
        ws = wb[sheet_name]
        for cell in ws[1]:
            header = str(cell.value or "")
            note = comments.get(header)
            if note:
                c = Comment(note, "Content Processor")
                c.width = 340
                c.height = 140
                cell.comment = c
                changed = True
    if changed:
        wb.save(xlsx_path)
    wb.close()


def read_tables(path: Path) -> list[Table]:
    """The sheets saved by `write_tables`."""
    data: list[dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))
    return [
        Table(
            name=str(t["name"]),
            columns=[str(c) for c in t["columns"]],
            rows=list(t["rows"]),
            wrap_columns=frozenset(str(c) for c in t.get("wrap_columns", [])),
            widths={str(k): float(v) for k, v in t.get("widths", {}).items()},
        )
        for t in data
    ]
