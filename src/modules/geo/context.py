"""The project's data the GEO build reads.

Knowledge base, search data, page report, GA4, theme map and page stamps. Each part is
optional; a missing part is named in the notes.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from src.modules.content_processor.analysis.semantic_report import join_key
from src.modules.content_processor.projects.store import ProjectStore
from src.modules.content_processor.webapi.projects_api import KnowledgeAccess
from src.modules.geo.classify import domain_matches
from src.modules.geo.match import PageFacts, SiteContext, content_words
from src.modules.geo.models import GeoSetup

__all__ = ["BuildInputs", "load_inputs"]

Hit = tuple[str, str, list[str], int | None, int | None, float | None, float]


@dataclass
class BuildInputs:
    """Everything the full build reads, and what was missing."""

    site: SiteContext
    notes: list[str] = field(default_factory=list)
    backlinks: Any = None
    """The latest backlink snapshot (Ahrefs), or None."""
    ai_sessions: dict[str, int] = field(default_factory=dict)
    """join key -> GA4 sessions from AI assistants."""
    page_text: Callable[[str], str] | None = None
    """The client's own text of a page (from its scrape), for drafting."""


def load_inputs(
    projects: ProjectStore, access: KnowledgeAccess | None, project_id: str, setup: GeoSetup
) -> BuildInputs:
    """Read what the project holds; never raises for a missing part."""
    notes: list[str] = []
    site = SiteContext(market_words=content_words(setup.market))
    inputs = BuildInputs(site=site, notes=notes)
    _research(projects, project_id, setup, site, notes)
    _pages(projects, project_id, site, inputs, notes)
    if access is not None:
        _knowledge(projects, access, project_id, site, inputs, notes)
    else:
        notes.append("no knowledge base access: prompts are not matched to pages")
    try:
        from src.modules.backlinks.service import backlinks_store

        inputs.backlinks = backlinks_store(projects).latest(project_id)
    except Exception:  # noqa: BLE001 - optional input
        inputs.backlinks = None
    if inputs.backlinks is None:
        notes.append(
            "no backlink data: outlet authority is not shown (add an Ahrefs export or pull)"
        )
    return inputs


def _research(
    projects: ProjectStore, project_id: str, setup: GeoSetup, site: SiteContext, notes: list[str]
) -> None:
    try:
        from src.modules.research.service import research_store

        store = research_store(projects)
        snapshot = store.latest(project_id)
        gsc = store.latest_gsc(project_id)
    except Exception:  # noqa: BLE001 - optional input
        snapshot, gsc = None, None
    if snapshot is not None:
        for w in snapshot.websites:
            if w.role == "client" or domain_matches(w.website, setup.owned_domains):
                site.keywords += [
                    (r.keyword, int(r.volume or 0), int(r.position), r.url or "")
                    for r in w.keywords
                ]
    else:
        notes.append("no search data (Semrush): the prompts' searches and rankings are missing")
    if gsc is not None:
        site.gsc += [
            (r.query or "", r.page or "", int(r.impressions), float(r.position))
            for r in gsc.pairs
            if r.query and r.page
        ]
    else:
        notes.append("no Search Console import: Google's own positions and impressions are missing")


def _pages(
    projects: ProjectStore,
    project_id: str,
    site: SiteContext,
    inputs: BuildInputs,
    notes: list[str],
) -> None:
    try:
        from src.modules.research.service import research_store

        report = research_store(projects).latest_pages(project_id)
    except Exception:  # noqa: BLE001 - optional input
        report = None
    if report is not None:
        for row in report.pages:
            site.pages[join_key(row.url)] = PageFacts(
                title=row.title or "",
                indexable=row.indexable,
                words=row.word_count,
                keywords=row.keywords,
                best_position=row.best_position,
                inbound_links=row.inbound_body_links,
                flags=list(row.flags),
                ga_conversions=row.ga_conversions,
                gsc_clicks=row.gsc_clicks,
                gsc_impressions=row.gsc_impressions,
            )
    else:
        notes.append(
            "no page report: page rankings, links and health are missing (build it in Research)"
        )
    try:
        from src.modules.theming.service import theme_store

        theme_map = theme_store(projects).latest(project_id)
    except Exception:  # noqa: BLE001 - optional input
        theme_map = None
    if theme_map is not None:
        for p in theme_map.pages:
            facts = site.pages.setdefault(join_key(p.url), PageFacts(title=p.title or ""))
            facts.funnel_stage = "" if p.funnel_stage == "unknown" else p.funnel_stage
    try:
        from src.modules.analytics.service import analytics_store

        ga4 = analytics_store(projects).latest(project_id)
    except Exception:  # noqa: BLE001 - optional input
        ga4 = None
    if ga4 is not None:
        for r in ga4.rows:
            key = (
                join_key(r.url)
                if r.url.startswith("http")
                else join_key("https://" + ga4.website + r.url)
            )
            inputs.ai_sessions[key] = inputs.ai_sessions.get(key, 0) + r.ai_sessions
            page = site.pages.get(key)
            if page is not None:
                page.ga_ai_sessions = (page.ga_ai_sessions or 0) + r.ai_sessions
                if page.ga_conversions is None:
                    page.ga_conversions = r.key_events


def _knowledge(
    projects: ProjectStore,
    access: KnowledgeAccess,
    project_id: str,
    site: SiteContext,
    inputs: BuildInputs,
    notes: list[str],
) -> None:
    from src.modules.analyst.playground import Playground, ScopeError

    try:
        play = Playground(projects, access, [project_id])
    except ScopeError as exc:
        notes.append(f"the knowledge base could not be opened: {exc}")
        return
    clients = [w for w in play.websites() if play.role_in_run(w) == "client"]
    datas = [d for w in clients if (d := play.site_data(w)) is not None]
    if not datas:
        notes.append("no client website has a searchable scrape: prompts are not matched to pages")
        return
    spaces = [d.copy.space() for d in datas]
    for d in datas:
        for url, stamp in play.stamps(d).items():
            facts = site.pages.setdefault(join_key(url), PageFacts(title=stamp.title or ""))
            robots = (stamp.robots_meta or "").lower()
            facts.noindex = "noindex" in robots
            if facts.noindex:
                facts.indexable = False
            if stamp.canonical and join_key(stamp.canonical) != join_key(url):
                facts.canonical_elsewhere = stamp.canonical
            if not facts.title:
                facts.title = stamp.title or ""
    counts: dict[str, int] = {}

    def page_chunks(url: str) -> int | None:
        if url in counts:
            return counts[url]
        for d in datas:
            store = play.open_store(d)
            try:
                rows = store.page_chunks(url)
            finally:
                store.close()
            if rows:
                counts[url] = len(rows)
                return counts[url]
        counts[url] = 0
        return None

    def search(prompt: str) -> list[Hit]:
        from src.modules.content_processor.knowledge.reranker import get_reranker
        from src.modules.content_processor.knowledge.retrieve import retrieve

        result = retrieve(
            spaces,
            prompt,
            open_store=access.open_store,
            embedder_for=access.embedder_for,
            k=6,
            reranker=get_reranker(),
        )
        hits: list[Hit] = []
        for found in result.hits:
            chunk = found.hit.chunk
            hits.append(
                (
                    chunk.url,
                    chunk.verbatim_text,
                    list(chunk.heading_path),
                    chunk.order,
                    page_chunks(chunk.url),
                    found.hit.rerank_score,
                    float(
                        found.hit.vector_score
                        if found.hit.vector_score is not None
                        else found.score
                    ),
                )
            )
        return hits

    def page_text(url: str) -> str:
        for d in datas:
            store = play.open_store(d)
            try:
                rows = store.page_chunks(url)
            finally:
                store.close()
            if rows:
                return "\n\n".join(r.verbatim_text for r in rows)
        return ""

    site.search = search
    inputs.page_text = page_text
