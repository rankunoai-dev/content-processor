"""The link audit of a project's client website, read from its latest scrape.

Needs no search data: the Research tab's page report needed a Search Console or Semrush
import before its link columns showed; this audit reads the inventory the scrape already
wrote, so it is available as soon as the client website has been scraped.
"""

from __future__ import annotations

from src.modules.analyst.playground import Playground
from src.modules.analyst.tools import _inventory
from src.modules.content_processor.projects.store import ProjectStore
from src.modules.content_processor.webapi.projects_api import KnowledgeAccess
from src.modules.linkaudit.audit import LinkAudit, audit_pages

__all__ = ["client_link_audit"]


def client_link_audit(
    projects: ProjectStore, access: KnowledgeAccess, project_id: str, *, top: int = 25
) -> LinkAudit | None:
    """The client website's link audit; None when the client website has no scrape yet."""
    play = Playground(projects, access, [project_id])
    client = next((w for w in play.websites() if play.role_in_run(w) == "client"), None)
    if client is None:
        return None
    data = play.site_data(client)
    if data is None:
        return None
    return audit_pages(_inventory(play, data), client.key, top=top)
