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


def _keep(_result: object) -> None:
    """Drop a result (callbacks return None)."""


TokenHeader = Annotated[str | None, Header(alias="X-Project-Token")]
_MAX_FILE = 25 * 1024 * 1024


class TrackerIn(StrictModel):
    """A prompt-tracker report, and a column mapping for unknown layouts."""

    file_name: str = Field(min_length=1, max_length=300)
    content_base64: str = Field(max_length=_MAX_FILE * 2)
    mapping: dict[str, str] = Field(default_factory=dict, description="field -> column header")


class DraftsIn(StrictModel):
    """The actions to draft, and how."""

    action_ids: list[str] = Field(min_length=1, max_length=50)
    backend: str = Field(default="pack", pattern=r"^(pack|claude)$")


class MediaIn(StrictModel):
    """A media-mention (brand intelligence) workbook or CSV."""

    file_name: str = Field(min_length=1, max_length=300)
    content_base64: str = Field(max_length=_MAX_FILE * 2)


class CaptureIn(StrictModel):
    """A capture of the latest import's prompts (or the prompts given)."""

    platforms: list[str] = Field(default_factory=list, max_length=7)
    runs: int | None = Field(default=None, ge=1, le=10)
    prompts: list[str] = Field(default_factory=list, max_length=2000)


def register_geo_routes(
    app: FastAPI,
    *,
    projects: ProjectStore,
    signer: TokenSigner,
    access: Any = None,
    analyst: Any = None,
    worker: Any = None,
) -> None:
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

    # -- steps 2-6: the full build ---------------------------------------------------------
    @app.post("/api/projects/{project_id}/geo/build")
    def post_build(project_id: str, token: TokenHeader = None) -> dict[str, object]:
        from src.modules.geo.build import start_build

        unlocked(project_id, token)
        imported = latest(project_id)
        try:
            return start_build(projects, access, project_id, imported.import_id).model_dump(
                mode="json"
            )
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from None

    @app.get("/api/projects/{project_id}/geo/build")
    def get_build(project_id: str) -> dict[str, object]:
        from src.modules.geo.build import build_status

        project(project_id)
        return build_status(projects, project_id).model_dump(mode="json")

    @app.get("/api/projects/{project_id}/geo/actions")
    def actions(project_id: str) -> dict[str, object]:
        from src.modules.geo.build import load_build

        imported = latest(project_id)
        build = load_build(projects, project_id, imported.import_id)
        if build is None:
            raise HTTPException(status_code=404, detail="Build the full report first.")
        kinds: dict[str, int] = {}
        for a in build.actions:
            kinds[a.type] = kinds.get(a.type, 0) + 1
        return {
            "import_id": build.import_id,
            "built_at": build.built_at.isoformat(),
            "seconds": build.seconds,
            "actions": [a.model_dump() for a in build.actions[:200]],
            "types": kinds,
            "briefs": [b.model_dump() for b in build.briefs],
            "notes": build.notes,
            "blocked_crawlers": [r.model_dump() for r in build.robots if r.allowed is False],
            "broken_addresses": [c.model_dump() for c in build.url_checks if c.broken],
            "held_back": sum(1 for d in build.diagnoses if d.held_back),
            "changes": build.changes[:200],
        }

    @app.get("/api/projects/{project_id}/geo/briefs/{action_id}")
    def brief(project_id: str, action_id: str) -> dict[str, str]:
        import re

        imported = latest(project_id)
        if not re.match(r"^A\d{3,4}$", action_id):
            raise HTTPException(status_code=404, detail="There is no such action.")
        path = (
            geo_store(projects).import_folder(project_id, imported.import_id)
            / "briefs"
            / f"{action_id}.md"
        )
        if not path.exists():
            raise HTTPException(status_code=404, detail="There is no brief for this action.")
        return {"action": action_id, "markdown": path.read_text(encoding="utf-8")}

    # -- step 5: drafts through the analyst cards -------------------------------------------
    @app.post("/api/projects/{project_id}/geo/drafts")
    def post_drafts(
        project_id: str, body: DraftsIn, token: TokenHeader = None
    ) -> dict[str, object]:
        from src.modules.geo.service import start_drafts

        unlocked(project_id, token)
        if analyst is None or worker is None:
            raise HTTPException(
                status_code=409, detail="The analyst module is not running in this app."
            )
        try:
            started = start_drafts(
                projects, analyst, worker.submit, project_id, body.action_ids, body.backend
            )
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from None
        return {"started": started}

    @app.get("/api/projects/{project_id}/geo/drafts")
    def get_drafts(project_id: str) -> dict[str, object]:
        from src.modules.geo.service import drafts_status

        project(project_id)
        if analyst is None:
            return {"drafts": []}
        return {"drafts": drafts_status(projects, analyst, project_id)}

    # -- step 6: media-mention reports for the off-site sheet --------------------------------
    @app.post("/api/projects/{project_id}/geo/media")
    def post_media(project_id: str, body: MediaIn, token: TokenHeader = None) -> dict[str, object]:
        import csv
        import io

        from src.modules.geo.technical import read_media_report

        unlocked(project_id, token)
        try:
            data = base64.b64decode(body.content_base64, validate=True)
        except (binascii.Error, ValueError):
            raise HTTPException(status_code=422, detail="The file could not be read.") from None
        outlets = []
        name = body.file_name.lower()
        if name.endswith((".xlsx", ".xlsm")):
            import openpyxl  # type: ignore[import-untyped]

            try:
                book = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
            except Exception:  # noqa: BLE001 - any unreadable workbook
                raise HTTPException(
                    status_code=422, detail="The workbook could not be opened."
                ) from None
            for sheet in book.worksheets:
                outlets += read_media_report(sheet.iter_rows(values_only=True))
        elif name.endswith(".csv"):
            outlets = read_media_report(
                csv.reader(io.StringIO(data.decode("utf-8-sig", errors="replace")))
            )
        else:
            raise HTTPException(status_code=422, detail="Upload the media report as .xlsx or .csv.")
        if not outlets:
            raise HTTPException(status_code=422, detail="No outlet with a web address was found.")
        unique = {o.domain: o for o in outlets}
        geo_store(projects).save_media(project_id, list(unique.values()))
        return {
            "outlets": len(unique),
            "mentioning": sum(1 for o in unique.values() if o.mentioned),
        }

    # -- step 7: capture in the app -----------------------------------------------------------
    def capture_inputs(
        project_id: str, body: CaptureIn
    ) -> tuple[list[tuple[str, str]], list[str], GeoSetup]:
        setup = setup_for(projects, project_id)
        if body.prompts:
            prompts = [(p.strip(), "") for p in body.prompts if p.strip()]
        else:
            store = geo_store(projects)
            import_id = store.latest_id(project_id)
            rows = store.load(project_id, import_id).rows if import_id else []
            prompts = list(dict.fromkeys((r.prompt, r.topic) for r in rows))
        platforms = body.platforms or setup.platforms
        return prompts, platforms, setup

    @app.get("/api/projects/{project_id}/geo/capture")
    def get_capture(project_id: str) -> dict[str, object]:
        from src.modules.geo.capture import capture_status, estimate

        project(project_id)
        prompts, platforms, _setup = capture_inputs(project_id, CaptureIn())
        root = geo_store(projects).root
        return {
            "estimate": estimate([p for p, _ in prompts], platforms).model_dump(),
            "status": capture_status(root, project_id).model_dump(mode="json"),
        }

    @app.post("/api/projects/{project_id}/geo/capture")
    def post_capture(
        project_id: str, body: CaptureIn, token: TokenHeader = None
    ) -> dict[str, object]:
        from src.modules.geo.capture import start_capture
        from src.modules.geo.service import save_capture

        unlocked(project_id, token)
        prompts, platforms, setup = capture_inputs(project_id, body)
        try:
            status = start_capture(
                projects, project_id, prompts, platforms, country=setup.country, runs=body.runs,
                on_done=lambda imported: _keep(save_capture(projects, imported)),
            )  # fmt: skip
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from None
        return status.model_dump(mode="json")
