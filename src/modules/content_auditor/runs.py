"""Audit runs: queued, audited page by page from stored HTML, kept with every finding.

One audit runs at a time (the engine's link-check switch is shared); inside it pages are
audited a few at a time (`CP_CONTENT_AUDIT_WORKERS`). Nothing is fetched to read a page; only
reference links are opened, and only when the audit asks. An audit is kept as one JSON file.
"""

from __future__ import annotations

import queue
import re
import threading
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

from src.core.logger import get_logger
from src.modules.content_auditor.engine import audit_html, data_dir
from src.modules.content_auditor.models import AuditPage, AuditRequest, AuditRun, RuleCount
from src.modules.content_auditor.profiles import ProfileStore
from src.modules.content_auditor.repo import StoredPage, load_html, resolve_target
from src.modules.content_processor.projects.store import ProjectStore

__all__ = ["AuditRunner", "AuditStore", "audit_store", "side_by_side"]

_logger = get_logger(__name__)
_ID: Final = re.compile(r"^aud-[A-Za-z0-9-]{1,80}$")
_SEVERE: Final = ("blocker", "major", "minor")


class AuditStore:
    """Audit runs under `<app data>/content_auditor/audits`."""

    def __init__(self, root: Path) -> None:
        """Bind to the folder."""
        self.root = root / "audits"
        self._lock = threading.Lock()

    def save(self, run: AuditRun) -> None:
        """Keep the run (replaces its previous copy)."""
        self.root.mkdir(parents=True, exist_ok=True)
        path = self.root / f"{run.audit_id}.json"
        with self._lock:
            tmp = path.with_suffix(".tmp")
            tmp.write_text(run.model_dump_json(), encoding="utf-8")
            tmp.replace(path)

    def get(self, audit_id: str) -> AuditRun:
        """One run; raises `KeyError`."""
        if not _ID.match(audit_id):
            raise KeyError(audit_id)
        path = self.root / f"{audit_id}.json"
        if not path.exists():
            raise KeyError(audit_id)
        with self._lock:
            return AuditRun.model_validate_json(path.read_text(encoding="utf-8"))

    def list(self) -> list[AuditRun]:
        """Every run, newest first (pages left out: see `get`)."""
        out = []
        for path in self.root.glob("aud-*.json") if self.root.exists() else []:
            try:
                run = AuditRun.model_validate_json(path.read_text(encoding="utf-8"))
            except ValueError:
                continue
            out.append(run.model_copy(update={"pages": []}))
        return sorted(out, key=lambda r: r.created_at, reverse=True)


def audit_store() -> AuditStore:
    """The audit store under the app data folder."""
    return AuditStore(data_dir())


def _page_result(
    page: StoredPage,
    request: AuditRequest,
    layer: str | None,
    project_layers: dict[str, tuple[Path, str]],
) -> AuditPage:
    base: dict[str, str | None] = {
        "url": page.url,
        "project_id": page.project_id,
        "site_id": page.site_id,
        "website": page.website,
        "role": page.role,
        "run_id": page.run_id,
    }
    guide = project_layers.get(page.project_id)
    base["project_guide"] = guide[1] if guide else None
    html = load_html(page)
    if html is None:
        return AuditPage(**base, error="the stored copy of this page could not be read")
    try:
        found = audit_html(
            html,
            page.url,
            client_layer=layer,
            project_layer=guide[0] if guide else None,
            primary_keyword=request.primary_keyword,
            secondary_keywords=request.secondary_keywords,
            page_type=request.page_type,
            check_links=request.check_links,
        )
    except Exception as exc:  # noqa: BLE001 - one page never stops the audit
        _logger.warning("content_audit_page_failed", extra={"url": page.url, "error": str(exc)})
        return AuditPage(**base, error=f"the audit could not read this page ({type(exc).__name__})")
    failed = [f for f in found["findings"] if not f["passed"]]
    severity = Counter(str(f["severity"]) for f in failed)
    return AuditPage(
        **base,
        title=found["title"],
        words=found["words"],
        passed=len(found["findings"]) - len(failed),
        failed=len(failed),
        blockers=severity["blocker"],
        major=severity["major"],
        minor=severity["minor"],
        recommendations=len(found["recs"]),
        findings=found["findings"],
        recs=found["recs"],
        skipped=found["skipped"][:30],
    )


def _usual(messages: Counter[str], pages: int) -> str:
    """The commonest reason, said to be one of several when it is not every page's."""
    text, n = messages.most_common(1)[0]
    return text if n >= pages else f"{text} ({n} of {pages} pages; the others differ)"


def _top_rules(pages: list[AuditPage]) -> list[RuleCount]:
    counts: Counter[str] = Counter()
    first: dict[str, dict[str, Any]] = {}
    said: dict[str, Counter[str]] = defaultdict(Counter)
    for page in pages:
        for rule in {f["rule_id"] for f in page.findings if not f["passed"]}:
            counts[rule] += 1
        for f in page.findings:
            if not f["passed"]:
                first.setdefault(f["rule_id"], f)
                said[f["rule_id"]][str(f["message"])] += 1
    return [
        RuleCount(
            rule_id=rule,
            module=str(first[rule]["module"]),
            severity=str(first[rule]["severity"]),
            failed_pages=n,
            message=_usual(said[rule], n)[:300],
        )
        for rule, n in counts.most_common(40)
    ]


def side_by_side(run: AuditRun) -> list[dict[str, Any]]:
    """Per website of the audit: pages, findings by severity and pass rate per rule."""
    sites: dict[tuple[str, str], list[AuditPage]] = defaultdict(list)
    for page in run.pages:
        sites[(page.project_id, page.site_id)].append(page)
    out = []
    for (project_id, site_id), pages in sites.items():
        rules: dict[str, list[bool]] = defaultdict(list)
        for page in pages:
            for f in page.findings:
                rules[f["rule_id"]].append(bool(f["passed"]))
        audited = [p for p in pages if p.error is None]
        out.append(
            {
                "project_id": project_id,
                "site_id": site_id,
                "website": pages[0].website,
                "role": pages[0].role,
                "pages": len(audited),
                "errors": len(pages) - len(audited),
                "failed": sum(p.failed for p in audited),
                "blockers": sum(p.blockers for p in audited),
                "major": sum(p.major for p in audited),
                "minor": sum(p.minor for p in audited),
                "recommendations": sum(p.recommendations for p in audited),
                "pass_rate": {
                    rule: round(sum(v) / len(v), 3) for rule, v in sorted(rules.items()) if v
                },
            }
        )
    out.sort(key=lambda s: (s["role"] != "client", str(s["website"])))
    return out


class AuditRunner:
    """The background queue of audits (one at a time)."""

    def __init__(
        self,
        projects: ProjectStore,
        profiles: ProfileStore,
        store: AuditStore,
        *,
        workers: int | None = None,
        max_pages: int | None = None,
    ) -> None:
        """Bind to the stores; settings default to `CP_CONTENT_AUDIT_*`."""
        from src.core.config import get_settings

        settings = get_settings()
        self.projects = projects
        self.profiles = profiles
        self.store = store
        self.workers = workers or settings.cp_content_audit_workers
        self.max_pages = max_pages or settings.cp_content_audit_max_pages
        self._queue: queue.Queue[str] = queue.Queue()
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()

    def submit(self, request: AuditRequest, *, started_by: str = "") -> AuditRun:
        """Check the request, list missing addresses and queue the audit.

        Raises `KeyError` for an unknown profile and `ValueError` (plain words) for an
        unknown project or when no page can be audited.
        """
        profile = self.profiles.get(request.profile_id)
        if profile.scope == "project":
            raise ValueError(
                f"{profile.name} is a project guideline: it applies by itself to its project's "
                "pages. Choose a guideline for all projects (or the default rulebook)."
            )
        pages, missing = resolve_target(self.projects, request.target)
        if not pages and not missing:
            where = "this project's websites" if request.target.project_id else "the projects"
            raise ValueError(f"No scraped pages to audit in {where} yet: scrape them first.")
        truncated = max(0, len(pages) - self.max_pages)
        project_guides = [
            name for _path, name in self._project_layers({p.project_id for p in pages}).values()
        ]
        now = datetime.now(UTC)
        run = AuditRun(
            audit_id=f"aud-{now:%Y%m%d-%H%M%S-%f}"[:-3],
            created_at=now,
            started_by=started_by,
            label=request.label,
            request=request,
            profile_name=profile.name,
            status="queued" if pages else "finished",
            message="Waiting to start."
            if pages
            else "Nothing to audit: none of the addresses is stored yet.",
            pages_total=min(len(pages), self.max_pages),
            missing=missing,
            guides=[profile.name, *sorted(project_guides)],
            truncated=truncated,
            finished_at=None if pages else now,
        )
        self.store.save(run)
        if pages:
            self._queue.put(run.audit_id)
            self._start()
        return run

    def _start(self) -> None:
        with self._lock:
            if self._thread is None or not self._thread.is_alive():
                self._thread = threading.Thread(
                    target=self._loop, name="content-audit", daemon=True
                )
                self._thread.start()

    def _loop(self) -> None:
        while True:
            try:
                audit_id = self._queue.get(timeout=2)
            except queue.Empty:
                return
            try:
                self.run_now(audit_id)
            except Exception as exc:  # noqa: BLE001 - the queue must keep going
                _logger.exception("content_audit_failed", extra={"audit_id": audit_id})
                run = self.store.get(audit_id)
                self.store.save(
                    run.model_copy(
                        update={
                            "status": "failed",
                            "message": f"The audit stopped: {type(exc).__name__}",
                            "finished_at": datetime.now(UTC),
                        }
                    )
                )

    def _project_layers(self, project_ids: set[str]) -> dict[str, tuple[Path, str]]:
        out: dict[str, tuple[Path, str]] = {}
        for project_id in project_ids:
            path = self.profiles.project_layer(project_id)
            guide = self.profiles.project_guide(project_id)
            if path is not None and guide is not None:
                out[project_id] = (path, guide.name)
        return out

    def run_now(self, audit_id: str) -> AuditRun:
        """Audit every page of a queued run in this thread (the queue calls this)."""
        run = self.store.get(audit_id)
        profile = self.profiles.get(run.request.profile_id)
        pages, _missing = resolve_target(self.projects, run.request.target)
        pages = pages[: self.max_pages]
        run = run.model_copy(
            update={
                "status": "running",
                "message": f"Auditing {len(pages)} page(s).",
                "pages_total": len(pages),
            }
        )
        self.store.save(run)
        results: list[AuditPage] = []
        with ThreadPoolExecutor(max_workers=self.workers) as pool:
            request, layer = run.request, profile.client_layer
            guides = self._project_layers({p.project_id for p in pages})
            for n, result in enumerate(
                pool.map(lambda p: _page_result(p, request, layer, guides), pages), 1
            ):
                results.append(result)
                if n % 10 == 0 or n == len(pages):
                    run = run.model_copy(
                        update={"pages_done": n, "message": f"{n} of {len(pages)} pages."}
                    )
                    self.store.save(run)
        finished = run.model_copy(
            update={
                "status": "finished",
                "pages": results,
                "pages_done": len(results),
                "top_rules": _top_rules(results),
                "finished_at": datetime.now(UTC),
                "message": f"{len(results)} page(s) audited"
                + (f"; {len(run.missing)} address(es) need scraping" if run.missing else "")
                + ".",
            }
        )
        self.store.save(finished)
        return finished
