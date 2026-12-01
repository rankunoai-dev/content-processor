"""The central repository of scraped clients.

Every project's scraped websites, their auditable pages, and which requested addresses
have a stored copy.

A page is auditable when its latest finished scrape stored an HTML answer that was not
blocked or failed. Its HTML is the browser-rendered view when the scrape rendered it (what a
reader saw), else the downloaded source. Nothing is fetched here.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from src.modules.content_auditor.models import AuditTarget, MissingUrl
from src.modules.content_processor.contracts import UrlRecord
from src.modules.content_processor.projects.models import RunState, SiteRecord
from src.modules.content_processor.projects.store import ProjectNotFoundError, ProjectStore
from src.modules.content_processor.recrawl.baseline import url_key

__all__ = ["StoredPage", "catalog", "load_html", "resolve_target"]

_SKIP_BADGES = {"BLOCKED", "FAILED"}


@dataclass(frozen=True)
class StoredPage:
    """A page with a stored HTML copy, ready to audit."""

    url: str
    project_id: str
    project_name: str
    site_id: str
    website: str
    role: str
    run_id: str
    record: UrlRecord


def _latest_run(projects: ProjectStore, project_id: str, site_id: str) -> RunState | None:
    done = [r for r in projects.runs(project_id, site_id) if r.status == "finished"]
    return max(done, key=lambda r: r.finished_at or r.created_at) if done else None


def _records(projects: ProjectStore, project_id: str, site_id: str, run_id: str) -> Path | None:
    path = projects.run_dir(project_id, site_id, run_id) / f"{run_id}.records.jsonl"
    return path if path.exists() else None


def _auditable(record: UrlRecord) -> bool:
    return (
        (record.sniffed_mime or "").startswith("text/html")
        and record.payload_sha256 is not None
        and str(record.badge) not in _SKIP_BADGES
    )


def _site_pages(
    projects: ProjectStore, project_id: str, project_name: str, site: SiteRecord
) -> Iterator[StoredPage]:
    run = _latest_run(projects, project_id, site.site_id)
    if run is None:
        return
    path = _records(projects, project_id, site.site_id, run.run_id)
    if path is None:
        return
    website = site.domains[0].split("/")[0] if site.domains else site.name
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            record = UrlRecord.model_validate_json(line)
            if _auditable(record):
                yield StoredPage(
                    url=record.requested_url,
                    project_id=project_id,
                    project_name=project_name,
                    site_id=site.site_id,
                    website=website,
                    role=str(site.role),
                    run_id=run.run_id,
                    record=record,
                )


def _sites(projects: ProjectStore, project_id: str, site_ids: Sequence[str]) -> list[SiteRecord]:
    sites = projects.sites(project_id)
    return [s for s in sites if not site_ids or s.site_id in site_ids]


def catalog(projects: ProjectStore) -> list[dict[str, Any]]:
    """Every project with its websites and how many pages each has ready to audit."""
    out: list[dict[str, Any]] = []
    for project in projects.projects():
        sites = []
        for site in project.sites:
            run = _latest_run(projects, project.project_id, site.site_id)
            count = sum(1 for _ in _site_pages(projects, project.project_id, project.name, site))
            sites.append(
                {
                    "site_id": site.site_id,
                    "name": site.name,
                    "role": str(site.role),
                    "domains": list(site.domains),
                    "run_id": run.run_id if run else None,
                    "scraped_at": run.finished_at.isoformat() if run and run.finished_at else None,
                    "pages": count,
                }
            )
        out.append(
            {
                "project_id": project.project_id,
                "name": project.name,
                "client_name": project.client_name,
                "pages": sum(s["pages"] for s in sites),
                "sites": sites,
            }
        )
    out.sort(key=lambda p: (-int(p["pages"] > 0), str(p["name"]).casefold()))
    return out


def _owner(url: str, candidates: Iterable[tuple[str, SiteRecord]]) -> tuple[str | None, str | None]:
    """The (project, website) whose domain the address belongs to, if any."""
    host = (urlsplit(url).hostname or "").lower().removeprefix("www.")
    for project_id, site in candidates:
        for domain in site.domains:
            d = domain.split("/")[0].lower().removeprefix("www.")
            if host == d or host.endswith("." + d):
                return project_id, site.site_id
    return None, None


def _other_slash(url: str) -> str:
    """The same address with its trailing slash added or removed (one page either way)."""
    parts = urlsplit(url)
    path = parts.path[:-1] if parts.path.endswith("/") and parts.path != "/" else parts.path + "/"
    return parts._replace(path=path).geturl()


def resolve_target(
    projects: ProjectStore, target: AuditTarget
) -> tuple[list[StoredPage], list[MissingUrl]]:
    """The stored pages to audit, and the requested addresses that have no stored copy.

    With a project and no addresses: every auditable page of its (chosen) websites. With
    addresses: each one looked up in the project (or, without a project, in every project);
    one that is not found is listed as missing, with the website it belongs to when known.
    """
    if target.project_id is not None:
        try:
            project = projects.get(target.project_id)
        except ProjectNotFoundError:
            raise ValueError(f"There is no project {target.project_id!r}.") from None
        scope = [(project, s) for s in _sites(projects, project.project_id, target.site_ids)]
    else:
        scope = [(p, s) for p in projects.projects() for s in p.sites]
    pages: list[StoredPage] = []
    for project, site in scope:
        pages.extend(_site_pages(projects, project.project_id, project.name, site))
    if not target.urls:
        return pages, []
    by_key: dict[str, StoredPage] = {}
    for page in pages:
        for u in (page.record.requested_url, page.record.final_url, *page.record.aliases):
            key = url_key(u)
            if key is not None:
                by_key.setdefault(key, page)
    wanted: list[StoredPage] = []
    missing: list[MissingUrl] = []
    seen: set[str] = set()
    owners = [(p.project_id, s) for p, s in scope]
    for raw in target.urls:
        url = raw.strip()
        key = url_key(url)
        if not url or key is None:
            if url:
                missing.append(MissingUrl(url=url, reason="not a web address"))
            continue
        if key in seen:
            continue
        seen.add(key)
        found = by_key.get(key) or by_key.get(url_key(_other_slash(url)) or "")
        if found is not None:
            wanted.append(found)
            continue
        project_id, site_id = _owner(url, owners)
        where = "this project" if target.project_id else "any project"
        reason = (
            f"not scraped in {where} yet"
            if site_id
            else f"its website is not in {where}; add it as a website first"
        )
        missing.append(MissingUrl(url=url, reason=reason, project_id=project_id, site_id=site_id))
    return wanted, missing


def load_html(page: StoredPage) -> str | None:
    """The page's stored HTML: the rendered view when there is one, else the source."""
    from src.core.config import get_settings
    from src.integrations.evidence_store import LocalEvidenceStore
    from src.modules.content_processor.knowledge.commands import store_loader
    from src.modules.content_processor.knowledge.stamp import rendered_views
    from src.modules.content_processor.projects.runner import DEFAULT_TENANT

    load = store_loader(LocalEvidenceStore(get_settings().cp_evidence_root, DEFAULT_TENANT))
    for _channel, sha in rendered_views(page.record):
        body = load(sha)
        if body:
            return body.decode("utf-8", errors="replace")
    body = load(page.record.payload_sha256) if page.record.payload_sha256 else None
    return body.decode("utf-8", errors="replace") if body else None
