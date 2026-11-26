"""Gaps tracks monitoring's ranking drops and client SEO regressions until they are fixed."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

from src.modules.gaps.build import build_findings
from src.modules.gaps.service import build_project_gaps, gap_store
from src.modules.monitoring.models import (
    MonitorCheck,
    PageChange,
    RankSignal,
    SearchSignals,
    SiteDiff,
)
from src.modules.monitoring.open_issues import (
    OpenIssues,
    PageRegression,
    open_issues,
    still_dropped,
)
from src.modules.monitoring.service import run_project_check
from src.modules.research.service import research_store
from src.modules.theming.models import ThemeMap
from tests.modules.analyst.conftest import CLIENT, World, stamp
from tests.modules.analyst.conftest import world as world  # noqa: F401 - the fixture
from tests.modules.monitoring.test_monitoring import _next_scrapes
from tests.modules.monitoring.test_monitoring import watched as watched  # noqa: F401
from tests.modules.monitoring.test_upgrades import T0, _row, _snap

SITE = "example.com"


def _drop(keyword: str, before: int, after: int | None, **kw: object) -> RankSignal:
    return RankSignal(
        website=SITE,
        name="Client",
        role="client",
        keyword=keyword,
        before=before,
        after=after,
        volume=int(kw.pop("volume", 900)),  # type: ignore[call-overload]
        url_before=str(kw.pop("url", CLIENT + "/term")),
        **kw,
    )


def _check(n: int, *, rankings: list[RankSignal] = (), diffs: list[SiteDiff] = ()) -> MonitorCheck:  # type: ignore[assignment]
    return MonitorCheck(
        check_id=f"check-2026110{n}-000000-000",
        project_id="p",
        created_at=T0 + timedelta(days=n),
        websites=list(diffs),
        signals=SearchSignals(
            research_before="research-a", research_after="research-b", rankings=list(rankings)
        ),
    )


def test_a_drop_stays_open_until_the_newest_snapshot_shows_it_recovered() -> None:
    drop = _drop("term life", 3, 14)
    still = _snap(T0 + timedelta(days=40), [_row("term life", 12)], [])
    assert still_dropped(drop, still) is not None and still_dropped(drop, still).after == 12  # type: ignore[union-attr]
    back = _snap(T0 + timedelta(days=40), [_row("term life", 6)], [])
    assert still_dropped(drop, back) is None
    cut = _snap(T0 + timedelta(days=40), [_row("other", 1)], [], limit=1)
    assert still_dropped(drop, cut).uncertain  # type: ignore[union-attr]
    deep = _drop("annuities", 12, 19)
    assert still_dropped(deep, _snap(T0, [_row("annuities", 15)], [])) is None, "back within 5"


def test_older_checks_count_and_the_newest_report_of_a_keyword_wins() -> None:
    newest = _check(3)  # saw no new drop of "term life": it stayed down
    older = _check(
        1, rankings=[_drop("term life", 3, 14), _drop("pet", 2, 30, url=CLIENT + "/pet")]
    )
    latest = _snap(T0 + timedelta(days=9), [_row("term life", 15), _row("pet", 2)], [])
    issues = open_issues([newest, older], latest, {})
    assert [(d.keyword, d.after) for d in issues.drops] == [("term life", 15)]


def _stamps(tmp_path: Path, **fields: object) -> Path:
    fields.setdefault("metadata_source", "stored_html")
    page = stamp(CLIENT, "/term", "Term life", "run-x", **fields)
    path = tmp_path / "run-x.stamps.jsonl"
    path.write_text(page.model_dump_json() + "\n", encoding="utf-8")
    return path


def _regressed(**change: object) -> MonitorCheck:
    page = PageChange(url=CLIENT + "/term", title="Term life", drift=0.1, **change)
    diff = SiteDiff(
        website=SITE, name="Client", role="client", baseline_run="r1", changed_pages=[page]
    )
    return _check(2, diffs=[diff])


def test_regressions_are_kept_only_while_the_latest_scrape_still_shows_them(tmp_path: Path) -> None:
    check = _regressed(noindex="added", schema_removed=["FAQPage", "Product"])
    broken = _stamps(tmp_path, robots_meta="noindex", schema_org={"types": ["Product"]})
    [page] = open_issues([check], None, {SITE: broken}).regressions
    assert page.regressions == ["now noindex", "structured data removed: FAQPage"]
    assert page.severe
    fixed = _stamps(tmp_path, robots_meta="index", schema_org={"types": ["FAQPage", "Product"]})
    assert open_issues([check], None, {SITE: fixed}).regressions == []
    gone = tmp_path / "empty.stamps.jsonl"
    gone.write_text("", encoding="utf-8")
    assert open_issues([check], None, {SITE: gone}).regressions == [], "page no longer scraped"
    unread = _stamps(tmp_path, metadata_source="missing_evidence", robots_meta="noindex")
    assert open_issues([check], None, {SITE: unread}).regressions == [], "cannot tell: not claimed"
    issues = open_issues([check], None, {SITE: None})
    assert issues.regressions == [] and "no scrape" in issues.notes[0]


def test_findings_one_per_page_with_the_cause_and_noindex_high() -> None:
    drops = [
        _drop("term life", 3, 14, page_change="H1 rewritten", intent="commercial"),
        _drop("term life quote", 6, None, volume=300),
        _drop("pet", 8, 30, url=CLIENT + "/pet", volume=20),
    ]
    issues = OpenIssues(
        drops=drops,
        regressions=[
            PageRegression(SITE, CLIENT + "/term", "Term life", ["now noindex"], True, False, "c1")
        ],
    )
    findings = build_findings(
        ThemeMap.model_validate(_EMPTY_MAP), {SITE: "client"}, monitoring=issues
    )
    kinds = {f.kind for f in findings}
    assert kinds == {"ranking_drop", "seo_regression"}
    term = next(f for f in findings if f.kind == "ranking_drop" and "/term" in f.title)
    assert "(+1 more keyword(s))" in term.title and "H1 rewritten" in term.detail
    assert term.demand == 1200 and term.action.startswith("Compare the page")
    seo = next(f for f in findings if f.kind == "seo_regression")
    assert seo.severity == "high"
    again = build_findings(ThemeMap.model_validate(_EMPTY_MAP), {SITE: "client"}, monitoring=issues)
    assert {f.finding_id for f in again} == {f.finding_id for f in findings}, "stable ids"


_EMPTY_MAP = {
    "map_id": "tm-1",
    "project_id": "p",
    "built_at": "2026-11-01T00:00:00Z",
    "method": "test",
    "themes": [],
    "pages": [],
    "websites": [],
}


def test_a_tracked_drop_keeps_its_status_and_resolves_when_the_keyword_recovers(
    watched: World,
) -> None:
    research = research_store(watched.store)
    pid = watched.project_id

    def save(when: datetime, position: int) -> None:
        snap = _snap(when, [_row("term life insurance", position, url=CLIENT + "/term")], [])
        research.save(snap.model_copy(update={"project_id": pid}))

    save(T0, 2)
    run_project_check(watched.store, watched.access, pid)
    save(T0 + timedelta(days=20), 25)
    run_project_check(watched.store, watched.access, pid)
    report = build_project_gaps(watched.store, watched.access, pid)[0]
    [drop] = [f for f in report.findings if f.kind == "ranking_drop"]
    gap_store(watched.store).set_status(pid, drop.finding_id, "accepted", "rewrite planned")
    _next_scrapes(watched)
    run_project_check(watched.store, watched.access, pid)  # nothing new in the search data
    report = build_project_gaps(watched.store, watched.access, pid)[0]
    [kept] = [f for f in report.findings if f.kind == "ranking_drop"]
    assert kept.finding_id == drop.finding_id and kept.status == "accepted"
    save(T0 + timedelta(days=40), 4)
    run_project_check(watched.store, watched.access, pid)
    report = build_project_gaps(watched.store, watched.access, pid)[0]
    assert not [f for f in report.findings if f.kind == "ranking_drop"]
    assert drop.title in report.resolved


def test_building_gaps_never_changes_scrape_records(watched: World) -> None:
    """Gaps only reads checks and scrapes: nothing in the run folders changes."""
    before = {p: p.stat().st_mtime for p in Path(str(watched.store.root)).rglob("*.jsonl")}
    run_project_check(watched.store, watched.access, watched.project_id)
    build_project_gaps(watched.store, watched.access, watched.project_id)
    after = {p: p.stat().st_mtime for p in Path(str(watched.store.root)).rglob("*.jsonl")}
    assert {p: t for p, t in after.items() if p in before} == before
