"""The topical map's workbook, in the analysts' layout.

Every total is computed from the rows of the sheets, so the text and the tables agree.
A sheet with nothing to show is left out; "Sources and limits" says what is missing.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence

from src.modules.content_processor.export.tabular import Cell, Table
from src.modules.topical_map.models import Keyword, PlannedPage, TopicalMap
from src.modules.topical_map.plan import client_position

__all__ = ["topical_tables"]

Row = dict[str, Cell]


def _blank(value: float | int | None) -> Cell:
    return "" if value is None else value


def _table(
    name: str, rows: list[Row], wide: Mapping[str, float] | None = None, wrap: Sequence[str] = ()
) -> Table:
    return Table(
        name=name,
        columns=list(rows[0]) if rows else [],
        rows=rows,
        widths=wide or {},
        wrap_columns=frozenset(wrap),
    )


def _band(position: int | None) -> str:
    if position is None:
        return "not found"
    for top, words in ((3, "1-3"), (10, "4-10"), (20, "11-20"), (50, "21-50")):
        if position <= top:
            return words
    return "51+"


def _page_row(p: PlannedPage) -> Row:
    return {
        "Theme": p.theme,
        "Page": p.name,
        "What to do": p.action,
        "When": p.phase,
        "Priority": p.priority,
        "Page type": p.page_type,
        "Business fit": p.fit,
        "Funnel": p.funnel,
        "Existing URL": p.url,
        "How it was matched": p.url_basis,
        "Suggested path": p.suggested_path,
        "Primary keyword": p.primary_keyword,
        "Also targets": " | ".join(p.also_targets[:30]),
        "Keywords": p.keywords,
        "Monthly searches": p.demand,
        "Difficulty": _blank(p.difficulty),
        "Client position": _blank(p.client_position),
        "Extra visits in reach": p.extra_visits,
        "Closest competitor": p.competitor,
        "Competitor position": _blank(p.competitor_position),
        "Competitor URL": p.competitor_url,
        "Why": p.why,
        "Notes": "\n".join(p.notes),
    }


def _themes(found: TopicalMap) -> list[Row]:
    rows: list[Row] = []
    for t in found.themes.themes:
        pages = [p for p in found.pages if p.theme_id == t.theme_id]
        if not pages:
            continue
        known = [(p.difficulty, p.demand + 1) for p in pages if p.difficulty is not None]
        weight = sum(w for _, w in known)
        rows.append(
            {
                "Theme": t.name,
                "Business fit": t.fit,
                "Pages": len(pages),
                "Keywords": sum(p.keywords for p in pages),
                "Monthly searches": sum(p.demand for p in pages),
                "Average difficulty": round(sum(d * w for d, w in known) / weight, 1)
                if weight
                else "",
                "Pages that exist": sum(bool(p.url) for p in pages),
                "Pages to build": sum(p.action == "Build" for p in pages),
                "Client searches on page one": sum(p.client_top10 for p in pages),
                "Competitor places on page one": sum(p.competitors_top10 for p in pages),
                "Extra visits in reach": round(sum(p.extra_visits for p in pages)),
                "What belongs here": t.description,
            }
        )
    rows.sort(key=lambda r: -float(str(r["Extra visits in reach"])))
    return rows


def _summary(found: TopicalMap, themes: list[Row], kept: int, excluded: int) -> list[Row]:
    pages = found.pages
    first = [p for p in pages if p.phase == "Do first"]
    lines: list[tuple[str, Cell]] = [
        ("Keywords organised", kept),
        ("Keywords set aside (with the reason)", excluded),
        ("Themes", len(themes)),
        ("Pages planned", len(pages)),
        ("Pages that already exist", sum(bool(p.url) for p in pages)),
        ("Pages to build", sum(p.action == "Build" for p in pages)),
        ("Monthly searches (each search counted once)", sum(p.demand for p in pages)),
        ("Extra visits a month in reach", round(sum(p.extra_visits for p in pages))),
        ("Themes approved by the team", "yes" if found.themes.approved else "not yet"),
        ("Market", found.database.upper()),
        ("Built", found.built_at.strftime("%d %b %Y")),
    ]
    rows: list[Row] = [{"What": a, "Value": b} for a, b in lines]
    rows.append({"What": "", "Value": ""})
    rows.append({"What": "Start with these pages", "Value": ""})
    rows += [{"What": f"{p.action}: {p.name}", "Value": p.why} for p in first[:10]]
    return rows


def topical_tables(found: TopicalMap, keywords: Sequence[Keyword]) -> list[Table]:
    """Every sheet of the workbook."""
    pages = {p.page_id: p for p in found.pages}
    themes = _themes(found)
    kept = [k for k in keywords if k.page_id and not k.excluded]
    excluded = [k for k in keywords if k.excluded]
    domains = found.client_domains
    places = {k.keyword: client_position(k, domains) for k in kept}

    def base(k: Keyword) -> Row:
        page = pages.get(k.page_id)
        place = places.get(k.keyword)
        return {
            "Theme": page.theme if page else "",
            "Page": page.name if page else "",
            "Keyword": k.keyword,
            "Monthly searches": _blank(k.volume),
            "Difficulty": _blank(k.difficulty),
            "CPC ($)": _blank(k.cpc),
            "Intent": k.intent,
            "Client position": _blank(place[0] if place else None),
            "Position band": _band(place[0] if place else None),
            "Client URL": place[1] if place else "",
            **{
                name: _blank(k.positions[d][0] if d in k.positions else None)
                for d, name in found.competitor_domains.items()
            },
        }

    kept.sort(key=lambda k: -(k.volume or 0))
    out = [
        _table(
            "Summary", _summary(found, themes, len(kept), len(excluded)), {"What": 46, "Value": 90}
        ),
        _table("Themes", themes, {"Theme": 34, "What belongs here": 80}),
    ]
    wide = {
        "Theme": 28, "Page": 40, "Existing URL": 60, "Primary keyword": 34, "Also targets": 60,
        "Competitor URL": 50, "Why": 70, "Notes": 60, "How it was matched": 30,
    }  # fmt: skip
    page_rows = [(p, _page_row(p)) for p in found.pages]
    out.append(
        _table("Do first", [r for p, r in page_rows if p.phase == "Do first"], wide, ["Notes"])
    )
    out.append(_table("Pages", [r for _, r in page_rows], wide, ["Notes"]))
    improve = [r for p, r in page_rows if p.action in ("Improve", "Fix", "Defend")]
    out.append(_table("Existing pages to improve", improve, wide, ["Notes"]))
    out.append(
        _table(
            "Keywords",
            [
                {
                    **base(k),
                    "Search Console impressions": _blank(k.gsc_impressions),
                    "Same search as": k.group,
                    "Found in": ", ".join(k.sources),
                    "Check": k.review,
                }
                for k in kept
            ],
            {"Keyword": 44, "Theme": 28, "Page": 36, "Client URL": 56, "Found in": 34, "Check": 34},
        )
    )
    gaps = [
        base(k)
        for k in kept
        if (places[k.keyword] or (101, ""))[0] > 10
        and any(d in k.positions and k.positions[d][0] <= 10 for d in found.competitor_domains)
    ]
    out.append(_table("Competitors ahead", gaps, {"Keyword": 44, "Page": 36, "Client URL": 56}))
    paid = sorted((k for k in kept if k.ads_cost), key=lambda k: -(k.ads_cost or 0))
    out.append(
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
            {"Keyword": 44, "Page": 36},
        )
    )
    out.append(_table("Near me", [base(k) for k in kept if k.near_me], {"Keyword": 44}))
    out.append(_table("Needs review", _review(kept, base), {"Keyword": 44, "Check": 44}))
    out.append(
        _table(
            "Set aside",
            [
                {
                    "Keyword": k.keyword,
                    "Monthly searches": _blank(k.volume),
                    "Why it was set aside": k.excluded,
                    "Found in": ", ".join(k.sources),
                }
                for k in sorted(excluded, key=lambda k: -(k.volume or 0))
            ],
            {"Keyword": 44, "Why it was set aside": 50, "Found in": 34},
        )
    )
    out.append(_table("Build plan", _phases(found.pages)))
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
    out.append(
        _table("Sources and limits", sources, {"Source": 40, "Details": 110, "What it adds": 60})
    )
    return [t for t in out if t.rows]


_LOGIC = (
    "Plurals and other word orders of one search are separate rows but count once in every total.",
    "A blank figure means no source gave it. It is never treated as zero.",
    "Priority = extra visits x business fit (1, 0.6, 0.3) x closeness to buying (1, 0.7, 0.4) "
    "/ effort (fix 0.7, improve 1, defend 1.5, build 2).",
    "Extra visits assume position 3 under difficulty 25, 4 under 40, 6 under 60 or unknown, else "
    "9. They are estimates, not promises.",
    "Competitor positions come from the keyword lists read; a blank means not in those lists.",
)


def _review(kept: Sequence[Keyword], base: object) -> list[Row]:
    rows = [k for k in kept if k.review]
    assert callable(base)  # noqa: S101 - a local function of the caller
    return [{**base(k), "Check": k.review} for k in rows]


def _phases(pages: Sequence[PlannedPage]) -> list[Row]:
    groups: dict[str, list[PlannedPage]] = defaultdict(list)
    for p in pages:
        groups[p.phase].append(p)
    return [
        {
            "When": phase,
            "Pages": len(groups[phase]),
            "To build": sum(p.action == "Build" for p in groups[phase]),
            "To improve or fix": sum(p.action in ("Improve", "Fix") for p in groups[phase]),
            "Monthly searches": sum(p.demand for p in groups[phase]),
            "Extra visits in reach": round(sum(p.extra_visits for p in groups[phase])),
        }
        for phase in ("Do first", "Next", "Later")
        if groups[phase]
    ]
