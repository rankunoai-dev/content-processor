"""HTTP routes of the GEO content module.

GET  /api/projects/{project}/geo/setup      the saved setup, else a draft from the project
POST /api/projects/{project}/geo/setup      save the setup form (unlock token)
POST /api/projects/{project}/geo/import     upload a prompt-tracker report (unlock token)
POST /api/projects/{project}/geo/rebuild    read the latest import again with the setup now
GET  /api/projects/{project}/geo            the latest import's summary
GET  /api/projects/{project}/geo/workbook   the latest import's workbook
"""

from __future__ import annotations

import base64
import binascii
from typing import Annotated, Any

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import Field

from src.core.schemas import StrictModel
from src.modules.content_processor.projects.security import TokenSigner
from src.modules.content_processor.projects.store import ProjectNotFoundError, ProjectStore
from src.modules.geo.analysis import analyse
from src.modules.geo.importer import FIELDS, TrackerImportError
from src.modules.geo.models import GeoSetup
from src.modules.geo.service import (
    build_report,
    geo_store,
    import_tracker,
    save_setup,
    setup_for,
    summary_of,
)

__all__ = ["register_geo_routes"]

TokenHeader = Annotated[str | None, Header(alias="X-Project-Token")]
_MAX_FILE = 25 * 1024 * 1024


class TrackerIn(StrictModel):
    """A prompt-tracker report, and a column mapping for unknown layouts."""

    file_name: str = Field(min_length=1, max_length=300)
    content_base64: str = Field(max_length=_MAX_FILE * 2)
    mapping: dict[str, str] = Field(default_factory=dict, description="field -> column header")


def register_geo_routes(app: FastAPI, *, projects: ProjectStore, signer: TokenSigner) -> None:
    """Add the GEO routes (before the app's catch-all routes)."""

    def project(project_id: str) -> str:
        try:
            return projects.get(project_id).owner_name
        except ProjectNotFoundError:
            raise HTTPException(status_code=404, detail="There is no such project.") from None

    def unlocked(project_id: str, token: str | None) -> str:
        owner = project(project_id)
        if not signer.check(token, project_id):
            raise HTTPException(
                status_code=401, detail="Unlock this project with its password to change GEO."
            )
        return owner

    @app.get("/api/geo/fields")
    def fields() -> dict[str, Any]:
        return {"fields": {k: list(v) for k, v in FIELDS.items()}}

    @app.get("/api/projects/{project_id}/geo/setup")
    def get_setup(project_id: str) -> GeoSetup:
        project(project_id)
        return setup_for(projects, project_id)

    @app.post("/api/projects/{project_id}/geo/setup")
    def post_setup(project_id: str, body: GeoSetup, token: TokenHeader = None) -> GeoSetup:
        owner = unlocked(project_id, token)
        if body.project_id != project_id:
            raise HTTPException(status_code=422, detail="The setup belongs to another project.")
        try:
            return save_setup(projects, body, by=owner)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None

    @app.post("/api/projects/{project_id}/geo/import")
    def post_import(
        project_id: str, body: TrackerIn, token: TokenHeader = None
    ) -> dict[str, object]:
        owner = unlocked(project_id, token)
        try:
            data = base64.b64decode(body.content_base64, validate=True)
        except (binascii.Error, ValueError):
            raise HTTPException(status_code=422, detail="The file could not be read.") from None
        if len(data) > _MAX_FILE:
            raise HTTPException(status_code=413, detail="The file is larger than 25 MB.")
        try:
            analysis, _path = import_tracker(
                projects, project_id, body.file_name, data, mapping=body.mapping or None, by=owner
            )
        except TrackerImportError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
        return summary_of(analysis).as_dict()

    def latest(project_id: str) -> Any:
        project(project_id)
        store = geo_store(projects)
        import_id = store.latest_id(project_id)
        if import_id is None:
            raise HTTPException(
                status_code=404, detail="No prompt-tracker report has been added yet."
            )
        return store.load(project_id, import_id)

    @app.post("/api/projects/{project_id}/geo/rebuild")
    def rebuild(project_id: str, token: TokenHeader = None) -> dict[str, object]:
        unlocked(project_id, token)
        analysis, _path = build_report(projects, latest(project_id))
        return summary_of(analysis).as_dict()

    @app.get("/api/projects/{project_id}/geo")
    def summary(project_id: str) -> dict[str, object]:
        imported = latest(project_id)
        return summary_of(analyse(imported, setup_for(projects, project_id))).as_dict()

    @app.get("/api/projects/{project_id}/geo/workbook")
    def workbook(project_id: str) -> FileResponse:
        imported = latest(project_id)
        path = geo_store(projects).workbook(project_id, imported.import_id)
        if not path.exists():
            build_report(projects, imported)
        return FileResponse(
            path,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            filename=f"{project_id}-geo-{imported.import_id}.xlsx",
        )
