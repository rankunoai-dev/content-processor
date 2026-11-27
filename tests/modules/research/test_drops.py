"""Ranking drops: the research rule, and one alert and one finding per page (no duplicates)."""

from __future__ import annotations

from datetime import UTC, datetime

from src.modules.research.build import ranking_drops
from src.modules.research.models import KeywordRow, ResearchSnapshot, WebsiteResearch
from src.modules.research.service import research_store
from tests.modules.analyst.conftest import World
from tests.modules.analyst.conftest import world as world  # noqa: F401 - the fixture
from tests.modules.theming.test_theming import themed as themed  # noqa: F401 - the fixture

NOW = datetime(2026, 11, 26, tzinfo=UTC)


def _snap(sid: str, rows: list[tuple[str, int, int]], *, limit: int | None = None,
          project: str = "p1") -> ResearchSnapshot:  # fmt: skip
    return ResearchSnapshot(
        snapshot_id=sid,
        project_id=project,
        created_at=NOW,
        database="us",
        websites=[
            WebsiteResearch(
                website="example.com",
                name="Example",
                role="client",
                source="semrush_api" if limit else "csv_import",
                pulled_at=NOW,
                keyword_limit=limit,
                keywords=[
                    KeywordRow(keyword=k, position=p, volume=v, url=f"https://example.com/{i}")
                    for i, (k, p, v) in enumerate(rows)
                ],
            )
        ],
    )


BEFORE = [
    ("term life quotes", 4, 8100),  # leaves page one
    ("whole life", 12, 2400),  # falls 10+
    ("annuity rates", 8, 5400),  # disappears
    ("steady", 5, 900),  # holds
    ("deep", 45, 100),  # was beyond 30: ignored
]
AFTER = [("term life quotes", 14, 8100), ("whole life", 25, 2400), ("steady", 6, 900),
         ("deep", 90, 100), ("annuity rates x", 50, 10)]  # fmt: skip


def test_drops_are_page_one_exits_big_falls_and_disappearances() -> None:
    old = _snap("research-20261101-000000-000", BEFORE)
    drops = ranking_drops(old, _snap("research-20261126-000000-000", AFTER), ["www.example.com"])
    assert [(d.keyword, d.before, d.after, d.certain) for d in drops] == [
        ("term life quotes", 4, 14, True),
        ("annuity rates", 8, None, True),
        ("whole life", 12, 25, True),
    ]
    cut = _snap("research-20261126-000000-000", AFTER, limit=5)  # 5 rows = the limit: cut short
    gone = next(d for d in ranking_drops(old, cut, ["example.com"]) if d.after is None)
    assert not gone.certain


def test_one_ranking_alert_and_one_finding_per_page_no_duplicates(themed: World) -> None:
    """Monitoring raises ranking_drop once per new snapshot; Gaps tracks it per page."""
    from src.modules.gaps.service import build_project_gaps
    from src.modules.monitoring.service import run_project_check

    store = research_store(themed.store)
    pid = themed.project_id
    store.save(_snap("research-20261101-000000-000", BEFORE, project=pid))
    run_project_check(themed.store, themed.access, pid)
    store.save(_snap("research-20261126-000000-000", AFTER, project=pid))
    check = run_project_check(themed.store, themed.access, pid)[0]
    kinds = [a.kind for a in check.alerts if "rank" in a.kind]
    assert kinds == ["ranking_drop"], "client_ranking_drop is no longer raised next to it"
    again = run_project_check(themed.store, themed.access, pid)[0]
    assert not [a for a in again.alerts if "rank" in a.kind], "the same data is not alerted twice"
    report = build_project_gaps(themed.store, themed.access, pid)[0]
    drops = [f for f in report.findings if f.kind == "ranking_drop"]
    pages = [e.url for f in drops for e in f.evidence[:1]]
    assert len(pages) == len(set(pages)) == 3, "one finding per ranking page"
