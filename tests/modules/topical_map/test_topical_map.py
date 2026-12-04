"""The topical map: exports, grouping, decisions, a full build and the routes."""

from __future__ import annotations

import base64
import json
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import openpyxl  # type: ignore[import-untyped]
import pytest
from fastapi.testclient import TestClient

from src.modules.analyst.policy import Budget, SpendLog
from src.modules.content_processor.projects.runner import ScrapeRunner
from src.modules.content_processor.projects.security import TokenSigner
from src.modules.content_processor.webapi.app import create_app
from src.modules.research.service import ResearchSettings
from src.modules.topical_map.claude import ClaudeError, JsonClaude
from src.modules.topical_map.importers import ExportError, read_export
from src.modules.topical_map.learn import Learner, group_key, text_vectors
from src.modules.topical_map.models import ClientPage, Keyword, ThemeDef, ThemeList, TopicalSetup
from src.modules.topical_map.organise import Group, PageGroup, group_keywords
from src.modules.topical_map.plan import plan_pages, reachable
from src.modules.topical_map.service import build_map, topical_store
from tests.modules.analyst.conftest import World
from tests.modules.analyst.conftest import world as world  # noqa: F401 - the fixture
from tests.modules.geo.test_geo import WRITE

NOW = datetime(2026, 12, 3, tzinfo=UTC)


def test_exports_are_recognised_by_their_columns() -> None:
    ads = (
        b"Search terms report\nAll time\nSearch term,Match type,Clicks,Cost,Conversions\n"
        b"probate lawyer,Exact,3,12.50,1\nTotal: account,,3,12.50,1\n"
    )
    found = read_export("ads.csv", ads, now=NOW)
    assert found.kind == "ads_terms" and found.skipped == 1
    assert [(r.keyword, r.cost, r.clicks) for r in found.rows] == [("probate lawyer", 12.5, 3)]
    ahrefs = (
        "Keyword\tVolume\tKD\tCPC\tCurrent position\tCurrent URL\n"
        "garage door\t22000\t\t1.20\t4\thttps://www.rival.com/doors\n"
    ).encode("utf-16")
    found = read_export("ahrefs.csv", ahrefs, now=NOW)
    row = found.rows[0]
    assert found.kind == "positions" and found.website == "rival.com"
    assert row.volume == 22000 and row.position == 4
    assert row.difficulty is None  # blank is unknown, never 0
    with pytest.raises(ExportError, match="no keyword column"):
        read_export("x.csv", b"a,b\n1,2\n", now=NOW)


def test_variants_are_one_search_and_brands_are_marked() -> None:
    assert group_key("software for RFPs") == group_key("rfp software")
    words = [
        Keyword("transfer on death deed", volume=14800),
        Keyword("transfer on death deeds", volume=14800),
        Keyword("couap", volume=90),
        Keyword("gep login", volume=50),
        Keyword("printer repair near me"),
    ]
    groups = group_keywords(words, ["gep"], ["coupa"])
    assert groups[0].demand == 14800 and len(groups[0].members) == 2
    assert [w.brand for w in words] == ["", "", "competitor", "client", ""]
    assert words[4].near_me and groups[-1].demand is None


def test_the_learner_places_the_rest_and_flags_disagreement() -> None:
    texts = [f"{a} {b}" for a in ("invoice", "payment") for b in ("tool", "app", "help", "cost")]
    texts += [f"{a} {b}" for a in ("ocean", "freight") for b in ("tool", "app", "help", "cost")]
    labels: list[str | None] = ["t1"] * 8 + ["t2"] * 8
    labels[0], labels[9] = None, None  # unlabelled
    labels[15] = "t1"  # wrong
    guesses = Learner(text_vectors(texts, None), labels).guesses()
    assert guesses[0][0] == "t1" and guesses[9][0] == "t2"
    assert guesses[15][0] == "t2"  # judged without its own label


def _page(name: str, volume: int, theme: str = "t1", **kw: Any) -> PageGroup:
    word = Keyword(name.casefold(), volume=volume, **kw)
    group = Group(key=group_key(name), head=word, members=[word])
    return PageGroup(
        name=name, page_type="Product page", fit="High", theme_id=theme, groups=[group]
    )


def test_one_address_serves_one_page_and_hard_searches_count_nothing() -> None:
    def known(path: str, **kw: Any) -> ClientPage:
        return ClientPage(url=f"https://gep.com{path}", key=f"gep.com{path}", read=True, **kw)

    pages = {
        p.key: p
        for p in (
            known("/rfp-software", h1="RFP software"),
            known("/old-rfp", canonical_key="gep.com/rfp-software"),
            known("/tag/rfp-software", h1="RFP software", listing=True),
            known("/hidden/tail-spend", h1="Tail spend", problem="noindex"),
        )
    }
    found = plan_pages(
        [
            # ranks through an address that points to the real page
            _page(
                "RFP software",
                1000,
                difficulty=20,
                positions={"gep.com": (8, "https://gep.com/old-rfp")},
            ),
            _page("RFP software tools", 500, difficulty=20),
            _page("Tail spend", 100, difficulty=20),
            _page("Supply chain", 500_000, difficulty=62),
        ],
        ThemeList(themes=[ThemeDef(theme_id="t1", name="Sourcing")]),
        pages,
        ["gep.com"],
        {"coupa.com": "Coupa"},
        None,
        list_cut=True,
    )
    by_name = {p.name: p for p in found}
    assert by_name["RFP software"].url == "https://gep.com/rfp-software"
    assert by_name["RFP software"].action == "Improve"
    assert by_name["RFP software tools"].action == "Build"
    assert by_name["Tail spend"].action == "Fix"
    broad = by_name["Supply chain"]
    assert broad.demand == 500_000 and broad.extra_visits == 0
    assert found[0].name == "RFP software"
    top = found[0]
    f = top.factors
    again = f["Extra visits"] * f["Business fit"] * f["Closeness to buying"] / f["Effort"]
    assert top.priority == pytest.approx(again, abs=0.2)
    assert reachable(None, None, seen=False) is None and reachable(70, 12, seen=True) == 9


class FakeClaude:
    """Answers the four kinds of question from the prompt itself."""

    def __init__(self, *, stop: str = "end_turn") -> None:
        self.beta = SimpleNamespace(messages=SimpleNamespace(stream=self._stream))
        self.stop = stop
        self.prompts: list[dict[str, Any]] = []

    def _answer(self, params: dict[str, Any]) -> dict[str, Any]:
        text = params["messages"][0]["content"]
        schema = params["output_config"]["format"]["schema"]
        wanted = schema["required"][0]
        if wanted == "themes":
            theme = {"name": "Managed print", "description": "Printing services", "fit": "High"}
            return {"themes": [{**theme, "suite": "Print"}]}
        fields = schema["properties"][wanted]["items"]["required"]
        if fields == ["n", "s"]:  # website pages into sub-themes
            rows = text.split("address'>")[1].split("</")[0].strip().splitlines()
            return {"pages": [{"n": i, "s": 1} for i in range(len(rows))]}
        if "buyer" in fields:
            why = {"buyer": "Office manager", "value": "Buys print", "focus": ["Show prices"]}
            return {"pages": [{"n": 0, "h1": "Managed print services", **why}]}
        block = text.split("<keywords>" if wanted == "labels" else "volume'>")[1].split("</")[0]
        rows = [r for r in block.strip().splitlines() if r]
        if wanted == "labels":
            return {
                "labels": [{"n": i, "t": int("game" not in r), "r": 1} for i, r in enumerate(rows)]
            }
        page = {"name": "Managed print services", "type": "Service page", "fit": "High"}
        page["sub"] = "Print services"
        return {"pages": [{**page, "keywords": list(range(len(rows)))}]}

    def _stream(self, **params: Any) -> Any:
        self.prompts.append(params)
        usage = SimpleNamespace(input_tokens=100, output_tokens=50)
        message = SimpleNamespace(
            usage=usage,
            model=params["model"],
            stop_reason=self.stop,
            content=[SimpleNamespace(type="text", text=json.dumps(self._answer(params)))],
        )

        class _Open:
            def __enter__(self) -> Any:
                return SimpleNamespace(get_final_message=lambda: message)

            def __exit__(self, *_: object) -> None:
                return None

        return _Open()


def _claude(root: Path, client: FakeClaude, cap: float = 2.0) -> JsonClaude:
    spend = SpendLog(root / "analyst")
    budget = Budget(spend, enabled=True, run_cap=cap, daily_cap=10, monthly_cap=10)
    return JsonClaude(
        budget, spend, "run", settings=SimpleNamespace(), client_for=lambda _route: client
    )


def test_claude_stays_inside_its_budget(tmp_path: Path) -> None:
    schema = {"required": ["themes"]}
    claude = _claude(tmp_path, FakeClaude())
    assert claude.ask("claude-haiku-5-5", "s", "p", schema)["themes"]
    assert claude.budget.spent > 0 and len(claude.spend.entries()) == 1
    poor = FakeClaude()
    with pytest.raises(ClaudeError, match="cannot pay"):
        _claude(tmp_path, poor, cap=0.0001).ask("claude-opus-5-5", "s", "p", schema)
    assert poor.prompts == []  # refused before anything was sent
    with pytest.raises(ClaudeError, match="declined"):
        _claude(tmp_path, FakeClaude(stop="refusal")).ask("claude-opus-5-5", "s", "p", schema)


def _semrush(request: httpx.Request) -> httpx.Response:
    query = dict(request.url.params)
    if query["type"] == "domain_organic":
        head = "Keyword;Position;Search Volume;CPC;Url;Keyword Difficulty;Intents"
        site = query["domain"]
        return httpx.Response(
            200,
            text=f"{head}\nmanaged print services;5;900;2.0;https://{site}/print;30;0\n"
            f"print game;9;400;0;https://{site}/game;10;1\n",
        )
    return httpx.Response(200, text="ERROR 50 :: NOTHING FOUND")


def _settings(**kw: Any) -> ResearchSettings:
    return ResearchSettings(
        enabled=True, api_key="k", monthly_units=20_000, min_interval_ms=0, **kw
    )


def test_a_full_build_writes_a_consistent_workbook(world: World) -> None:  # noqa: F811
    store = topical_store(world.store)
    store.save_setup(TopicalSetup(project_id=world.project_id, brand_terms=["acme"]))
    client = FakeClaude()
    options: dict[str, Any] = {
        "research": _settings(),
        "http": lambda: httpx.Client(transport=httpx.MockTransport(_semrush)),
        "sitemap": None,
        "embed": lambda _texts: None,
    }
    found, path = build_map(
        world.store,
        world.access,
        world.project_id,
        claude=_claude(Path(str(world.store.root)), client),
        **options,
    )
    assert [p.name for p in found.pages] == ["Managed print services"]
    words = {k.keyword: k for k in store.keywords(world.project_id, found.map_id)}
    assert words["print game"].excluded == "Another subject or meaning"
    assert words["managed print services"].difficulty == 30
    assert found.stats["semrush_units"] > 0
    book = openpyxl.load_workbook(path, read_only=True)
    assert book.sheetnames[:2] == ["Summary", "Theme structure"]
    plan = list(book["Page plan"].iter_rows(values_only=True))
    tree = list(book["Theme structure"].iter_rows(values_only=True))
    assert str(plan[0][0]).startswith("What to review") and str(plan[1][0]).startswith("Why")
    demand, name = plan[2].index("Monthly searches"), "Monthly searches"
    total = sum(r[demand] for r in plan[3:])
    assert [r[tree[2].index(name)] for r in tree[3:]] == [total] * 3  # L0, L1 and L2 agree
    assert tree[3][1] == "Print" and tree[5][3] == "Print services"
    assert found.pages[0].buyer == "Office manager"
    book.close()
    # the same data again keeps every decision and asks Claude nothing
    quiet = FakeClaude()
    same, _ = build_map(
        world.store,
        world.access,
        world.project_id,
        claude=_claude(Path(str(world.store.root)), quiet),
        **options,
    )
    assert quiet.prompts == [] and [p.name for p in same.pages] == [p.name for p in found.pages]
    # a rebuild uses the saved Semrush lists; without Claude the map is still built
    store.save_setup(
        TopicalSetup(project_id=world.project_id, brand_terms=["acme"], use_claude=False)
    )
    again, _ = build_map(world.store, world.access, world.project_id, **options)
    assert again.stats["semrush_units"] == 0 and again.pages
    assert any(s.key == "claude" and s.state == "refused" for s in again.sources)


def test_routes_need_the_unlock_token(world: World, tmp_path: Path) -> None:  # noqa: F811
    signer = TokenSigner(b"s" * 32)
    exports = tmp_path / "exports"
    exports.mkdir()
    runner = ScrapeRunner(world.store)
    app = create_app(exports, projects=(world.store, runner, signer), knowledge=world.access)
    http = TestClient(app, base_url="http://127.0.0.1")
    base = f"/api/projects/{world.project_id}/topical"
    state = http.get(f"{base}/state").json()
    assert {s["key"] for s in state["sources"]} >= {"semrush", "gsc", "ads", "claude"}
    assert http.get(f"{base}/map").status_code == 404
    body = {
        "file_name": "k.csv",
        "content_base64": base64.b64encode(b"Keyword,Volume\nprint,10\n").decode(),
    }
    assert http.post(f"{base}/upload", json=body, headers=WRITE).status_code == 401
    token, _expires = signer.issue(world.project_id)
    headers = {**WRITE, "X-Project-Token": token}
    sent = http.post(f"{base}/upload", json=body, headers=headers)
    assert sent.status_code == 200 and sent.json()["keywords"] == 1
    themes = {"themes": [{"theme_id": "t1", "name": "Print"}]}
    assert http.post(f"{base}/themes", json=themes, headers=headers).json()["approved"] is True
    doubled = {"themes": [*themes["themes"], *themes["themes"]]}
    assert http.post(f"{base}/themes", json=doubled, headers=headers).status_code == 422
    removed = {"upload_id": sent.json()["upload_id"]}
    assert http.post(f"{base}/remove", json=removed, headers=headers).status_code == 200
    assert http.get(f"{base}/state").json()["uploads"] == []


def test_uploads_and_unread_pages_feed_the_map_without_any_api(world: World) -> None:  # noqa: F811
    store = topical_store(world.store)
    pid = world.project_id
    store.save_setup(TopicalSetup(project_id=pid, use_claude=False, max_semrush_units=0))
    files = {
        "ads.csv": b"Search term,Clicks,Cost,Conversions\ninkjet refill service,9,40,2\n",
        "gsc.csv": b"Query,Landing Page,Clicks,Impressions,Position\n"
        b"inkjet refill service,https://www.example.com/inkjet-refill-service,5,900,7.2\n",
        "list.csv": b"Keyword,Volume,KD\ninkjet refill service,700,22\nlaser toner price,300,\n",
    }
    for minute, (name, data) in enumerate(files.items()):
        store.add_upload(pid, read_export(name, data, now=NOW.replace(minute=minute)))
    assert store.save_urls(pid, ["https://www.example.com/laser-toner-price", "junk"]) == 1
    found, path = build_map(
        world.store,
        world.access,
        pid,
        research=ResearchSettings(),
        sitemap=lambda _domain: ["https://www.example.com/inkjet-refill-service"],
        embed=lambda _texts: None,
    )
    word = next(k for k in store.keywords(pid, found.map_id) if k.keyword.startswith("inkjet"))
    assert (word.volume, word.difficulty, word.ads_cost) == (700, 22, 40)
    assert word.gsc_impressions == 900 and len(word.sources) == 3
    page = next(p for p in found.pages if "inkjet refill service" in p.primary_keyword)
    assert page.url.endswith("/inkjet-refill-service") and not page.url_read
    assert page.client_position == 7 and any("not been scraped" in n for n in page.notes)
    book = openpyxl.load_workbook(path, read_only=True)
    assert "Paid to organic" in book.sheetnames and "Competitors ahead" not in book.sheetnames
    book.close()


def test_a_background_build_reports_how_it_ended(world: World) -> None:  # noqa: F811
    from src.modules.topical_map import service

    store = topical_store(world.store)
    pid = world.project_id
    store.save_setup(TopicalSetup(project_id=pid, use_claude=False, max_semrush_units=0))
    assert service.start_build(world.store, world.access, pid).state == "running"
    service._RUNNING[pid].join(60)
    ended = store.status(pid)
    assert ended.state == "failed" and "no keywords were found" in ended.message
