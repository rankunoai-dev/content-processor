"""Post-scrape auto-enrichment: reuse shared captures ($0) and optionally run paid pulls.

Step A ($0, always safe):
  1. Build/refresh the project's Theme Map from its scraped knowledge base.
  2. Check `<app_data>/capture_cache` for fresh Semrush and Ahrefs captures on the
     client and competitors; slice them to this project's business line / scraped URLs
     and save snapshots into the project at $0.
  3. Build Gap Findings from the resulting Theme Map, Research, and Backlinks.

Step B (off by default; gated by `CP_AUTO_ENRICH_ENABLED=true` and all caps):
  - Pull missing/stale Semrush and Ahrefs data (cache-first, write-through).
  - Queue Focused Scans (<= 20 key pages) for unscraped competitors.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from src.core.config import get_settings
from src.core.logger import get_logger
from src.modules.content_processor.projects.store import ProjectStore

__all__ = ["auto_enrich_project"]

_logger = get_logger("projects.enrich")


def _roles(projects: ProjectStore, project_id: str) -> dict[str, str]:
    proj = projects.get(project_id)
    out: dict[str, str] = {}
    for s in proj.sites:
        role = "client" if s.role == "client" else "competitor"
        for dom in s.domains:
            out[dom] = role
    return out


def _hydrate_semrush_from_cache(
    projects: ProjectStore, access: Any, project_id: str, *, fresh_days: int
) -> int:
    from src.modules.analyst.playground import Playground
    from src.modules.capture_cache import cache_for, domain_key, slice_keywords_for_project
    from src.modules.research.build import finish_snapshot
    from src.modules.research.models import ResearchSnapshot, WebsiteResearch
    from src.modules.research.service import ResearchSettings, _theme_map, research_store

    if projects.get(project_id).confidential or fresh_days <= 0:
        return 0
    store = research_store(projects)
    if store.latest(project_id) is not None:
        return 0
    settings = ResearchSettings.from_env()
    play = Playground(projects, access, [project_id])
    roles = _roles(projects, project_id)
    cache = cache_for(projects.root)
    reused: list[WebsiteResearch] = []
    for site in play.websites():
        entry = cache.get_fresh(
            "semrush", domain_key(site.key, settings.database), max_age_days=fresh_days
        )
        if entry is None:
            continue
        cached = WebsiteResearch.model_validate(entry.payload)
        site_data = play.site_data(site)
        stamps = play.stamps(site_data) if site_data is not None else {}
        sliced = slice_keywords_for_project(cached.keywords, scraped_urls=stamps.keys())
        role = "client" if roles.get(site.key) == "client" else "competitor"
        reused.append(
            cached.model_copy(update={"name": site.name, "role": role, "keywords": sliced})
        )
    if not reused:
        return 0
    now = datetime.now(UTC)
    snap = ResearchSnapshot(
        snapshot_id=f"research-{now:%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:3]}",
        project_id=project_id,
        created_at=now,
        database=settings.database,
        websites=reused,
        notes=["Hydrated from shared capture cache ($0)"],
    )
    theme_map = _theme_map(projects, access, project_id) if access is not None else None
    store.save(finish_snapshot(snap, theme_map))
    return len(reused)


def _hydrate_backlinks_from_cache(projects: ProjectStore, access: Any, project_id: str) -> int:
    from src.modules.analyst.playground import Playground
    from src.modules.backlinks.insights import build_insights
    from src.modules.backlinks.models import BacklinkSnapshot, WebsiteBacklinks
    from src.modules.backlinks.service import backlinks_store
    from src.modules.capture_cache import cache_for, domain_key

    if projects.get(project_id).confidential:
        return 0
    store = backlinks_store(projects)
    if store.latest(project_id) is not None:
        return 0
    play = Playground(projects, access, [project_id])
    roles = _roles(projects, project_id)
    cache = cache_for(projects.root)
    reused: list[WebsiteBacklinks] = []
    for site in play.websites():
        entry = cache.get_fresh("ahrefs", domain_key(site.key), max_age_days=14)
        if entry is None:
            continue
        cached = WebsiteBacklinks.model_validate(entry.payload)
        role = "client" if roles.get(site.key) == "client" else "competitor"
        reused.append(cached.model_copy(update={"name": site.name, "role": role}))
    if not reused:
        return 0
    now = datetime.now(UTC)
    ordered = sorted(reused, key=lambda w: (0 if w.role == "client" else 1, w.name.lower()))
    snap = BacklinkSnapshot(
        snapshot_id=f"backlinks-{now:%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:3]}",
        project_id=project_id,
        created_at=now,
        websites=ordered,
        insights=build_insights(ordered),
        notes=["Hydrated from shared capture cache ($0)"],
    )
    store.save(snap)
    return len(reused)


def auto_enrich_project(
    projects: ProjectStore,
    access: Any,
    project_id: str,
    *,
    allow_paid: bool | None = None,
    runner: Any = None,
) -> dict[str, Any]:
    """Enrich `project_id` after a scrape (or on demand): cache-first ($0), then optional paid."""
    settings = get_settings()
    paid = settings.cp_auto_enrich_enabled if allow_paid is None else allow_paid
    out: dict[str, Any] = {
        "project_id": project_id,
        "themes": False,
        "semrush_cached": 0,
        "ahrefs_cached": 0,
        "gaps": 0,
        "paid_ran": False,
        "focused_scans_queued": 0,
        "notes": [],
    }
    if access is not None:
        try:
            from src.modules.theming.service import build_project_themes

            build_project_themes(projects, access, project_id)
            out["themes"] = True
        except Exception as exc:  # noqa: BLE001
            out["notes"].append(f"themes skipped: {exc}")

    out["semrush_cached"] = _hydrate_semrush_from_cache(
        projects, access, project_id, fresh_days=settings.cp_semrush_fresh_days
    )
    out["ahrefs_cached"] = _hydrate_backlinks_from_cache(projects, access, project_id)

    if paid:
        out["paid_ran"] = True
        try:
            from src.modules.research.service import ResearchSettings, pull_project

            rs = ResearchSettings.from_env()
            if rs.enabled and rs.api_key and rs.monthly_units > 0:
                pull_project(projects, access, project_id, rs)
        except Exception as exc:  # noqa: BLE001
            out["notes"].append(f"semrush pull skipped: {exc}")
        try:
            from src.modules.backlinks.service import BacklinksSettings
            from src.modules.backlinks.service import pull_project as pull_backlinks

            bs = BacklinksSettings.from_env()
            if bs.enabled and bs.api_key and bs.monthly_units > 0:
                pull_backlinks(projects, access, project_id, bs)
        except Exception as exc:  # noqa: BLE001
            out["notes"].append(f"ahrefs pull skipped: {exc}")
        if runner is not None:
            try:
                from src.modules.lite_scan.service import start_lite_scan

                for site in projects.get(project_id).sites:
                    if site.role == "competitor" and site.domains:
                        runs = projects.runs(project_id, site.site_id)
                        if not runs:
                            start_lite_scan(
                                projects,
                                runner,
                                project_id,
                                site.site_id,
                                started_by="auto-enrich",
                                focus=True,
                            )
                            out["focused_scans_queued"] += 1
            except Exception as exc:  # noqa: BLE001
                out["notes"].append(f"focused scan skipped: {exc}")

    if access is not None:
        try:
            from src.modules.gaps.service import build_project_gaps

            report, _files = build_project_gaps(projects, access, project_id)
            out["gaps"] = len(report.findings)
        except Exception as exc:  # noqa: BLE001
            _logger.debug("gaps build skipped for %s: %s", project_id, exc)
    return out
