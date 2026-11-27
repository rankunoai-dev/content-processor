"""Per-connection monthly caps: a connection's own limit counts only the projects that use it."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

import pytest

from src.modules.connections.store import (
    ConnectionStore,
    SavedConnectionError,
    bound_budget,
)
from src.modules.research.semrush import (
    UNITS_PER_LINE,
    SemrushError,
    UnitBudget,
    UnitEntry,
    UnitLog,
)


def _log(tmp_path: Path) -> UnitLog:
    return UnitLog(tmp_path / "research")


def _spend(log: UnitLog, project: str, units: int) -> None:
    log.add(
        UnitEntry(
            at=datetime.now(UTC),
            project_id=project,
            report="domain_organic",
            target="example.com",
            lines=1,
            units=units,
        )
    )


def test_the_log_can_count_only_some_projects(tmp_path: Path) -> None:
    log = _log(tmp_path)
    _spend(log, "a", 300)
    _spend(log, "b", 5000)
    since = datetime.now(UTC).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    assert log.used(since) == 5300
    assert log.used(since, projects=frozenset({"a"})) == 300
    assert log.used(since, projects=frozenset({"c"})) == 0


def test_a_connection_cap_ignores_other_projects_spend(tmp_path: Path) -> None:
    log = _log(tmp_path)
    _spend(log, "a", 300)
    _spend(log, "b", 5000)  # another client on another connection: not counted
    budget = UnitBudget(
        log,
        enabled=True,
        monthly_units=0,
        pull_units=100_000,
        scope_units=1000,
        scope_projects=frozenset({"a"}),
    )
    assert budget.month_left == 700
    assert budget.refusal() is None


def test_a_connection_cap_refuses_a_call_that_would_pass_it(tmp_path: Path) -> None:
    log = _log(tmp_path)
    _spend(log, "a", 300)
    budget = UnitBudget(
        log,
        enabled=True,
        monthly_units=0,
        pull_units=100_000,
        scope_units=1000,
        scope_projects=frozenset({"a"}),
    )
    with pytest.raises(SemrushError, match="connection"):
        budget.reserve("domain_organic", 100_000)


def test_the_server_cap_still_counts_everyones_spend(tmp_path: Path) -> None:
    log = _log(tmp_path)
    _spend(log, "b", 5000)
    budget = UnitBudget(
        log,
        enabled=True,
        monthly_units=1000,  # server-wide cap, already passed by project b
        pull_units=100_000,
        scope_units=0,
        scope_projects=None,
    )
    assert budget.refusal() is not None and "used up" in budget.refusal()


def test_a_used_up_connection_cap_says_so(tmp_path: Path) -> None:
    log = _log(tmp_path)
    _spend(log, "a", 1000)
    budget = UnitBudget(
        log,
        enabled=True,
        monthly_units=0,
        pull_units=100_000,
        scope_units=1000,
        scope_projects=frozenset({"a"}),
    )
    refusal = budget.refusal()
    assert refusal is not None and "this connection" in refusal


def test_a_budget_without_a_cap_is_unchanged(tmp_path: Path) -> None:
    budget = UnitBudget(_log(tmp_path), enabled=True, monthly_units=0, pull_units=5000)
    assert budget.refusal() is not None  # no monthly cap set: the old refusal
    budget.reserve("domain_organic", 1)  # no monthly cap, so only the pull cap applies
    assert UNITS_PER_LINE["domain_organic"] > 0


@dataclass
class _Project:
    project_id: str
    connections: dict[str, str] = field(default_factory=dict)


def _connections(tmp_path: Path) -> ConnectionStore:
    return ConnectionStore(
        tmp_path, secret_lookup=lambda name: "key-value" if name == "SEMRUSH_A" else None
    )


def test_a_connection_saves_its_monthly_cap(tmp_path: Path) -> None:
    store = _connections(tmp_path)
    item = store.add(
        platform="semrush",
        label="Agency",
        secret_env="SEMRUSH_A",
        created_by="ana",
        monthly_cap_units=2500,
    )
    assert store.get(item.connection_id).monthly_cap_units == 2500
    raw = (tmp_path / "connections.json").read_text(encoding="utf-8")
    assert '"monthly_cap_units": 2500' in raw


def test_a_negative_cap_is_refused(tmp_path: Path) -> None:
    with pytest.raises(SavedConnectionError, match="negative"):
        _connections(tmp_path).add(
            platform="semrush",
            label="Agency",
            secret_env="SEMRUSH_A",
            created_by="ana",
            monthly_cap_units=-1,
        )


def test_older_saved_connections_without_a_cap_read_as_no_cap(tmp_path: Path) -> None:
    (tmp_path / "connections.json").write_text(
        '[{"connection_id": "old", "platform": "semrush", "label": "Old", '
        '"secret_env": "SEMRUSH_A", "property_ref": "", "created_at": '
        '"2026-11-01T09:00:00Z", "created_by": "x"}]',
        encoding="utf-8",
    )
    assert _connections(tmp_path).get("old").monthly_cap_units == 0


def test_bound_budget_gives_the_key_cap_and_the_projects_that_share_it(tmp_path: Path) -> None:
    store = _connections(tmp_path)
    item = store.add(
        platform="semrush",
        label="Agency",
        secret_env="SEMRUSH_A",
        created_by="ana",
        monthly_cap_units=2500,
    )
    projects = [
        _Project("a", {"semrush": item.connection_id}),
        _Project("b", {"semrush": item.connection_id}),
        _Project("c", {}),
    ]
    fields = bound_budget(store, projects, {"semrush": item.connection_id}, "semrush")
    assert fields["api_key"] == "key-value"
    assert fields["scope_units"] == 2500
    assert fields["scope_projects"] == frozenset({"a", "b"})


def test_bound_budget_without_a_cap_applies_no_scope(tmp_path: Path) -> None:
    store = _connections(tmp_path)
    item = store.add(platform="semrush", label="Free", secret_env="SEMRUSH_A", created_by="ana")
    fields = bound_budget(store, [_Project("a")], {"semrush": item.connection_id}, "semrush")
    assert fields["scope_units"] == 0 and fields["scope_projects"] is None


def test_bound_budget_is_empty_when_nothing_is_chosen(tmp_path: Path) -> None:
    assert bound_budget(_connections(tmp_path), [], {}, "semrush") == {}
