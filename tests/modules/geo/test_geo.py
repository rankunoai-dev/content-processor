"""GEO module step 1: setup form, tracker import, states, competitors, sources, workbook, API."""

from __future__ import annotations

import base64
import csv
import io
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.modules.content_processor.projects.runner import ScrapeRunner
from src.modules.content_processor.projects.security import TokenSigner
from src.modules.content_processor.webapi.app import create_app
from src.modules.geo.analysis import analyse, analyse_row
from src.modules.geo.classify import kind_of, names_found
from src.modules.geo.importer import (
    TrackerImportError,
    detect_mapping,
    normalise_url,
    parse_citations,
    parse_rate,
    read_tracker,
)
from src.modules.geo.models import Competitor, GeoSetup
from src.modules.geo.report import geo_tables
from src.modules.geo.service import draft_setup, import_tracker, save_setup
from tests.modules.analyst.conftest import World
from tests.modules.analyst.conftest import world as world  # noqa: F401 - the fixture

WRITE = {"X-Requested-With": "content-processor"}
HEADER = [
    "Section", "Prompt", "Platform", "Client Brand Cited", "Client Brand Citation rate",
    "Client Brand Mentioned", "Client Brand Mention rate", "Competitor Brand Cited",
    "Competitor Brand Citation rate", "Competitor Brand Mentioned", "Competitor Brand Mention rate",
    "Citations - First Run", "Citations - Second Run", "Citations in Both", "Citation Overlap (%)",
    "Client Brand Mention Snippet - First Run", "Client Brand Mention Snippet - Second Run",
    "Competitor Brand Mention Snippet - First Run", "Competitor Brand Mention Snippet - Second Run",
    "Full Response - First Run", "Full Response - Second Run", "Media Outlet Cited?",
    "Media Outlet", "Note",
]  # fmt: skip


def _cites(*urls: str) -> str:
    return "\n".join(f"{i}. {u.split('/')[2]} - {u}" for i, u in enumerate(urls, start=1))


def _row(
    topic: str,
    prompt: str,
    platform: str,
    c1: list[str],
    c2: list[str],
    a1: str,
    a2: str,
    cited: str = "0 of 2 (0%)",
    named: str = "0 of 2 (0%)",
    overlap: str = "50%",
) -> list[str]:
    return [
        topic, prompt, platform, "No", cited, "No", named, "No", "0 of 2 (0%)", "No",
        "0 of 2 (0%)", _cites(*c1), _cites(*c2), "", overlap, "", "", "", "", a1, a2, "No", "", "",
    ]  # fmt: skip


ROWS = [
    # neither: the rival's own pages win; the rival is named
    _row("Term life", "best term life insurance", "ChatGPT Search",
         ["https://www.rival.com/term?utm_source=openai", "https://www.bowtie.com.hk/term"],
         ["https://www.rival.com/term"], "Rival leads term cover.", "Rival and others."),
    # mentioned, not cited (Chinese alias), steady
    _row("Term life", "term life for families", "Google AI Mode",
         ["https://www.ia.org.hk/en/x"], ["https://www.ia.org.hk/en/x"],
         "保險公司如 示例人壽 提供定期保險。", "示例人壽 is one option.", named="2 of 2 (100%)"),
    # cited, not mentioned, not steady (cited in one run), open slot
    _row("Claims", "how fast are death claims paid", "COPILOT",
         ["https://www.example.com/claims"], ["https://www.reddit.com/r/insurance/x"],
         "Claims are paid quickly.", "It depends.", cited="1 of 2 (50%)", overlap="0%"),
    # cited and mentioned, glued text ("Example LifeRival")
    _row("Claims", "who pays claims fastest", "Google AI Overview",
         ["https://example.com/claims", "https://www.google.com/search?q=x"],
         ["https://www.example.com/claims"], "1. Example LifeRival", "Example Life pays fast.",
         cited="2 of 2 (100%)", named="2 of 2 (100%)"),
]  # fmt: skip


def _csv() -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(HEADER)
    w.writerows(ROWS)
    return buf.getvalue().encode("utf-8")


def _setup(project_id: str = "p1") -> GeoSetup:
    return GeoSetup(
        project_id=project_id,
        brand_names=["Example Life", "示例人壽"],
        owned_domains=["https://www.example.com/"],
        competitors=[Competitor(name="Rival", domains=["rival.com"], aliases=["Rival Insurance"])],
    )


def test_cells_are_read() -> None:
    assert parse_rate("1 of 2 (50%)") == (1, 2) and parse_rate("3/3") == (3, 3)
    assert parse_rate("-") is None
    assert normalise_url("https://WWW.Rival.com/term?utm_source=openai&id=4#top") == (
        "https://www.rival.com/term?id=4"
    )
    cites = parse_citations("1. rival.com - https://rival.com/a\n2. x.com - https://x.com/b).\n")
    assert [(c.domain, c.position) for c in cites] == [("rival.com", 1), ("x.com", 2)]
    mapping, layout = detect_mapping(HEADER)
    assert layout == "prompt tracker (Hong Kong layout)" and mapping["answer_2"] == HEADER[20]


def test_a_tracker_is_imported_and_read_with_the_setup() -> None:
    imported = read_tracker("p1", "tracker.csv", _csv())
    assert len(imported.rows) == 4 and imported.rows[2].platform == "Copilot"
    assert imported.rows[0].citations[0][0].url == "https://www.rival.com/term"
    analysis = analyse(imported, _setup())
    states = {r.prompt: (r.state, r.steady) for r in analysis.rows}
    assert states == {
        "best term life insurance": ("neither", True),
        "term life for families": ("mentioned_not_cited", True),
        "how fast are death claims paid": ("cited_not_mentioned", False),
        "who pays claims fastest": ("cited_and_mentioned", True),
    }
    first = analysis.rows[0]
    assert first.competitors_cited == ["Rival"] and first.competitors_mentioned == ["Rival"]
    assert "tracker shows no competitor" in first.disagreements[0]
    assert "competitors' own pages" in first.first_step
    assert analysis.rows[2].open_slot and analysis.rows[2].client_urls == [
        "https://www.example.com/claims"
    ]
    assert analysis.rows[3].source_kinds.get("search_engine") == 1  # google.com counted, not shown
    assert "google.com" not in analysis.rows[3].top_sources
    assert analysis.counts() == {
        "cited_and_mentioned": 1,
        "cited_not_mentioned": 1,
        "mentioned_not_cited": 1,
        "neither": 1,
    }
    assert [s.domain for s in analysis.suggestions][:2] == ["rival.com", "ia.org.hk"]
    assert analysis.suggestions[0].in_setup and analysis.suggestions[1].kind == "regulator"
    names = [t.name for t in geo_tables(analysis)]
    assert names == [
        "Summary", "By platform", "By topic", "Prompt diagnosis", "Cited sources",
        "Competitors", "Suggested competitors", "Setup used", "How to read",
    ]  # fmt: skip
    only_google = _setup().model_copy(update={"platforms": ["Google AI Mode"]})
    assert len(analyse(imported, only_google).rows) == 1


def test_names_kinds_and_setup_checks() -> None:
    assert names_found("AIA ManulifeSun Life", ["Manulife"]) == ["Manulife"]
    assert names_found("Manulifes", ["Manulife"]) == []
    assert names_found("宏利人壽", ["宏利"]) == ["宏利"]
    assert kind_of("vhis.gov.hk") == "regulator" and kind_of("www.youtube.com") == "community"
    assert kind_of("maps.google.com") == "search_engine" and kind_of("acme.com") == "other"
    bad = _setup().model_copy(
        update={
            "competitors": [
                Competitor(name="Twin", domains=["example.com"], aliases=["Example Life"])
            ]
        }
    )
    assert len(bad.problems()) == 2
    with pytest.raises(ValueError, match="unknown platform"):
        GeoSetup(project_id="p", brand_names=["A"], owned_domains=["a.com"], platforms=["Bard"])


def test_tracker_flags_used_when_there_are_no_answers_or_citations() -> None:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Prompt", "Platform", "Client Brand Citation rate", "Client Brand Mention rate"])
    w.writerow(["q", "chatgpt", "1 of 3", "2 of 3"])
    imported = read_tracker("p1", "t.csv", buf.getvalue().encode())
    row = analyse_row(imported.rows[0], _setup())
    assert (row.runs, row.cited_runs, row.mentioned_runs, row.state) == (
        3,
        1,
        2,
        "cited_and_mentioned",
    )
    assert not row.steady and len(imported.warnings) == 2
    with pytest.raises(TrackerImportError, match="No column found for prompt"):
        read_tracker("p1", "t.csv", b"Question?,Engine?\nq,x\n")
    with pytest.raises(TrackerImportError, match=".xlsx or .csv"):
        read_tracker("p1", "t.pdf", b"%PDF")
    mapped = read_tracker(
        "p1",
        "t.csv",
        b"Question?,Engine?\nq,chatgpt\n",
        mapping={"prompt": "Question?", "platform": "Engine?"},
    )
    assert mapped.layout == "mapped by hand" and mapped.rows[0].platform == "ChatGPT Search"


def test_setup_import_and_workbook_through_the_service_and_the_api(world: World) -> None:
    pid = world.project_id
    draft = draft_setup(world.store, pid)
    assert draft.brand_names == ["Example Life"] and not draft.saved
    assert draft.owned_domains == ["example.com"] and draft.competitors[0].domains == ["rival.com"]
    signer = TokenSigner(b"k" * 32)
    runner = ScrapeRunner(world.store, command=lambda *_a: 0, knowledge=lambda *_a: (True, ""))
    exports = world.root.parent / "exports"
    exports.mkdir()
    client = TestClient(
        create_app(exports, projects=(world.store, runner, signer)), base_url="http://127.0.0.1"
    )
    base = f"/api/projects/{pid}/geo"
    assert client.get(f"{base}/setup").json()["saved"] is False
    assert client.get(base).status_code == 404
    body = {"file_name": "tracker.csv", "content_base64": base64.b64encode(_csv()).decode()}
    assert client.post(f"{base}/import", json=body, headers=WRITE).status_code == 401
    token, _ = signer.issue(pid)
    auth = {**WRITE, "X-Project-Token": token}
    setup = _setup(pid).model_dump(mode="json")
    saved = client.post(f"{base}/setup", json=setup, headers=auth)
    assert saved.status_code == 200, saved.text
    assert saved.json()["saved"] is True
    clash = {**setup, "competitors": [{"name": "Twin", "domains": ["example.com"]}]}
    assert client.post(f"{base}/setup", json=clash, headers=auth).status_code == 422
    done = client.post(f"{base}/import", json=body, headers=auth)
    assert done.status_code == 200, done.text
    summary = done.json()
    assert summary["rows"] == 4 and summary["states"]["Neither cited nor mentioned"] == 1
    assert summary["suggestions"][0]["domain"] == "rival.com"
    assert client.get(base).json()["import_id"] == summary["import_id"]
    book = client.get(f"{base}/workbook")
    assert book.status_code == 200
    with zipfile.ZipFile(io.BytesIO(book.content)) as z:
        assert "Prompt diagnosis" in z.read("xl/workbook.xml").decode()
    assert client.post(f"{base}/rebuild", headers=auth, json={}).status_code == 200
    bad = {"file_name": "x.csv", "content_base64": base64.b64encode(b"a,b\n1,2\n").decode()}
    assert client.post(f"{base}/import", json=bad, headers=auth).status_code == 422


def test_service_import_keeps_the_original(world: World, tmp_path: Path) -> None:
    save_setup(world.store, _setup(world.project_id))
    analysis, path = import_tracker(world.store, world.project_id, "t.csv", _csv())
    assert path.exists() and path.name == "geo.xlsx"
    assert any(p.name.startswith("original-") for p in path.parent.iterdir())
    assert analysis.setup.saved
