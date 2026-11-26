"""HTTP route of the portfolio view.

    GET /api/portfolio   every project's urgent gaps, latest alerts and last scrape (viewer)

Read-only. Projects are listed for anyone who can read the app; a confidential project's
page text is still never sent to Claude (this view shows counts, titles and actions only).
"""

from __future__ import annotations

from fastapi import FastAPI

from src.modules.content_processor.projects.store import ProjectStore
from src.modules.portfolio.service import Portfolio, portfolio

__all__ = ["register_portfolio_routes"]


def register_portfolio_routes(app: FastAPI, *, projects: ProjectStore) -> None:
    """Add the portfolio route."""

    @app.get("/api/portfolio")
    def view() -> Portfolio:
        return portfolio(projects)
