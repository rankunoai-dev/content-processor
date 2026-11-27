"""Build and save a project's gap report from every module's latest data."""

from __future__ import annotations

import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from src.core.eta import eta_book
from src.modules.analyst.playground import Playground
from src.modules.analytics.models import AnalyticsReport
from src.modules.backlinks.service import backlinks_store
from src.modules.content_processor.knowledge.catalog_models import Catalog
from src.modules.content_processor.projects.store import ProjectStore
from src.modules.content_processor.webapi.projects_api import KnowledgeAccess
from src.modules.gaps.build import build_findings
from src.modules.gaps.models import GapReport
from src.modules.gaps.store import GapStore, write_gap_workbook
from src.modules.monitoring.models import MonitorCheck
from src.modules.monitoring.open_issues import RECENT_CHECKS, OpenIssues, open_issues
from src.modules.monitoring.service import monitor_store
from src.modules.research.competitors import client_domains_everywhere
from src.modules.research.models import ResearchSnapshot
from src.modules.research.service import competitor_book, research_store, theme_map_for

__all__ = ["build_project_gaps", "gap_store"]

_LONG_PREFIX = "\\\\?\\"  # Windows extended-length path prefix, not shown to people


def gap_store(projects: ProjectStore) -> GapStore:
    """The gap store next to the projects (`<app data>/gaps`)."""
    return GapStore(Path(str(projects.root)) / "gaps")


def _catalogs(play: Playground) -> dict[str, list[tuple[str, str | None]]]:
    out: dict[str, list[tuple[str, str | None]]] = {}
    for website in play.websites():
        data = play.site_data(website)
        path = data.file(".catalog.json") if data else None
        if path is None:
            continue
        catalog = Catalog.model_validate_json(path.read_text(encoding="utf-8"))
        out[website.key] = [(o.name, o.href) for o in catalog.offerings]
    return out


def _monitoring(
    projects: ProjectStore, play: Playground, project_id: str, research: ResearchSnapshot | None
) -> OpenIssues | None:
    """Ranking drops and SEO regressions of recent checks that are still true now."""
    store = monitor_store(projects)
    checks: list[MonitorCheck] = []
    for check_id in store.history(project_id)[:RECENT_CHECKS]:
        try:
            checks.append(store.get(project_id, check_id))
        except (KeyError, ValueError):
            continue
    if not checks:
        return None
    stamps = {}
    for website in play.websites():
        if play.role_in_run(website) == "client":
            data = play.site_data(website)
            stamps[website.key] = data.file(".stamps.jsonl") if data else None
    return open_issues(checks, research, stamps)


def _analytics(
    projects: ProjectStore, access: KnowledgeAccess, project_id: str
) -> AnalyticsReport | None:
    """The GA4 report when the project has GA4 data."""
    from src.modules.analytics.service import build_analytics_report

    built = build_analytics_report(projects, access, project_id)
    return built[0] if built else None


def build_project_gaps(
    projects: ProjectStore, access: KnowledgeAccess, project_id: str
) -> tuple[GapReport, dict[str, str]]:
    """Build the report (theme map built when missing or stale), apply statuses, save it.

    Its time is recorded as kind `gaps`, per website, for the app's estimates.
    """
    started = time.monotonic()
    play = Playground(projects, access, [project_id])
    roles = {w.key: play.role_in_run(w) for w in play.websites()}
    theme_map, _rebuilt = theme_map_for(projects, access, project_id)
    research = research_store(projects).latest(project_id)
    if research is not None and theme_map is not None and research.theme_map_id != theme_map.map_id:
        from src.modules.research.service import refresh_research_themes

        refreshed = refresh_research_themes(projects, project_id, theme_map)
        if refreshed is not None:
            research = refreshed
    check = monitor_store(projects).latest(project_id)
    missing = []
    if research is None:
        missing.append("research: no keyword data yet, so keyword and demand findings are left out")
    if check is None:
        missing.append("monitoring: no check yet, so competitor momentum is left out")
    pages = None
    if research is not None:
        from src.modules.research.service import build_project_pages

        pages, _files = build_project_pages(projects, access, project_id)
    findings = build_findings(
        theme_map,
        roles,
        research=research,
        check=check,
        catalogs=_catalogs(play),
        suggested=competitor_book(projects, project_id).suggestions,
        settings=gap_store(projects).settings(project_id),
        client_domains=client_domains_everywhere(projects.projects()),
        pages=pages,
        backlinks=backlinks_store(projects).latest(project_id),
        analytics=_analytics(projects, access, project_id),
        monitoring=(issues := _monitoring(projects, play, project_id, research)),
    )
    if issues is not None:
        missing += issues.notes
    store = gap_store(projects)
    statuses = store.statuses(project_id)
    findings = [
        f.model_copy(update={"status": s.status, "note": s.note})
        if (s := statuses.get(f.finding_id))
        else f
        for f in findings
    ]
    previous = store.latest(project_id)
    now_ids = {f.finding_id for f in findings}
    resolved = [
        f.title
        for f in (previous.findings if previous else [])
        if f.finding_id not in now_ids and f.status in ("open", "accepted")
    ]
    created = datetime.now(UTC)
    report = GapReport(
        report_id="gaps-"
        + created.strftime("%Y%m%d-%H%M%S-")
        + f"{created.microsecond // 1000:03d}",
        project_id=project_id,
        created_at=created,
        theme_map_id=theme_map.map_id,
        research_snapshot_id=research.snapshot_id if research else None,
        monitor_check_id=check.check_id if check else None,
        missing_inputs=missing,
        settings=store.settings(project_id),
        findings=findings,
        resolved=resolved,
        stats={
            "findings": len(findings),
            "high": sum(1 for f in findings if f.severity == "high"),
            **{f"kind_{k}": v for k, v in Counter(f.kind for f in findings).items()},
        },
    )
    path = store.save(report)
    workbook = write_gap_workbook(report, store.workbook(report))
    files = {"report": path, "workbook": workbook}
    eta_book(projects.root).record(
        "gaps", time.monotonic() - started, len(projects.get(project_id).sites)
    )
    return report, {k: str(v).removeprefix(_LONG_PREFIX) for k, v in files.items()}
