"""HTTP routes of the Core Web Vitals module.

    GET  /api/vitals/status                      is PageSpeed on, is a key set, pages per run
    GET  /api/projects/{project_id}/vitals       the latest run (viewer)
    POST /api/projects/{project_id}/vitals/run   measure now (editor, unlock token)

The API key is never returned; status says only whether it is set.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated, Any, Literal

from fastapi import FastAPI, Header, HTTPException
from pydantic import Field

from src.core.schemas import StrictModel
from src.modules.content_processor.projects.security import TokenSigner
from src.modules.content_processor.projects.store import ProjectNotFoundError, ProjectStore
from src.modules.content_processor.webapi.projects_api import KnowledgeAccess
from src.modules.vitals.models import VitalsRun
from src.modules.vitals.service import (
    VitalsError,
    VitalsSettings,
    refusal,
    run_vitals,
    vitals_store,
)

__all__ = ["register_vitals_routes"]

TokenHeader = Annotated[str | None, Header(alias="X-Project-Token")]


class RunIn(StrictModel):
    """What to measure."""

    strategy: Literal["mobile", "desktop"] = "mobile"
    limit: int | None = Field(default=None, ge=1, le=500, description="Pages (at most the cap)")


def register_vitals_routes(
    app: FastAPI,
    *,
    projects: ProjectStore,
    access: KnowledgeAccess,
    signer: TokenSigner,
    settings: Callable[[], VitalsSettings] = VitalsSettings.from_env,
) -> None:
    """Add the Core Web Vitals routes."""
    store = vitals_store(projects)

    def project(project_id: str) -> None:
        try:
            projects.get(project_id)
        except ProjectNotFoundError:
            raise HTTPException(status_code=404, detail="There is no such project.") from None

    @app.get("/api/vitals/status")
    def status() -> dict[str, Any]:
        s = settings()
        return {
            "enabled": s.enabled and bool(s.api_key),
            "api_key_set": bool(s.api_key),
            "max_urls": s.max_urls,
            "refusal": refusal(s),
        }

    @app.get("/api/projects/{project_id}/vitals")
    def latest(project_id: str) -> VitalsRun:
        project(project_id)
        found = store.latest(project_id)
        if found is None:
            raise HTTPException(status_code=404, detail="No Core Web Vitals measured yet.")
        return found

    @app.post("/api/projects/{project_id}/vitals/run")
    def run(project_id: str, body: RunIn, token: TokenHeader = None) -> VitalsRun:
        project(project_id)
        if not signer.check(token, project_id):
            raise HTTPException(
                status_code=401, detail="Unlock this project with its password to measure it."
            )
        try:
            return run_vitals(
                projects, access, project_id, settings(), strategy=body.strategy, limit=body.limit
            )
        except VitalsError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from None
