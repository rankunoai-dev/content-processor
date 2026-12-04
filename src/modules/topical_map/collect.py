"""Gather a project's keywords and the client's addresses from every source it has.

Order: uploaded exports, what the app already holds (research snapshot, shared Semrush
captures, Search Console), then Semrush within the caps. A missing source is named with
what the report loses; it never stops the build. Dummy data (the stand-ins) is refused.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Final
from urllib.parse import unquote, urlsplit

import httpx

from src.modules.analyst.playground import Playground
from src.modules.content_processor.analysis.semantic_report import join_key
from src.modules.content_processor.projects.store import ProjectStore
from src.modules.research.importer import keyword_rows
from src.modules.research.semrush import (
    SHARED_PACER,
    UNITS_PER_LINE,
    SemrushClient,
    SemrushError,
    UnitBudget,
)
from src.modules.research.service import ResearchSettings, address_refusal, unit_log
from src.modules.topical_map.importers import KeywordExport
from src.modules.topical_map.models import ClientPage, Keyword, SourceState, TopicalSetup

__all__ = ["Collected", "client_pages", "collect", "path_words", "readiness"]

Say = Callable[[str], None]
INTENTS: Final = {
    "0": "commercial",
    "1": "informational",
    "2": "navigational",
    "3": "transactional",
}
CACHE_PLATFORM: Final = "semrush-nonbrand"
METRICS_PLATFORM: Final = "semrush-keywords"
CLIENT_SHARE: Final = 0.45
METRICS_SHARE: Final = 0.15
MIN_LINES: Final = 20
_LOCALE = re.compile(r"^/([a-z]{2})(?:[-_][a-z]{2})?(?:/|$)", re.I)
_NOT_PAGE = re.compile(
    r"\.(pdf|jpe?g|png|gif|svg|webp|css|js|json|xml|zip|docx?|xlsx?|pptx?|mp[34]|m4a|wav|webm|ico)$",
    re.I,
)


@dataclass
class Collected:
    """Everything gathered for one build."""

    keywords: dict[str, Keyword] = field(default_factory=dict)
    pages: dict[str, ClientPage] = field(default_factory=dict)
    sources: list[SourceState] = field(default_factory=list)
    client_domains: list[str] = field(default_factory=list)
    competitors: dict[str, str] = field(default_factory=dict)
    offerings: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    semrush_units: int = 0
    site_lists: dict[str, KeywordExport] = field(default_factory=dict)
    """website -> an uploaded list of its pages"""
    client_floor: int | None = None
    """Every search of this volume or more that the client ranks for (top 100) is known."""
    client_list_cut: bool = False
    """The client's keyword list stopped at a limit: a missing search may still rank."""

    def word(self, text: str, source: str) -> Keyword:
        """The keyword's record (made when new), marked as seen in `source`."""
        key = " ".join(text.casefold().split())
        found = self.keywords.get(key)
        if found is None:
            found = self.keywords[key] = Keyword(keyword=key)
        if source not in found.sources:
            found.sources.append(source)
        return found


def _root(domain: str) -> str:
    return domain.casefold().removeprefix("www.").split("/", 1)[0]


def path_words(url: str) -> str:
    """The address's last folder as words ("/info-guide/rfp-process" -> "rfp process")."""
    parts = [p for p in unquote(urlsplit(url).path).split("/") if p]
    return re.sub(r"[-_.]+", " ", re.sub(r"\.\w{2,5}$", "", parts[-1])).strip() if parts else ""


_LISTING = re.compile(
    r"/(tags?|categor(y|ies)|authors?|topics?|search|archives?|page)(/|$)|[?&](s|q|page)=", re.I
)


def _is_listing(url: str) -> bool:
    """Tag, category, author and search pages list other pages: never a page to optimise."""
    parts = urlsplit(url)
    return bool(_LISTING.search(f"{parts.path}?{parts.query}"))


def _other_language(url: str, language: str) -> bool:
    found = _LOCALE.match(urlsplit(url).path)
    return bool(found) and found is not None and found.group(1).casefold() != language


# -- the client's addresses --------------------------------------------------------------


def client_pages(
    projects: ProjectStore,
    play: Playground,
    project_id: str,
    setup: TopicalSetup,
    added: Iterable[str],
    *,
    sitemap: Callable[[str], list[str]] | None = None,
) -> tuple[dict[str, ClientPage], list[SourceState]]:
    """Every page address known for the client, by join key, and where they came from."""
    pages: dict[str, ClientPage] = {}
    counts: dict[str, int] = {}

    def add(url: str, source: str) -> ClientPage | None:
        if _NOT_PAGE.search(urlsplit(url).path) or _other_language(url, "en"):
            return None
        if setup.section and not urlsplit(url).path.startswith(setup.section):
            return None
        key = join_key(url)
        page = pages.get(key)
        if page is None:
            page = pages[key] = ClientPage(url=url, key=key, listing=_is_listing(url))
        if source not in page.sources:
            page.sources.append(source)
            counts[source] = counts.get(source, 0) + 1
        return page

    for website in play.websites():
        if play.role_in_run(website) != "client":
            continue
        data = play.site_data(website)
        if data is None:
            continue
        for stamp in play.stamps(data).values():
            if stamp.is_asset or (stamp.lang and not stamp.lang.casefold().startswith("en")):
                continue
            page = add(stamp.url, "scraped")
            if page is None:
                continue
            page.read = True
            page.title = stamp.title or ""
            page.h1 = stamp.h1 or ""
            page.words = stamp.main_word_count or stamp.word_count
            if "noindex" in (stamp.robots_meta or "").casefold():
                page.problem = "noindex"
            elif stamp.canonical and join_key(stamp.canonical) != page.key:
                page.canonical_key = join_key(stamp.canonical)
    for site in projects.get(project_id).sites:
        if site.role == "competitor":
            continue
        for item in projects.urls(project_id, site.site_id):
            add(item.url, "project addresses")
        if sitemap is not None:
            for domain in site.domains[:1]:
                for url in sitemap(domain):
                    add(url, "sitemap")
    for url in added:
        add(url, "added by the team")
    read = sum(p.read for p in pages.values())
    states = [
        SourceState(
            key="addresses",
            name="Client pages",
            state="used" if pages else "missing",
            keywords=0,
            detail=(
                f"{len(pages):,} addresses known, {read:,} read ("
                + ", ".join(f"{k} {v:,}" for k, v in counts.items())
                + ")"
                if pages
                else "no client address is known"
            ),
            gives="which searches already have a page",
        )
    ]
    return pages, states


def live_sitemap(domain: str) -> list[str]:
    """The website's sitemap addresses (free); empty when it has none or refuses."""
    from src.modules.content_processor.workers.fetch_worker import visitor_user_agent
    from src.modules.monitoring.recrawl import read_sitemaps

    try:
        with httpx.Client(
            timeout=20, follow_redirects=True, headers={"User-Agent": visitor_user_agent()}
        ) as client:
            return read_sitemaps(domain, client).urls
    except (httpx.HTTPError, ValueError, OSError):
        return []


# -- keywords --------------------------------------------------------------------------


def _set_position(word: Keyword, domain: str, position: float | None, url: str) -> None:
    if position is None or position < 1:
        return
    old = word.positions.get(domain)
    if old is None or position < old[0]:
        word.positions[domain] = (int(round(position)), url)


def _metrics(
    word: Keyword, volume: int | None, difficulty: float | None, cpc: float | None
) -> None:
    """Fill what is still unknown (the first source keeps its say, so sources never mix)."""
    if word.volume is None and volume is not None:
        word.volume = volume
    if word.difficulty is None and difficulty is not None:
        word.difficulty = difficulty
    if word.cpc is None and cpc:
        word.cpc = cpc


def _uploads(found: Collected, uploads: Sequence[KeywordExport]) -> None:
    for export in uploads:
        if export.kind == "pages":
            found.site_lists[export.website] = export
            found.sources.append(
                SourceState(
                    key=f"upload:{export.upload_id}",
                    name=f"{export.kind_words}: {export.file_name}",
                    state="used",
                    detail=f"{export.website}: {len(export.rows):,} pages",
                )
            )
            continue
        if export.floor is not None and export.website in found.client_domains:
            found.client_floor = min(export.floor, found.client_floor or export.floor)
        name = f"upload: {export.kind_words}"
        for row in export.rows:
            word = found.word(row.keyword, name)
            _metrics(word, row.volume, row.difficulty, row.cpc)
            if row.group:
                word.team_group = row.group
            if export.kind in ("ads_terms", "ads_keywords"):
                word.ads_cost = (word.ads_cost or 0.0) + (row.cost or 0.0)
                word.ads_clicks = (word.ads_clicks or 0) + (row.clicks or 0)
                word.ads_conversions = (word.ads_conversions or 0.0) + (row.conversions or 0.0)
            elif export.kind == "search_console":
                _search_console(word, row.impressions or 0, row.clicks or 0, row.position, row.url)
            elif export.website:
                _set_position(word, export.website, row.position, row.url)
                word.list_volume = max(word.list_volume or 0, row.volume or 0)
                if row.position is None and export.website in found.client_domains:
                    word.checked = True
        found.sources.append(
            SourceState(
                key=f"upload:{export.upload_id}",
                name=f"{export.kind_words}: {export.file_name}",
                state="used",
                keywords=len(export.rows),
                detail=export.website,
            )
        )


def _search_console(
    word: Keyword, impressions: int, clicks: int, position: float | None, url: str
) -> None:
    better = impressions > (word.gsc_impressions or 0)
    word.gsc_impressions = (word.gsc_impressions or 0) + impressions
    word.gsc_clicks = (word.gsc_clicks or 0) + clicks
    if better or word.gsc_position is None:
        word.gsc_position = position
        word.gsc_url = url or word.gsc_url


def _held(projects: ProjectStore, project_id: str, found: Collected) -> None:
    """What the app already holds: the research snapshot and the Search Console pull."""
    from src.modules.research.service import research_store
    from src.modules.research.standin import DUMMY_NOTE

    store = research_store(projects)
    snapshot = store.latest(project_id)
    if snapshot is not None and DUMMY_NOTE in snapshot.notes:
        found.notes.append("The saved research data is dummy data: it was left out")
        snapshot = None
    if snapshot is not None:
        count = 0
        for site in snapshot.websites:
            for row in site.keywords:
                word = found.word(row.keyword, "research")
                _metrics(word, row.volume or None, row.difficulty, row.cpc)
                _set_position(word, _root(site.website), row.position, row.url or "")
                count += 1
        found.sources.append(
            SourceState(
                key="research",
                name="Research tab (Semrush)",
                state="used",
                keywords=count,
                detail=f"saved {snapshot.created_at:%d %b %Y}",
            )
        )
    gsc = store.latest_gsc(project_id)
    if gsc is None:
        found.sources.append(
            SourceState(
                key="gsc",
                name="Search Console",
                state="missing",
                detail="pull it or upload an export in the Research tab",
                gives="Google's own positions, clicks and the searches tools miss",
            )
        )
        return
    rows = gsc.pairs or gsc.queries
    for item in rows:
        if item.query:
            word = found.word(item.query, "search console")
            _search_console(word, item.impressions, item.clicks, item.position, item.page or "")
    found.sources.append(
        SourceState(
            key="gsc",
            name="Search Console",
            state="used",
            keywords=len(rows),
            detail=gsc.period + (" (cut short by Google's limit)" if gsc.truncated else ""),
        )
    )


def _brand_words(setup: TopicalSetup, domain: str) -> list[str]:
    stem = _root(domain).split(".")[-2] if "." in domain else domain
    words = [stem] + [b for b in setup.brand_terms if " " not in b and stem in b.casefold()]
    return list(dict.fromkeys(w.casefold() for w in words if len(w) >= 3))


def _semrush(
    projects: ProjectStore,
    project_id: str,
    setup: TopicalSetup,
    found: Collected,
    settings: ResearchSettings,
    say: Say,
    http: Callable[[], httpx.Client] | None,
    seeds: Sequence[str],
) -> None:
    """Non-brand keywords of the client and its competitors, then metrics for the rest."""
    from src.modules.capture_cache import CaptureEntry, cache_for, domain_key

    source = SourceState(
        key="semrush",
        name="Semrush",
        state="refused",
        gives="search volumes, difficulty, prices and competitors' positions",
    )
    found.sources.append(source)
    log = unit_log(projects)
    budget = UnitBudget(
        log,
        enabled=settings.enabled and bool(settings.api_key),
        monthly_units=settings.monthly_units,
        pull_units=min(settings.pull_units, setup.max_semrush_units),
        scope_units=settings.scope_units,
        scope_projects=settings.scope_projects,
    )
    refusal = budget.refusal() or address_refusal(settings.base_url)
    confidential = projects.get(project_id).confidential
    cache = cache_for(projects.root)
    domains = [found.client_domains[0]] if found.client_domains else []
    domains += [d for d in found.competitors if d not in domains]
    per_line = UNITS_PER_LINE["domain_organic"]
    total = max(0, budget.left if refusal is None else 0)
    client = None
    if refusal is None and settings.api_key:
        SHARED_PACER.interval_s = settings.min_interval_ms / 1000
        client = SemrushClient(
            settings.api_key,
            budget,
            log,
            project_id,
            client=http() if http else None,
            base_url=settings.base_url,
            pacer=SHARED_PACER,
        )
    keywords, details = 0, []
    try:
        for i, domain in enumerate(domains):
            share = (
                CLIENT_SHARE
                if i == 0
                else ((1 - CLIENT_SHARE - METRICS_SHARE) / max(1, len(domains) - 1))
            )
            lines = int(total * share) // per_line
            key = domain_key(domain, setup.database)
            entry = (
                None
                if confidential
                else cache.get_fresh(CACHE_PLATFORM, key, max_age_days=settings.fresh_days)
            )
            rows: list[dict[str, str]] = []
            kept = entry.payload if entry is not None else {}
            # a cached list cut far shorter than this run may ask for is not the whole website
            if kept and (client is None or int(kept["limit"]) * 2 >= lines):
                rows = [dict(r) for r in kept["rows"]]
                details.append(f"{domain} {len(rows)} (saved)")
            elif client is not None and lines >= MIN_LINES:
                say(f"reading {domain} from Semrush")
                try:
                    rows = client.domain_organic(
                        domain, setup.database, lines, exclude=_brand_words(setup, domain)
                    )
                except SemrushError as exc:
                    found.notes.append(f"Semrush, {domain}: {exc}")
                    continue
                details.append(
                    f"{domain} {len(rows)}" + (" (more exist)" if len(rows) >= lines else "")
                )
                if not confidential and "api.semrush.com" in settings.base_url and rows:
                    cache.put(
                        CaptureEntry(
                            platform=CACHE_PLATFORM,
                            key=key,
                            domain=domain,
                            scope=setup.database,
                            captured_at=datetime.now(UTC),
                            ttl_days=max(settings.fresh_days, 1),
                            source="api",
                            payload={"limit": lines, "rows": rows},
                        )
                    )
            if i == 0:
                asked_for = int(kept["limit"]) if kept and "(saved)" in details[-1] else lines
                found.client_list_cut = len(rows) >= asked_for
            intents = {r.get("Keyword", "").casefold(): r.get("Intents", "") for r in rows}
            for row in keyword_rows(rows):
                word = found.word(row.keyword, "semrush")
                _metrics(word, row.volume, row.difficulty, row.cpc)
                _set_position(word, domain, row.position, row.url or "")
                code = intents.get(row.keyword.casefold(), "").split(",")[0].strip()
                word.intent = word.intent or INTENTS.get(code, "")
                keywords += 1
        if client is not None or not confidential:  # saved figures are used without units too
            keywords += _seed_metrics(
                found, client, setup, seeds, int(total * METRICS_SHARE), cache, confidential
            )
            found.semrush_units = budget.spent if client is not None else 0
    finally:
        if client is not None:
            client.close()
    source.keywords = keywords
    if keywords:
        source.state = "used"
        source.detail = "; ".join(details) + f"; {found.semrush_units:,} units"
    else:
        source.detail = refusal or "no keyword was returned"


def _seed_metrics(
    found: Collected,
    client: SemrushClient | None,
    setup: TopicalSetup,
    seeds: Sequence[str],
    units: int,
    cache: Any,
    confidential: bool,
) -> int:
    """Volumes for known searches without one, then for what the client's pages are called.

    Answers are kept (also "Semrush does not know it"), so a rebuild asks only what is new.
    """
    from src.modules.capture_cache import CaptureEntry

    key = f"{setup.project_id}__{setup.database}"
    entry = None if confidential else cache.get_fresh(METRICS_PLATFORM, key, max_age_days=60)
    kept: dict[str, dict[str, str]] = dict(entry.payload["rows"]) if entry is not None else {}
    unknown = [
        k.keyword
        for k in sorted(
            found.keywords.values(), key=lambda k: -(k.gsc_impressions or k.ads_clicks or 0)
        )
        if k.volume is None
    ]
    wanted = list(dict.fromkeys([*unknown, *(s for s in seeds if s not in found.keywords)]))
    asked = [w for w in wanted if w not in kept][: units // UNITS_PER_LINE["phrase_these"]]
    for start in range(0, len(asked) if client is not None else 0, 100):
        assert client is not None  # noqa: S101 - the range is empty without it
        batch = asked[start : start + 100]
        try:
            rows = client.phrase_these(batch, setup.database)
        except SemrushError as exc:
            found.notes.append(f"Semrush keyword figures: {exc}")
            break
        kept.update({phrase: {} for phrase in batch})
        kept.update({r["Keyword"].casefold(): r for r in rows if r.get("Keyword")})
    if asked and client is not None and not confidential:
        cache.put(
            CaptureEntry(
                platform=METRICS_PLATFORM,
                key=key,
                domain=setup.project_id,
                scope=setup.database,
                captured_at=entry.captured_at if entry is not None else datetime.now(UTC),
                ttl_days=60,
                payload={"rows": kept},
            )
        )
    count = 0
    for phrase in wanted:
        row = kept.get(phrase)
        if not row:
            continue
        word = found.word(phrase, "semrush" if phrase in found.keywords else "client pages")
        difficulty = row.get("Keyword Difficulty Index") or row.get("Keyword Difficulty")
        _metrics(
            word,
            int(float(row.get("Search Volume") or 0)),
            float(difficulty) if difficulty else None,
            float(row.get("CPC") or 0),
        )
        code = (row.get("Intent") or row.get("Intents") or "").split(",")[0].strip()
        word.intent = word.intent or INTENTS.get(code, "")
        count += 1
    return count


_EDITORIAL = re.compile(
    r"/(blogs?|news\w*|podcasts?|webcasts?|bulletins?|events?|case-studies|careers?|company"
    r"|white-papers|research-reports|knowledge-bank|download)(/|$)"
)
_SEED = re.compile(r"^[a-z][a-z0-9&/+ -]{3,48}$")


def _seeds(found: Collected, brands: Sequence[str]) -> list[str]:
    """Short names of what the client sells and writes about (offerings, then H1s)."""
    names = [*found.offerings]
    names += [
        p.h1
        for p in found.pages.values()
        if p.read and p.h1 and not p.listing and not _EDITORIAL.search(urlsplit(p.url).path)
    ]
    out: list[str] = []
    for name in names:
        text = " ".join(name.casefold().replace("’", "'").split())
        if 2 <= len(text.split()) <= 5 and _SEED.match(text) and not any(b in text for b in brands):
            out.append(text)
    return list(dict.fromkeys(out))


def _who(projects: ProjectStore, play: Playground, project_id: str, found: Collected) -> None:
    """The client's domains (subdomains of another left out) and its competitors."""
    sites = projects.get(project_id).sites
    roots = sorted({_root(d) for s in sites if s.role != "competitor" for d in s.domains}, key=len)
    for d in roots:
        if not any(d.endswith("." + kept) for kept in found.client_domains):
            found.client_domains.append(d)
    found.competitors = {
        _root(s.domains[0]): s.name for s in sites if s.role == "competitor" and s.domains
    }
    from src.modules.content_processor.knowledge.catalog_models import Catalog

    for website in play.websites():
        if play.role_in_run(website) != "client":
            continue
        data = play.site_data(website)
        path = data.file(".catalog.json") if data is not None else None
        if path is not None:
            catalog = Catalog.model_validate_json(path.read_text(encoding="utf-8"))
            found.offerings += [o.name for o in catalog.offerings]
    found.offerings = list(dict.fromkeys(found.offerings))


def collect(
    projects: ProjectStore,
    access: Any,
    project_id: str,
    setup: TopicalSetup,
    uploads: Sequence[KeywordExport],
    added_urls: Sequence[str],
    *,
    settings: ResearchSettings,
    say: Say,
    http: Callable[[], httpx.Client] | None = None,
    sitemap: Callable[[str], list[str]] | None = live_sitemap,
) -> Collected:
    """Everything one build needs (see the module text)."""
    found = Collected()
    play = Playground(projects, access, [project_id])
    _who(projects, play, project_id, found)
    say("listing the client's pages")
    found.pages, found.sources = client_pages(
        projects, play, project_id, setup, added_urls, sitemap=sitemap
    )
    say("reading the keywords already held")
    _uploads(found, uploads)
    _held(projects, project_id, found)
    brands = [b.casefold() for b in setup.brand_terms]
    if setup.max_semrush_units:
        seeds = _seeds(found, brands)
        _semrush(projects, project_id, setup, found, settings, say, http, seeds)
    if not any(u.kind.startswith("ads_") for u in uploads):
        found.sources.append(
            SourceState(
                key="ads",
                name="Google Ads",
                state="missing",
                detail="upload the search terms report",
                gives="what people who clicked the ads typed, and the paid-to-organic sheet",
            )
        )
    # addresses that rank but no other source listed
    for word in found.keywords.values():
        ranking = [word.gsc_url] + [
            word.positions[d][1] for d in found.client_domains if d in word.positions
        ]
        for url in ranking:
            if url and join_key(url) not in found.pages and not _other_language(url, "en"):
                key = join_key(url)
                found.pages[key] = ClientPage(
                    url=url, key=key, sources=["search results"], listing=_is_listing(url)
                )
    return found


def readiness(
    projects: ProjectStore,
    project_id: str,
    uploads: Sequence[KeywordExport],
    settings: ResearchSettings,
    claude_refusal: str | None,
) -> list[SourceState]:
    """What each source can give before a build (no network, nothing spent)."""
    from src.modules.research.service import research_store

    log = unit_log(projects)
    budget = UnitBudget(
        log,
        enabled=settings.enabled and bool(settings.api_key),
        monthly_units=settings.monthly_units,
        pull_units=settings.pull_units,
        scope_units=settings.scope_units,
        scope_projects=settings.scope_projects,
    )
    refusal = budget.refusal()
    store = research_store(projects)
    gsc = store.latest_gsc(project_id)
    ads = [u for u in uploads if u.kind.startswith("ads_")]
    return [
        SourceState(
            key="uploads",
            name="Uploaded keyword exports",
            state="ready" if uploads else "missing",
            keywords=sum(len(u.rows) for u in uploads),
            detail=f"{len(uploads)} file(s)" if uploads else "none yet",
            gives="large keyword lists without using API units",
        ),
        SourceState(
            key="semrush",
            name="Semrush",
            state="refused" if refusal else "ready",
            detail=refusal or f"{budget.left:,} units can be used now",
            gives="search volumes, difficulty, prices and competitors' positions",
        ),
        SourceState(
            key="gsc",
            name="Search Console",
            state="ready" if gsc else "missing",
            keywords=len(gsc.queries) if gsc else 0,
            detail=gsc.period if gsc else "pull it or upload an export in the Research tab",
            gives="Google's own positions, clicks and the searches tools miss",
        ),
        SourceState(
            key="ads",
            name="Google Ads",
            state="ready" if ads else "missing",
            keywords=sum(len(u.rows) for u in ads),
            detail="" if ads else "upload the search terms report",
            gives="the paid-to-organic sheet",
        ),
        SourceState(
            key="claude",
            name="Claude",
            state="refused" if claude_refusal else "ready",
            detail=claude_refusal or "within its run, daily and monthly caps",
            gives="themes, relevance and page grouping (a simpler local method is used without it)",
        ),
    ]
