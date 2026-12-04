"""The semantic similarity workbook: sheets, plain-language method, and a JSON sidecar.

The sidecar (`semantic_tables`, written as JSON next to the workbook) lets the Downloads
module offer the same tables as Excel, CSV or Word without running the analysis again.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from src.modules.content_processor.analysis.review import (
    FALSE,
    LOW,
    REASON_COLUMN,
    REVIEW,
    SEMANTIC_RULES,
    VERDICT_COLUMN,
    VERDICTS,
    WORTH,
    semantic_verdict,
)
from src.modules.content_processor.analysis.semantic import (
    TIER_ORDER,
    SemanticPage,
    SemanticPair,
    SemanticResult,
    jaccard,
    overlap_reading,
    words_of,
)
from src.modules.content_processor.export.review_book import BookGuide, SheetGuide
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
    "listed_pairs",
    "pair_seo",
    "read_tables",
    "semantic_guide",
    "semantic_tables",
    "wording_duplicates",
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
        "Pages that say the same thing in different words, scored by meaning rather than by "
        "shared wording. Pages that share the same wording are in the duplication report, "
        "not here.",
    ),
    (
        "Step 1: standing text removed",
        "Sections a website repeats on purpose are taken out of every page before any score: "
        "disclaimers and disclosures, issuer statements, the 'About the company' paragraph of "
        "press releases, sign-up and consent text, program terms, related-article links, "
        "menus. Every version of such a section counts, not only exact copies (a year, an "
        "amount or one sentence may differ). Two pages are never paired because of them. "
        "The Standing text removed sheet lists what was taken out.",
    ),
    (
        "Step 2: three numbers per pair",
        "Meaning score: how close the two pages' own content is in meaning (0 to 1). Word "
        "overlap: the share of words the two pages have in common. Coverage: how much of "
        "each page's own content has a matching paragraph on the other page.",
    ),
    (
        "Step 3: same wording sent to the duplication report",
        "A pair with the same text (Identical), or sharing most of its words (word overlap "
        "0.60 or more), is a wording duplicate: it is listed in the duplication report "
        "(added there if the five-word phrase check missed it), not here.",
    ),
    (
        "Step 4: recurring series and templates set aside",
        "Pages with the same title once dates, numbers and amounts are replaced (monthly fund "
        "notices, the same notice for several funds) are a recurring series and are never "
        "paired here. A High or Copy pair needs paragraph evidence: most words in common, or "
        "half of each page matching paragraph by paragraph.",
    ),
    (
        "Tiers (meaning score on own content)",
        "Copy: 0.95 or more, the same content with small changes. High: 0.85 to 0.95, the "
        "same content said again in other words. Moderate: 0.70 to 0.85, the same topic with "
        "different content (pages to link, not merge). Below 0.70 is not reported.",
    ),
    (
        "Matching passages (the evidence)",
        "For each pair, the paragraphs that say the same thing on both pages (paragraph "
        "score 0.75 or more, each paragraph used once, best first), with their wording: same "
        "wording, partly reworded, or reworded (same meaning).",
    ),
    (
        "Topics of the matching passages",
        "What both paragraphs are about, and the topic on each page side by side. A page's topic "
        "is the heading above the paragraph, or the page title, when its words are in the "
        "paragraph; otherwise the in-house AI model writes one from the paragraph, and it is "
        "kept only when its words are there too.",
    ),
    (
        "Survivor and SEO action",
        "The page to keep: the canonical already chosen, else the page open to search, else "
        "the one with more Search Console clicks (or other search figures), else the one "
        "with more own content.",
    ),
    (
        "First review",
        "Every row gets a first verdict and a reason by the rules in Part 3. Yellow rows "
        "need an analyst: the rules could not decide alone.",
    ),
)


PASSAGE_SEPARATOR = " ... "
"""Between two matching passages of one page in a single cell."""

WORDING_OVERLAP = 0.6
"""A pair sharing this much of its words is a wording duplicate (the duplication report)."""


def is_wording_duplicate(pair: SemanticPair, a: SemanticPage, b: SemanticPage) -> bool:
    """The pair shares its wording: it belongs in the duplication report, not here."""
    return (
        pair.tier == "Identical"
        or pair.overlap >= WORDING_OVERLAP
        or (pair.same_text is not None and pair.same_text >= 0.9)
        or _broken(a)
        or _broken(b)
    )


def wording_duplicates(result: SemanticResult) -> list[SemanticPair]:
    """The pairs the similarity check found with the same wording (for the duplication report)."""
    by_url = {p.url: p for p in result.pages}
    return [p for p in result.duplicates if is_wording_duplicate(p, by_url[p.a], by_url[p.b])]


def _split_long(table: Table, *columns: str) -> Table:
    """Split list columns that can exceed one Excel cell (long series, big hubs)."""
    order = list(table.columns)
    for column in columns:
        if any(isinstance(r.get(column), str) and len(str(r[column])) > 30_000 for r in table.rows):
            order = expand_split_column(table.rows, order, column)
    table.columns = order
    return table


def _has_gsc(seo: SeoContext | None) -> bool:
    return seo is not None and any(
        p.gsc_clicks is not None or p.gsc_impressions is not None for p in seo.pages.values()
    )


def _figure(value: float | None) -> Cell:
    return "" if value is None else value


def _page_rows(
    pages: Sequence[SemanticPage], series_names: Mapping[str, str], seo: SeoContext | None
) -> Table:
    gsc = _has_gsc(seo)
    rows: list[dict[str, Cell]] = []
    for p in sorted(pages, key=lambda p: p.url):
        row: dict[str, Cell] = {"URL": p.url}
        if gsc and seo is not None:
            found = seo.page(p.url)
            row["GSC clicks (3 months)"] = _figure(found.gsc_clicks if found else None)
            row["GSC impressions (3 months)"] = _figure(found.gsc_impressions if found else None)
        row.update(
            {
                "Website": p.website,
                "Title": p.title,
                "Page type": p.page_type,
                "Section": p.section,
                "Recurring series": series_names.get(p.series_id or "", ""),
                "Published": p.published,
                "Captured words": p.captured_words,
                "Own words": p.own_words,
                "Standing text words": p.furniture_words,
                "Thin (whole text only)": "yes" if p.thin else "no",
                "Robots meta": p.robots_meta,
                "Canonical is itself": ""
                if p.canonical_self is None
                else ("yes" if p.canonical_self else "no"),
                "Placeholder text": "yes" if p.placeholder else "no",
            }
        )
        rows.append(row)
    return Table(
        name="All pages",
        columns=list(rows[0]) if rows else ["URL"],
        rows=rows,
        widths={"URL": 60, "Title": 50, "Website": 18, "Section": 16, "Recurring series": 40},
    )


SIMILAR_COLUMNS: tuple[str, ...] = (
    "Tier",
    "SEO action",
    "Survivor URL",
    "URL A",
    "URL B",
    "Title A",
    "Title B",
    "Meaning score",
    "Word overlap",
    "Overlap reading",
    "Coverage A",
    "Coverage B",
    "Matching passages",
    "Shared topics",
    "Why",
    "Canonical status",
    "Indexable",
    "GSC clicks A (3 months)",
    "GSC impressions A (3 months)",
    "GSC clicks B (3 months)",
    "GSC impressions B (3 months)",
    "H1 A",
    "H1 B",
    "Title overlap",
    "Same title or H1 target",
    "Page type A",
    "Page type B",
    "Intent check",
    "Why this survivor",
    VERDICT_COLUMN,
    REASON_COLUMN,
)


def _standing_rows(result: SemanticResult) -> Table:
    """What was taken out before scoring: one row per standing-text family or repeated line."""
    rows: list[dict[str, Cell]] = []
    seen: set[int] = set()
    standing = result.standing
    for paragraph, count in result.furniture:
        family = standing.family(paragraph) if standing is not None else None
        if family is not None:
            if family.family_id in seen:
                continue
            seen.add(family.family_id)
            rows.append(
                {
                    "Kind": family.kind,
                    "Text (most common version)": family.text,
                    "Versions": len(family.versions),
                    "On pages": family.pages,
                    "Example page": family.example_url,
                }
            )
        else:
            rows.append(
                {
                    "Kind": "repeated word for word on many pages",
                    "Text (most common version)": paragraph,
                    "Versions": 1,
                    "On pages": count,
                    "Example page": "",
                }
            )
    rows.sort(key=lambda r: (-int(str(r["On pages"])), str(r["Kind"])))
    return Table(
        name="Standing text removed",
        columns=["Kind", "Text (most common version)", "Versions", "On pages", "Example page"],
        rows=rows,
        wrap_columns=frozenset({"Text (most common version)"}),
        widths={"Kind": 30, "Text (most common version)": 100, "Example page": 50},
    )


def listed_pairs(
    result: SemanticResult, listed: frozenset[frozenset[str]] = frozenset()
) -> tuple[list[SemanticPair], int, int]:
    """The pairs the workbook lists, and how many it leaves out and why.

    Returns (listed, left to the duplication report, same topic without one shared paragraph).
    """
    by_url = {p.url: p for p in result.pages}
    meaning = [
        p
        for p in result.duplicates
        if not is_wording_duplicate(p, by_url[p.a], by_url[p.b])
        and frozenset((p.a, p.b)) not in listed
    ]
    # a same-topic pair with not one shared paragraph points the same way overall only:
    # there is nothing to link or fix
    kept = [p for p in meaning if p.tier != "Moderate" or p.passages_total > 0]
    return kept, len(result.duplicates) - len(meaning), len(meaning) - len(kept)


def _shared_topics(pair: SemanticPair) -> str:
    """The pair's topics, most frequent first, each once."""
    names: dict[str, str] = {}
    for m in pair.passages:
        if m.topic:
            names.setdefault(m.topic.casefold(), m.topic)
    counts = Counter(m.topic.casefold() for m in pair.passages if m.topic)
    return "; ".join(names[key] for key, _ in counts.most_common())


def semantic_tables(
    result: SemanticResult,
    seo: SeoContext | None = None,
    listed: frozenset[frozenset[str]] = frozenset(),
) -> list[Table]:
    """Every sheet of the workbook, Summary first (the JSON sidecar keeps them all).

    `listed` holds the URL pairs of the duplication report: a pair found there by its
    wording is never repeated here.

    Pairs with the same wording (`is_wording_duplicate`) are left to the duplication
    report. `seo` adds Search Console figures and chooses the survivor by them.
    """
    by_url = {p.url: p for p in result.pages}
    series_names = {s.series_id: s.name for s in result.series}
    gsc = _has_gsc(seo)
    kept, moved, no_paragraph = listed_pairs(result, listed)
    group_best = survivor_groups(result.duplicates, by_url, seo)
    dup_rows: list[dict[str, Cell]] = []
    verdicts: Counter[str] = Counter()
    for pair in kept:
        a, b = by_url[pair.a], by_url[pair.b]
        seo_cells = pair_seo(
            pair,
            a,
            b,
            seo,
            group_best.get(pair.a) if group_best.get(pair.a) is group_best.get(pair.b) else None,
        )
        verdict = semantic_verdict(
            tier=pair.tier,
            meaning=pair.meaning,
            overlap=pair.overlap,
            coverage_a=pair.coverage_a,
            coverage_b=pair.coverage_b,
            passages=pair.passages_total,
            same_target=seo_cells["Same title or H1 target"] == "yes",
            intent=str(seo_cells["Intent check"]),
            canonical_status=str(seo_cells["Canonical status"]),
            indexable=str(seo_cells["Indexable"]),
            type_a=a.page_type,
            type_b=b.page_type,
        )
        verdicts[verdict.value] += 1
        row: dict[str, Cell] = {
            "Tier": pair.tier,
            "URL A": pair.a,
            "URL B": pair.b,
            "Title A": a.title,
            "Title B": b.title,
            "Meaning score": pair.meaning,
            "Word overlap": pair.overlap,
            "Overlap reading": overlap_reading(pair.overlap),
            "Coverage A": pair.coverage_a,
            "Coverage B": pair.coverage_b,
            "Matching passages": pair.passages_total,
            "Shared topics": _shared_topics(pair),
            "Why": pair.why,
            **seo_cells,
            VERDICT_COLUMN: verdict.value,
            REASON_COLUMN: verdict.reason,
        }
        if gsc and seo is not None:
            for side, page in (("A", a), ("B", b)):
                found = seo.page(page.url)
                row[f"GSC clicks {side} (3 months)"] = _figure(found.gsc_clicks if found else None)
                row[f"GSC impressions {side} (3 months)"] = _figure(
                    found.gsc_impressions if found else None
                )
        dup_rows.append({c: row.get(c, "") for c in SIMILAR_COLUMNS if gsc or "GSC" not in c})
    order = {WORTH: 0, REVIEW: 1, LOW: 2, FALSE: 3}
    dup_rows.sort(
        key=lambda r: (
            order.get(str(r[VERDICT_COLUMN]), 4),
            TIER_ORDER.get(str(r["Tier"]), 9),
            -float(str(r["Meaning score"]) or 0),
        )
    )
    columns = [c for c in SIMILAR_COLUMNS if gsc or "GSC" not in c]
    similar = Table(
        name="Similar content",
        columns=columns,
        rows=dup_rows,
        wrap_columns=frozenset(
            {"SEO action", "Shared topics", "Why this survivor", "Canonical status", REASON_COLUMN}
        ),
        widths={
            "SEO action": 60,
            "URL A": 55,
            "URL B": 55,
            "Title A": 40,
            "Title B": 40,
            "Shared topics": 50,
            "Why": 40,
            "H1 A": 36,
            "H1 B": 36,
            "Canonical status": 30,
            "Intent check": 30,
            "Survivor URL": 55,
            "Why this survivor": 36,
            VERDICT_COLUMN: 22,
            REASON_COLUMN: 70,
        },
    )

    passage_rows: list[dict[str, Cell]] = []
    for pair in kept:
        for number, m in enumerate(pair.passages, 1):
            passage_rows.append(
                {
                    "Tier": pair.tier,
                    "URL A": pair.a,
                    "URL B": pair.b,
                    "Passage": number,
                    "Topic both share": m.topic,
                    "Topic on A": m.topic_a,
                    "Topic on B": m.topic_b,
                    "Text on A": m.text_a,
                    "Text on B": m.text_b,
                    "Passage meaning score": m.score,
                    "Wording": m.wording,
                    "Topics come from": f"A: {m.topic_a_from}, B: {m.topic_b_from}"
                    if m.topic_a_from
                    else "",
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
            "Topic both share",
            "Topic on A",
            "Topic on B",
            "Text on A",
            "Text on B",
            "Passage meaning score",
            "Wording",
            "Topics come from",
            "Page meaning score",
        ],
        rows=passage_rows,
        wrap_columns=frozenset(
            {"Topic both share", "Topic on A", "Topic on B", "Text on A", "Text on B"}
        ),
        widths={
            "URL A": 50,
            "URL B": 50,
            "Topic both share": 32,
            "Topic on A": 36,
            "Topic on B": 36,
            "Text on A": 70,
            "Text on B": 70,
            "Wording": 22,
            "Topics come from": 30,
        },
    )
    counts = Counter(p.tier for p in kept)
    review_rows: list[dict[str, Cell]] = [
        {"Item": f"First review: {v}", "Value": verdicts.get(v, 0)} for v in VERDICTS
    ]
    standing = result.standing
    summary_rows: list[dict[str, Cell]] = [
        {"Item": "Pages read", "Value": len(result.pages)},
        {"Item": "Pages compared by meaning", "Value": sum(1 for p in result.pages if not p.thin)},
        {
            "Item": "Thin pages (compared on whole text only)",
            "Value": sum(1 for p in result.pages if p.thin),
        },
        {
            "Item": "Standing-text sections recognised (disclaimers, about us, sign-up ...)",
            "Value": len(standing.families) if standing is not None else 0,
        },
        {"Item": "Paragraphs taken out before scoring", "Value": len(result.furniture)},
        {"Item": "Copy pairs (0.95+)", "Value": counts.get("Copy", 0)},
        {"Item": "High pairs (0.85 to 0.95)", "Value": counts.get("High", 0)},
        {"Item": "Moderate pairs (0.70 to 0.85, same topic)", "Value": counts.get("Moderate", 0)},
        {
            "Item": "Pairs with the same wording, listed in the duplication report instead",
            "Value": moved,
        },
        {
            "Item": "Same-topic pairs without one shared paragraph (counted, not listed)",
            "Value": no_paragraph,
        },
        {"Item": "Recurring series (fund notices and the like)", "Value": len(result.series)},
        {"Item": "Series pairs set aside (not duplicates)", "Value": result.series_pairs},
        {
            "Item": "Pairs across two series or templates set aside",
            "Value": result.cross_series_pairs,
        },
        {
            "Item": "High-scoring pairs without paragraph evidence set aside",
            "Value": result.unsupported_pairs,
        },
        *review_rows,
        {"Item": "Matching passages listed (paragraph pairs)", "Value": len(passage_rows)},
        {"Item": "Embedding model", "Value": result.model},
        {
            "Item": "Search figures used",
            "Value": (seo.source if seo and seo.source else "")
            or "none in the project: survivors chosen by canonical, indexing and content",
        },
        {"Item": "Pair list capped", "Value": "yes" if result.capped else "no"},
    ]
    summary = Table(
        name="Summary",
        columns=["Item", "Value"],
        rows=summary_rows,
        widths={"Item": 60, "Value": 40},
    )
    method = Table(
        name="Method",
        columns=["Step", "Meaning"],
        rows=[{"Step": k, "Meaning": v} for k, v in METHOD_ROWS],
        wrap_columns=frozenset({"Meaning"}),
        widths={"Step": 36, "Meaning": 120},
    )
    return [
        summary,
        similar,
        _split_long(passage_sheet, "Text on A", "Text on B"),
        _page_rows(result.pages, series_names, seo),
        _standing_rows(result),
        method,
    ]


def semantic_guide(tables: Sequence[Table], project: str = "the client") -> BookGuide:
    """What the semantic workbook's Summary and Logic used sheets say."""
    by_name = {t.name: t for t in tables}
    facts = [(str(r["Item"]), r["Value"]) for r in by_name["Summary"].rows]
    value = dict(facts)
    pages = value.get("Pages read", 0)
    moved = value.get("Pairs with the same wording, listed in the duplication report instead", 0)
    return BookGuide(
        title=f"{project} website: similar content check, in plain English",
        does=(
            f"We read {pages} pages and compared every page with every other page by meaning: "
            "pages that say the same thing in different words, which a word-matching check "
            "misses. Disclaimers, the 'About us' paragraph of press releases, sign-up text "
            "and other sections meant to repeat were taken out first, so no pair is formed "
            f"because of them. {moved} pairs that share the same wording are in the "
            "duplication report instead."
        ),
        point=(
            "Most rows are two pages on one subject (blue, low priority: link them). Green "
            "rows say the same content twice and are worth merging or rewriting. Yellow rows "
            "need an analyst: the rules could not decide alone. Grey rows are already handled "
            "or have no shared paragraph."
        ),
        recommend=(
            "Start with the green rows on Similar content: merge the page into the Survivor "
            "URL and 301 it, or rewrite it for its own intent. Then read the yellow rows. "
            "Matching passages shows the paragraphs behind each pair and the topic they share."
        ),
        sheets=[
            SheetGuide(
                "Similar content",
                "Pairs of pages that say the same thing in other words (Copy, High) or cover "
                "the same topic (Moderate), each with an SEO action and a first review.",
                "A pair of pages close in meaning",
                SIMILAR_CONTENT_COMMENTS,
                "Meaning score on each page's own content (standing text out); wording "
                "duplicates sent to the duplication report; first review by the rules below.",
            ),
            SheetGuide(
                "Matching passages",
                "The paragraphs behind each pair: the topic both share, the topic on each page, "
                "what page A says and where page B says the same, and how reworded they are.",
                "A paragraph of page A and the paragraph of page B that says the same",
                PASSAGE_COMMENTS,
                "Paragraph pairs scoring 0.75 or more, each paragraph used once.",
                verdicts=False,
            ),
        ],
        reference=[
            ("All pages", "Every page read, with its words, own content and search figures."),
            (
                "Standing text removed",
                "Sections meant to repeat, taken out before any score (every version counted).",
            ),
        ],
        method=METHOD_ROWS,
        rules=SEMANTIC_RULES,
        facts=facts,
    )


PASSAGE_COMMENTS: dict[str, str] = {
    "Tier": "The pair's tier (Copy, High, Moderate).",
    "URL A": "First page of the pair.",
    "URL B": "Second page of the pair.",
    "Passage": "Number of the passage within the pair (page A's reading order).",
    "Topic both share": "What the two paragraphs are both about.",
    "Topic on A": (
        "The topic of page A's paragraph: the heading above it or the page title when that "
        "fits the paragraph, otherwise a topic written from the paragraph."
    ),
    "Topic on B": "The same for page B's paragraph.",
    "Text on A": "The paragraph on page A.",
    "Text on B": "The paragraph on page B that says the same thing.",
    "Passage meaning score": "How close the two paragraphs are in meaning (0 to 1).",
    "Wording": (
        "Same wording, partly reworded, or reworded (same meaning): the last is what "
        "word-matching misses."
    ),
    "Topics come from": (
        "Heading, page title, written (by the in-house AI model from the passage), reviewed "
        "(named after reading the passage) or shared words (no model was available)."
    ),
    "Page meaning score": "The pair's score on the whole page.",
}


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
        "How close the two pages are in meaning.\n"
        "- Copy (0.95+): the same content with small changes\n"
        "- High (0.85-0.95): the same content written differently\n"
        "- Moderate (0.70-0.85): the same topic, different content\n"
        "Pages with the same wording are in the duplication report."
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
    "Shared topics": "What the matching paragraphs of the two pages are about.",
    "Matching passages": (
        "How many paragraphs of one page say what a paragraph of the other says (0.75 or "
        "more). The Matching passages sheet shows them."
    ),
    "GSC clicks A (3 months)": "Search Console clicks of URL A over the last 3 months.",
    "GSC impressions A (3 months)": "Search Console impressions of URL A over the last 3 months.",
    "GSC clicks B (3 months)": "Search Console clicks of URL B over the last 3 months.",
    "GSC impressions B (3 months)": "Search Console impressions of URL B over the last 3 months.",
    VERDICT_COLUMN: (
        "First review: Worth working, Needs analyst review (yellow), Low priority or False "
        "positive. Pick another from the drop-down to change it."
    ),
    REASON_COLUMN: "Why the row got its first review, in plain words.",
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
    "GSC clicks (3 months)": "Search Console clicks over the last 3 months.",
    "GSC impressions (3 months)": "Search Console impressions over the last 3 months.",
    "Standing text words": (
        "Words in sections meant to repeat (menus, disclaimers, about us, sign-up text), "
        "taken out before scoring."
    ),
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
