"""Build a project's topical map, in the background or at once."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from src.core.logger import get_logger
from src.modules.analyst.policy import Budget, DataPolicy, SpendLog
from src.modules.content_processor.analysis.semantic_report import join_key
from src.modules.content_processor.export.tabular import write_xlsx
from src.modules.content_processor.projects.store import ProjectStore
from src.modules.research.service import ResearchSettings
from src.modules.topical_map.claude import ClaudeError, JsonClaude
from src.modules.topical_map.collect import Collected, collect
from src.modules.topical_map.confidence import theme_confidence
from src.modules.topical_map.coverage import (
    coverage_rows,
    nearest_pages,
    page_confidence,
    site_pages,
    subthemes,
)
from src.modules.topical_map.learn import Embed
from src.modules.topical_map.models import (
    BuildStatus,
    Keyword,
    SourceState,
    ThemeList,
    TopicalMap,
    TopicalSetup,
)
from src.modules.topical_map.organise import (
    NOT_RELEVANT,
    REASONS,
    Earlier,
    Group,
    PageGroup,
    group_keywords,
    label_groups,
    make_pages,
    suggest_themes,
)
from src.modules.topical_map.plan import plan_pages
from src.modules.topical_map.rationale import explain_pages
from src.modules.topical_map.report import topical_tables
from src.modules.topical_map.store import TopicalStore

__all__ = [
    "build_map",
    "claude_for",
    "claude_refusal",
    "draft_setup",
    "setup_for",
    "start_build",
    "topical_store",
]

_logger = get_logger("topical_map.service")
_GUARD = threading.Lock()
_RUNNING: dict[str, threading.Thread] = {}
_COMPARES = (" vs ", " versus ", "alternative", "competitor", "compare")


def topical_store(projects: ProjectStore) -> TopicalStore:
    """The topical maps next to the projects (`<app data>/topical_map`)."""
    return TopicalStore(Path(str(projects.root)) / "topical_map")


def draft_setup(projects: ProjectStore, project_id: str) -> TopicalSetup:
    """A setup prefilled from the project."""
    project = projects.get(project_id)
    ours = [s for s in project.sites if s.role != "competitor"]
    stems = [d.removeprefix("www.").split(".")[0] for s in ours for d in s.domains[:1]]
    brands = [project.client_name, *(s.name for s in ours), *(stems[:1])]
    return TopicalSetup(
        project_id=project_id,
        brand_terms=list(dict.fromkeys(b.casefold() for b in brands if b and len(b) >= 3)),
    )


def setup_for(projects: ProjectStore, project_id: str) -> TopicalSetup:
    """The saved setup, else the draft."""
    return topical_store(projects).setup(project_id) or draft_setup(projects, project_id)


def _claude_parts(projects: ProjectStore, setup: TopicalSetup) -> tuple[Budget, SpendLog, Any]:
    from src.core.config import get_settings

    s = get_settings()
    spend = SpendLog(Path(str(projects.root)) / "analyst")
    budget = Budget(
        spend,
        enabled=s.cp_claude_enabled,
        run_cap=min(s.cp_claude_run_cap_usd, setup.max_claude_usd),
        daily_cap=s.cp_claude_daily_cap_usd,
        monthly_cap=s.cp_claude_monthly_cap_usd,
    )
    return budget, spend, s


def claude_refusal(projects: ProjectStore, setup: TopicalSetup) -> str | None:
    """Why this project's map is built without Claude, or None."""
    if not setup.use_claude:
        return "switched off in this map's setup"
    policy = DataPolicy(Path(str(projects.root)) / "analyst", projects)
    if policy.data_class(setup.project_id) != "public":
        return "this project is confidential: nothing is sent to Claude"
    return _claude_parts(projects, setup)[0].refusal()


def claude_for(
    projects: ProjectStore, setup: TopicalSetup, run_id: str
) -> tuple[JsonClaude | None, str | None]:
    """Claude under the app's caps, or None with the reason."""
    refusal = claude_refusal(projects, setup)
    if refusal:
        return None, refusal
    budget, spend, settings = _claude_parts(projects, setup)
    return JsonClaude(budget, spend, run_id, settings=settings), None


def _local_embed() -> Embed | None:
    """The small CPU model, when it is already installed."""
    from src.core.config import get_settings
    from src.modules.content_processor.knowledge.cpu_embedder import (
        cpu_available,
        shared_cpu_embedder,
    )

    if not cpu_available():
        return None
    try:
        return shared_cpu_embedder(cache_dir=get_settings().cp_model_cache_dir).embed
    except RuntimeError:
        return None


def _set_aside(groups: list[Group]) -> list[Group]:
    """Keep the groups worth a page; mark the others with the reason."""
    kept: list[Group] = []
    for g in groups:
        reason = ""
        if g.head.brand == "client":
            reason = "the client's own brand"
        elif g.head.brand == "competitor" and not any(c in g.head.keyword for c in _COMPARES):
            reason = "a competitor's brand"
        if reason:
            for k in g.members:
                k.excluded = reason
        else:
            kept.append(g)
    return kept


def _business(setup: TopicalSetup, found: Collected) -> str:
    text = setup.business or (
        f"{', '.join(setup.brand_terms[:3]) or 'The client'} offers: "
        + ", ".join(found.offerings[:60])
    )
    if setup.audience:
        text += f"\nBuyers: {setup.audience}"
    if setup.not_offered:
        text += f"\nIt does not offer: {', '.join(setup.not_offered)}"
    return text


def _earlier(store: TopicalStore, themes: ThemeList, project_id: str) -> Earlier | None:
    """The previous map's decisions, when it used Claude and the same themes."""
    last = store.latest(project_id)
    if last is None or last.themes.themes != themes.themes:
        return None
    if not any(s.key == "claude" and s.state == "used" for s in last.sources):
        return None
    out = Earlier()
    held: dict[str, set[str]] = {}
    for k in store.keywords(project_id, last.map_id):
        if k.theme_id:
            out.themes[k.group] = k.theme_id
            if k.theme_id == NOT_RELEVANT:
                out.reasons[k.group] = k.excluded
        if k.page_id and not k.excluded:
            held.setdefault(k.page_id, set()).add(k.group)
    out.pages = [
        (PageGroup(p.name, p.page_type, p.fit, p.theme_id, subtheme=p.subtheme), held[p.page_id])
        for p in last.pages
        # pages grouped without Claude have no sub-theme of their own: Claude designs them now
        if p.page_id in held and p.subtheme != p.theme
    ]
    return out


def build_map(
    projects: ProjectStore,
    access: Any,
    project_id: str,
    *,
    research: ResearchSettings | None = None,
    progress: Callable[[str], None] | None = None,
    claude: JsonClaude | None = None,
    embed: Embed | None = None,
    **collecting: Any,
) -> tuple[TopicalMap, Path]:
    """Collect, organise, plan and save; returns the map and its workbook."""
    from src.core.config import get_settings
    from src.core.eta import eta_book

    started = time.monotonic()
    say = progress or (lambda _text: None)
    settings = get_settings()
    store = topical_store(projects)
    setup = setup_for(projects, project_id)
    built = datetime.now(UTC)
    map_id = built.strftime("map-%Y%m%d-%H%M%S-") + f"{built.microsecond // 1000:03d}"
    found = collect(
        projects,
        access,
        project_id,
        setup,
        store.uploads(project_id),
        store.urls(project_id),
        settings=research or ResearchSettings.from_env(),
        say=say,
        **collecting,
    )
    if not found.keywords:
        msg = "no keywords were found: upload an export, pull Search Console, or switch Semrush on"
        raise ValueError(msg)
    notes = found.notes
    refusal: str | None = None
    if claude is None:
        claude, refusal = claude_for(projects, setup, map_id)
    if embed is None:
        embed = _local_embed()
    rivals = [d.split(".")[0] for d in found.competitors] + list(found.competitors.values())
    groups = _set_aside(group_keywords(found.keywords.values(), setup.brand_terms, rivals))
    business = _business(setup, found)
    model = settings.cp_claude_model
    themes = store.themes(project_id)
    if themes is None or not themes.themes:
        say("suggesting themes")
        try:
            themes = suggest_themes(
                groups, business, found.offerings, claude, model, built, setup.suites
            )
        except ClaudeError as exc:
            notes.append(f"Themes were not suggested by Claude: {exc}")
            themes = suggest_themes(groups, business, found.offerings, None, model, built)
        store.save_themes(project_id, themes)
    say(f"sorting {len(groups):,} searches into {len(themes.themes)} themes")
    earlier = _earlier(store, themes, project_id)
    label_groups(
        groups,
        themes,
        business,
        store.corrections(project_id),
        claude,
        settings.cp_topical_label_model,
        embed,
        limit=settings.cp_topical_label_limit,
        notes=notes,
        earlier=earlier,
    )
    for g in groups:
        for k in g.members:
            k.theme_id, k.review = g.theme_id, g.review
            if g.theme_id == NOT_RELEVANT:
                k.excluded = g.reason or REASONS[1]
                if k.team_group and not k.review:
                    k.review = "set aside, although the team's own list has it"
    last = store.latest(project_id)
    say("checking how sure the themes are")
    confidence = theme_confidence(
        groups,
        themes,
        business,
        found.offerings,
        setup.suites,
        claude,
        model,
        settings.cp_topical_label_model,
        last.confidence if last is not None and earlier is not None else None,
        notes,
    )
    say("grouping searches into pages")
    pages = make_pages(
        groups, themes, business, claude, model, embed, notes=notes, say=say, earlier=earlier
    )
    theme_names = {t.theme_id: t.name for t in themes.themes}
    for page in pages:
        page.subtheme = page.subtheme or theme_names[page.theme_id]
    say("sorting every website page into the themes")
    labels = store.page_labels(project_id)
    site = site_pages(
        found,
        found.keywords.values(),
        subthemes(pages),
        themes,
        business,
        claude,
        settings.cp_topical_label_model,
        embed,
        labels,
        notes,
    )
    store.save_page_labels(project_id, labels)
    say("matching pages to the client's website")
    planned = plan_pages(
        pages,
        themes,
        found.pages,
        found.client_domains,
        found.competitors,
        embed,
        list_cut=found.client_list_cut,
        topics={join_key(p.url): p for p in site if p.website == "client"},
    )
    nearest_pages(planned, site, embed)
    explain_pages(planned, business, claude, model, last, notes)
    page_confidence(site, confidence)
    words: list[Keyword] = sorted(found.keywords.values(), key=lambda k: k.keyword)
    found.sources.append(
        SourceState(
            key="claude",
            name="Claude",
            state="refused" if claude is None else "used",
            detail=refusal
            or (f"${claude.budget.spent:.2f}, {claude.calls} calls" if claude else ""),
            gives="themes, relevance and page grouping by meaning",
        )
    )
    result = TopicalMap(
        map_id=map_id,
        project_id=project_id,
        built_at=built,
        seconds=round(time.monotonic() - started, 1),
        database=setup.database,
        themes=themes,
        pages=planned,
        coverage=coverage_rows(site, planned, themes, found.competitors, embed),
        confidence=confidence,
        sources=found.sources,
        client_domains=found.client_domains,
        competitor_domains=found.competitors,
        stats={
            "keywords": len(words),
            "set_aside": sum(bool(k.excluded) for k in words),
            "to_review": sum(bool(k.review) and not k.excluded for k in words),
            "client_pages": len(found.pages),
            "client_floor": found.client_floor or 0,
            "client_pages_read": sum(p.read for p in found.pages.values()),
            "semrush_units": found.semrush_units,
            "claude_usd": round(claude.budget.spent, 4) if claude else 0.0,
        },
        notes=notes,
    )
    say("writing the workbook")
    store.save_map(result, words)
    store.save_site_pages(project_id, map_id, site)
    path = store.workbook(project_id, map_id)
    write_xlsx(path, topical_tables(result, words, site))
    eta_book(projects.root).record("topical_map", time.monotonic() - started, 1)
    return result, path


def start_build(
    projects: ProjectStore,
    access: Any,
    project_id: str,
    *,
    research: ResearchSettings | None = None,
) -> BuildStatus:
    """Start a build in the background (one per project at a time)."""
    from src.core.eta import eta_book

    store = topical_store(projects)
    with _GUARD:
        running = _RUNNING.get(project_id)
        if running is not None and running.is_alive():
            raise ValueError("A topical map of this project is already being built.")
        status = BuildStatus(
            state="running",
            step="starting",
            started_at=datetime.now(UTC),
            eta_seconds=round(eta_book(projects.root).estimate("topical_map", 1).seconds),
        )
        store.save_status(project_id, status)

        def run() -> None:
            def say(step: str) -> None:
                store.save_status(project_id, status.model_copy(update={"step": step}))

            try:
                found, _path = build_map(
                    projects, access, project_id, research=research, progress=say
                )
                end = {
                    "state": "done",
                    "step": "done",
                    "message": f"{len(found.pages)} pages, {int(found.stats['keywords'])} keywords",
                }
            except Exception as exc:  # noqa: BLE001 - a failed build is reported, never raised
                _logger.warning("topical map of %s failed", project_id, exc_info=True)
                end = {"state": "failed", "message": f"{type(exc).__name__}: {str(exc)[:300]}"}
            store.save_status(
                project_id, status.model_copy(update={**end, "finished_at": datetime.now(UTC)})
            )

        thread = threading.Thread(target=run, name=f"topical-{project_id}", daemon=True)
        _RUNNING[project_id] = thread
        thread.start()
    return status


def approve_themes(
    projects: ProjectStore, project_id: str, themes: ThemeList, by: str
) -> ThemeList:
    """Save the team's theme list as approved."""
    saved = themes.model_copy(
        update={
            "approved": True,
            "source": "approved by the team",
            "updated_at": datetime.now(UTC),
            "updated_by": by,
        }
    )
    topical_store(projects).save_themes(project_id, saved)
    return saved
