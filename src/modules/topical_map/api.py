"""HTTP routes of the topical map (`/api/projects/{project}/topical/...`).

GET  state      setup, themes, uploads, sources and the running build
GET  map        the latest finished map            GET  keywords   the searches of one page
GET  workbook   its Excel file                     POST setup      save the setup form
POST themes     approve the theme list             POST upload     add a keyword export
POST remove     forget an upload                   POST urls       add client addresses
POST correct    move searches to another theme     POST build      build in the background
Changes need the project's unlock token.
"""

from __future__ import annotations

import base64
import binascii
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime
from typing import Annotated, Any, Final

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import Field

from src.core.schemas import StrictModel
from src.modules.connections.store import ConnectionStore, SavedConnectionError, bound_budget
from src.modules.content_processor.projects.security import TokenSigner
from src.modules.content_processor.projects.store import ProjectNotFoundError, ProjectStore
from src.modules.research.service import ResearchSettings
from src.modules.topical_map.collect import readiness
from src.modules.topical_map.importers import ExportError, read_export
from src.modules.topical_map.models import ThemeDef, ThemeList, TopicalMap, TopicalSetup
from src.modules.topical_map.service import (
    approve_themes,
    claude_refusal,
    setup_for,
    start_build,
    topical_store,
)

__all__ = ["register_topical_routes"]

TokenHeader = Annotated[str | None, Header(alias="X-Project-Token")]
MAX_FILE: Final = 40 * 1024 * 1024
MAX_ROWS: Final = 500


class UploadIn(StrictModel):
    """A keyword export."""

    file_name: str = Field(min_length=1, max_length=300)
    content_base64: str = Field(max_length=MAX_FILE * 2)
    website: str = Field(default="", max_length=200, description="Whose positions it holds")


class RemoveIn(StrictModel):
    """The upload to forget."""

    upload_id: str = Field(max_length=60)


class UrlsIn(StrictModel):
    """Client addresses, replacing the earlier list."""

    urls: list[str] = Field(max_length=100_000)


class ThemesIn(StrictModel):
    """The approved theme list."""

    themes: list[ThemeDef] = Field(min_length=1, max_length=60)


class CorrectIn(StrictModel):
    """Keywords and the theme they belong to ("" when not relevant)."""

    keywords: list[str] = Field(min_length=1, max_length=2000)
    theme_id: str = Field(default="", pattern=r"^(t\d{1,3})?$")


def register_topical_routes(
    app: FastAPI,
    *,
    projects: ProjectStore,
    signer: TokenSigner,
    access: Any = None,
    settings: Callable[[], ResearchSettings] = ResearchSettings.from_env,
    connections: ConnectionStore | None = None,
) -> None:
    """Add the topical map's routes (before the app's catch-all routes)."""
    store = topical_store(projects)
    base = "/api/projects/{project_id}/topical"

    def project(project_id: str) -> str:
        try:
            return projects.get(project_id).owner_name
        except ProjectNotFoundError:
            raise HTTPException(status_code=404, detail="There is no such project.") from None

    def unlocked(project_id: str, token: str | None) -> str:
        owner = project(project_id)
        if not signer.check(token, project_id):
            raise HTTPException(
                status_code=401,
                detail="Unlock this project with its password to change the topical map.",
            )
        return owner

    def research(project_id: str) -> ResearchSettings:
        found = settings()
        if connections is not None:
            try:
                bound = bound_budget(
                    connections,
                    projects.projects(),
                    projects.get(project_id).connections,
                    "semrush",
                )
            except SavedConnectionError:  # the chosen account was removed: go on without it
                return replace(found, enabled=False)
            if bound:
                found = replace(found, **bound)
        return found

    def latest(project_id: str) -> TopicalMap:
        project(project_id)
        found = store.latest(project_id)
        if found is None:
            raise HTTPException(status_code=404, detail="No topical map has been built yet.")
        return found

    @app.get(f"{base}/state")
    def state(project_id: str) -> dict[str, Any]:
        project(project_id)
        setup = setup_for(projects, project_id)
        uploads = store.uploads(project_id)
        return {
            "setup": setup,
            "themes": store.themes(project_id),
            "uploads": [
                {
                    "upload_id": u.upload_id,
                    "file_name": u.file_name,
                    "kind": u.kind_words,
                    "website": u.website,
                    "keywords": len(u.rows),
                    "uploaded_at": u.uploaded_at,
                }
                for u in uploads
            ],
            "sources": readiness(
                projects,
                project_id,
                uploads,
                research(project_id),
                claude_refusal(projects, setup),
            ),
            "added_urls": len(store.urls(project_id)),
            "status": store.status(project_id),
        }

    @app.get(f"{base}/map")
    def get_map(project_id: str) -> TopicalMap:
        return latest(project_id)

    @app.get(f"{base}/keywords")
    def keywords(project_id: str, page_id: str = "", review: bool = False) -> dict[str, Any]:
        found = latest(project_id)
        rows = [
            k
            for k in store.keywords(project_id, found.map_id)
            if (k.review and not k.excluded if review else k.page_id == page_id)
        ]
        rows.sort(key=lambda k: -(k.volume or 0))
        return {"total": len(rows), "keywords": [k.to_json() for k in rows[:MAX_ROWS]]}

    @app.get(f"{base}/workbook")
    def workbook(project_id: str) -> FileResponse:
        found = latest(project_id)
        path = store.workbook(project_id, found.map_id)
        if not path.exists():
            raise HTTPException(status_code=404, detail="The workbook is missing: build again.")
        return FileResponse(
            path,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            filename=f"{project_id}-topical-{found.built_at:%Y-%m-%d}.xlsx",
        )

    @app.post(f"{base}/setup")
    def post_setup(project_id: str, body: TopicalSetup, token: TokenHeader = None) -> TopicalSetup:
        owner = unlocked(project_id, token)
        if body.project_id != project_id:
            raise HTTPException(status_code=422, detail="The setup belongs to another project.")
        saved = body.model_copy(
            update={"saved": True, "updated_at": datetime.now(UTC), "updated_by": owner}
        )
        store.save_setup(saved)
        return saved

    @app.post(f"{base}/themes")
    def post_themes(project_id: str, body: ThemesIn, token: TokenHeader = None) -> ThemeList:
        owner = unlocked(project_id, token)
        ids = [t.theme_id for t in body.themes]
        if len(set(ids)) != len(ids) or "t0" in ids:
            raise HTTPException(status_code=422, detail="Two themes have the same number.")
        return approve_themes(projects, project_id, ThemeList(themes=body.themes), owner)

    @app.post(f"{base}/upload")
    def post_upload(project_id: str, body: UploadIn, token: TokenHeader = None) -> dict[str, Any]:
        unlocked(project_id, token)
        try:
            data = base64.b64decode(body.content_base64, validate=True)
        except (binascii.Error, ValueError):
            raise HTTPException(status_code=422, detail="The file could not be read.") from None
        if len(data) > MAX_FILE:
            raise HTTPException(status_code=413, detail="The file is larger than 40 MB.")
        try:
            export = read_export(
                body.file_name, data, website=body.website.strip(), now=datetime.now(UTC)
            )
        except ExportError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
        saved = store.add_upload(project_id, export)
        return {
            "upload_id": saved.upload_id,
            "kind": saved.kind_words,
            "website": saved.website,
            "keywords": len(saved.rows),
        }

    @app.post(f"{base}/remove")
    def post_remove(project_id: str, body: RemoveIn, token: TokenHeader = None) -> dict[str, bool]:
        unlocked(project_id, token)
        try:
            store.remove_upload(project_id, body.upload_id)
        except KeyError:
            raise HTTPException(status_code=404, detail="There is no such upload.") from None
        return {"removed": True}

    @app.post(f"{base}/urls")
    def post_urls(project_id: str, body: UrlsIn, token: TokenHeader = None) -> dict[str, int]:
        unlocked(project_id, token)
        return {"added_urls": store.save_urls(project_id, body.urls)}

    @app.post(f"{base}/correct")
    def post_correct(project_id: str, body: CorrectIn, token: TokenHeader = None) -> dict[str, int]:
        unlocked(project_id, token)
        placed = {" ".join(k.casefold().split()): body.theme_id for k in body.keywords}
        return {"corrections": len(store.correct(project_id, placed))}

    @app.post(f"{base}/build")
    def post_build(project_id: str, token: TokenHeader = None) -> dict[str, Any]:
        unlocked(project_id, token)
        try:
            found = start_build(projects, access, project_id, research=research(project_id))
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from None
        return found.model_dump(mode="json")
