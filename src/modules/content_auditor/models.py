"""What the Content Auditor keeps.

Profiles (the rules to audit against), guide imports, and audit runs with each page's
findings.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import Field

from src.core.schemas import StrictModel

__all__ = [
    "AuditPage",
    "AuditRequest",
    "AuditRun",
    "AuditTarget",
    "GuideImport",
    "MissingUrl",
    "Profile",
    "RuleCount",
]

PageType = Literal["product", "blog", "landing", "other"]
RunStatus = Literal["queued", "running", "finished", "failed"]


class Profile(StrictModel):
    """The rules an audit checks: the default rulebook plus, optionally, a client layer."""

    profile_id: str
    name: str
    kind: Literal["default", "bundled", "imported"]
    description: str = ""
    client_layer: str | None = Field(
        default=None, description="The rulebook client layer it adds (None: the default rulebook)"
    )
    source_file: str | None = Field(default=None, description="The guide it was imported from")
    created_at: datetime | None = None
    rules_added: int = Field(default=0, ge=0)
    overrides: int = Field(default=0, ge=0)
    disables: int = Field(default=0, ge=0)
    active_rules: int = Field(default=0, ge=0, description="Rules active when this profile runs")
    scope: Literal["all", "project"] = Field(
        default="all",
        description="all: chosen for any audit (the house guideline when marked so); project: "
        "applied by itself to every page of one project",
    )
    project_id: str | None = Field(
        default=None, description="The project a project guideline is for"
    )
    house: bool = Field(default=False, description="The guideline every audit starts from")


class GuideImport(StrictModel):
    """A brand guide read into candidate rules, waiting for a person to confirm."""

    import_id: str
    profile_name: str
    filename: str
    created_at: datetime
    status: Literal["draft", "confirmed"] = "draft"
    profile_id: str | None = None
    scope: Literal["all", "project"] = "all"
    project_id: str | None = None
    stats: dict[str, Any] = Field(default_factory=dict)
    candidates: list[dict[str, Any]] = Field(default_factory=list)
    placeholders: dict[str, Any] = Field(default_factory=dict)


class AuditTarget(StrictModel):
    """Where the pages come from: a project (all its scraped pages, or a list) or a list."""

    project_id: str | None = None
    site_ids: list[str] = Field(default_factory=list, description="Empty: every website")
    urls: list[str] = Field(default_factory=list, description="Empty with a project: every page")


class AuditRequest(StrictModel):
    """An audit to start."""

    profile_id: str = "default"
    target: AuditTarget
    primary_keyword: str | None = Field(default=None, max_length=200)
    secondary_keywords: list[str] = Field(default_factory=list, max_length=50)
    page_type: PageType = "other"
    check_links: bool = Field(
        default=False, description="Open each page's reference links (requests to other sites)"
    )
    label: str = Field(default="", max_length=200)


class MissingUrl(StrictModel):
    """An address asked for that has no stored copy yet."""

    url: str
    reason: str
    project_id: str | None = None
    site_id: str | None = Field(default=None, description="The website it belongs to, if known")


class RuleCount(StrictModel):
    """How often one rule failed across the audit."""

    rule_id: str
    module: str
    severity: str
    failed_pages: int
    message: str


class AuditPage(StrictModel):
    """One page's audit."""

    url: str
    project_id: str
    site_id: str
    website: str
    role: str
    run_id: str
    title: str | None = None
    words: int = 0
    passed: int = 0
    failed: int = 0
    blockers: int = 0
    major: int = 0
    minor: int = 0
    recommendations: int = 0
    findings: list[dict[str, Any]] = Field(default_factory=list)
    recs: list[dict[str, Any]] = Field(default_factory=list)
    skipped: list[str] = Field(default_factory=list)
    project_guide: str | None = Field(default=None, description="The project guideline applied")
    error: str | None = None


class AuditRun(StrictModel):
    """One audit: what was asked, its progress and its results."""

    audit_id: str
    created_at: datetime
    finished_at: datetime | None = None
    started_by: str = ""
    label: str = ""
    request: AuditRequest
    profile_name: str
    status: RunStatus = "queued"
    message: str = ""
    pages_total: int = 0
    pages_done: int = 0
    missing: list[MissingUrl] = Field(default_factory=list)
    guides: list[str] = Field(
        default_factory=list, description="The guidelines applied: the profile, then project ones"
    )
    truncated: int = Field(default=0, ge=0, description="Pages left out by the page limit")
    pages: list[AuditPage] = Field(default_factory=list)
    top_rules: list[RuleCount] = Field(default_factory=list)
