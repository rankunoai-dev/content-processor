"""Timing of the web app's slow requests that no service times itself, for their ETAs.

Most long jobs write their own time into the estimates book (`src.core.eta`). The rest
are timed here, by route, as the request is answered:

- the actions in `TIMED_ROUTES` (a lite scan plan, a recrawl plan, every file import,
  the internal link audit), recorded under their kind when they succeed;
- every download: any successful answer sent as an attachment (`Content-Disposition:
  attachment`) is recorded under `download_kind(...)`, so each report, workbook and zip
  gets its own measured estimate.

`GET /api/eta/download?path=/api/...` answers the estimate for a download link before it
is clicked, using the same kind, so the web app can show "about 40 seconds" while the
server builds the file.
"""

from __future__ import annotations

import re
import time
from collections.abc import Awaitable, Callable
from typing import Annotated, Final

from fastapi import FastAPI, Query, Request, Response
from starlette.concurrency import run_in_threadpool
from starlette.routing import Match

from src.core.eta import EtaBook

__all__ = [
    "FILE_PARAMS",
    "TIMED_ROUTES",
    "download_kind",
    "register_eta_timing",
    "route_of",
]

TIMED_ROUTES: Final[dict[tuple[str, str], str]] = {
    ("POST", "/api/projects/{project_id}/sites/{site_id}/lite"): "lite_scan",
    ("POST", "/api/projects/{project_id}/monitoring/recrawl"): "recrawl_plan",
    ("POST", "/api/projects/{project_id}/backlinks/import"): "backlinks_import",
    ("POST", "/api/projects/{project_id}/analytics/import"): "ga4_import",
    ("POST", "/api/projects/{project_id}/research/gsc/import"): "gsc_import",
    ("POST", "/api/projects/{project_id}/research/competitors/import"): "competitors_import",
    ("POST", "/api/projects/{project_id}/urls/import"): "urls_import",
    ("POST", "/api/projects/{project_id}/sites/{site_id}/urls/import"): "urls_import",
    ("GET", "/api/projects/{project_id}/links"): "link_audit",
}
"""(method, route) -> kind, for the actions timed here (their services do not time them)."""

FILE_PARAMS: Final = frozenset({"file_name", "name", "filename", "fmt", "format"})
"""Path parameters that name the file itself (kept in a download's kind); ids are dropped."""

_CLEAN = re.compile(r"[^a-z0-9_.\-]+")


def route_of(app: FastAPI, method: str, path: str) -> tuple[str, dict[str, str]] | None:
    """The route template and path parameters a request to `path` reaches, or None."""
    scope = {"type": "http", "method": method, "path": path, "root_path": ""}
    for route in app.router.routes:
        template = getattr(route, "path", None)
        if not isinstance(template, str) or not template.startswith("/api/"):
            continue
        if template == "/api/{rest:path}":
            continue  # the catch-all "unknown address"
        match, child = route.matches(scope)
        if match == Match.FULL:
            params = child.get("path_params") or {}
            return template, {k: str(v) for k, v in params.items()}
    return None


def download_kind(template: str, params: dict[str, str]) -> str:
    """The estimates-book kind of a download: its route, ids dropped, file names kept.

    `/api/projects/{project_id}/exports/{file_name}` with `themes.xlsx` gives
    `download:projects:exports:themes.xlsx`.
    """
    parts: list[str] = []
    for segment in template.removeprefix("/api/").split("/"):
        if segment.startswith("{") and segment.endswith("}"):
            name = segment[1:-1].split(":", 1)[0]
            if name in FILE_PARAMS and params.get(name):
                parts.append(params[name])
            continue
        parts.append(segment)
    body = ":".join(_CLEAN.sub("-", p.casefold()).strip("-") for p in parts if p)
    return f"download:{body}"[:120]


def _is_attachment(response: Response) -> bool:
    return "attachment" in response.headers.get("content-disposition", "").casefold()


def register_eta_timing(app: FastAPI, *, book: Callable[[], EtaBook | None]) -> None:
    """Time the requests above, and add `GET /api/eta/download` (before the catch-all)."""

    @app.middleware("http")
    async def eta_timing(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        started = time.monotonic()
        response = await call_next(request)
        path = request.url.path
        if not path.startswith("/api/") or not 200 <= response.status_code < 300:
            return response
        template = getattr(request.scope.get("route"), "path", None)
        params = {k: str(v) for k, v in (request.scope.get("path_params") or {}).items()}
        if not isinstance(template, str):
            found = route_of(app, request.method, path)
            if found is None:
                return response
            template, params = found
        kind = TIMED_ROUTES.get((request.method, template))
        if kind is None and request.method == "GET" and _is_attachment(response):
            kind = download_kind(template, params)
        if kind is not None:
            current = book()
            if current is not None:
                await run_in_threadpool(current.record, kind, time.monotonic() - started)
        return response

    @app.get("/api/eta/download")
    def download_estimate(
        path: Annotated[str, Query(min_length=6, max_length=2000, pattern=r"^/api/")],
    ) -> dict[str, object]:
        from src.modules.content_processor.webapi.eta_api import eta_out

        found = route_of(app, "GET", path.split("?", 1)[0])
        kind = download_kind(*found) if found else "download:other"
        current = book()
        if current is None:
            return {"kind": kind, "known": False}
        return {**eta_out(current.estimate(kind, 1)).model_dump(), "known": found is not None}
