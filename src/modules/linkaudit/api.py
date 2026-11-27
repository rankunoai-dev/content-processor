"""HTTP route of the internal link audit.

    GET /api/projects/{project_id}/links   the client website's internal link audit (viewer)

Read-only, and needs no search data. 404 until the client website has been scraped.
"""

from __future__ import annotations

from fastapi import FastAPI, HTTPException

from src.modules.content_processor.projects.store import ProjectNotFoundError, ProjectStore
from src.modules.content_processor.webapi.projects_api import KnowledgeAccess
from src.modules.linkaudit.audit import LinkAudit
from src.modules.linkaudit.service import client_link_audit

__all__ = ["register_link_routes"]


def register_link_routes(app: FastAPI, *, projects: ProjectStore, access: KnowledgeAccess) -> None:
    """Add the link audit route."""

    @app.get("/api/projects/{project_id}/links")
    def links(project_id: str) -> LinkAudit:
        try:
            projects.get(project_id)
        except ProjectNotFoundError:
            raise HTTPException(status_code=404, detail="There is no such project.") from None
        audit = client_link_audit(projects, access, project_id)
        if audit is None:
            raise HTTPException(
                status_code=404,
                detail="No internal link audit yet: scrape the client website first.",
            )
        return audit
