"""The analyst API and the built web app, served from one process.

Every route is GET except the project changes under `/api/projects`, the
read-only MCP tool calls (`POST /api/mcp/call`, never from a web page) and
`POST /api/runs/{run}/decisions`, which appends a reviewer's decision to the
run's decisions log (`export/decisions.py`). A write is accepted only as
JSON carrying the `X-Requested-With: content-processor` header (a page on
another site cannot send it without a cross-origin grant,
which this server never gives) and, when the browser sends an Origin, only
from an allowed origin; every other method or path is refused as read-only. The
server binds `CP_BIND_HOST` (127.0.0.1 unless set; see `__main__`), accepts only
the Host headers in `CP_ALLOWED_HOSTS` (DNS-rebinding guard; local names unless
set), accepts changes only from the origins in `CP_ALLOWED_ORIGINS` plus those
hosts, and sends a strict Content-Security-Policy. Once an admin account
exists (`accounts create-admin`), every request needs a signed-in account or a
personal access token and each role may do only its share (`src/modules/accounts`);
before that, every GET route is open and the server must stay on this machine.
Downloads are limited to the files that exist in the run's reports folder; a name
is matched against the folder listing, never joined onto a path, so `..` and
absolute paths cannot escape it.
"""

from __future__ import annotations

import re
from collections.abc import Awaitable, Callable, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Any, Literal
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import ValidationError

from src.core.config import get_settings
from src.modules.content_processor.export.bundle import BUNDLE_FILES, bundle_file_name
from src.modules.content_processor.export.decisions import (
    Decision,
    append_decision,
    decisions_path,
)
from src.modules.content_processor.projects.runner import ScrapeRunner
from src.modules.content_processor.projects.security import TokenSigner
from src.modules.content_processor.projects.store import ProjectStore
from src.modules.content_processor.webapi import reports
from src.modules.content_processor.webapi.models import (
    ContradictionsResponse,
    DecisionIn,
    DecisionOut,
    DecisionsResponse,
    DownloadFile,
    DownloadsResponse,
    DuplicatesResponse,
    Overview,
    PageDetail,
    PagesResponse,
    ReviewResponse,
    RunsResponse,
)
from src.modules.content_processor.webapi.projects_api import (
    KnowledgeAccess,
    register_project_routes,
)
from src.modules.content_processor.webapi.store import (
    PageQuery,
    RunData,
    RunNotFoundError,
    RunStore,
    SortField,
)

if TYPE_CHECKING:
    from src.modules.accounts.store import AccountStore
    from src.modules.analyst.runs import CardRunner

__all__ = [
    "DEFAULT_ALLOWED_HOSTS",
    "WRITE_HEADER",
    "WRITE_HEADER_VALUE",
    "create_app",
    "origin_allowed",
]

WRITE_HEADER = "X-Requested-With"
WRITE_HEADER_VALUE = "content-processor"
_DECISIONS_PATH = re.compile(r"^/api/runs/[^/]+/decisions$")
# Every project change lives under /api/projects; each route also checks the unlock token.
_PROJECT_WRITE_PATH = re.compile(r"^/api/projects(/[A-Za-z0-9_.-]+)*$")
# Content Auditor: guides, profiles, audits (editor role when accounts are on; scraping
# missing pages also checks the project's unlock token).
_CONTENT_AUDIT_PATH = re.compile(r"^/api/content-audit(/[A-Za-z0-9_.-]+)*$")
# Read-only tool calls of the local MCP server (POST only to carry the arguments).
_MCP_CALL_PATH = re.compile(r"^/api/mcp/call$")
# Downloading the tables a screen shows (POST only to carry them; changes nothing).
_VIEW_DOWNLOAD_PATH = re.compile(r"^/api/exports/view\.[a-z]+$")
# Signing in and out, one's own password, and account management (admins).
_ACCOUNT_PATH = re.compile(
    r"^/api/(auth/(login|logout|password)|accounts(/[a-z0-9._-]+/(update|password))?)$"
)

DEFAULT_ALLOWED_HOSTS: tuple[str, ...] = ("127.0.0.1", "localhost")
_CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; font-src 'self' data:; connect-src 'self'; "
    "object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
)
_SECURITY_HEADERS = {
    "Content-Security-Policy": _CSP,
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
}


def _split(values: Sequence[str] | None) -> list[str]:
    """Accept both `?status=A&status=B` and `?status=A,B`."""
    out: list[str] = []
    for value in values or []:
        out.extend(v.strip() for v in value.split(",") if v.strip())
    return out


def create_app(
    exports_dir: Path,
    *,
    static_dir: Path | None = None,
    allowed_hosts: Sequence[str] | None = None,
    allowed_origins: Sequence[str] | None = None,
    projects: tuple[ProjectStore, ScrapeRunner, TokenSigner] | None = None,
    knowledge: KnowledgeAccess | None = None,
    analyst: CardRunner | None = None,
    accounts: AccountStore | None = None,
) -> FastAPI:
    """Build the app for one exports folder (and, optionally, the built web app).

    With `projects` (store, runner, token signer) the app also serves App module 1:
    projects, their URL inventory, scraping runs and their reports. With `analyst`
    as well, it serves the Senior Analyst Action Cards of those projects.
    `allowed_hosts` and `allowed_origins` default to the settings (`CP_ALLOWED_HOSTS`,
    `CP_ALLOWED_ORIGINS`), which default to this machine's names.
    """
    settings = get_settings()
    hosts = list(allowed_hosts if allowed_hosts is not None else settings.cp_allowed_hosts)
    origins = list(allowed_origins if allowed_origins is not None else settings.cp_allowed_origins)
    store = RunStore(exports_dir, max_entries=settings.cp_run_cache_entries)
    app = FastAPI(
        title="Content processor analyst API",
        version="1.0",
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    app.state.run_store = store  # reachable for tests and operators (cache size)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts)

    @app.middleware("http")
    async def security_headers(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        if request.method not in ("GET", "HEAD"):
            refusal = _write_refusal(request, [*hosts, *origins])
            if refusal is not None:
                return refusal
        response = await call_next(request)
        for name, value in _SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        if request.url.path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    def load(name: str) -> RunData:
        try:
            return store.get(name)
        except RunNotFoundError:
            raise HTTPException(
                status_code=404,
                detail=f"There is no run called '{name}' in the exports folder.",
            ) from None

    @app.get("/api/runs")
    def list_runs() -> RunsResponse:
        # Summaries only: the list never loads every run's pages into memory.
        return RunsResponse(exports_dir=str(exports_dir), runs=store.summaries())

    @app.get("/api/runs/{run}/overview")
    def overview(run: str) -> Overview:
        return store.overview(load(run))

    @app.get("/api/runs/{run}/pages")
    def pages(
        run: str,
        status: Annotated[list[str] | None, Query()] = None,
        host: Annotated[list[str] | None, Query()] = None,
        content_type: Annotated[list[str] | None, Query(alias="format")] = None,
        issue: Annotated[list[str] | None, Query()] = None,
        has_issues: bool | None = None,
        q: Annotated[str, Query(max_length=200)] = "",
        sort: SortField = "status",
        order: Literal["asc", "desc"] = "asc",
        page: Annotated[int, Query(ge=1, le=100_000)] = 1,
        size: Annotated[int, Query(ge=1, le=200)] = 50,
    ) -> PagesResponse:
        query = PageQuery(
            status=_split(status),
            host=_split(host),
            content_type=_split(content_type),
            issue=_split(issue),
            has_issues=has_issues,
            q=q,
            sort=sort,
            order=order,
            page=page,
            size=size,
        )
        return store.pages(load(run), query)

    @app.get("/api/runs/{run}/pages/{page_key}")
    def page_detail(run: str, page_key: str) -> PageDetail:
        detail = store.detail(load(run), page_key)
        if detail is None:
            raise HTTPException(status_code=404, detail="This page is not part of the run.")
        return detail

    @app.get("/api/runs/{run}/pages/{page_key}/raw")
    def page_raw(run: str, page_key: str) -> dict[str, Any]:
        raw = store.raw(load(run), page_key)
        if raw is None:
            raise HTTPException(status_code=404, detail="This page is not part of the run.")
        return raw

    @app.get("/api/runs/{run}/duplicates")
    def duplicates(run: str) -> DuplicatesResponse:
        return reports.duplicates(load(run))

    @app.get("/api/runs/{run}/contradictions")
    def contradictions(run: str) -> ContradictionsResponse:
        data = load(run)
        return reports.with_contradiction_decisions(
            reports.contradictions(data), reports.decision_log(data)
        )

    @app.get("/api/runs/{run}/review")
    def review(run: str) -> ReviewResponse:
        data = load(run)
        return reports.with_review_decisions(reports.review(data), reports.decision_log(data))

    @app.get("/api/runs/{run}/decisions")
    def decisions(run: str) -> DecisionsResponse:
        data = load(run)
        log = reports.decision_log(data)
        return DecisionsResponse(
            path=decisions_path(data.path.parent, data.name).name,
            items=[DecisionOut.model_validate(d.model_dump()) for d in reversed(log)],
        )

    @app.post("/api/runs/{run}/decisions")
    def save_decision(run: str, body: DecisionIn) -> DecisionOut:
        data = load(run)
        if body.kind == "contradiction":
            known = {i.pair_id for i in reports.contradictions(data).items}
        else:
            known = {i.url for i in reports.review(data).items}
        if body.key not in known:
            raise HTTPException(status_code=404, detail="That item is not part of this run.")
        try:
            decision = Decision(
                reviewer=body.reviewer.strip(),
                kind=body.kind,
                key=body.key,
                decision=body.decision.strip().lower(),
                note=body.note.strip(),
            )
        except ValidationError as exc:
            reason = exc.errors()[0].get("msg", "invalid decision")
            raise HTTPException(status_code=422, detail=f"Not saved: {reason}.") from None
        append_decision(decisions_path(data.path.parent, data.name), decision)
        return DecisionOut.model_validate(decision.model_dump())

    def report_files(data: RunData) -> dict[str, Path]:
        folder = data.reports_dir
        if not folder.is_dir():
            return {}
        return {p.name: p for p in sorted(folder.iterdir()) if p.is_file()}

    @app.get("/api/runs/{run}/downloads")
    def downloads(run: str) -> DownloadsResponse:
        data = load(run)
        files = report_files(data)
        return DownloadsResponse(
            folder=data.reports_dir.name if data.reports_dir.is_dir() else None,
            files=[
                DownloadFile.model_validate(
                    {"name": n, "size": p.stat().st_size, "modified_at": p.stat().st_mtime}
                )
                for n, p in files.items()
            ],
        )

    @app.get("/api/runs/{run}/downloads/{file_name}")
    def download(run: str, file_name: str) -> FileResponse:
        path = report_files(load(run)).get(file_name)
        if path is None:
            raise HTTPException(status_code=404, detail="That file is not in this run's reports.")
        # Reports from different runs must not share a name once downloaded: files
        # written before run names were added get the run's name in front.
        download_name = file_name
        if file_name in BUNDLE_FILES:
            download_name = bundle_file_name(run, file_name)
        return FileResponse(path, filename=download_name, content_disposition_type="attachment")

    if projects is not None:
        project_store, runner, signer = projects
        from src.modules.accounts.access import SessionSigner
        from src.modules.accounts.api import install_accounts
        from src.modules.accounts.store import AccountStore

        account_store = accounts or AccountStore(Path(str(project_store.root)) / "accounts")
        app.state.accounts = account_store
        install_accounts(
            app,
            accounts=account_store,
            sessions=SessionSigner(signer.subkey("session"), hours=settings.cp_session_hours),
        )
        register_project_routes(
            app, store=project_store, runner=runner, signer=signer, knowledge=knowledge
        )
        from src.modules.connections.api import register_connection_routes
        from src.modules.connections.store import ConnectionStore

        connection_store = ConnectionStore(Path(str(project_store.root)) / "connections")
        register_connection_routes(
            app, projects=project_store, connections=connection_store, signer=signer
        )
        from src.modules.lite_scan.api import register_lite_routes

        register_lite_routes(app, projects=project_store, runner=runner, signer=signer)
        from src.modules.content_auditor.api import register_content_audit_routes

        register_content_audit_routes(app, projects=project_store, signer=signer, runner=runner)
        analyst_worker = None
        if analyst is not None:
            from src.modules.analyst.api import register_analyst_routes

            analyst_worker = register_analyst_routes(app, runner=analyst, signer=signer)
        from src.modules.geo.api import register_geo_routes

        register_geo_routes(
            app,
            projects=project_store,
            signer=signer,
            access=knowledge,
            analyst=analyst,
            worker=analyst_worker,
        )
        if knowledge is not None:
            from src.modules.theming.api import register_theming_routes

            register_theming_routes(app, projects=project_store, access=knowledge, signer=signer)
            from src.modules.monitoring.api import register_monitoring_routes

            register_monitoring_routes(
                app, projects=project_store, access=knowledge, signer=signer, runner=runner
            )
            from src.modules.research.api import register_research_routes

            register_research_routes(
                app,
                projects=project_store,
                access=knowledge,
                signer=signer,
                connections=connection_store,
            )
            from src.modules.topical_map.api import register_topical_routes

            register_topical_routes(
                app,
                projects=project_store,
                access=knowledge,
                signer=signer,
                connections=connection_store,
            )
            from src.modules.backlinks.api import register_backlinks_routes

            register_backlinks_routes(
                app,
                projects=project_store,
                access=knowledge,
                signer=signer,
                connections=connection_store,
            )
            from src.modules.analytics.api import register_analytics_routes

            register_analytics_routes(app, projects=project_store, access=knowledge, signer=signer)
            from src.modules.vitals.api import register_vitals_routes

            register_vitals_routes(app, projects=project_store, access=knowledge, signer=signer)
            from src.modules.portfolio.api import register_portfolio_routes

            register_portfolio_routes(app, projects=project_store)
            from src.modules.linkaudit.api import register_link_routes

            register_link_routes(app, projects=project_store, access=knowledge)
            from src.modules.gaps.api import register_gap_routes

            register_gap_routes(app, projects=project_store, access=knowledge, signer=signer)
            from src.modules.mcp_server.bridge import register_mcp_routes

            register_mcp_routes(
                app,
                projects=project_store,
                access=knowledge,
                runs=analyst.runs if analyst is not None else None,
            )
        from src.modules.reports.api import register_report_routes

        register_report_routes(
            app,
            projects=project_store,
            analyst_runs=(
                (lambda pid: [r for r in analyst.runs.all() if pid in r.project_ids])
                if analyst is not None
                else None
            ),
            analyst_text=_analyst_text(analyst),
        )
        from src.modules.workspace.status import register_workspace_routes

        register_workspace_routes(app, projects=project_store)

    from src.core.eta import eta_book
    from src.modules.content_processor.webapi.eta_api import register_eta_routes

    eta_root = Path(str(projects[0].root)) if projects is not None else None
    from src.modules.content_processor.webapi.eta_timing import register_eta_timing

    register_eta_timing(app, book=lambda: eta_book(eta_root))
    register_eta_routes(app, book=lambda: eta_book(eta_root))

    @app.get("/api/{rest:path}")
    def api_not_found(rest: str) -> JSONResponse:
        return JSONResponse({"detail": "Unknown API address."}, status_code=404)

    _mount_web_app(app, static_dir)
    return app


def _analyst_text(analyst: CardRunner | None) -> Callable[[object], str | None] | None:
    """The reports' reader of a run's result text (None without the analyst module)."""
    if analyst is None:
        return None
    from src.modules.analyst.desktop import deliverable_text
    from src.modules.analyst.models import RunRecord

    def read(record: object) -> str | None:
        return deliverable_text(analyst.runs, record) if isinstance(record, RunRecord) else None

    return read


def _mount_web_app(app: FastAPI, static_dir: Path | None) -> None:
    """Serve the built app: real files from the build folder, index.html for app routes."""
    root = static_dir.resolve() if static_dir is not None else None
    index = root / "index.html" if root is not None else None

    def listing() -> dict[str, Path]:
        if root is None or not root.is_dir():
            return {}
        return {p.relative_to(root).as_posix(): p for p in root.rglob("*") if p.is_file()}

    files = listing()

    @app.get("/{rest:path}", include_in_schema=False)
    def web_app(rest: str) -> Response:
        nonlocal files
        if index is None or not index.is_file():
            return JSONResponse(
                {"detail": "The web app is not built. Run `npm run build` in webui/."},
                status_code=404,
            )
        if rest and rest not in files and "." in rest.rsplit("/", 1)[-1]:
            files = listing()  # the app was rebuilt while the server ran
        path = files.get(rest)
        if path is not None:
            cache = (
                "public, max-age=31536000, immutable" if rest.startswith("assets/") else "no-cache"
            )
            return FileResponse(path, headers={"Cache-Control": cache})
        return FileResponse(index, headers={"Cache-Control": "no-cache"})


def origin_allowed(origin: str, allowed: Sequence[str]) -> bool:
    """True when the Origin header matches an allowed entry.

    An entry with a scheme (`https://app.example.com`) must equal the whole origin
    (scheme, host and port); any other entry is a host name compared with the
    origin's host, where `*` matches every host and `*.example.com` every subdomain
    (the same forms `TrustedHostMiddleware` accepts for `CP_ALLOWED_HOSTS`).
    """
    host = (urlsplit(origin).hostname or "").lower()
    whole = origin.strip().lower().rstrip("/")
    for entry in allowed:
        pattern = entry.strip().lower().rstrip("/")
        if not pattern:
            continue
        if "://" in pattern:
            if whole == pattern:
                return True
            continue
        if pattern == "*" or host == pattern:
            return True
        if pattern.startswith("*.") and host.endswith(pattern[1:]):
            return True
    return False


def _write_refusal(request: Request, allowed_origins: Sequence[str]) -> JSONResponse | None:
    """None when this non-GET request is an acceptable write, else the refusal.

    Two kinds of write exist: a reviewer decision, and the project changes of App
    module 1 (which also need the project's unlock token, checked by the route).
    Both must come from this app (the header), as JSON, from an allowed origin (the
    server's own addresses unless `CP_ALLOWED_ORIGINS` adds more). The MCP
    server's read-only tool calls are POSTs too; they must not come from any page at
    all (no Origin header), only from the local MCP server process.
    """
    path = request.url.path
    if request.method != "POST" or not (
        _DECISIONS_PATH.match(path)
        or _PROJECT_WRITE_PATH.match(path)
        or _MCP_CALL_PATH.match(path)
        or _ACCOUNT_PATH.match(path)
        or _CONTENT_AUDIT_PATH.match(path)
        or _VIEW_DOWNLOAD_PATH.match(path)
    ):
        return JSONResponse({"detail": "This server is read-only."}, status_code=405)
    if request.headers.get(WRITE_HEADER) != WRITE_HEADER_VALUE:
        return JSONResponse(
            {"detail": "Changes can only be made from the web app."}, status_code=403
        )
    if not request.headers.get("content-type", "").startswith("application/json"):
        return JSONResponse({"detail": "Changes must be sent as JSON."}, status_code=415)
    origin = request.headers.get("origin")
    if origin and _MCP_CALL_PATH.match(path):
        return JSONResponse({"detail": "Only the local MCP server may call this."}, status_code=403)
    if origin and not origin_allowed(origin, allowed_origins):
        return JSONResponse(
            {"detail": "Changes can only be made from the app's own address."}, status_code=403
        )
    return None
