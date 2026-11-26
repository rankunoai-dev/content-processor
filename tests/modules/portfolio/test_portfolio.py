"""Portfolio: every project's urgent gaps, latest alerts and last scrape, read-only."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

from src.modules.content_processor.projects.store import ProjectStore
from src.modules.portfolio import service as svc
from src.modules.portfolio.service import portfolio

WHEN = datetime(2026, 11, 26, 9, 0, tzinfo=UTC)


@dataclass
class _Finding:
    title: str
    priority: int
    action: str
    status: str = "open"


@dataclass
class _Alert:
    title: str
    severity: str
    website: str = "example.com"


@dataclass
class _Store:
    """Stands in for the gap or monitoring store: one latest item per project."""

    items: dict[str, object] = field(default_factory=dict)

    def latest(self, project_id: str):  # noqa: ANN201 - stub
        return self.items.get(project_id)


def _project(store: ProjectStore, name: str) -> str:
    record = store.create(
        name=name,
        owner_name="Owner",
        client_name=f"{name} Client",
        password="a-long-password",
    )
    return record.project_id


def _setup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[ProjectStore, str, str]:
    store = ProjectStore(tmp_path / "app_data")
    busy = _project(store, "Busy client")
    quiet = _project(store, "Quiet client")
    gaps = _Store(
        {
            busy: SimpleNamespace(
                created_at=WHEN,
                findings=[
                    _Finding("Missing pricing page", 90, "Write a pricing page"),
                    _Finding("Thin FAQ", 72, "Add FAQ answers"),
                    _Finding("Minor word count", 30, "Expand"),
                    _Finding("Already done", 95, "x", status="done"),
                ],
            )
        }
    )
    alerts = _Store(
        {
            busy: SimpleNamespace(
                created_at=WHEN,
                alerts=[
                    _Alert("Competitor cut prices", "high"),
                    _Alert("New blog section", "low"),
                    _Alert("Page moved", "medium"),
                ],
            )
        }
    )
    monkeypatch.setattr(svc, "gap_store", lambda _projects: gaps)
    monkeypatch.setattr(svc, "monitor_store", lambda _projects: alerts)
    return store, busy, quiet


def test_urgent_gaps_and_high_alerts_are_counted_per_project(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store, busy, _quiet = _setup(tmp_path, monkeypatch)
    view = portfolio(store, now=WHEN)
    row = next(r for r in view.projects if r.project_id == busy)
    assert row.gaps is not None
    assert row.gaps.open == 3  # the done finding is not open
    assert row.gaps.urgent == 2  # priorities 90 and 72 reach the urgent line; 30 does not
    assert row.gaps.done == 1
    assert row.alerts is not None and row.alerts.high == 1 and row.alerts.low == 1
    assert view.urgent_gaps == 2 and view.high_alerts == 1


def test_top_items_are_ranked_most_urgent_first(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store, busy, _quiet = _setup(tmp_path, monkeypatch)
    row = next(r for r in portfolio(store, now=WHEN).projects if r.project_id == busy)
    assert [g.title for g in row.top_gaps] == [
        "Missing pricing page",
        "Thin FAQ",
        "Minor word count",
    ]
    assert row.top_alerts[0].severity == "high"  # highest severity first
    assert all(isinstance(g.action, str) and g.action for g in row.top_gaps)


def test_the_busiest_project_comes_first_and_a_project_with_no_reports_shows_none(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store, busy, quiet = _setup(tmp_path, monkeypatch)
    view = portfolio(store, now=WHEN)
    assert view.projects[0].project_id == busy
    empty = next(r for r in view.projects if r.project_id == quiet)
    assert empty.gaps is None and empty.alerts is None
    assert empty.top_gaps == [] and empty.top_alerts == []
    assert empty.last_scrape_status is None  # never scraped


def test_a_confidential_project_is_listed_with_its_flag_and_no_page_text(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store, busy, _quiet = _setup(tmp_path, monkeypatch)
    store.update(busy, confidential=True)
    row = next(r for r in portfolio(store, now=WHEN).projects if r.project_id == busy)
    assert row.confidential is True
    # The summary holds titles and counts only: no page text field exists to leak.
    assert "text" not in row.model_dump()


def test_the_portfolio_only_reads_and_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store, _busy, _quiet = _setup(tmp_path, monkeypatch)
    before = sorted(p.name for p in (tmp_path / "app_data").rglob("*"))
    portfolio(store, now=WHEN)
    assert sorted(p.name for p in (tmp_path / "app_data").rglob("*")) == before
