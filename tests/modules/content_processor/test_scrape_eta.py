"""Time left for a scrape and for the queue, and `GET /api/eta` for the web app's buttons."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.core.eta import DEFAULTS, eta_book
from src.modules.content_processor.projects.models import RunState
from src.modules.content_processor.projects.runner import ScrapeRunner
from src.modules.content_processor.projects.scrape_eta import (
    TRUST_PAGES,
    ScrapeEta,
    queue_etas,
    run_eta,
)
from src.modules.content_processor.projects.security import TokenSigner
from src.modules.content_processor.projects.store import ProjectStore, SiteSpec
from src.modules.content_processor.webapi.app import create_app


def _state(**changes: object) -> RunState:
    base: dict[str, object] = {
        "run_id": "r1",
        "project_id": "p",
        "site_id": "s",
        "status": "running",
        "created_at": datetime(2026, 11, 26, 9, 0, tzinfo=UTC),
        "started_by": "Gaurav",
        "url_count": 200,
        "batch_size": 25,
        "batches_total": 8,
    }
    return RunState.model_validate(base | changes)


# -- one scrape --------------------------------------------------------------------------


def test_a_scrape_that_has_not_started_takes_its_pages_at_the_instance_rate() -> None:
    eta = run_eta(_state(status="queued"), history_rate=30.0, tail_seconds=20.0)
    assert eta.basis == "history" and eta.pages_left == 200
    assert eta.seconds == pytest.approx(200 * 30.0 + 20.0)
    assert eta.label == "about 2 hours"


def test_its_own_rate_takes_over_as_pages_are_done() -> None:
    few = run_eta(_state(pages_done=10, active_seconds=50.0), history_rate=30.0)
    weight = 10 / TRUST_PAGES
    assert few.basis == "blended"
    assert few.seconds_per_page == pytest.approx(weight * 5.0 + (1 - weight) * 30.0)
    many = run_eta(_state(pages_done=100, active_seconds=500.0), history_rate=30.0)
    assert many.basis == "measured" and many.seconds_per_page == pytest.approx(5.0)
    assert many.seconds == pytest.approx(100 * 5.0) and many.pages_left == 100


def test_it_counts_down_while_a_batch_runs_and_then_through_the_tail() -> None:
    state = _state(pages_done=100, active_seconds=500.0)
    fresh = run_eta(state, history_rate=30.0, tail_seconds=60.0)
    later = run_eta(state, history_rate=30.0, running_for=120.0, tail_seconds=60.0)
    assert later.seconds == pytest.approx(fresh.seconds - 120.0)
    # pages all counted: the time since goes to the reports and the knowledge space
    ending = _state(pages_done=200, active_seconds=1000.0, message="Writing the reports.")
    assert run_eta(ending, history_rate=30.0, running_for=20.0, tail_seconds=60.0).seconds == 40.0
    # past every estimate: zero, never negative (the app then says it takes longer)
    assert run_eta(state, history_rate=30.0, running_for=10_000.0, tail_seconds=60.0).seconds == 0
    built = _state(pages_done=200, active_seconds=1000.0, knowledge_status="ready")
    assert run_eta(built, history_rate=30.0, tail_seconds=60.0).seconds == 0


def test_the_queue_waits_for_everything_ahead() -> None:
    def eta(seconds: float) -> ScrapeEta:
        return ScrapeEta(seconds=seconds, seconds_per_page=1.0, pages_left=1, basis="history")

    waits, total = queue_etas([eta(100.0)], [eta(50.0), eta(30.0), eta(10.0)])
    assert waits == [100.0, 150.0, 180.0]
    assert total == 190.0
    assert queue_etas([], []) == ([], 0.0)


def test_the_runner_uses_the_book_for_the_tail_and_records_finished_scrapes(
    tmp_path: Path,
) -> None:
    store = ProjectStore(tmp_path / "app_data")
    runner = ScrapeRunner(store, command=lambda *_: 0, report=lambda *_: 0)
    book = eta_book(store.root)
    tail = (DEFAULTS["scrape_reports"] + DEFAULTS["knowledge_index"]) * 200
    queued = runner.run_eta(_state(status="queued"), rate=10.0)
    assert queued.seconds == pytest.approx(200 * 10.0 + tail)
    runner._finish(_state(active_seconds=400.0), "finished", "Done.")  # noqa: SLF001
    assert book.samples("scrape") == [2.0], "400 s over 200 pages"
    assert book.estimate("scrape", 50).seconds == pytest.approx(100.0)


# -- the API -----------------------------------------------------------------------------


@pytest.fixture
def client(tmp_path: Path) -> tuple[TestClient, ProjectStore]:
    store = ProjectStore(tmp_path / "app_data")
    runner = ScrapeRunner(store, command=lambda *_: 0, report=lambda *_: 0)
    exports = tmp_path / "exports"
    exports.mkdir()
    signer = TokenSigner(b"k" * 32)
    app = create_app(exports, projects=(store, runner, signer))
    return TestClient(app, base_url="http://127.0.0.1"), store


def test_the_eta_route_estimates_one_kind_or_lists_them_all(
    client: tuple[TestClient, ProjectStore],
) -> None:
    http, store = client
    one = http.get("/api/eta", params={"kind": "theme_map", "units": 3}).json()
    assert one == {
        "kind": "theme_map",
        "units": 3.0,
        "unit": "websites",
        "seconds": DEFAULTS["theme_map"] * 3,
        "label": "about 1 minute",
        "basis": "default",
        "samples": 0,
    }
    eta_book(store.root).record("theme_map", 8.0, 2)  # what a real build writes
    measured = http.get("/api/eta", params={"kind": "theme_map", "units": 3}).json()
    assert (measured["seconds"], measured["basis"], measured["samples"]) == (12.0, "measured", 1)
    card = http.get("/api/eta", params={"kind": "card:gap-brief:claude"}).json()
    assert card["unit"] == "runs" and card["label"] == "about 2 minutes"
    listed = http.get("/api/eta").json()["items"]
    kinds = {i["kind"] for i in listed}
    assert {"theme_map", "gaps", "scrape", "project_reports"} <= kinds
    assert all("*" not in k for k in kinds)
    assert http.get("/api/eta", params={"kind": "Bad Kind!"}).status_code == 422
    assert http.get("/api/eta", params={"kind": "gaps", "units": -1}).status_code == 422


def test_a_running_scrape_shows_its_time_left_on_the_website_and_its_batches(
    client: tuple[TestClient, ProjectStore],
) -> None:
    http, store = client
    record = store.create(
        name="Example",
        owner_name="Gaurav",
        client_name="Example Inc",
        password="correct horse 42",
        client_site=SiteSpec("Example", "https://www.example.com"),
        competitors=[],
    )
    site = record.sites[0]
    state = _state(
        project_id=record.project_id,
        site_id=site.site_id,
        pages_done=100,
        active_seconds=500.0,
        current_batch=5,
    )
    store.save_run(state)
    shown = http.get(f"/api/projects/{record.project_id}").json()["sites"][0]
    assert shown["eta_seconds"] > 0 and shown["eta_label"].startswith("about")
    base = f"/api/projects/{record.project_id}/sites/{site.site_id}/runs/{state.run_id}"
    batches = http.get(f"{base}/batches").json()
    assert batches["eta_seconds"] == shown["eta_seconds"]
    assert batches["seconds_per_page"] == 5.0
    store.save_run(state.model_copy(update={"status": "finished"}))
    assert http.get(f"{base}/batches").json()["eta_seconds"] is None
    assert http.get(f"/api/projects/{record.project_id}").json()["sites"][0]["eta_label"] == ""
