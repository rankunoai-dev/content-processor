"""GEO module steps 2-7.

Matching, causes and plan, winning pages, briefs, drafts, technical, off-site,
measurement and capture.
"""

from __future__ import annotations

import base64
import csv
import io
import json
import time
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from src.core.config import get_settings
from src.modules.content_processor.projects.runner import ScrapeRunner
from src.modules.content_processor.projects.security import TokenSigner
from src.modules.content_processor.webapi.app import create_app
from src.modules.geo.analysis import analyse
from src.modules.geo.briefs import brief_text
from src.modules.geo.build import full_build, load_build
from src.modules.geo.capture import answer_of, estimate, run_capture
from src.modules.geo.compliance import check_text
from src.modules.geo.diagnose import diagnose, in_holdout
from src.modules.geo.importer import read_tracker
from src.modules.geo.match import PageFacts, SiteContext, content_words, match_prompts
from src.modules.geo.models import Competitor, GeoSetup
from src.modules.geo.paid import GeoBudget, GeoPaidError, address_refusal
from src.modules.geo.service import geo_store, import_tracker, save_setup
from src.modules.geo.sources import compare, read_winning_pages
from src.modules.geo.technical import (
    MediaOutlet,
    check_urls,
    measurement,
    offsite_rows,
    read_media_report,
    robots_rows,
)
from tests.modules.analyst.conftest import World
from tests.modules.analyst.conftest import world as world  # noqa: F401 - the fixture
from tests.modules.geo.test_geo import WRITE, _csv, _setup

PAGE = "https://www.example.com/life/term"


def _prompts_csv(rows: list[list[str]]) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(
        [
            "Section",
            "Prompt",
            "Platform",
            "Citations - First Run",
            "Citations - Second Run",
            "Citation Overlap (%)",
            "Full Response - First Run",
            "Full Response - Second Run",
        ]
    )
    w.writerows(rows)
    return buf.getvalue().encode()


def _cite(*urls: str) -> str:
    return "\n".join(f"{i}. {u.split('/')[2]} - {u}" for i, u in enumerate(urls, start=1))


def _search(hits: dict[str, list[Any]]) -> Any:
    return lambda prompt: hits.get(prompt, [])


def test_prompts_are_matched_to_pages_and_their_searches() -> None:
    setup = _setup()
    ctx = SiteContext(
        search=_search(
            {
                "term life insurance for families": [
                    (
                        "https://www.rival.com/x",
                        "rival text",
                        [],
                        0,
                        4,
                        0.9,
                        0.9,
                    ),  # not owned: skipped
                    (PAGE, "Term life covers 10 to 30 years.", ["Term life?"], 0, 10, 0.8, 0.7),
                    (
                        "https://www.example.com/about",
                        "About us.",
                        [],
                        7,
                        8,
                        None,
                        0.2,
                    ),  # weak, no reranker
                ]
            }
        ),
        keywords=[
            ("term life insurance", 9000, 14, PAGE),
            ("car insurance", 100, 3, "https://www.example.com/car"),
        ],
        gsc=[
            ("term life for families", PAGE, 1200, 8.4),
            ("term life for families", "https://www.example.com/b", 50, 30.0),
        ],
        pages={
            "example.com/life/term": PageFacts(
                title="Term life", funnel_stage="learn", best_position=8
            )
        },
    )
    m = match_prompts(
        [("term life insurance for families", "Term life"), ("nothing here", "")], setup, ctx
    )
    first = m["term life insurance for families"]
    assert first.answered and first.best is not None and first.best.url == PAGE and first.best.early
    assert [q.query for q in first.queries] == ["term life insurance", "term life for families"]
    assert first.best_position == 8.4 and first.ranking_page_matches
    assert first.facts is not None and first.facts.funnel_stage == "learn"
    assert not m["nothing here"].answered
    assert content_words("Best term life plans in Hong Kong", ["hong", "kong"]) == {
        "term",
        "life",
        "plan",
    }


def test_causes_actions_and_priority() -> None:
    data = _prompts_csv(
        [
            [
                "Term",
                "term life for families",
                "ChatGPT Search",
                _cite("https://www.rival.com/term"),
                _cite("https://www.rival.com/term"),
                "100%",
                "Rival",
                "Rival",
            ],
            [
                "Term",
                "term life prices",
                "Copilot",
                _cite("https://www.bowtie.com.hk/a"),
                _cite("https://www.ia.org.hk/b"),
                "0%",
                "x",
                "y",
            ],
            [
                "Claims",
                "claims payout time",
                "Google AI Overview",
                _cite(PAGE),
                _cite(PAGE),
                "100%",
                "fast",
                "fast",
            ],
            [
                "Claims",
                "claim form address",
                "Google AI Mode",
                _cite("https://www.example.com/old"),
                _cite("https://www.example.com/old"),
                "100%",
                "Example Life",
                "Example Life",
            ],
        ]
    )
    analysis = analyse(
        read_tracker("p1", "t.csv", data), _setup().model_copy(update={"holdout_share": 0.0})
    )
    ctx = SiteContext(
        search=_search(
            {
                "term life prices": [(PAGE, "Prices from $10 a month.", [], 9, 10, 0.7, 0.7)],
                "claims payout time": [(PAGE, "We pay claims fast.", [], 0, 10, 0.7, 0.7)],
            }
        ),
        keywords=[("term life prices", 500, 25, PAGE)],
    )
    matches = match_prompts([(r.prompt, r.topic) for r in analysis.rows], analysis.setup, ctx)
    rows, actions = diagnose(analysis, matches, broken=frozenset({"https://www.example.com/old"}))
    causes = {r.row_id: (r.cause, r.action_type) for r in rows}
    by_prompt = {r.prompt: causes[r.row_id] for r in analysis.rows}
    assert by_prompt == {
        "term life for families": ("no_page", "create"),
        "term life prices": ("not_ranking", "ranking"),
        "claims payout time": ("generic_passage", "update"),
        "claim form address": ("broken_cited", "fix"),
    }
    assert [a.priority for a in actions] == sorted((a.priority for a in actions), reverse=True)
    assert actions[0].priority == 100.0 and actions[0].action_id == "A001"
    ranking = next(a for a in actions if a.type == "ranking")
    assert ranking.target_url == PAGE and any("Bing" in d for d in ranking.details)
    assert set(ranking.factors) == {
        "demand",
        "value",
        "severity",
        "steadiness",
        "winnability",
        "effort",
    }
    held = diagnose(analysis, matches, holdout_share=1.0)
    assert all(r.held_back for r in held[0] if r.action_type != "fix") and all(
        a.type == "fix" for a in held[1]
    )
    assert in_holdout("x", 0.0) is False and in_holdout("x", 1.0) is True


def test_winning_pages_are_read_and_compared() -> None:
    data = _prompts_csv(
        [
            [
                "Term",
                "term life for families",
                "ChatGPT Search",
                _cite("https://www.rival.com/term", "https://www.google.com/x"),
                "",
                "",
                "Rival",
                "",
            ]
        ]
    )
    analysis = analyse(
        read_tracker("p1", "t.csv", data), _setup().model_copy(update={"holdout_share": 0.0})
    )
    matches = match_prompts(
        [(r.prompt, r.topic) for r in analysis.rows], analysis.setup, SiteContext()
    )
    _rows, actions = diagnose(analysis, matches)
    text = "Intro.\n\nTerm life for families costs 12% less in 2026, from $9 a month.\n\nMore."
    read = []

    def reader(url: str) -> tuple[str, str, list[str], str]:
        read.append(url)
        return "Rival term", text, ["What is term life?"], url

    passages = read_winning_pages(actions, analysis.imported, analysis.setup, reader, limit=5)
    assert read == ["https://www.rival.com/term"]  # google.com is never read
    p = passages[0]
    assert p.kind == "competitor" and p.figures >= 3 and p.question_headings == 1 and p.dated
    assert "costs 12% less" in p.passage and p.position_share is not None and p.position_share < 0.5
    notes = compare(matches["term life for families"], passages)
    assert any("figures" in n for n in notes) and any("question-shaped" in n for n in notes)
    brief = brief_text(actions[0], analysis, matches, passages)
    assert (
        "theirs: compare, never copy" in brief
        and "## The shape" in brief
        and "Example Life" in brief
    )


def test_technical_offsite_and_measurement() -> None:
    def fetch_text(url: str) -> tuple[int | None, str]:
        return 200, "User-agent: GPTBot\nDisallow: /\n\nUser-agent: OAI-SearchBot\nDisallow: /\n"

    robots = robots_rows(["example.com"], fetch_text)
    by_bot = {r.bot: r.allowed for r in robots}
    assert (
        by_bot["GPTBot"] is False
        and by_bot["OAI-SearchBot"] is False
        and by_bot["Googlebot"] is True
    )
    analysis = analyse(read_tracker("p1", "t.csv", _csv()), _setup())
    statuses = {"https://www.example.com/claims": (404, "https://www.example.com/claims")}
    checks = check_urls(analysis, lambda u: statuses.get(u, (403, u)), limit=10)
    assert checks[0].broken and checks[0].citations == 2
    blocked = check_urls(analysis, lambda u: (403, u), limit=10)
    assert not blocked[0].broken and "refuses automated checks" in blocked[0].error

    class Ref:
        domain, domain_rating = "bowtie.com.hk", 55.0

    class Site:
        name, refdomains = "Rival", [Ref()]

    class Snap:
        websites = [Site()]

    rows = offsite_rows(
        analysis,
        backlinks=Snap(),
        media=[MediaOutlet(domain="ia.org.hk", mentioned=True, recent=True)],
    )
    by = {r.domain: r for r in rows}
    assert (
        "rival.com" not in by and "google.com" not in by
    )  # competitors and search engines excluded
    assert by["bowtie.com.hk"].domain_rating == 55.0 and by["bowtie.com.hk"].links_to == ["Rival"]
    assert (
        by["ia.org.hk"].kind == "regulator"
        and by["ia.org.hk"].mentions_client == "yes (last 12 months)"
    )
    plan, changes = measurement(analysis, analysis, ai_sessions={}, matches={})
    assert len(plan) == 4 and {c["Change"] for c in changes} == {"same"}
    media = read_media_report(
        [
            (
                "Outlet",
                "Website Address",
                "Manulife Mentioned?",
                "Mentioned in Last 12 Months",
                "Sentiment",
            ),
            ("Reuters", "https://www.reuters.com/", "Yes", "No", "Neutral"),
            ("x", "-", "No", "", ""),
        ]
    )
    assert [(m.domain, m.mentioned, m.recent) for m in media] == [("reuters.com", True, False)]


def test_compliance_flags() -> None:
    setup = _setup().model_copy(
        update={"compliance": "us_life_insurance", "never_claims": ["no medical exam"]}
    )
    flags = check_text(
        "We are the best insurer, better than Rival. No medical exam needed. "
        "Rates fell 12% in 2026.",
        setup,
    )
    rules = " | ".join(f.rule for f in flags)
    assert "superlative" in rules and "Rival" in rules and "no medical exam" in rules
    assert (
        "figure without a source" in rules
        and "NAIC Model 570" in rules
        and "no compliance reviewer" in rules
    )
    ok = check_text("Rates fell 12% in 2026 [ref: chunk:abc].", _setup())
    assert not any(f.rule.startswith("a figure") for f in ok)


def test_full_build_api_briefs_and_drafts(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    pid = world.project_id
    save_setup(world.store, _setup(pid).model_copy(update={"holdout_share": 0.0}))
    analysis, _ = import_tracker(world.store, pid, "t.csv", _csv())
    import_id = analysis.imported.import_id
    result, book = full_build(
        world.store,
        world.access,
        pid,
        import_id,
        reader=lambda url: ("Rival", "Rival term life.\n\nFrom $9 a month.", [], url),
        fetch_text=lambda url: (404, ""),
        fetch_status=lambda url: (200, url),
    )
    assert result.actions and result.briefs and book.exists()
    assert load_build(world.store, pid, import_id) is not None
    assert {r.bot for r in result.robots} >= {"OAI-SearchBot", "Bingbot"}
    signer = TokenSigner(b"k" * 32)
    runner = ScrapeRunner(world.store, command=lambda *_a: 0, knowledge=lambda *_a: (True, ""))
    exports = world.root.parent / "exports"
    exports.mkdir()
    card_runner = world.runner()
    client = TestClient(
        create_app(
            exports,
            projects=(world.store, runner, signer),
            knowledge=world.access,
            analyst=card_runner,
        ),
        base_url="http://127.0.0.1",
    )
    token, _ = signer.issue(pid)
    auth = {**WRITE, "X-Project-Token": token}
    base = f"/api/projects/{pid}/geo"
    acts = client.get(f"{base}/actions").json()
    assert acts["actions"][0]["action_id"] == "A001" and acts["briefs"]
    brief = client.get(f"{base}/briefs/A001").json()["markdown"]
    assert brief.startswith("# A001:")
    assert client.get(f"{base}/briefs/../x").status_code == 404
    started = client.post(
        f"{base}/drafts", json={"action_ids": ["A001"], "backend": "pack"}, headers=auth
    )
    assert started.status_code == 200, started.text
    run_id = started.json()["started"][0]["run"]
    assert run_id
    for _ in range(100):
        drafts = client.get(f"{base}/drafts").json()["drafts"]
        if drafts[0]["status"] in ("finished", "failed", "refused"):
            break
        time.sleep(0.1)
    assert drafts[0]["run"] == run_id and drafts[0]["status"] == "finished", drafts
    pack = card_runner.runs.folder(run_id)
    assert "GEO brief A001" in (pack / "ledger.json").read_text(encoding="utf-8")
    monkeypatch.setattr("src.modules.geo.build.full_build", lambda *a, **k: (result, book))
    assert client.post(f"{base}/build", json={}, headers=auth).status_code == 200
    for _ in range(50):
        if client.get(f"{base}/build").json()["state"] != "running":
            break
        time.sleep(0.05)
    assert client.get(f"{base}/build").json()["state"] == "done"
    media = base64.b64encode(
        b"Outlet,Website Address,Mentioned?\nReuters,reuters.com,Yes\n"
    ).decode()
    assert client.post(
        f"{base}/media", json={"file_name": "m.csv", "content_base64": media}, headers=auth
    ).json() == {
        "outlets": 1,
        "mentioning": 1,
    }
    assert geo_store(world.store).media(pid)[0].domain == "reuters.com"
    cap = client.get(f"{base}/capture").json()
    assert "switched off" in cap["estimate"]["refused"] and cap["status"]["state"] == "idle"
    assert client.post(f"{base}/capture", json={}, headers=auth).status_code == 409


def test_capture_through_bright_data(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert (
        address_refusal("https://api.brightdata.com") is None
        and address_refusal("http://127.0.0.1:9") is None
    )
    assert address_refusal("https://evil.example.com") is not None
    for key, value in {
        "CP_GEO_CAPTURE_ENABLED": "true",
        "BRIGHTDATA_API_TOKEN": "t",
        "CP_GEO_CAPTURE_MONTHLY_CAP_USD": "1",
        "CP_GEO_CAPTURE_RUN_CAP_USD": "0.05",
        "CP_BRIGHTDATA_DATASET_CHATGPT": "gd_chatgpt",
        "CP_BRIGHTDATA_API_BASE": "http://127.0.0.1:9",
        "CP_GEO_CAPTURE_RUNS": "2",
        "CP_GEO_CAPTURE_INTERVAL_MS": "0",
    }.items():
        monkeypatch.setenv(key, value)
    get_settings.cache_clear()
    try:
        est = estimate(["a", "b"], ["ChatGPT Search", "Copilot"])
        assert "no Bright Data dataset is set for Copilot" in est.refused
        big = estimate([str(i) for i in range(10)], ["ChatGPT Search"])
        assert "above the run cap" in big.refused
        ok = estimate(["a"], ["ChatGPT Search"])
        assert ok.refused == "" and ok.answers == 2 and ok.worst_case_usd == 0.02
        asked: list[dict[str, Any]] = []

        def handle(request: httpx.Request) -> httpx.Response:
            asked.append(
                {
                    "url": str(request.url),
                    "body": json.loads(request.content),
                    "auth": request.headers["authorization"],
                }
            )
            return httpx.Response(
                200,
                json=[
                    {
                        "answer_text": "Example Life and Rival offer term cover.",
                        "citations": [
                            {"url": "https://www.example.com/term?utm_source=chatgpt"},
                            "https://rival.com/t",
                        ],
                    }
                ],
            )

        budget = GeoBudget(tmp_path, monthly_usd=1.0, job_usd=1.0, project_id="p1")
        imported = run_capture(
            "p1",
            [("term life", "Term")],
            ["ChatGPT Search"],
            country="hk",
            raw_folder=tmp_path / "raw",
            budget=budget,
            client=httpx.Client(transport=httpx.MockTransport(handle)),
        )
        assert len(asked) == 2 and asked[0]["body"] == [
            {"url": "https://chatgpt.com/", "prompt": "term life", "country": "HK"}
        ]
        assert "dataset_id=gd_chatgpt" in asked[0]["url"] and asked[0]["auth"] == "Bearer t"
        row = imported.rows[0]
        assert row.method == "captured_ui" and row.runs == 2 and row.overlap_pct == 100.0
        assert row.citations[0][0].url == "https://www.example.com/term"
        assert len(list((tmp_path / "raw").iterdir())) == 2 and budget.spent == 2
        analysis = analyse(imported, _setup())
        assert analysis.rows[0].state == "cited_and_mentioned" and analysis.rows[
            0
        ].competitors_mentioned == ["Rival"]
        tight = GeoBudget(
            tmp_path, monthly_usd=0.02, job_usd=1.0, project_id="p1"
        )  # 2 cents already spent
        with pytest.raises(GeoPaidError, match="only 0.00 USD are left"):
            tight.reserve("capture", 1)
        assert (
            answer_of({"response": "x", "sources": [{"link": "https://a.com/x"}]})[1][0].domain
            == "a.com"
        )
    finally:
        get_settings.cache_clear()


def test_geo_brief_tool(world: World) -> None:
    from src.modules.analyst.playground import Playground
    from src.modules.analyst.tools import run_tool

    pid = world.project_id
    play = Playground(world.store, world.access, [pid])
    text, is_error = run_tool(play, "get_geo_brief", {"action": "A001"})
    assert is_error and "no prompt-tracker report" in text
    save_setup(
        world.store,
        GeoSetup(
            project_id=pid,
            brand_names=["Example Life"],
            owned_domains=["example.com"],
            competitors=[Competitor(name="Rival", domains=["rival.com"])],
        ),
    )
    analysis, _ = import_tracker(world.store, pid, "t.csv", _csv())
    full_build(
        world.store,
        None,
        pid,
        analysis.imported.import_id,
        reader=None,
        fetch_text=lambda u: (404, ""),
        fetch_status=lambda u: (200, u),
    )
    text, is_error = run_tool(play, "get_geo_brief", {"action": "A001"})
    assert not is_error and json.loads(text)["data"]["brief"].startswith("# A001")
