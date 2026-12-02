"""Core Web Vitals of a project's client website, measured through PageSpeed Insights.

Off until an operator sets `PAGESPEED_API_KEY` and `CP_PSI_ENABLED=true`. A run measures at
most `CP_PSI_MAX_URLS` pages of the client website: the indexable pages with the most
internal authority (PageRank over body links, from the internal link audit), because those
are the pages the site itself treats as most important. Each run is kept with its pages.
"""

from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Final
from urllib.parse import urlsplit

import httpx

from src.core.eta import eta_book
from src.modules.content_processor.projects.store import ProjectStore
from src.modules.content_processor.webapi.projects_api import KnowledgeAccess
from src.modules.vitals.client import PsiClient
from src.modules.vitals.models import Strategy, VitalsRun

__all__ = [
    "VitalsError",
    "VitalsSettings",
    "VitalsStore",
    "address_refusal",
    "choose_urls",
    "run_vitals",
    "vitals_store",
]

REAL_HOST: Final = "www.googleapis.com"
REAL_PATH: Final = "/pagespeedonline/"


class VitalsError(RuntimeError):
    """A run could not start (the message says why, for people; never the key)."""


@dataclass(frozen=True)
class VitalsSettings:
    """The `CP_PSI_*` settings (passed in so tests can set them)."""

    enabled: bool = False
    api_key: str | None = None
    max_urls: int = 25
    min_interval_ms: int = 1000
    base_url: str = "https://www.googleapis.com/pagespeedonline/v5/"

    @classmethod
    def from_env(cls) -> VitalsSettings:
        """Read the settings from `.env`."""
        from src.core.config import get_settings

        s = get_settings()
        return cls(
            enabled=s.cp_psi_enabled,
            api_key=s.pagespeed_api_key.get_secret_value() if s.pagespeed_api_key else None,
            max_urls=s.cp_psi_max_urls,
            min_interval_ms=s.cp_psi_min_interval_ms,
            base_url=s.cp_psi_base_url,
        )


def address_refusal(base_url: str) -> str | None:
    """Why the API may not be called at this address (None when it may).

    The key travels with every request, so it goes only to Google's PageSpeed address
    (https) or to a stand-in on this computer.
    """
    parts = urlsplit(base_url)
    host = (parts.hostname or "").casefold()
    if parts.scheme == "https" and host == REAL_HOST and parts.path.startswith(REAL_PATH):
        return None
    if parts.scheme in ("http", "https") and host in ("127.0.0.1", "localhost", "::1"):
        return None
    return (
        f"CP_PSI_BASE_URL {base_url!r} is refused: the API key is sent only to "
        "https://www.googleapis.com/pagespeedonline/v5/ or to a stand-in on this computer"
    )


def refusal(settings: VitalsSettings) -> str | None:
    """Why a run may not start, or None."""
    if not settings.enabled:
        return "Core Web Vitals is switched off: set CP_PSI_ENABLED=true and PAGESPEED_API_KEY"
    if not settings.api_key:
        return "no PageSpeed Insights key is set (PAGESPEED_API_KEY)"
    return address_refusal(settings.base_url)


class VitalsStore:
    """`<root>/<project>/latest.json` and every run in `history/`."""

    def __init__(self, root: Path) -> None:
        """Bind to the vitals folder."""
        self.root = root

    def folder(self, project_id: str) -> Path:
        """The project's folder."""
        return self.root / project_id

    def save(self, run: VitalsRun) -> Path:
        """Keep a run and make it the latest."""
        folder = self.folder(run.project_id)
        (folder / "history").mkdir(parents=True, exist_ok=True)
        text = run.model_dump_json(indent=1)
        (folder / "history" / f"{run.run_id}.json").write_text(text, encoding="utf-8")
        latest = folder / "latest.json"
        tmp = latest.with_suffix(".tmp")
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(latest)
        return latest

    def latest(self, project_id: str) -> VitalsRun | None:
        """The newest run, or None."""
        path = self.folder(project_id) / "latest.json"
        if not path.is_file():
            return None
        return VitalsRun.model_validate(json.loads(path.read_text(encoding="utf-8")))


def vitals_store(projects: ProjectStore) -> VitalsStore:
    """The vitals store next to the projects (`<app data>/vitals`)."""
    return VitalsStore(Path(str(projects.root)) / "vitals")


def choose_urls(
    projects: ProjectStore, access: KnowledgeAccess, project_id: str, limit: int
) -> tuple[str, list[str]]:
    """The client website and its `limit` indexable pages with the most internal authority."""
    from src.modules.linkaudit.service import client_link_audit

    audit = client_link_audit(projects, access, project_id, top=max(limit * 3, limit))
    if audit is None:
        raise VitalsError("scrape the client website first: its pages are measured")
    urls = [row.url for row in audit.top_by_pagerank if row.indexable][:limit]
    return audit.website, urls


def run_vitals(
    projects: ProjectStore,
    access: KnowledgeAccess,
    project_id: str,
    settings: VitalsSettings,
    *,
    strategy: Strategy = "mobile",
    limit: int | None = None,
    http: httpx.Client | None = None,
    now: datetime | None = None,
) -> VitalsRun:
    """Measure the client website's most important pages and keep the run."""
    reason = refusal(settings)
    if reason:
        raise VitalsError(reason)
    count = max(1, min(limit or settings.max_urls, settings.max_urls))
    website, urls = choose_urls(projects, access, project_id, count)
    if not urls:
        raise VitalsError("the client website has no indexable pages in its scrape to measure")
    key = settings.api_key or ""  # refusal() has checked it is set
    client = PsiClient(
        key,
        base_url=settings.base_url,
        client=http,
        min_interval_ms=settings.min_interval_ms,
    )
    moment = now or datetime.now(UTC)
    started = time.monotonic()
    pages = [client.measure(url, strategy, now=moment) for url in urls]
    eta_book(projects.root).record("vitals", time.monotonic() - started, len(urls))
    host = (urlsplit(settings.base_url).hostname or "").casefold()
    notes = [
        "Field data is what real Chrome visitors saw over 28 days; lab data is one simulated "
        "load. Ratings use field data when Google has it, else lab data.",
        f"Measured the {len(urls)} indexable pages with the most internal links (of at most "
        f"{settings.max_urls} a run).",
    ]
    run = VitalsRun(
        run_id=f"{moment:%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:6]}",
        project_id=project_id,
        website=website,
        strategy=strategy,
        built_at=moment,
        source="pagespeed" if host == REAL_HOST else "standin",
        requested=len(urls),
        pages=pages,
        notes=notes,
    )
    vitals_store(projects).save(run)
    return run
