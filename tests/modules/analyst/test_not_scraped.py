"""Unscraped competitors: cards that allow them, live reads of their key pages, focused scans."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import httpx
import pytest

from src.modules.analyst.library import CARDS, card
from src.modules.analyst.tools import run_tool
from src.modules.content_processor.live import LiveReader, LiveRefusal
from src.modules.content_processor.live import reader as live_module
from src.modules.content_processor.projects.store import SiteSpec
from src.modules.content_processor.scope.ssrf import EgressDecision
from src.modules.lite_scan.sample import Ranking
from src.modules.lite_scan.service import focus_sample, start_lite_scan
from src.modules.research.models import KeywordRow, ResearchSnapshot, WebsiteResearch
from src.modules.research.service import research_store
from tests.modules.analyst.conftest import World
from tests.modules.analyst.conftest import world as world  # noqa: F401 - the fixture
from tests.modules.lite_scan.test_lite_scan import Recorder

NOW = datetime(2026, 11, 26, tzinfo=UTC)
STRICT = {
    "eeat-trust-audit",
    "offering-coverage-matrix",
    "competitor-strategy-radar",
    "head-to-head-gap",
}
PAGE = """<html><head><title>Third term life</title>
<meta name="description" content="Term life from Third.">
<script type="application/ld+json">{"@type": "FAQPage"}</script></head>
<body><nav>Menu</nav><main><h1>Term life cover</h1><p>Cover from $9 a month.</p>
<h2>Why Third</h2><p>Rated A+.</p><a href="/quote">Get a quote</a></main>
<footer>Footer text</footer></body></html>"""


def _public(host: str) -> EgressDecision:
    return EgressDecision(
        host=host, allowed=True, resolved=["93.184.216.34"], classes=[], reason="public"
    )


def _site(requests: list[str], robots: str = "User-agent: *\nDisallow: /private\n") -> httpx.Client:
    def handle(request: httpx.Request) -> httpx.Response:
        requests.append(str(request.url))
        path = request.url.path
        if path == "/robots.txt":
            return httpx.Response(200, text=robots)
        if path == "/old":
            return httpx.Response(301, headers={"location": "/term"})
        if path == "/term":
            return httpx.Response(200, text=PAGE, headers={"content-type": "text/html"})
        if path == "/file.pdf":
            return httpx.Response(200, content=b"%PDF", headers={"content-type": "application/pdf"})
        return httpx.Response(404)

    return httpx.Client(transport=httpx.MockTransport(handle))


def _reader(tmp_path: Path, requests: list[str]) -> LiveReader:
    return LiveReader(tmp_path / "live", http=lambda: _site(requests), resolve=_public)


def _with_third(world: World) -> None:
    world.store.add_site(world.project_id, SiteSpec(name="Third", website="https://third.net"))
    research_store(world.store).save(
        ResearchSnapshot(
            snapshot_id="research-20261126-000000-000",
            project_id=world.project_id,
            created_at=NOW,
            database="us",
            websites=[
                WebsiteResearch(
                    website="third.net",
                    name="Third",
                    role="competitor",
                    source="csv_import",
                    pulled_at=NOW,
                    keywords=[
                        KeywordRow(keyword="term life", position=2, volume=9000,
                                   url="https://third.net/term", traffic_share=12.0),
                        KeywordRow(keyword="whole life", position=5, volume=900,
                                   url="https://third.net/whole", traffic_share=2.0),
                    ],
                )
            ],
        )
    )  # fmt: skip


def test_only_page_by_page_cards_need_every_competitor_scraped() -> None:
    assert {c.id for c in CARDS if c.needs_scrape == "all"} == STRICT


def test_lenient_cards_run_without_a_competitor_scrape_and_say_so(world: World) -> None:
    _with_third(world)
    runner = world.runner()
    raw = {"project": world.project_id, "competitors": "rival.com,third.net", "topic": "term life"}
    check, _ = runner.preflight(card("funnel-coverage"), raw)
    assert check.runnable, check.problems
    assert check.not_scraped == ["third.net"]
    assert any(w.startswith("not scraped: Third") for w in check.warnings)
    strict, _ = runner.preflight(card("offering-coverage-matrix"), raw)
    assert not strict.runnable and "focused scan" in strict.problems[0]


def test_get_page_reads_an_unscraped_competitor_live(world: World, tmp_path: Path) -> None:
    _with_third(world)
    _check, play = world.runner().preflight(card("funnel-coverage"), {"project": world.project_id})
    assert play is not None
    requests: list[str] = []
    play.live = _reader(tmp_path, requests)
    text, is_error = run_tool(play, "get_page", {"url": "https://third.net/old"})
    assert not is_error, text
    data = json.loads(text)["data"]
    assert data["not_scraped"] and data["source"] == "live read (not scraped)"
    assert data["facts"]["title"] == "Third term life" and data["facts"]["h1"] == "Term life cover"
    assert data["facts"]["schema_types"] == ["FAQPage"]
    assert data["facts"]["ctas"][0]["text"] == "Get a quote"
    assert "Cover from $9 a month." in data["text"] and "Footer text" not in data["text"]
    assert data["ref"] in play.ledger.entries
    assert play.live_reads == 1
    # the second read comes from the cache and does not count
    again = json.loads(run_tool(play, "get_page_facts", {"url": "https://third.net/old"})[0])
    assert again["data"]["facts"]["title"] == "Third term life" and play.live_reads == 1
    # the Claude Desktop bridge never contacts websites, not even from the cache
    play.allow_live = False
    text, is_error = run_tool(play, "get_page", {"url": "https://third.net/old"})
    assert is_error and "never contacts websites" in text
    play.allow_live = True
    # scraped websites still read from their scrape
    rival = json.loads(run_tool(play, "get_page", {"url": "https://www.rival.com/term-life"})[0])
    assert "not_scraped" not in rival["data"]


def test_live_reads_respect_robots_types_addresses_and_the_run_cap(
    world: World, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    requests: list[str] = []
    reader = _reader(tmp_path, requests)
    with pytest.raises(LiveRefusal, match="robots.txt"):
        reader.read("https://third.net/private/page")
    with pytest.raises(LiveRefusal, match="not an HTML page"):
        reader.read("https://third.net/file.pdf")
    blocked = LiveReader(
        tmp_path / "b",
        http=lambda: _site([]),
        resolve=lambda h: EgressDecision(
            host=h, allowed=False, resolved=[], classes=[], reason="denied:private"
        ),
    )
    with pytest.raises(LiveRefusal, match="not a public website"):
        blocked.read("https://intranet.local/")
    with pytest.raises(LiveRefusal, match="not a web address"):
        reader.read("ftp://third.net/x")

    _with_third(world)
    monkeypatch.setenv("CP_LIVE_READ_MAX_PAGES_PER_RUN", "1")
    from src.core.config import get_settings

    get_settings.cache_clear()
    try:
        _check, play = world.runner().preflight(
            card("funnel-coverage"), {"project": world.project_id}
        )
        assert play is not None
        play.live = _reader(tmp_path / "fresh", [])
        assert not run_tool(play, "get_page", {"url": "https://third.net/term"})[1]
        text, is_error = run_tool(play, "get_page", {"url": "https://third.net/whole"})
        assert is_error and "already read 1 pages live" in text
    finally:
        get_settings.cache_clear()


def test_a_card_run_reads_the_competitors_ranking_page_for_its_keyword(
    world: World, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _with_third(world)
    requests: list[str] = []
    monkeypatch.setattr(live_module, "_READER", _reader(tmp_path, requests))
    runner = world.runner()
    record = runner.start(
        card("content-brief"),
        {"project": world.project_id, "keyword": "term life", "competitors": "third.net"},
        "pack",
    )
    done = runner.execute(card("content-brief"), record)
    assert done.status == "finished", done.message
    pack = next(runner.runs.folder(done.run_id).glob("context*.md")).read_text(encoding="utf-8")
    assert "not_scraped" in pack and "Third term life" in pack
    assert "https://third.net/term" in requests and "https://third.net/whole" not in requests


def test_a_focused_scan_takes_only_the_key_pages(world: World) -> None:
    picks = focus_sample(
        home="https://rival.com",
        ranking={"https://rival.com/a": Ranking(5, 10.0), "https://rival.com/b": Ranking(1, 1.0)},
        linked={"https://rival.com/guide": 40, "https://rival.com/a": 3},
        pinned=["https://rival.com/pricing"],
        limit=4,
    )
    assert [(p.url, p.reason) for p in picks] == [
        ("https://rival.com/pricing", "pinned"),
        ("https://rival.com", "core"),
        ("https://rival.com/a", "ranking"),
        ("https://rival.com/guide", "linked"),
    ]
    runner = cast(Any, Recorder())
    found, _state = start_lite_scan(
        world.store, runner, world.project_id, world.site_ids["competitor"],
        started_by="Tester", focus=True,
    )  # fmt: skip
    assert found.focus and found.basis().endswith("(focused scan)")
    assert runner.calls[0]["lite"]["focus"] is True and runner.calls[0]["urls"]


def test_a_focused_scan_may_render_its_few_pages(tmp_path: Path) -> None:
    from src.modules.content_processor.projects.runner import LITE_FILE, build_scope, is_focus_scan

    (tmp_path / LITE_FILE).write_text(json.dumps({"focus": True}), encoding="utf-8")
    assert is_focus_scan(tmp_path) and not is_focus_scan(tmp_path / "none")
    project = cast(Any, type("P", (), {"project_id": "p", "owner_name": "o"})())
    urls = ["https://rival.com/a"]
    assert build_scope(project, urls, lite=True)["access_tier_ceiling"] == "T2_IMPERSONATED_HTTP"
    focused = build_scope(project, urls, lite=True, focus=True)
    assert (
        focused["access_tier_ceiling"] == "T3_FIDELITY_BROWSER"
        and focused["mode"] == "SUPPLIED_URLS"
    )
