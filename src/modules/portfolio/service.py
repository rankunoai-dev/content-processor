"""The portfolio: every project's urgent gaps, latest alerts and last scrape, in one read-only view.

It only reads what each project already holds (the latest gap report, the latest monitoring
check, the newest scrape run). It builds nothing, scrapes nothing and costs nothing. An
analyst opens the portfolio to see which clients need attention first, then opens the
project.
"""

from __future__ import annotations

from datetime import UTC, datetime

from pydantic import Field

from src.core.schemas import StrictModel
from src.modules.content_processor.projects.models import ProjectRecord
from src.modules.content_processor.projects.store import ProjectStore
from src.modules.gaps.service import gap_store
from src.modules.gaps.store import GapStore
from src.modules.monitoring.service import monitor_store
from src.modules.monitoring.store import MonitorStore

__all__ = ["URGENT_PRIORITY", "Portfolio", "ProjectSummary", "portfolio"]

# A gap at or above this priority (0-100) counts as urgent on the portfolio.
URGENT_PRIORITY = 70
TOP = 3


class GapCounts(StrictModel):
    open: int = Field(ge=0)
    urgent: int = Field(ge=0, description=f"open findings with priority {URGENT_PRIORITY}+")
    accepted: int = Field(ge=0)
    done: int = Field(ge=0)


class TopGap(StrictModel):
    title: str
    priority: int
    action: str


class AlertCounts(StrictModel):
    high: int = Field(ge=0)
    medium: int = Field(ge=0)
    low: int = Field(ge=0)


class TopAlert(StrictModel):
    title: str
    severity: str
    website: str


class ProjectSummary(StrictModel):
    """One project on the portfolio: its gaps, latest alerts and last scrape."""

    project_id: str
    name: str
    client_name: str
    confidential: bool
    url_count: int = Field(ge=0)
    last_scrape_status: str | None = None
    last_scrape_at: datetime | None = None
    gaps_built_at: datetime | None = None
    gaps: GapCounts | None = None
    top_gaps: list[TopGap] = Field(default_factory=list)
    alerts_checked_at: datetime | None = None
    alerts: AlertCounts | None = None
    top_alerts: list[TopAlert] = Field(default_factory=list)


class Portfolio(StrictModel):
    """Every project, most urgent first, with the totals across them."""

    built_at: datetime
    projects: list[ProjectSummary]
    urgent_gaps: int = Field(ge=0, description="Urgent open gaps across all projects")
    high_alerts: int = Field(ge=0, description="High-severity alerts across all projects")


def _summary(
    projects: ProjectStore, gaps: GapStore, monitoring: MonitorStore, project: ProjectRecord
) -> ProjectSummary:
    runs = projects.runs(project.project_id)  # newest first
    last = runs[0] if runs else None
    report = gaps.latest(project.project_id)
    check = monitoring.latest(project.project_id)
    summary = ProjectSummary(
        project_id=project.project_id,
        name=project.name,
        client_name=project.client_name,
        confidential=project.confidential,
        url_count=projects.url_count(project.project_id),
        last_scrape_status=last.status if last else None,
        last_scrape_at=(last.finished_at or last.started_at) if last else None,
    )
    if report is not None:
        open_ = [f for f in report.findings if f.status == "open"]
        ranked = sorted(open_, key=lambda f: (-f.priority, f.title))
        summary.gaps_built_at = report.created_at
        summary.gaps = GapCounts(
            open=len(open_),
            urgent=sum(1 for f in open_ if f.priority >= URGENT_PRIORITY),
            accepted=sum(1 for f in report.findings if f.status == "accepted"),
            done=sum(1 for f in report.findings if f.status == "done"),
        )
        summary.top_gaps = [
            TopGap(title=f.title, priority=f.priority, action=f.action) for f in ranked[:TOP]
        ]
    if check is not None:
        order = {"high": 0, "medium": 1, "low": 2, "info": 3}
        alerts = sorted(check.alerts, key=lambda a: (order.get(a.severity, 9), a.title))
        summary.alerts_checked_at = check.created_at
        summary.alerts = AlertCounts(
            high=sum(1 for a in alerts if a.severity == "high"),
            medium=sum(1 for a in alerts if a.severity == "medium"),
            low=sum(1 for a in alerts if a.severity == "low"),
        )
        summary.top_alerts = [
            TopAlert(title=a.title, severity=a.severity, website=a.website) for a in alerts[:TOP]
        ]
    return summary


def portfolio(projects: ProjectStore, *, now: datetime | None = None) -> Portfolio:
    """Every project's summary, most urgent first (urgent gaps, then high alerts, then name)."""
    gaps = gap_store(projects)
    monitoring = monitor_store(projects)
    rows = [_summary(projects, gaps, monitoring, p) for p in projects.projects()]
    rows.sort(
        key=lambda r: (
            -(r.gaps.urgent if r.gaps else 0),
            -(r.alerts.high if r.alerts else 0),
            r.name.casefold(),
        )
    )
    return Portfolio(
        built_at=now or datetime.now(UTC),
        projects=rows,
        urgent_gaps=sum(r.gaps.urgent for r in rows if r.gaps),
        high_alerts=sum(r.alerts.high for r in rows if r.alerts),
    )
