# ruff: noqa: E501 - findings are written as plain sentences
"""Find the client's gaps against its competitors, from every module's data.

Inputs (each optional except the theme map, which is built when missing):

- **theme map** (Theming): themes the client does not cover or where a competitor
  leads, themes without a client pillar page, funnel stages competitors cover in a
  theme and the client does not;
- **research snapshot** (Research): keywords competitors rank in the top 10 for and
  the client does not rank for (or ranks past 20), and the client's keywords on page
  two (positions 11-20), grouped by theme, weighted by search volume;
- **monitoring check** (Monitoring): themes where competitors added pages since the
  previous scrape and the client did not;
- **offering catalogs** (Content Extractor): competitor offerings with no client
  offering of a similar name;
- **backlink snapshot** (Backlinks, Ahrefs): websites linking to competitors and not to
  the client (link intersect), and competitors with much stronger links (authority gap);
- **open monitoring issues** (Monitoring, `monitoring/open_issues.py`): client ranking
  drops still down in the newest research snapshot, one finding per ranking page, and
  client pages still worse for search engines in the latest scrape (noindex, canonical
  moved, structured data removed or broken), one finding per page.

Priority (0-100) grows with competitor coverage and search demand; each finding
lists its evidence (pages, pillars, keywords, counts) and a recommended next step.
"""

from __future__ import annotations

import hashlib
import math
import re
from collections import Counter, defaultdict
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

from src.modules.analytics.models import AnalyticsReport
from src.modules.backlinks.models import BacklinkSnapshot
from src.modules.gaps.models import EvidenceItem, Finding, FindingKind, GapSettings
from src.modules.monitoring.models import MonitorCheck, RankSignal
from src.modules.monitoring.open_issues import OpenIssues, PageRegression
from src.modules.research.competitors import CompetitorSuggestion, is_client_domain
from src.modules.research.intent import brand_terms, names_brand
from src.modules.research.models import ResearchSnapshot, WebsiteResearch
from src.modules.research.page_models import ConsolidationPlan, LinkSuggestion, PageReport
from src.modules.theming.models import Theme, ThemeMap

__all__ = ["build_findings", "finding_id", "priority"]

_BASE: dict[FindingKind, int] = {
    "theme_gap": 50,
    "keyword_gap": 45,
    "theme_behind": 40,
    "offering_gap": 40,
    "competitor_momentum": 35,
    "striking_distance": 30,
    "unwatched_competitor": 30,
    "keyword_behind": 35,
    "keyword_unverified": 30,
    "pillar_gap": 25,
    "funnel_gap": 15,
    "ctr_opportunity": 40,
    "cannibalisation": 35,
    "stuck_page": 35,
    "link_opportunity": 30,
    "unlinked_pages": 25,
    "zero_traffic": 15,
    "link_intersect": 35,
    "authority_gap": 30,
    "leaky_page": 45,
    "traffic_decay": 45,
    "cta_no_conversions": 40,
    "ranking_drop": 45,
    "seo_regression": 40,
}
_SEVERE_SEO = 30  # noindex or a canonical moved away: the page can drop out of search
_PILLAR_SEO = 10
_MAX_MONITOR_FINDINGS = 25
_CONVERTING_THEME = 1.5  # a theme converting 1.5x the site average: its findings rank higher
_ROI_BONUS = 6
_COMMERCIAL_SHARE = 0.5  # buyer intent is the bigger part: priority up
_INFORMATIONAL_SHARE = 0.2  # buyer intent is a small part: priority down
_MAX_PAGE_FINDINGS = 10
_WORD = re.compile(r"[a-z0-9]+")
_STOP = {"and", "for", "the", "of", "with", "our", "your", "services", "service", "solutions"}
_MAX_EVIDENCE = 5_000
# Menu labels that are navigation or site sections, not offerings
_NOT_OFFERING = re.compile(
    r"^(next|previous|prev|read|learn|see|view|back|go to|more)\b|"
    r"\b(industries we serve|about|contact|careers|blog|news|resources|support|log ?in|"
    r"sign ?in|privacy|terms|sitemap|locations?|events?|press)\b",
    re.IGNORECASE,
)
_MAX_OFFERING_WORDS = 6
_TOP10 = 10
_FAR = 20


def finding_id(kind: str, key: str) -> str:
    """Stable id of a finding: its kind and what it is about."""
    return "gap-" + hashlib.sha1(f"{kind}\x1f{key}".encode()).hexdigest()[:12]  # noqa: S324


def priority(
    kind: FindingKind, *, competitor_pages: int = 0, demand: int = 0, intent_bonus: int = 0
) -> int:
    """Base by kind, plus competitor coverage, search demand (log scale) and intent, 0-100."""
    score = _BASE[kind] + min(20, 4 * competitor_pages) + (min(30, int(6 * math.log10(demand + 1))))
    return max(0, min(100, score + intent_bonus))


def _intent_mix(rows: Sequence[_Row]) -> tuple[str, int]:
    """' Intent: 62% commercial or transactional (...)' and the priority adjustment."""
    total = sum(r.volume for r in rows)
    if not total or not any(r.intent for r in rows):
        return "", 0
    buyer = sum(r.volume for r in rows if r.intent in ("commercial", "transactional"))
    share = buyer / total
    line = (
        f" Intent: {share:.0%} of these searches are commercial or transactional "
        f"({buyer:,} a month), {1 - share:.0%} informational or navigational."
    )
    if share >= _COMMERCIAL_SHARE:
        return line + " Buyer searches: ranked higher.", 8
    if share < _INFORMATIONAL_SHARE:
        return line + " Mostly research searches: ranked lower.", -5
    return line, 0


def _severity(score: int) -> str:
    return "high" if score >= 70 else "medium" if score >= 45 else "low"


def _finding(
    kind: FindingKind,
    key: str,
    *,
    title: str,
    detail: str,
    action: str,
    theme: Theme | None = None,
    competitors: Sequence[str] = (),
    competitor_pages: int = 0,
    demand: int = 0,
    evidence: Sequence[EvidenceItem] = (),
    intent_bonus: int = 0,
) -> Finding:
    score = priority(
        kind, competitor_pages=competitor_pages, demand=demand, intent_bonus=intent_bonus
    )
    return Finding(
        finding_id=finding_id(kind, key),
        kind=kind,
        severity=_severity(score),
        priority=score,
        title=title,
        detail=detail,
        action=action,
        theme_id=theme.theme_id if theme else None,
        theme=theme.label if theme else None,
        competitors=sorted(set(competitors)),
        demand=demand,
        evidence=list(evidence)[:_MAX_EVIDENCE],
    )


def _theme_demand(snapshot: ResearchSnapshot | None) -> dict[str | None, int]:
    if snapshot is None:
        return {}
    return {d.theme_id: d.volume for d in snapshot.demand}


def _theme_findings(
    theme_map: ThemeMap, roles: Mapping[str, str], demand: Mapping[str | None, int]
) -> list[Finding]:
    out: list[Finding] = []
    for theme in theme_map.themes:
        client = [c for c in theme.coverage if roles.get(c.website) == "client"]
        rivals = [c for c in theme.coverage if roles.get(c.website) == "competitor" and c.pages]
        client_pages = sum(c.pages for c in client)
        rival_pages = max((c.pages for c in rivals), default=0)
        rival_inferred = max((c.inferred for c in rivals), default=0)
        more = (
            f" (and about {rival_inferred:,} more in a sitemap, judged by their addresses)"
            if rival_inferred
            else ""
        )
        volume = demand.get(theme.theme_id, 0)
        pillars = [
            EvidenceItem(
                kind="pillar",
                label=c.pillar.title or c.pillar.url,
                website=c.website,
                url=c.pillar.url,
            )
            for c in rivals
            if c.pillar is not None
        ]
        counts = [
            EvidenceItem(
                kind="count",
                label=f"{c.website}: {c.pages} pages"
                + (f" + about {c.inferred} in its sitemap" if c.inferred else ""),
                website=c.website,
                value=c.pages,
            )
            for c in theme.coverage
        ]
        if theme.ownership == "client_gap":
            out.append(
                _finding(
                    "theme_gap",
                    theme.theme_id,
                    theme=theme,
                    title=f"No client content on {theme.label}",
                    detail=f"Competitors cover it with up to {rival_pages} pages{more}; the client "
                    "has none." + (f" About {volume:,} searches a month." if volume else ""),
                    action="Create a pillar page for this theme, then supporting pages for its topics; "
                    "use the competitors' pillar pages as the benchmark.",
                    competitors=[c.website for c in rivals],
                    competitor_pages=rival_pages,
                    demand=volume,
                    evidence=[*pillars, *counts],
                )
            )
        elif theme.ownership == "competitor_led":
            out.append(
                _finding(
                    "theme_behind",
                    theme.theme_id,
                    theme=theme,
                    title=f"Behind on {theme.label}",
                    detail=f"A competitor has {rival_pages} pages{more} against the client's "
                    f"{client_pages}." + (f" About {volume:,} searches a month." if volume else ""),
                    action="Expand the client's coverage: add the subtopics competitors cover and "
                    "strengthen the pillar page.",
                    competitors=[c.website for c in rivals if c.pages > client_pages],
                    competitor_pages=rival_pages - client_pages,
                    demand=volume,
                    evidence=[*pillars, *counts],
                )
            )
        client_pillar = any(c.pillar for c in client)
        if client_pages >= 1 and not client_pillar and pillars:
            out.append(
                _finding(
                    "pillar_gap",
                    theme.theme_id,
                    theme=theme,
                    title=f"No client pillar page for {theme.label}",
                    detail=f"The client has {client_pages} page(s) on it but none anchors the theme; "
                    f"{len(pillars)} competitor(s) have one.",
                    action="Turn the strongest client page into a pillar (overview of every topic, "
                    "linking to supporting pages) or create one.",
                    competitors=[e.website or "" for e in pillars],
                    competitor_pages=len(pillars),
                    demand=volume,
                    evidence=pillars,
                )
            )
        stages_client: Counter[str] = Counter(
            p.funnel_stage
            for p in theme_map.pages
            if p.theme_id == theme.theme_id and roles.get(p.website) == "client"
        )
        stages_rival: dict[str, set[str]] = defaultdict(set)
        for p in theme_map.pages:
            if p.theme_id == theme.theme_id and roles.get(p.website) == "competitor":
                stages_rival[p.funnel_stage].add(p.website)
        missing = sorted(s for s in stages_rival if s != "unknown" and not stages_client.get(s))
        if client_pages and missing:
            out.append(
                _finding(
                    "funnel_gap",
                    theme.theme_id,
                    theme=theme,
                    title=f"Missing {', '.join(missing)} content on {theme.label}",
                    detail="Competitors have pages at these buying stages for this theme; the client "
                    "does not.",
                    action="Add content for the missing stages (for example comparisons, pricing, "
                    "how-to or help pages) and link them from the theme's pillar.",
                    competitors=sorted({w for s in missing for w in stages_rival[s]}),
                    competitor_pages=len(missing),
                    demand=volume,
                    evidence=[
                        EvidenceItem(
                            kind="count", label=f"{s}: " + ", ".join(sorted(stages_rival[s]))
                        )
                        for s in missing
                    ],
                )
            )
    return out


def _client_positions(
    snapshot: ResearchSnapshot, roles: Mapping[str, str]
) -> tuple[dict[str, tuple[int, str | None]], list[WebsiteResearch]]:
    """The client's best position (and ranking page) per keyword, and its websites."""
    best: dict[str, tuple[int, str | None]] = {}
    sites = [s for s in snapshot.websites if roles.get(s.website, s.role) == "client"]
    for site in sites:
        for r in site.keywords:
            k = r.keyword.casefold()
            if k not in best or r.position < best[k][0]:
                best[k] = (r.position, r.url)
    return best, sites


@dataclass
class _Row:
    keyword: str
    volume: int
    website: str
    position: int
    url: str | None
    client_position: int | None = None
    client_url: str | None = None
    intent: str | None = None


def _best_rows(rows: list[_Row]) -> list[_Row]:
    """One row per keyword (the best-ranking competitor), highest volume first."""
    best: dict[str, _Row] = {}
    for row in rows:
        k = row.keyword.casefold()
        if k not in best or row.position < best[k].position:
            best[k] = row
    return sorted(best.values(), key=lambda r: (-r.volume, r.keyword))


def _by_competitor(rows: list[_Row], every: list[_Row]) -> str:
    """'coupa.com ranks for 120 of them with 25 pages; rival.com for 60 with 8 pages'."""
    wanted = {r.keyword.casefold() for r in rows}
    per: dict[str, tuple[set[str], set[str]]] = defaultdict(lambda: (set(), set()))
    for r in every:
        if r.keyword.casefold() in wanted:
            per[r.website][0].add(r.keyword.casefold())
            if r.url:
                per[r.website][1].add(r.url)
    ordered = sorted(per.items(), key=lambda kv: (-len(kv[1][0]), kv[0]))
    parts = []
    for i, (site, (words, pages)) in enumerate(ordered[:4]):
        lead = f"{site} ranks for {len(words)} of them" if i == 0 else f"{site} for {len(words)}"
        parts.append(lead + (f" with {len(pages)} page(s)" if pages else ""))
    return "; ".join(parts)


def _evidence(rows: list[_Row], client_text: Callable[[_Row], str]) -> list[EvidenceItem]:
    return [
        EvidenceItem(
            kind="keyword",
            label=f"{r.keyword} (#{r.position} {r.website}, {r.volume:,}/mo; {client_text(r)})",
            website=r.website,
            url=r.url,
            value=r.volume,
        )
        for r in rows
    ]


def _keyword_findings(
    snapshot: ResearchSnapshot,
    theme_map: ThemeMap,
    roles: Mapping[str, str],
    settings: GapSettings | None = None,
) -> list[Finding]:
    """Keyword opportunities by the client's position, theme by theme.

    For every keyword a competitor ranks in its top `competitor_top` for (with at least
    `min_volume` searches a month), the client's own position decides the kind:

    - not in the client's list and that list is complete -> **complete deficit**: the
      client does not rank in the top 100;
    - not in the client's list but the list was cut (pull limit) -> **probable gap**:
      it may still rank beyond the keywords pulled;
    - the client ranks 21-100 -> **behind**: a page exists and needs optimizing;
    - the client ranks 11-20 -> **page two** (quick win; also listed from the client's
      own keywords).
    """
    s = settings or GapSettings()
    labels = {t.theme_id: t for t in theme_map.themes}
    client, client_sites = _client_positions(snapshot, roles)
    complete = bool(client_sites) and all(site.complete for site in client_sites)
    coverage = "; ".join(f"{site.website}: {site.coverage}" for site in client_sites)
    every: dict[str | None, list[_Row]] = defaultdict(list)
    rivals = [w for w in snapshot.websites if roles.get(w.website, w.role) == "competitor"]
    brands = brand_terms([w.website for w in rivals] + [w.name for w in rivals])
    for site in rivals:
        for r in site.keywords:
            if r.position > s.competitor_top or r.volume < s.min_volume:
                continue
            if names_brand(r.keyword, brands):
                continue  # people look for that company: not a page the client can win
            found = client.get(r.keyword.casefold())
            every[r.theme_id].append(
                _Row(
                    r.keyword,
                    r.volume,
                    site.website,
                    r.position,
                    r.url,
                    found[0] if found else None,
                    found[1] if found else None,
                    r.intent,
                )  # fmt: skip
            )
    near: dict[str | None, list[tuple[str, int, int, str | None]]] = defaultdict(list)
    for site in client_sites:
        for r in site.keywords:
            if _TOP10 < r.position <= _FAR and r.volume >= s.min_volume:
                near[r.theme_id].append((r.keyword, r.volume, r.position, r.url))
    out: list[Finding] = []
    for theme_id, rows in every.items():
        theme = labels.get(theme_id) if theme_id else None
        name = theme.label if theme else "keywords outside the themes"
        quick = len({k for k, *_ in near.get(theme_id, [])})
        quick_line = (
            f" {quick} other keyword(s) of this theme are on page two for the client: the "
            "quickest wins (see Page two)."
            if quick
            else ""
        )
        missing = _best_rows([r for r in rows if r.client_position is None])
        behind = _best_rows(
            [r for r in rows if r.client_position is not None and r.client_position > _FAR]
        )
        if missing and complete:
            volume = sum(r.volume for r in missing)
            mix, bonus = _intent_mix(missing)
            out.append(
                _finding(
                    "keyword_gap",
                    f"{theme_id}",
                    theme=theme,
                    title=f"Complete deficit in {name}: {len(missing)} keyword(s), "
                    f"{volume:,} searches a month",
                    detail=f"{_by_competitor(missing, rows)}. The client does not rank in the "
                    f"top 100 for any of them (its search data holds {coverage})."
                    + mix
                    + quick_line,
                    action="Plan new pages for these: start with the highest-volume keywords "
                    "and study the competitor pages that rank for them.",
                    competitors=[r.website for r in missing],
                    competitor_pages=len({r.url for r in missing if r.url}),
                    demand=volume,
                    evidence=_evidence(missing, lambda _r: "client not in the top 100"),
                    intent_bonus=bonus,
                )
            )
        elif missing:
            volume = sum(r.volume for r in missing)
            mix, bonus = _intent_mix(missing)
            why = (
                f"the client's search data holds only {coverage}"
                if client_sites
                else "there is no search data for the client yet"
            )
            out.append(
                _finding(
                    "keyword_unverified",
                    f"{theme_id}",
                    theme=theme,
                    title=f"Probable gap in {name}: {len(missing)} keyword(s), "
                    f"{volume:,} searches a month",
                    detail=f"{_by_competitor(missing, rows)}. They are not in the client's "
                    f"rankings, but {why}, so the client may still rank lower for some."
                    + mix
                    + quick_line,
                    action="Confirm with the client's full Semrush export or a pull with a "
                    "higher keyword limit, then plan pages for the real gaps.",
                    competitors=[r.website for r in missing],
                    competitor_pages=len({r.url for r in missing if r.url}),
                    demand=volume,
                    evidence=_evidence(missing, lambda _r: "client not in the data pulled"),
                    intent_bonus=bonus,
                )
            )
        if behind:
            volume = sum(r.volume for r in behind)
            mix, bonus = _intent_mix(behind)
            out.append(
                _finding(
                    "keyword_behind",
                    f"{theme_id}",
                    theme=theme,
                    title=f"{len(behind)} keyword(s) where the client is far behind in {name}",
                    detail=f"{_by_competitor(behind, rows)}. The client ranks between 21 and "
                    f"100 for them, so it has pages to improve rather than pages to write. "
                    f"About {volume:,} searches a month together." + mix + quick_line,
                    action="Optimize the client's ranking page for each keyword: answer the "
                    "query directly, cover what the competitor page covers, add internal links "
                    "from the pillar.",
                    competitors=[r.website for r in behind],
                    competitor_pages=len({r.url for r in behind if r.url}),
                    demand=volume,
                    evidence=_evidence(
                        behind,
                        lambda r: f"client #{r.client_position} {r.client_url or ''}".strip(),
                    ),
                    intent_bonus=bonus,
                )
            )
    for theme_id, near_rows in near.items():
        near_rows.sort(key=lambda r: -r[1])
        volume = sum(r[1] for r in near_rows)
        theme = labels.get(theme_id) if theme_id else None
        name = theme.label if theme else "keywords outside the themes"
        out.append(
            _finding(
                "striking_distance",
                f"{theme_id}",
                theme=theme,
                title=f"{len(near_rows)} client keyword(s) on page two in {name}",
                detail=f"The client ranks 11-20 for these; moving them to page one is usually the "
                f"quickest win. About {volume:,} searches a month together.",
                action="Improve the ranking pages (answer the query directly, add missing subtopics, "
                "internal links from the pillar) and recheck rankings.",
                demand=volume,
                evidence=[
                    EvidenceItem(
                        kind="keyword", label=f"{r[0]} (#{r[2]}, {r[1]:,}/mo)", url=r[3], value=r[1]
                    )
                    for r in near_rows
                ],
            )
        )
    return out


def _momentum_findings(
    check: MonitorCheck,
    theme_map: ThemeMap,
    roles: Mapping[str, str],
    demand: Mapping[str | None, int],
) -> list[Finding]:
    themes = {t.theme_id: t for t in theme_map.themes}
    out: list[Finding] = []
    for drift in check.theme_drift:
        rival_new = {s: n for s, n in drift.new_pages.items() if roles.get(s) == "competitor" and n}
        client_new = sum(n for s, n in drift.new_pages.items() if roles.get(s) == "client")
        if not rival_new or client_new:
            continue
        total = sum(rival_new.values())
        theme = themes.get(drift.theme_id)
        out.append(
            _finding(
                "competitor_momentum",
                drift.theme_id,
                theme=theme,
                title=f"Competitors are adding pages on {drift.label}",
                detail=f"{total} new competitor page(s) since the previous scrape "
                f"({', '.join(f'{s} {n}' for s, n in sorted(rival_new.items()))}); none from the client.",
                action="Read the new competitor pages (Monitoring tab) and decide whether to answer "
                "with new or updated client content.",
                competitors=list(rival_new),
                competitor_pages=total,
                demand=demand.get(drift.theme_id, 0),
                evidence=[
                    EvidenceItem(
                        kind="change", label=p.title or p.url, website=d.website, url=p.url
                    )
                    for d in check.websites
                    if d.website in rival_new
                    for p in d.new_pages
                    if p.theme_id == drift.theme_id
                ],
            )
        )
    return out


def _place(n: int | None) -> str:
    return f"#{n}" if n is not None else "out of the list"


def _drop_findings(drops: Sequence[RankSignal]) -> list[Finding]:
    """One finding per client page that lost rankings (keywords without a page: per keyword)."""
    by_page: dict[str, list[RankSignal]] = defaultdict(list)
    for d in drops:
        by_page[d.url_before or f"keyword:{d.keyword.casefold()}"].append(d)
    out: list[Finding] = []
    for key, rows in by_page.items():
        rows.sort(key=lambda r: -r.volume)
        page = rows[0].url_before
        demand = sum(r.volume for r in rows)
        buyer = sum(r.volume for r in rows if r.intent in ("commercial", "transactional"))
        bonus = 8 if demand and buyer / demand >= _COMMERCIAL_SHARE else 0
        top3 = any((r.before or 99) <= 3 and not r.uncertain for r in rows)
        causes = sorted({r.page_change for r in rows if r.page_change})
        lead = rows[0]
        out.append(
            _finding(
                "ranking_drop",
                key,
                title=(
                    f"{page or lead.keyword} lost rankings: “{lead.keyword}” "
                    f"{_place(lead.before)} → {_place(lead.after)}"
                    + (f" (+{len(rows) - 1} more keyword(s))" if len(rows) > 1 else "")
                ),
                detail=(
                    "; ".join(
                        f"“{r.keyword}” {_place(r.before)} → {_place(r.after)}, {r.volume:,}/mo"
                        + (" (list cut: may rank lower)" if r.uncertain else "")
                        for r in rows[:8]
                    )
                    + "."
                    + (
                        " Seen on the page in the same weeks: "
                        + "; ".join(causes)
                        + " (a lead to check, not proof of the cause)."
                        if causes
                        else ""
                    )
                    + (
                        f" Google now ranks {lead.url_after} instead."
                        if lead.url_after and page and lead.url_after != page
                        else ""
                    )
                ),
                action=(
                    "Compare the page with its earlier version (Monitoring tab) and restore what "
                    "was cut or rewritten, then check the next search data."
                    if causes
                    else "Check the search results for these keywords: what now ranks above the "
                    "page, and what it offers that this page does not."
                ),
                demand=demand,
                intent_bonus=bonus + (8 if top3 else 0),
                evidence=[
                    EvidenceItem(
                        kind="keyword",
                        label=f"{r.keyword} ({_place(r.before)} → {_place(r.after)}, {r.volume:,}/mo)",
                        website=r.website,
                        url=r.url_before,
                        value=r.volume,
                    )
                    for r in rows
                ],
            )
        )
    out.sort(key=lambda f: -f.priority)
    return out[:_MAX_MONITOR_FINDINGS]


def _seo_findings(regressions: Sequence[PageRegression]) -> list[Finding]:
    """One finding per client page still worse for search engines than it was."""
    out = [
        _finding(
            "seo_regression",
            r.url,
            title=f"{r.title or r.url}: " + "; ".join(r.regressions),
            detail="The latest scrape still shows this, first seen by monitoring check "
            f"{r.seen_in}" + (" on a pillar page." if r.is_pillar else "."),
            action=(
                "Remove the noindex or point the canonical back at the page itself, unless the "
                "change was meant; then confirm the page is indexed again."
                if r.severe
                else "Restore the structured data (or the images' alt text) the page had before."
            ),
            intent_bonus=(_SEVERE_SEO if r.severe else 0) + (_PILLAR_SEO if r.is_pillar else 0),
            evidence=[
                EvidenceItem(kind="change", label=text, website=r.website, url=r.url)
                for text in r.regressions
            ],
        )
        for r in regressions
    ]
    out.sort(key=lambda f: -f.priority)
    return out[:_MAX_MONITOR_FINDINGS]


def _words(text: str) -> set[str]:
    return {w for w in _WORD.findall(text.casefold()) if w not in _STOP and len(w) > 2}


def _offering_findings(
    catalogs: Mapping[str, list[tuple[str, str | None]]], roles: Mapping[str, str]
) -> list[Finding]:
    client_names = [
        _words(name)
        for site, offers in catalogs.items()
        if roles.get(site) == "client"
        for name, _href in offers
    ]
    seen: dict[str, list[tuple[str, str | None]]] = defaultdict(list)
    for site, offers in catalogs.items():
        if roles.get(site) != "competitor":
            continue
        for name, href in offers:
            words = _words(name)
            plain = " ".join(name.split())  # also turns non-breaking spaces into spaces
            if not words or _NOT_OFFERING.search(plain) or len(plain.split()) > _MAX_OFFERING_WORDS:
                continue
            covered = any(
                len(words & c) / len(words | c) >= 0.5 or words <= c for c in client_names if c
            )
            if not covered:
                seen[" ".join(sorted(words))].append((site, href or name))
    out: list[Finding] = []
    for key, where in seen.items():
        name = next(
            n
            for site, offers in catalogs.items()
            for n, _ in offers
            if " ".join(sorted(_words(n))) == key
        )
        out.append(
            _finding(
                "offering_gap",
                key,
                title=f"Competitors offer {name}; the client's catalog does not",
                detail=f"Found in the offering catalog of {', '.join(sorted({s for s, _ in where}))}; no "
                "client offering has a similar name.",
                action="Check whether the client offers this under another name (then align naming "
                "and add a page) or decide it is out of scope.",
                competitors=[s for s, _ in where],
                competitor_pages=len(where),
                evidence=[
                    EvidenceItem(
                        kind="offering",
                        label=name,
                        website=s,
                        url=h if h and h.startswith("http") else None,
                    )
                    for s, h in where
                ],
            )
        )
    return out


_CLOSE_RELEVANCE = 0.3
_CLOSE_COMMON = 50
_CLOSE_RESULTS = 2


def _unwatched_findings(
    suggested: Sequence[CompetitorSuggestion], client_domains: Sequence[str] = ()
) -> list[Finding]:
    """Suggested competitors close enough to matter; never a client website of any project."""
    close = [
        s
        for s in suggested
        if s.status == "suggested"
        and not is_client_domain(s.domain, client_domains)
        and (
            (s.relevance or 0.0) >= _CLOSE_RELEVANCE
            or s.common_keywords >= _CLOSE_COMMON
            or s.search_results >= _CLOSE_RESULTS
        )
    ]
    if not close:
        return []
    shared = sum(s.common_keywords for s in close)
    names = ", ".join(s.domain for s in close[:5]) + (" and others" if len(close) > 5 else "")
    return [
        _finding(
            "unwatched_competitor",
            "unwatched",
            title=f"{len(close)} competitor(s) in the search results are not in the project",
            detail=f"The search data shows {names} competing with the client"
            + (f" ({shared:,} keywords in common together)" if shared else "")
            + "; their pages are not scraped, so no gap against them is measured.",
            action="Review the suggested competitors in the Research tab; add the closest ones "
            "to the project and scrape them, or dismiss the ones that are not real competitors.",
            competitors=[s.domain for s in close],
            demand=0,
            evidence=[
                EvidenceItem(
                    kind="competitor",
                    label=s.domain
                    + (f" (relevance {s.relevance:.0%})" if s.relevance is not None else "")
                    + (f", {s.common_keywords:,} common keywords" if s.common_keywords else "")
                    + (f", top 10 for {s.search_results} keyword(s)" if s.search_results else ""),
                    website=s.domain,
                    url=f"https://{s.domain}/",
                    value=float(s.common_keywords or s.search_results),
                )
                for s in close
            ],
        )
    ]


PATTERN_NAMES: dict[str, str] = {
    "hand_off_to_child": "Hand off to the child page",
    "point_up_to_parent": "Point up to the parent page",
    "separate_by_intent": "Separate by intent",
    "answer_then_link": "Answer, then link",
    "differentiate_siblings": "Differentiate the sibling pages",
    "localise": "Localise",
    "merge_and_redirect": "Merge and redirect",
    "remove_from_index": "Remove from the index",
}


def _plan_findings(plan: ConsolidationPlan) -> list[Finding]:
    """One finding per competing pair of the cannibalisation plan, its pattern and fix."""
    out = []
    unit = "impressions" if plan.source == "search_console" else "estimated visits"
    for pair in plan.pairs[:_MAX_PAGE_FINDINGS]:
        links = [x for x in plan.links if x.group == pair.group]
        technical = [t for t in plan.technical if t.group == pair.group]
        top = pair.searches[0].query if pair.searches else pair.topic or ""
        buyer = sum(s.weight for s in pair.searches if s.funnel != "tofu")
        changes = (f" Link changes: {len(links)}." if links else "") + (
            f" Technical: {', '.join(t.kind.replace('_', ' ') for t in technical)}."
            if technical
            else ""
        )
        out.append(
            _finding(
                "cannibalisation",
                f"plan:{pair.page}>{pair.owner}",
                title=f"{PATTERN_NAMES[pair.pattern]}: {pair.page} takes “{top}” from {pair.owner}",
                detail=f"{len(pair.searches)} search(es) of {pair.topic or 'this topic'} land on "
                f"the wrong page ({round(pair.weight):,} {unit}, priority {pair.priority})."
                + (
                    f" The two pages share {pair.shared_paragraphs} paragraphs."
                    if pair.shared_paragraphs
                    else ""
                ),
                action=pair.fix + changes,
                demand=round(pair.weight),
                intent_bonus=8 if buyer >= pair.weight / 2 else 0,
                evidence=[
                    EvidenceItem(
                        kind="keyword",
                        label=f"{s.query} ({s.funnel.upper()}, {round(s.weight):,} {unit})",
                        url=s.page,
                        value=s.weight,
                    )
                    for s in pair.searches
                ]
                + [
                    EvidenceItem(
                        kind="link",
                        label=f"{x.kind.replace('_', ' ')}: {x.source} -> "
                        f"{x.new_destination or x.destination}"
                        + (
                            f" (anchor “{x.suggested_anchor or x.anchor}”)"
                            if x.suggested_anchor or x.anchor
                            else ""
                        ),
                        url=x.source,
                    )
                    for x in links
                ],
            )
        )
    return out


def _page_findings(report: PageReport) -> list[Finding]:
    """Findings from the client's page report: cannibalisation, stuck pages, links, CTR."""
    out: list[Finding] = []
    by_url = {r.url: r for r in report.pages}
    plan = report.plan
    if plan is not None and plan.pairs:
        out += _plan_findings(plan)
    for c in ([] if plan is not None and plan.pairs else report.cannibalisation)[
        :_MAX_PAGE_FINDINGS
    ]:
        found = {
            "semrush_rows": "the search data lists several of its pages",
            "url_swap": "the ranking page changed since the last snapshot",
            "search_console": "Search Console shows several pages sharing its impressions",
        }[c.source]
        out.append(
            _finding(
                "cannibalisation",
                c.keyword.casefold(),
                title=f"{len(c.pages)} pages compete for “{c.keyword}”",
                detail=f"{c.note}: {found}. Two pages of one site splitting a keyword usually "
                "both rank lower than one clear page would.",
                action="Choose the page that should rank; merge or differentiate the others, "
                "point their internal links (and a canonical, if they are near copies) to it.",
                demand=c.volume,
                intent_bonus=8 if c.intent in ("commercial", "transactional") else 0,
                evidence=[EvidenceItem(kind="page", label=p, url=p) for p in c.pages],
            )
        )
    for url in report.stuck[:_MAX_PAGE_FINDINGS]:
        row = by_url.get(url)
        if row is None:
            continue
        flags = [f for f in row.flags if f != "not in the scrape"]
        out.append(
            _finding(
                "stuck_page",
                url,
                title=f"Ranks {row.best_position} for “{row.top_keyword}” with on-page problems",
                detail=f"{url} ranks for {row.keywords} keyword(s), {row.volume:,} searches a "
                f"month, best at {row.best_position}; the scrape found: {', '.join(flags)}.",
                action="Fix the on-page problems first (title, meta description, one H1, heading "
                "order, more depth where the text is thin), then recheck the rankings.",
                demand=row.volume,
                evidence=[EvidenceItem(kind="page", label=row.title or url, url=url)],
            )
        )
    targets: dict[str, list[LinkSuggestion]] = defaultdict(list)
    for s in report.link_suggestions:
        targets[s.target_url].append(s)
    for target, suggestions in list(targets.items())[:_MAX_PAGE_FINDINGS]:
        first = suggestions[0]
        out.append(
            _finding(
                "link_opportunity",
                target,
                title=f"Link to the page for “{first.anchor}” from {len(suggestions)} stronger "
                "page(s)",
                detail=f"{target} {first.reason}.",
                action=f"Add a link with the anchor text “{first.anchor}” in the body of each "
                "page listed.",
                demand=first.keyword_volume,
                evidence=[
                    EvidenceItem(
                        kind="link",
                        label=f"from {s.source_title or s.source_url} (PageRank {s.source_pagerank})",
                        url=s.source_url,
                        value=s.source_pagerank,
                    )
                    for s in suggestions
                ],
            )
        )
    for o in report.ctr_opportunities[:_MAX_PAGE_FINDINGS]:
        what = "page" if o.kind == "page" else "query"
        out.append(
            _finding(
                "ctr_opportunity",
                f"{o.kind}:{o.label}",
                title=f"CTR {o.ctr:.1%} at position {o.position} for the {what} “{o.label}”: "
                f"about {o.extra_clicks:,} more clicks possible",
                detail=f"Search Console ({report.gsc_period or 'the export period'}): "
                f"{o.impressions:,} impressions, {o.clicks:,} clicks. Position {o.position} "
                f"usually gets about {o.expected_ctr:.1%}.",
                action="Rewrite the title and meta description to match what searchers want "
                "and stand out in the results; no new content or links needed.",
                demand=o.impressions,
                evidence=[
                    EvidenceItem(
                        kind="page" if o.kind == "page" else "keyword",
                        label=o.label,
                        url=o.label if o.kind == "page" else None,
                        value=o.extra_clicks,
                    )
                ],
            )
        )
    ranking_unlinked = [
        u for u in report.orphans if (r := by_url.get(u)) is not None and r.keywords
    ]
    if ranking_unlinked:
        volume = sum(by_url[u].volume for u in ranking_unlinked)
        out.append(
            _finding(
                "unlinked_pages",
                "unlinked",
                title=f"{len(ranking_unlinked)} ranking page(s) with no links from page text",
                detail=f"They rank for keywords worth {volume:,} searches a month, yet no "
                "scraped page links to them from its content (menus and footers aside). "
                + (report.notes[0] if report.notes else ""),
                action="Link to them from related articles and the theme's pillar page.",
                demand=volume,
                evidence=[
                    EvidenceItem(kind="page", label=by_url[u].top_keyword or u, url=u)
                    for u in ranking_unlinked
                ],
            )
        )
    if report.zero_traffic:
        out.append(
            _finding(
                "zero_traffic",
                "zero",
                title=f"{len(report.zero_traffic)} scraped page(s) rank for no keyword",
                detail="Indexable pages of the scrape that are not in the client's rankings: "
                "candidates to improve, merge into a stronger page, or drop."
                + (
                    " The client's keyword list is cut short, so some may rank beyond it."
                    if any("cut short" in n for n in report.notes)
                    else ""
                ),
                action="Check which of them should rank; improve or merge those, and leave "
                "out of the sitemap the ones that should not.",
                evidence=[EvidenceItem(kind="page", label=u, url=u) for u in report.zero_traffic],
            )
        )
    return out


_DR_GAP = 10.0  # Domain Rating points behind a competitor that make a finding
_REFDOMAIN_RATIO = 2.0  # or a competitor with this many times the referring domains


def _backlink_findings(snapshot: BacklinkSnapshot) -> list[Finding]:
    """Findings from the backlink snapshot: the link intersect and the authority gap."""
    out: list[Finding] = []
    insights = snapshot.insights
    rows = insights.link_intersect
    if rows and insights.client:
        rivals = sorted({c for r in rows for c in r.competitors})
        need = insights.min_competitors
        names = ", ".join(
            r.domain + (f" (DR {r.domain_rating:g})" if r.domain_rating is not None else "")
            for r in rows[:5]
        )
        out.append(
            _finding(
                "link_intersect",
                "link-intersect",
                title=f"{len(rows)} website(s) link to "
                + ("2 or more competitors" if need > 1 else "the competitor")
                + " but not to the client",
                detail=f"The strongest are {names}. They already link to pages like the "
                f"client's on {', '.join(rivals)}, so they are the likeliest to link to it "
                "too.",
                action="Open what these websites link to on the competitors' sites (guides, "
                "tools, research, listings, partner pages), make or improve the client's page "
                "on the same subject, and ask them for a link, strongest first.",
                competitors=rivals,
                competitor_pages=len(rows),
                evidence=[
                    EvidenceItem(
                        kind="link",
                        label=r.domain
                        + (f" (DR {r.domain_rating:g})" if r.domain_rating is not None else "")
                        + f": links to {', '.join(r.competitors)}",
                        website=r.domain,
                        url=f"https://{r.domain}/",
                        value=r.domain_rating,
                    )
                    for r in rows
                ],
            )
        )
    for gap in insights.authority:
        if gap.metric == "domain_rating":
            if gap.gap < _DR_GAP:
                continue
            title = (
                f"{gap.competitor} has Domain Rating {gap.competitor_value:g} against the "
                f"client's {gap.client:g}"
            )
            points = int(gap.gap // 10)
        else:
            if gap.competitor_value < _REFDOMAIN_RATIO * max(1.0, gap.client):
                continue
            title = (
                f"{gap.competitor} has {gap.competitor_value:,.0f} referring domains against "
                f"the client's {gap.client:,.0f}"
            )
            points = min(5, int(gap.competitor_value // max(1.0, gap.client)))
        out.append(
            _finding(
                "authority_gap",
                gap.competitor,
                title=title,
                detail=f"Stronger links let {gap.competitor} rank higher for the same content. "
                f"Referring domains: client {gap.client_refdomains:,}, {gap.competitor} "
                f"{gap.competitor_refdomains:,}.",
                action="Earn links to the client's strongest pages first: start with the link "
                "intersect list, then pages worth citing (research, tools, guides). Track the "
                "gap with a new pull or export each month.",
                competitors=[gap.competitor],
                competitor_pages=points,
                evidence=[
                    EvidenceItem(
                        kind="count",
                        label=(
                            "Domain Rating"
                            if gap.metric == "domain_rating"
                            else "Referring domains"
                        )
                        + f": client {gap.client:g}, {gap.competitor} {gap.competitor_value:g}",
                        website=gap.competitor,
                        value=gap.gap,
                    )
                ],
            )
        )
    return out


def _analytics_findings(report: AnalyticsReport) -> list[Finding]:
    """GA4: leaky pages, falling traffic or conversions, CTAs that never convert."""
    out: list[Finding] = []
    period = f" ({report.period})" if report.period else ""
    for p in report.leaky[:_MAX_PAGE_FINDINGS]:
        search = p.organic_sessions or p.gsc_clicks or 0
        out.append(
            _finding(
                "leaky_page",
                p.url,
                title=f"Search traffic that does not convert: {p.url}",
                detail=f"{search:,} visits from search{period}, but {p.reason}. Visitors arrive "
                "and leave: the page does not match what they searched for, or its next step is "
                "hard to find.",
                action="Check the searches that bring visitors here against what the page "
                "offers first; make the next step (form, call, product) visible above the fold.",
                demand=search,
                evidence=[EvidenceItem(kind="page", label=p.url, url=p.url, value=search)],
            )
        )
    for d in report.decays[:_MAX_PAGE_FINDINGS]:
        what = {
            "organic_sessions": "organic sessions",
            "sessions": "sessions",
            "key_events": "conversions",
        }[d.metric]
        out.append(
            _finding(
                "traffic_decay",
                f"{d.metric}:{d.url}",
                title=f"{what.capitalize()} down {abs(d.change):.0%}: {d.url}",
                detail=f"{d.before:,.0f} to {d.after:,.0f} {what} against the period before"
                f"{period}. Rankings can look flat while visits fall (an AI Overview above the "
                "result) or conversions stop (a broken form after a release).",
                action="Compare the page's rankings and search results for the same dates; if "
                "they held, test the form and the call to action, then check recent edits.",
                demand=round(d.before),
                evidence=[
                    EvidenceItem(
                        kind="change",
                        label=f"{what}: {d.before:,.0f} -> {d.after:,.0f}",
                        url=d.url,
                        value=d.change,
                    )
                ],
            )
        )
    for c in report.cta_gaps[:_MAX_PAGE_FINDINGS]:
        offers = ", ".join(c.ctas[:3]) or f"{c.forms} form(s)"
        out.append(
            _finding(
                "cta_no_conversions",
                c.url,
                title=f"A call to action nobody completes: {c.url}",
                detail=f"{c.sessions:,} sessions started here{period}, the page offers "
                f"{offers}, and GA4 recorded no key event, while other pages convert.",
                action="Submit the form yourself and check the key event fires in GA4 "
                "DebugView; if it does, move or reword the call to action.",
                demand=c.sessions,
                evidence=[EvidenceItem(kind="page", label=offers, url=c.url, value=c.sessions)],
            )
        )
    return out


def _roi_weighted(findings: list[Finding], report: AnalyticsReport) -> list[Finding]:
    """Findings in themes whose pages convert well above the site's average rank higher."""
    sessions = report.totals.get("sessions", 0) or 0
    average = (report.totals.get("key_events", 0) or 0) / sessions if sessions else 0.0
    converting = {
        t.key: t.conversion_rate
        for t in report.themes
        if average and t.sessions >= 50 and t.conversion_rate >= _CONVERTING_THEME * average
    }
    out = []
    for f in findings:
        rate = converting.get(f.theme_id or "")
        if rate is None:
            out.append(f)
            continue
        score = min(100, f.priority + _ROI_BONUS)
        out.append(
            f.model_copy(
                update={
                    "priority": score,
                    "severity": _severity(score),
                    "detail": f.detail
                    + f" GA4: this theme's pages convert {rate:.1%} of sessions against "
                    f"{average:.1%} for the site, so it ranks higher.",
                }
            )
        )
    return out


def build_findings(
    theme_map: ThemeMap,
    roles: Mapping[str, str],
    *,
    research: ResearchSnapshot | None = None,
    check: MonitorCheck | None = None,
    catalogs: Mapping[str, list[tuple[str, str | None]]] | None = None,
    suggested: Sequence[CompetitorSuggestion] = (),
    settings: GapSettings | None = None,
    client_domains: Sequence[str] = (),
    pages: PageReport | None = None,
    backlinks: BacklinkSnapshot | None = None,
    analytics: AnalyticsReport | None = None,
    monitoring: OpenIssues | None = None,
) -> list[Finding]:
    """Every finding, highest priority first.

    `client_domains` are addresses that are a client's website in any project: a
    suggested competitor at one of them (a sister brand) is never an unwatched
    competitor.
    """
    demand = _theme_demand(research)
    findings = _theme_findings(theme_map, roles, demand)
    if research is not None:
        findings += _keyword_findings(research, theme_map, roles, settings)
    if check is not None:
        findings += _momentum_findings(check, theme_map, roles, demand)
    if catalogs:
        findings += _offering_findings(catalogs, roles)
    findings += _unwatched_findings(suggested, client_domains)
    if pages is not None:
        findings += _page_findings(pages)
    if backlinks is not None:
        findings += _backlink_findings(backlinks)
    if monitoring is not None:
        findings += _drop_findings(monitoring.drops)
        findings += _seo_findings(monitoring.regressions)
    if analytics is not None:
        findings += _analytics_findings(analytics)
        findings = _roi_weighted(findings, analytics)
    findings = [_with_basis(f, theme_map) for f in findings]
    return sorted(findings, key=lambda f: (-f.priority, f.kind, f.title))


def _with_basis(finding: Finding, theme_map: ThemeMap) -> Finding:
    """A finding naming a lite-scanned competitor says what its figures rest on."""
    lite = {w.website: w.basis for w in theme_map.websites if w.scan == "lite" and w.basis}
    named = [w for w in finding.competitors if w in lite]
    if not named:
        return finding
    return finding.model_copy(update={"basis": "; ".join(f"{w}: {lite[w]}" for w in named)})
