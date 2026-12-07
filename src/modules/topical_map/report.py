"""The topical map's workbook.

The first sheet says what every other sheet is for; every sheet repeats what to review and
why above its headers. Totals are computed from the rows, so the text and the tables agree.
A sheet with nothing to show is left out.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from src.modules.content_processor.export.tabular import Cell, Table, url_list
from src.modules.topical_map.models import (
    CoverageRow,
    Keyword,
    PlannedPage,
    SitePage,
    ThemeDef,
    TopicalMap,
)
from src.modules.topical_map.plan import client_position

__all__ = ["topical_tables"]

Row = dict[str, Cell]
GAPS = ("Missing", "Articles only", "Competitors stronger")
STATUS_MARKS = {
    "Covered": "good",
    "Enough pages, ranks well": "good",
    "Only the client": "good",
    "Enough pages, ranks poorly": "check",
    "Some pages missing": "check",
    "Competitors stronger": "check",
    "Ranks poorly": "check",
    "Articles only": "check",
    "Missing": "bad",
    "Pages missing": "bad",
}
SURE_MARKS = {"High": "good", "Medium": "check", "Low": "bad"}


@dataclass(frozen=True)
class _Guide:
    shows: str
    differs: str
    helps: str
    review: str
    why: str


GUIDES: dict[str, _Guide] = {
    "Theme structure": _Guide(
        "The whole subject map as a tree: product line (L0), theme (L1), sub-theme (L2), with the "
        "number of client and competitor URLs on each",
        "The only sheet with totals for every level. No single keywords or pages",
        "Agree the structure with the client, and see at a glance how much content each theme has",
        "Names and nesting: would the client's sales team recognise them? Filter Level = L1 first",
        "Every other sheet uses these themes, so a wrong theme here is wrong everywhere",
    ),
    "Coverage gaps": _Guide(
        "Each sub-theme compared: client pages against each competitor's pages, with a status",
        "About whole subjects, not single searches. Competitors ahead is about single searches",
        "Shows where the client has enough pages, and where competitors have pages and it has none",
        "Rows marked Missing or Articles only. Open the competitor's page and the \"closest "
        'client page" to confirm the gap',
        "These are the subjects where competitors can win a buyer the client never meets",
    ),
    "Missing pages": _Guide(
        "Pages a competitor has and the client does not, with the competitor's URL as proof",
        "Coverage gaps compares whole subjects. This names the exact page that is missing",
        "The list of new pages to propose to the client, each with an example to beat",
        'Open the "Closest client page". If it already answers the search, improve it instead',
        "A competitor already earns these visitors, and the client has nothing to show them",
    ),
    "Page plan": _Guide(
        "Every page the client should have (L3): keep, improve or build, in working order",
        "The to-do list. Coverage gaps says where, this says exactly which page",
        "Brief writers and developers: heading, address, keywords, reasons and content focus",
        "Tier 1 and Do first rows: is the page type right, and is the existing URL the right one?",
        "Two pages for one subject compete with each other; one clear owner per subject ranks best",
    ),
    "Competitors ahead": _Guide(
        "Searches where a competitor is on page one of Google and the client is not",
        "One row per search, with both positions and both URLs",
        "Proof for the client, and targets for improving the client URL named in the row",
        'Rows where "Client URL is" says it ranks: the page exists, so improving it is quickest',
        "Searches between position 11 and 30 usually need the least work to reach page one",
    ),
    "Keywords": _Guide(
        "Every relevant search with its theme, page, volume, difficulty and positions",
        "The full evidence behind all the totals",
        "Filter by theme or page to get the keyword list for a brief",
        'Spot-check that searches sit in the right theme. The "Check" column names doubtful ones',
        "Volumes and page choices are only as good as the sorting of the searches",
    ),
    "Client URLs": _Guide(
        "Every page found on the client's website, with the theme it belongs to",
        "The client's real pages today. Page plan is what should exist",
        "Content inventory: find duplicates, thin themes and pages that belong nowhere",
        'Pages without a theme, and several main pages under one sub-theme ("Page kind" = Main)',
        "Several pages on one subject split their rankings; pages without a theme may be outdated",
    ),
    "Competitor URLs": _Guide(
        "Competitor pages that are known to exist, with the theme they belong to",
        "The proof behind Coverage gaps. It is not a full list of their websites",
        "Examples to learn from when briefing a missing page",
        "The pages with the most keywords in the themes you plan to build",
        "They show what Google already rewards for that subject",
    ),
    "Paid to organic": _Guide(
        "Searches the client pays for in Google Ads",
        "Only searches with ad costs",
        "Find where a page could replace paid clicks",
        "High cost and a poor organic position",
        "Ranking for them can lower the ad budget",
    ),
    "Near me": _Guide(
        'Searches with "near me"',
        "Local searches only",
        "Plan local pages and Google Business Profile work",
        "Whether the client serves people locally",
        "Google answers these mostly with its map results",
    ),
    "Needs review": _Guide(
        "Searches whose sorting two methods disagree about",
        "A short list to decide by hand. The other searches raised no doubt",
        "Correct the sorting once: later reports keep the correction",
        "The theme of each row, biggest searches first",
        "A large search in the wrong place changes priorities",
    ),
    "Set aside": _Guide(
        "Searches left out of the plan, each with the reason",
        "The opposite of Keywords",
        "Shows the client that nothing was dropped silently",
        "The biggest ones: is any of them relevant after all?",
        "A wrongly removed search is a missed page",
    ),
    "How themes were made": _Guide(
        "The method step by step, and tests of how certain the list of themes is",
        "About the method, not the findings",
        "Answers the client's question: why these themes and why this many?",
        "Themes with low certainty: decide whether to merge or split them",
        "The number of themes is partly a choice; this shows where the choice is open",
    ),
    "Sources and limits": _Guide(
        "Which data was used, what was missing, and how the figures are calculated",
        "The small print",
        "Check it before quoting a number to the client",
        "Sources marked missing or refused",
        "Adding one can change priorities",
    ),
}


def _blank(value: float | int | None) -> Cell:
    return "" if value is None else value


def _table(
    name: str,
    rows: list[Row],
    wide: Mapping[str, float] | None = None,
    marks: Mapping[str, Mapping[str, str]] | None = None,
) -> Table:
    guide = GUIDES[name]
    columns = list(rows[0]) if rows else []
    widths = {c: (wide or {}).get(c, max(11.0, min(16.0, len(c) * 0.8))) for c in columns}
    return Table(
        name=name,
        columns=columns,
        rows=rows,
        widths=widths,
        guide=(f"What to review: {guide.review}.", f"Why: {guide.why}."),
        marks=marks or {},
    )


def _urls(pages: Iterable[SitePage]) -> dict[tuple[str, str, str], Counter[str]]:
    """(website, theme id, sub-theme) -> page kinds."""
    out: dict[tuple[str, str, str], Counter[str]] = defaultdict(Counter)
    for p in pages:
        if p.theme_id and p.kind != "company":
            out[p.website, p.theme_id, p.subtheme][p.kind] += 1
    return out


def _sure(share: float | None) -> str:
    if share is None:
        return "Not tested"
    return "High" if share >= 0.7 else "Medium" if share >= 0.45 else "Low"


def _theme_status(rows: Sequence[CoverageRow]) -> str:
    """Has the client enough pages, and do they rank? Sub-themes count by their searches."""
    total = sum(r.demand + 50 for r in rows) or 1
    present = sum(r.demand + 50 for r in rows if r.status not in (*GAPS[:2], "No pages")) / total
    ranking = sum(r.demand + 50 for r in rows if r.status in ("Covered", "Only the client")) / total
    if present < 0.8:
        return "Pages missing" if present < 0.5 else "Some pages missing"
    return "Enough pages, ranks well" if ranking >= 0.6 else "Enough pages, ranks poorly"


def _structure(found: TopicalMap) -> list[Row]:
    by_theme: dict[str, list[CoverageRow]] = defaultdict(list)
    for r in found.coverage:
        by_theme[r.theme_id].append(r)
    plans: dict[tuple[str, str], list[PlannedPage]] = defaultdict(list)
    for p in found.pages:
        plans[p.theme_id, p.subtheme].append(p)

    def row(level: str, names: tuple[str, str, str], rows: Sequence[CoverageRow], more: Row) -> Row:
        pages = [p for r in rows for p in plans[r.theme_id, r.subtheme]]
        rivals = {
            f"{n} URLs": sum(sum(r.rivals.get(n, (0, 0))) for r in rows)
            for n in found.competitor_domains.values()
        }
        return {
            "Level": level,
            "Product line (L0)": names[0],
            "Theme (L1)": names[1],
            "Sub-theme (L2)": names[2],
            "Coverage": more.get("Coverage", ""),
            "Client URLs": sum(r.client_main + r.client_articles for r in rows),
            "of which main pages": sum(r.client_main for r in rows),
            "of which articles": sum(r.client_articles for r in rows),
            **rivals,
            "Pages planned (L3)": len(pages),
            "Pages to build": sum(p.action == "Build" for p in pages),
            "of which competitors have": sum(p.missing for p in pages),
            "Keywords": sum(p.keywords for p in pages),
            "Monthly searches": sum(p.demand for p in pages),
            "Extra visits in reach": round(sum(p.extra_visits for p in pages)),
            "Client keywords on page one": sum(p.client_top10 for p in pages),
            "Business fit": more.get("Business fit", ""),
            "Certainty of the theme": more.get("Certainty", ""),
            "What belongs here": more.get("What belongs here", ""),
        }

    suites: dict[str, list[ThemeDef]] = defaultdict(list)
    for t in found.themes.themes:
        if by_theme[t.theme_id]:
            suites[t.suite or "Other"].append(t)

    def size(rows: Iterable[CoverageRow]) -> int:
        return -sum(r.client_main + r.client_articles + r.demand // 100 for r in rows)

    out: list[Row] = []
    order = sorted(suites, key=lambda s: size(r for t in suites[s] for r in by_theme[t.theme_id]))
    for suite in order:
        themes = suites[suite]
        rows = [r for t in themes for r in by_theme[t.theme_id]]
        out.append(row("L0", (suite, "", ""), rows, {"Coverage": _theme_status(rows)}))
        for t in sorted(themes, key=lambda t: size(by_theme[t.theme_id])):
            rows = by_theme[t.theme_id]
            more: Row = {
                "Coverage": _theme_status(rows),
                "Business fit": t.fit,
                "Certainty": _sure(found.confidence.themes.get(t.theme_id)),
                "What belongs here": t.description,
            }
            out.append(row("L1", (suite, t.name, ""), rows, more))
            out += [
                row("L2", (suite, t.name, r.subtheme), [r], {"Coverage": r.status})
                for r in sorted(rows, key=lambda r: -r.demand)
            ]
    return out


def _missing_pages(found: TopicalMap) -> list[Row]:
    only = {"main": "A page on something close", "article": "Only an article on something close"}
    return [
        {
            "Build #": p.build,
            "Product line (L0)": p.suite,
            "Theme (L1)": p.theme,
            "Sub-theme (L2)": p.subtheme,
            "Missing page (L3)": p.name,
            "Page type": p.page_type,
            "Business fit": p.fit,
            "Primary keyword": p.primary_keyword,
            "Monthly searches": p.demand,
            "Difficulty": _blank(p.difficulty),
            "Competitor with a page": p.competitor,
            "Competitor position": _blank(p.competitor_position),
            "Competitor URL": p.competitor_url,
            "Client position": p.client_position or "Not ranking",
            "What the client has": only.get(p.closest_kind, "Nothing close"),
            "Closest client page": p.closest,
            "New URL": p.suggested_path,
        }
        for p in found.pages
        if p.missing
    ]


def _coverage(found: TopicalMap, site: Sequence[SitePage]) -> list[Row]:
    mine: dict[tuple[str, str], list[str]] = defaultdict(list)
    for p in site:
        if p.website == "client" and p.theme_id and p.kind != "company":
            mine[p.theme_id, p.subtheme].append(p.url)
    order = {
        s: i
        for i, s in enumerate((*GAPS, "Ranks poorly", "Covered", "Only the client", "No pages"))
    }
    rows = sorted(found.coverage, key=lambda r: (order[r.status], -r.demand))
    return [
        {
            "Status": r.status,
            "Certainty": r.confidence,
            "Product line (L0)": r.suite,
            "Theme (L1)": r.theme,
            "Sub-theme (L2)": r.subtheme,
            "Monthly searches": r.demand,
            "Client main pages": r.client_main,
            "Client articles": r.client_articles,
            **{
                f"{n} {kind}": r.rivals.get(n, (0, 0))[i]
                for n in found.competitor_domains.values()
                for i, kind in enumerate(("main pages", "articles"))
            },
            "Client keywords on page one": r.client_top10,
            "Best competitor's keywords on page one": r.rivals_top10,
            "Why": r.why,
            "Closest client page": r.closest,
            "Page URLs": url_list(mine[r.theme_id, r.subtheme], "Client URLs"),
            **{f"{n} page (proof)": r.proof.get(n, "") for n in found.competitor_domains.values()},
        }
        for r in rows
    ]


def _seo_reason(p: PlannedPage) -> str:
    rival = (
        f" {p.competitor} is at position {p.competitor_position}."
        if p.competitor and p.competitor_position
        else ""
    )
    level = f"difficulty {p.difficulty:.0f}" if p.difficulty is not None else "difficulty unknown"
    return (
        f"Demand: {p.demand:,} searches a month, {level}. Intent: {p.page_type.lower()}, "
        f"{ {'BOFU': 'ready to choose', 'MOFU': 'comparing', 'TOFU': 'learning'}[p.funnel] }. "
        f"Score: {p.score:,.0f}.{rival}"
    )


def _business_reason(p: PlannedPage) -> str:
    parts = [f"Buyer: {p.buyer}." if p.buyer else "", f"Value: {p.value}." if p.value else ""]
    return " ".join(x.replace("..", ".") for x in [*parts, f"Fit: {p.fit}."] if x)


def _page_row(p: PlannedPage) -> Row:
    focus = p.focus or [f'Answer "{w}"' for w in [p.primary_keyword, *p.also_targets[:3]]]
    crumbs = list({c.casefold(): c for c in (p.suite, p.theme, p.subtheme, p.name)}.values())
    return {
        "Build #": p.build,
        "When": p.phase,
        "Tier": p.tier,
        "What to do": p.action,
        "Product line (L0)": p.suite,
        "Theme (L1)": p.theme,
        "Sub-theme (L2)": p.subtheme,
        "Page (L3)": p.name,
        "Heading (H1)": p.h1,
        "Client URL": p.url,
        "New URL (if to build)": p.suggested_path,
        "Breadcrumb": " > ".join(["Home", *(c for c in crumbs if c)]),
        "Page type": p.page_type,
        "Primary keyword": p.primary_keyword,
        "Also targets": " | ".join(p.also_targets[:30]),
        "Keywords": p.keywords,
        "Monthly searches": p.demand,
        "Difficulty": _blank(p.difficulty),
        "Score": p.score,
        "Client position": _blank(p.client_position),
        "Extra visits in reach": p.extra_visits,
        "Closest competitor": p.competitor,
        "Competitor position": _blank(p.competitor_position),
        "Competitor URL": p.competitor_url,
        "SEO reason": _seo_reason(p),
        "Business reason": _business_reason(p),
        "Content focus": "; ".join(focus),
        "Why now": p.why,
        "Notes": "; ".join(p.notes),
    }


def _certain(found: TopicalMap) -> list[Row]:
    c = found.confidence
    kept = len(found.themes.themes)

    def share(value: float | None) -> str:
        return "not tested" if value is None else f"{value:.0%}"

    rows: list[tuple[str, str, Cell, str]] = [
        ("Method", "1. Collect", int(found.stats["keywords"]), "searches from Google rankings, "
         "Search Console, exports and competitors, with plurals and word orders joined"),
        ("Method", "2. Suggest themes", kept, "Claude reads what the client sells and the biggest "
         "searches, and names subjects that each deserve one main page and do not overlap"),
        ("Method", "3. Product lines (L0)", len({t.suite for t in found.themes.themes}),
         "each theme is placed under one of the client's product lines"),
        ("Method", "4. Sort the searches", int(found.stats["keywords"] - found.stats["set_aside"]),
         "every search goes to one theme, or is set aside with a reason; a second, local method "
         "checks the sorting without seeing the answer"),
        ("Method", "5. Sub-themes (L2) and pages (L3)", len(found.pages), "searches that one page "
         "can answer form a page, and related pages form a sub-theme"),
        ("Method", "6. Sort the URLs", int(found.stats["client_pages"]), "every client page and "
         "every known competitor page is placed in a sub-theme by its title and address"),
    ]  # fmt: skip
    if c.reruns:
        alike = sum(c.rerun_agreement) / len(c.rerun_agreement)
        rows += [
            ("Certainty", "Is this the right number of themes?",
             ", ".join(map(str, c.reruns)),
             f"themes were found when the question was asked {len(c.reruns)} more times, each "
             f"time from half of the searches and without seeing this list. This list has {kept}"),
            ("Certainty", "Do the themes come back?", share(alike), "of a sample of searches were "
             "sorted the same way under the new lists. 100% is not expected: a theme may be split "
             "in two, or two joined, without being wrong"),
        ]  # fmt: skip
    rows.append(
        ("Certainty", "Does a second method agree?", share(c.local_agreement),
         "of the searches were put in the same theme by a local method that only saw the others")
    )  # fmt: skip
    if c.team_agreement is not None:
        rows.append(
            ("Certainty", "Do the team's own groups agree?", share(c.team_agreement),
             f"of {c.team_keywords} searches the team had grouped by hand into {c.team_groups} "
             "groups stay together with their group")
        )  # fmt: skip
    rows.append(
        ("Certainty", "Do the themes cover the website?", share(c.pages_placed),
         "of the client's subject pages fit one of the themes"
         + (f". Most common words on the rest: {', '.join(c.leftovers[:8])}" if c.leftovers else "")
         )
    )  # fmt: skip
    for t in sorted(found.themes.themes, key=lambda t: c.themes.get(t.theme_id, 1.0)):
        value = c.themes.get(t.theme_id)
        if value is None:
            continue
        moved = c.moved.get(t.theme_id)
        rows.append(
            ("Each theme", t.name, share(value), f"{_sure(value)} certainty: this share of its "
             "searches stayed together under the new lists"
             + (f'. The new lists put many of them in "{moved}"' if moved else ""))
        )  # fmt: skip
    rows += [
        ("Competitor pages", "How do we know they exist?", "", "A competitor page is counted only "
         "when its address ranks in Google for at least one search (from SEO tools). A page that "
         "ranks exists, so scraping the website is not needed"),
        ("Competitor pages", "What is never claimed?", "", "That a competitor has no page. Pages "
         "that rank for nothing are not in these lists, so real competitor numbers can be higher"),
        ("Competitor pages", "How do we know the client has none?", "", "The client's list is "
         "complete: sitemap, scrape and Google rankings together. Each gap also names the closest "
         "client page, so a person can confirm it"),
    ]  # fmt: skip
    return [
        {"Part": a, "Step or question": b, "Result": d, "What it means": e} for a, b, d, e in rows
    ]


def _summary(found: TopicalMap, tables: Sequence[Table]) -> Table:
    status: dict[str, list[CoverageRow]] = defaultdict(list)
    for r in found.coverage:
        status[r.theme].append(r)
    overall = {t: _theme_status(rows) for t, rows in status.items()}
    gaps = Counter(r.status for r in found.coverage)
    missing = sorted((r for r in found.coverage if r.status in GAPS[:2]), key=lambda r: -r.demand)
    absent = sorted((p for p in found.pages if p.missing), key=lambda p: p.build)
    urls = sum(r.client_main + r.client_articles for r in found.coverage)
    lines = [
        f"Topical map, {found.built_at:%d %B %Y}, market {found.database.upper()}",
        f"{len(found.themes.themes)} themes in {len(found.coverage)} sub-themes hold {urls:,} "
        f"client URLs. {len(found.pages)} pages are planned: "
        f"{sum(bool(p.url) for p in found.pages)} exist and "
        f"{sum(p.action == 'Build' for p in found.pages)} are to build.",
    ]
    for label in ("Enough pages, ranks well", "Enough pages, ranks poorly", "Some pages missing"):
        named = [t for t, s in overall.items() if s == label]
        if named:
            lines.append(f"{label}: {', '.join(named)}.")
    lacking = [t for t, s in overall.items() if s == "Pages missing"]
    if lacking:
        lines.append(f"Pages missing: {', '.join(lacking)}.")
    if missing:
        lines.append(
            f"Competitors have pages and the client has none (or only articles) on "
            f"{gaps['Missing'] + gaps['Articles only']} sub-themes. The biggest: "
            + ", ".join(r.subtheme for r in missing[:6]) + "."
        )  # fmt: skip
    if absent:
        lines.append(
            f"On {len(absent)} single pages a competitor has a page and the client does not. The "
            f"first: {', '.join(p.name for p in absent[:6])}."
        )
    if not found.themes.approved:
        lines.append("The themes are suggestions: nobody on the team has approved them yet.")
    rows: list[Row] = []
    for t in tables:
        g = GUIDES[t.name]
        rows.append(
            {
                "Sheet": t.name,
                "Rows": len(t.rows),
                "What it shows": g.shows,
                "How it differs from the others": g.differs,
                "How it helps": g.helps,
                "What to review": g.review,
                "Why review it": g.why,
            }
        )
    wide = dict.fromkeys(rows[0], 46.0) | {"Sheet": 22.0, "Rows": 8.0}
    return Table(
        name="Summary",
        columns=list(rows[0]),
        rows=rows,
        widths=wide,
        wrap_columns=frozenset(rows[0]),
        guide=tuple(lines),
    )


def topical_tables(
    found: TopicalMap, keywords: Sequence[Keyword], site: Sequence[SitePage] = ()
) -> list[Table]:
    """Every sheet of the workbook."""
    pages = {p.page_id: p for p in found.pages}
    kept = sorted(
        (k for k in keywords if k.page_id and not k.excluded), key=lambda k: -(k.volume or 0)
    )
    excluded = sorted((k for k in keywords if k.excluded), key=lambda k: -(k.volume or 0))
    places = {k.keyword: client_position(k, found.client_domains) for k in kept}
    floor = found.stats.get("client_floor") or 0
    same: dict[str, str] = {}  # the biggest way of typing each search
    for k in kept:
        same.setdefault(k.group, k.keyword)
    suites = {t.theme_id: t.suite for t in found.themes.themes}
    names = {t.theme_id: t.name for t in found.themes.themes}

    def base(k: Keyword) -> Row:
        page, place = pages.get(k.page_id), places.get(k.keyword)
        position: Cell = "Not in the data"
        if place:
            position = place[0]
        elif k.checked or (floor and (k.list_volume or 0) >= floor):
            position = "Not in top 100"
        url, basis = "", "No page yet"
        if place and place[1]:
            url, basis = place[1], "Ranks for this search"
        elif page is not None and page.url:
            url, basis = page.url, "Should rank (about the subject)"
        elif page is not None and page.closest:
            url = page.closest
            basis = (
                "May already cover it: check" if page.overlap else "No page yet: closest one shown"
            )
        return {
            "Product line (L0)": page.suite if page else "",
            "Theme (L1)": page.theme if page else "",
            "Sub-theme (L2)": page.subtheme if page else "",
            "Page (L3)": page.name if page else "",
            "Keyword": k.keyword,
            "Monthly searches": _blank(k.volume),
            "Difficulty": _blank(k.difficulty),
            "Client position": position,
            "Client URL": url or "No page yet",
            "Client URL is": basis,
        }

    def rivals(k: Keyword) -> Row:
        out: Row = {}
        for d, name in found.competitor_domains.items():
            place = k.positions.get(d)
            out[f"{name} position"] = _blank(place[0] if place else None)
            out[f"{name} URL"] = place[1] if place else ""
        return out

    wide = {
        "Product line (L0)": 22, "Theme (L1)": 28, "Sub-theme (L2)": 28, "Page (L3)": 36,
        "Keyword": 38, "Client URL": 58, "Client URL is": 32, "Client position": 16,
        "Why": 70, "Notes": 60,
        "What belongs here": 80, "Closest client page": 58, "Page URLs": 58,
        "Heading (H1)": 40, "URL": 70,
        "Title": 60, "New URL (if to build)": 40, "Breadcrumb": 60, "Primary keyword": 32,
        "Also targets": 60, "Competitor URL": 58, "SEO reason": 70, "Business reason": 70,
        "Content focus": 70, "Why now": 60, "Check": 44, "Why it was set aside": 46,
        "Found in": 32, "Step or question": 38, "What it means": 120, "Source": 40,
        "Details": 110, "What it adds": 50, "Coverage": 27, "Status": 20, "Part": 18,
        "Should serve the page": 36, "Missing page (L3)": 36, "New URL": 40,
        "What the client has": 32, "Competitor with a page": 18,
        **{f"{n} URL": 56 for n in found.competitor_domains.values()},
        **{f"{n} page (proof)": 56 for n in found.competitor_domains.values()},
    }  # fmt: skip
    status = {"Status": STATUS_MARKS, "Coverage": STATUS_MARKS, "Certainty": SURE_MARKS}
    ahead = [
        {**base(k), **rivals(k)}
        for k in kept
        if (places[k.keyword] or (101, ""))[0] > 10
        and any(d in k.positions and k.positions[d][0] <= 10 for d in found.competitor_domains)
    ]
    owner = {p.url: p for p in found.pages if p.url}

    def address(p: SitePage, name: str) -> Row:
        kind = {"main": "Main", "article": "Article", "company": "Company"}[p.kind]
        out: Row = {
            "Product line (L0)": suites.get(p.theme_id, ""),
            "Theme (L1)": names.get(p.theme_id, "Company page" if kind == "Company" else "None"),
            "Sub-theme (L2)": p.subtheme,
            "Page kind": kind,
            "URL": p.url,
            "Title": p.title,
        }
        if name:
            return {"Competitor": name, **out, "Keywords it ranks for": p.keywords}
        page = owner.get(p.url)
        return {**out, "Should serve the page": page.name if page else ""}

    def by_theme(p: SitePage) -> tuple[bool, str, str, int, str]:
        return (not p.theme_id, names.get(p.theme_id, ""), p.subtheme, -p.keywords, p.url)

    mine = sorted((p for p in site if p.website == "client"), key=by_theme)
    theirs = sorted((p for p in site if p.website != "client"), key=by_theme)
    paid = sorted((k for k in kept if k.ads_cost), key=lambda k: -(k.ads_cost or 0))
    doubtful = [k for k in [*kept, *excluded] if k.review]
    sources: list[Row] = [
        {
            "Source": s.name,
            "State": s.state,
            "Keywords": s.keywords or "",
            "Details": s.detail,
            "What it adds": s.gives if s.state in ("missing", "refused") else "",
        }
        for s in found.sources
    ]
    sources += [
        {"Source": "Note", "State": "", "Keywords": "", "Details": n, "What it adds": ""}
        for n in [*found.notes, *_LOGIC]
    ]
    tables = [
        _table("Theme structure", _structure(found), wide, status),
        _table("Coverage gaps", _coverage(found, site), wide, status),
        _table("Missing pages", _missing_pages(found), wide),
        _table("Page plan", [_page_row(p) for p in found.pages], wide),
        _table("Competitors ahead", ahead, wide),
        _table(
            "Keywords",
            [
                {
                    **base(k),
                    "CPC ($)": _blank(k.cpc),
                    "Search Console impressions": _blank(k.gsc_impressions),
                    **{
                        f"{name} position": _blank(k.positions[d][0] if d in k.positions else None)
                        for d, name in found.competitor_domains.items()
                    },
                    "Same search as": same[k.group] if same[k.group] != k.keyword else "",
                    "Found in": ", ".join(k.sources),
                    "Check": k.review,
                }
                for k in kept
            ],
            wide,
        ),
        _table("Client URLs", [address(p, "") for p in mine], wide),
        _table(
            "Competitor URLs",
            [address(p, found.competitor_domains.get(p.website, p.website)) for p in theirs],
            wide,
        ),
        _table(
            "Paid to organic",
            [
                {
                    **base(k),
                    "Ads cost": _blank(k.ads_cost),
                    "Ads clicks": _blank(k.ads_clicks),
                    "Ads conversions": _blank(k.ads_conversions),
                }
                for k in paid
            ],
            wide,
        ),
        _table("Near me", [base(k) for k in kept if k.near_me], wide),
        _table(
            "Needs review",
            [
                {
                    "Keyword": k.keyword,
                    "Monthly searches": _blank(k.volume),
                    "Placed in (L1)": names.get(k.theme_id, "Set aside"),
                    "Check": k.review,
                }
                for k in sorted(doubtful, key=lambda k: -(k.volume or 0))
            ],
            wide | {"Placed in (L1)": 32},
        ),
        _table(
            "Set aside",
            [
                {
                    "Keyword": k.keyword,
                    "Monthly searches": _blank(k.volume),
                    "Why it was set aside": k.excluded,
                    "Found in": ", ".join(k.sources),
                }
                for k in excluded
            ],
            wide,
        ),
        _table("How themes were made", _certain(found), wide),
        _table("Sources and limits", sources, wide),
    ]
    tables = [t for t in tables if t.rows]
    return [_summary(found, tables), *tables]


_LOGIC = (
    "Plurals and other word orders of one search are separate rows but count once in every total.",
    "A blank figure means no source gave it. It is never treated as zero.",
    '"Not in top 100": the ranking tool knows this search, lists every search of that size the '
    'client ranks for, and this one is missing. "Not in the data": the tool does not say.',
    "Score = searches in reach x (100 - difficulty) / 100, with 50 for an unknown difficulty. Tier "
    "1 from 1,000, Tier 2 from 250.",
    "Order of the page plan = extra visits x business fit (1, 0.6, 0.3) x closeness to buying (1, "
    "0.7, 0.4) / effort (fix 0.7, improve 1, defend 1.5, build 2).",
    "Extra visits assume position 3 under difficulty 25, 4 under 40, 6 under 60 or unknown, else "
    "9. They are estimates, not promises.",
    "Coverage: Missing = only competitors have pages. Articles only = competitors have selling "
    "pages, the client has articles. Competitors stronger = the client has pages, but a competitor "
    "has more than twice as many keywords on page one. Ranks poorly = the client has pages, but "
    "under 25% of the searches are on page one.",
    "A theme has enough pages when sub-themes with client pages hold at least 80% of its searches. "
    "It ranks well when covered sub-themes hold at least 60%.",
)
