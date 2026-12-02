"""HTTP routes of the Content Auditor.

GET  /api/content-audit/catalog                    every project and website with pages ready
GET  /api/content-audit/profiles                   the rule profiles (default, bundled, imported)
GET  /api/content-audit/profiles/{id}/rules        a profile's rule layer (YAML text)
POST /api/content-audit/profiles/{id}/house        make it the guideline for all projects
POST /api/content-audit/profiles/{id}/delete       remove an imported profile
POST /api/content-audit/guides                     read a brand guide into a draft profile
GET  /api/content-audit/guides/{id}                the draft
POST /api/content-audit/guides/{id}/confirm        keep chosen rules, save the profile
POST /api/content-audit/check                      which addresses are stored and which are not
POST /api/content-audit/audits                     start an audit
GET  /api/content-audit/audits                     every audit (newest first)
GET  /api/content-audit/audits/{id}                one audit with its pages and side by side
GET  /api/content-audit/audits/{id}/download.{fmt} the audit as xlsx, csv, docx, pdf or json
POST /api/content-audit/audits/{id}/scrape-missing add the missing addresses and queue scrapes

Reading is open. Starting audits and importing guides need the editor role when accounts are
on (the gate checks every write); queueing scrapes also needs the project unlocked.
"""

from __future__ import annotations

import base64
import binascii
import shutil
import tempfile
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import Field
from starlette.background import BackgroundTask

from src.core.schemas import StrictModel
from src.modules.content_auditor.models import (
    AuditRequest,
    AuditRun,
    AuditTarget,
    GuideImport,
    Profile,
)
from src.modules.content_auditor.profiles import (
    ALLOWED_GUIDES,
    MAX_GUIDE_BYTES,
    ProfileStore,
    profile_store,
)
from src.modules.content_auditor.repo import catalog, resolve_target
from src.modules.content_auditor.runs import AuditRunner, AuditStore, audit_store, side_by_side
from src.modules.content_processor.projects.runner import ScrapeRunner
from src.modules.content_processor.projects.security import ACTING, TokenSigner
from src.modules.content_processor.projects.store import ProjectNotFoundError, ProjectStore

__all__ = ["register_content_audit_routes"]


class GuideIn(StrictModel):
    """A brand guide to read (the file as base64, like the other uploads)."""

    profile_name: str = Field(min_length=2, max_length=80)
    file_name: str = Field(min_length=3, max_length=200)
    content_base64: str = Field(max_length=MAX_GUIDE_BYTES * 2)
    scope: Literal["all", "project"] = Field(
        default="all", description="all: for every project; project: for one project only"
    )
    project_id: str | None = Field(default=None, description="The project (scope project)")


class ConfirmIn(StrictModel):
    """The rules to keep (candidate indexes), and values a person filled in."""

    accepted: list[int] | None = None
    edits: dict[int, dict[str, Any]] = Field(default_factory=dict)
    make_house: bool = Field(
        default=False, description="A guideline for all projects becomes the house default"
    )


class ScrapeIn(StrictModel):
    """Where to add addresses whose website is not known (optional)."""

    project_id: str | None = None
    site_id: str | None = None


_MEDIA = {
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "pdf": "application/pdf",
    "csv": "text/csv",
    "json": "application/json",
    "zip": "application/zip",
}


def register_content_audit_routes(
    app: FastAPI,
    *,
    projects: ProjectStore,
    signer: TokenSigner,
    runner: ScrapeRunner | None = None,
    profiles: ProfileStore | None = None,
    audits: AuditStore | None = None,
) -> AuditRunner:
    """Add the routes (before the app's catch-all routes); returns the audit queue."""
    profiles = profiles or profile_store()
    audits = audits or audit_store()
    queue = AuditRunner(projects, profiles, audits)

    def who() -> str:
        return ACTING.get() or "analyst"

    def get_run(audit_id: str) -> AuditRun:
        try:
            return audits.get(audit_id)
        except KeyError:
            raise HTTPException(status_code=404, detail="There is no such audit.") from None

    @app.get("/api/content-audit/catalog")
    def repo() -> dict[str, Any]:
        return {"projects": catalog(projects)}

    @app.get("/api/content-audit/profiles")
    def list_profiles() -> list[Profile]:
        return profiles.all()

    @app.get("/api/content-audit/profiles/{profile_id}/rules")
    def profile_rules(profile_id: str) -> PlainTextResponse:
        try:
            return PlainTextResponse(
                profiles.layer_yaml(profile_id) or "# the default rulebook only\n"
            )
        except KeyError:
            raise HTTPException(status_code=404, detail="There is no such profile.") from None

    @app.post("/api/content-audit/profiles/{profile_id}/house")
    def make_house(profile_id: str) -> list[Profile]:
        try:
            profiles.set_house(profile_id)
        except KeyError:
            raise HTTPException(status_code=404, detail="There is no such profile.") from None
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from None
        return profiles.all()

    @app.post("/api/content-audit/profiles/{profile_id}/delete")
    def delete_profile(profile_id: str) -> dict[str, str]:
        try:
            profiles.delete(profile_id)
        except KeyError:
            raise HTTPException(status_code=404, detail="There is no such profile.") from None
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from None
        return {"deleted": profile_id}

    @app.post("/api/content-audit/guides")
    def read_guide(body: GuideIn) -> GuideImport:
        suffix = Path(body.file_name).suffix.lower()
        if suffix not in ALLOWED_GUIDES:
            raise HTTPException(
                status_code=422,
                detail=f"Upload the guide as {', '.join(ALLOWED_GUIDES)}.",
            )
        try:
            data = base64.b64decode(body.content_base64, validate=True)
        except (binascii.Error, ValueError):
            raise HTTPException(status_code=422, detail="The file could not be read.") from None
        if len(data) > MAX_GUIDE_BYTES:
            raise HTTPException(status_code=413, detail="The guide is larger than 15 MB.")
        folder = Path(tempfile.mkdtemp(prefix="cp-guide-"))
        try:
            path = folder / f"guide{suffix}"
            path.write_bytes(data)
            if body.scope == "project":
                try:
                    projects.get(body.project_id or "")
                except ProjectNotFoundError:
                    raise ValueError("Choose the project this guideline is for.") from None
            return profiles.start_import(
                path,
                body.file_name,
                body.profile_name.strip(),
                scope=body.scope,
                project_id=body.project_id,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
        finally:
            shutil.rmtree(folder, ignore_errors=True)

    @app.get("/api/content-audit/guides/{import_id}")
    def get_guide(import_id: str) -> GuideImport:
        try:
            return profiles.get_import(import_id)
        except KeyError:
            raise HTTPException(status_code=404, detail="There is no such guide import.") from None

    @app.post("/api/content-audit/guides/{import_id}/confirm")
    def confirm_guide(import_id: str, body: ConfirmIn) -> Profile:
        try:
            return profiles.confirm(
                import_id, accepted=body.accepted, edits=body.edits, make_house=body.make_house
            )
        except KeyError:
            raise HTTPException(status_code=404, detail="There is no such guide import.") from None
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from None

    @app.post("/api/content-audit/check")
    def check(target: AuditTarget) -> dict[str, Any]:
        try:
            pages, missing = resolve_target(projects, target)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from None
        return {
            "found": len(pages),
            "limit": queue.max_pages,
            "websites": sorted({p.website for p in pages}),
            "missing": [m.model_dump() for m in missing],
        }

    @app.post("/api/content-audit/audits")
    def start(body: AuditRequest) -> AuditRun:
        try:
            return queue.submit(body, started_by=who())
        except KeyError:
            raise HTTPException(status_code=404, detail="There is no such profile.") from None
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from None

    @app.get("/api/content-audit/audits")
    def list_audits() -> list[AuditRun]:
        return audits.list()

    @app.get("/api/content-audit/audits/{audit_id}")
    def one(audit_id: str) -> dict[str, Any]:
        run = get_run(audit_id)
        return {**run.model_dump(mode="json"), "side_by_side": side_by_side(run)}

    @app.get("/api/content-audit/audits/{audit_id}/download.{fmt}")
    def download(audit_id: str, fmt: str) -> FileResponse:
        from src.modules.content_auditor.report import audit_report
        from src.modules.reports.api import formats
        from src.modules.reports.writers import file_slug, write_report

        run = get_run(audit_id)
        if fmt not in formats():
            raise HTTPException(status_code=404, detail="There is no such download.")
        if run.status != "finished":
            raise HTTPException(status_code=409, detail="The audit has not finished yet.")
        folder = Path(tempfile.mkdtemp(prefix="cp-audit-"))
        try:
            name = file_slug(f"content_audit_{run.label or run.profile_name}_{run.audit_id[4:19]}")
            path = write_report(audit_report(run), fmt, folder, name)
        except BaseException:
            shutil.rmtree(folder, ignore_errors=True)
            raise
        return FileResponse(
            path,
            filename=path.name,
            media_type=_MEDIA.get(path.suffix.lstrip("."), "application/octet-stream"),
            content_disposition_type="attachment",
            background=BackgroundTask(shutil.rmtree, folder, ignore_errors=True),
        )

    @app.post("/api/content-audit/audits/{audit_id}/scrape-missing")
    def scrape_missing(
        audit_id: str, body: ScrapeIn | None = None, x_project_token: str | None = Header(None)
    ) -> dict[str, Any]:
        if runner is None:
            raise HTTPException(status_code=409, detail="Scrapes cannot be queued here.")
        run = get_run(audit_id)
        how = body or ScrapeIn()
        placed: dict[tuple[str, str], list[str]] = {}
        unplaced: list[str] = []
        for m in run.missing:
            pid = m.project_id or how.project_id or run.request.target.project_id
            sid = m.site_id or how.site_id
            if pid and sid:
                placed.setdefault((pid, sid), []).append(m.url)
            else:
                unplaced.append(m.url)
        queued = []
        for (pid, sid), urls in placed.items():
            if not signer.check(x_project_token, pid):
                raise HTTPException(
                    status_code=401,
                    detail="Unlock the project with its password to add pages and scrape them.",
                )
            projects.add_urls(pid, sid, urls)
            try:
                state = runner.submit(pid, sid, started_by=who())
                queued.append(
                    {"project_id": pid, "site_id": sid, "run_id": state.run_id, "urls": len(urls)}
                )
            except ValueError as exc:  # a scrape of that website is already queued
                queued.append(
                    {
                        "project_id": pid,
                        "site_id": sid,
                        "run_id": None,
                        "urls": len(urls),
                        "note": str(exc),
                    }
                )
        return {"queued": queued, "unplaced": unplaced}

    return queue
