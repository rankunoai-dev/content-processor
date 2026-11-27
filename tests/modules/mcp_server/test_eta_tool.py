"""Claude Desktop's ETA: every tool call is timed, `get_eta` estimates a plan, ETA comes first."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.core.eta import DEFAULTS, eta_book
from src.modules.analyst.library import CARDS
from src.modules.mcp_server.catalog import EXTRA_TOOLS, definitions, instructions, parse_scope
from src.modules.mcp_server.eta_tool import COMPOSE_KIND, get_eta, tool_kind
from tests.modules.analyst.conftest import World
from tests.modules.analyst.conftest import world as world  # noqa: F401 - the fixture
from tests.modules.mcp_server.test_mcp_server import _app, _call
from tests.modules.theming.test_theming import themed as themed  # noqa: F401 - the fixture

KNOWN = {d.name for d in definitions()}


def test_get_eta_is_listed_in_every_scope_and_takes_no_project() -> None:
    assert "get_eta" in EXTRA_TOOLS
    for scope in (None, parse_scope("themes"), parse_scope("gaps,research")):
        found = next(d for d in definitions(scope) if d.name == "get_eta")
        assert "project_id" not in found.input_schema["properties"]  # type: ignore[operator]
        assert found.module is None and not found.writes


def test_the_instructions_put_the_eta_line_first_and_keep_the_safety_rules() -> None:
    for scope in (None, parse_scope("themes")):
        text = instructions(scope)
        assert "call get_eta" in text
        assert "The very first line of\n  your reply must be the line it returns" in text
        assert '"ETA: about 30 seconds (4 lookups)"' in text
        assert "takes longer than its estimate, say so" in text
        # the existing rules are untouched
        assert "Confidential projects are not shown to you at all" in text
        assert "check_deliverable" in text and "Evidence only" in text


def test_get_eta_sums_planned_calls_and_adds_writing_the_answer(tmp_path: Path) -> None:
    book = eta_book(tmp_path)
    book.record(tool_kind("search_knowledge"), 4.0)
    answer, is_error = get_eta(
        book, {"tools": ["search_knowledge", "search_knowledge", "get_theme_map"]}, KNOWN
    )
    assert not is_error
    # two measured searches, one theme map borrowing the measured tool rate, and the writing
    expected = 4.0 + 4.0 + 4.0 + DEFAULTS[COMPOSE_KIND]
    assert answer["seconds"] == round(expected)
    assert answer["line"] == f"ETA: {answer['label']} (3 lookups)"
    assert answer["label"] == "about 30 seconds"
    assert [s["step"] for s in answer["steps"]][-1] == "writing the answer"
    assert answer["basis"] == "mixed"


def test_get_eta_for_a_card_or_a_job_kind(tmp_path: Path) -> None:
    book = eta_book(tmp_path)
    card = CARDS[0]
    answer, is_error = get_eta(book, {"card_id": card.id}, KNOWN)
    planned = [
        *(s.tool for s in card.prefetch),
        *card.required_tools,
        *card.optional_tools,
    ]
    assert not is_error and answer["line"].endswith(f"({len(planned)} lookups)")
    job, is_error = get_eta(book, {"kind": "theme_map", "units": 3}, KNOWN)
    assert not is_error and job["seconds"] == round(DEFAULTS["theme_map"] * 3)
    assert job["line"] == "ETA: about 1 minute" and job["steps"][0]["unit"] == "websites"


@pytest.mark.parametrize(
    ("arguments", "says"),
    [
        ({}, "give the tools"),
        ({"tools": ["start_scrape"]}, "unknown tool(s): start_scrape"),
        ({"card_id": "no-such-card"}, "unknown card"),
        ({"tools": "search_knowledge"}, "invalid input"),
        ({"surprise": 1}, "invalid input"),
    ],
)
def test_get_eta_answers_mistakes(tmp_path: Path, arguments: dict[str, object], says: str) -> None:
    answer, is_error = get_eta(eta_book(tmp_path), arguments, KNOWN)
    assert is_error and says in answer["error"]


def test_the_bridge_times_every_successful_call(themed: World, tmp_path: Path) -> None:
    client = TestClient(_app(themed, tmp_path), base_url="http://127.0.0.1")
    book = eta_book(themed.store.root)
    assert book.samples(tool_kind("get_theme_map")) == []
    _, is_error = _call(client, "get_theme_map", project_id=themed.project_id)
    assert not is_error
    assert len(book.samples(tool_kind("get_theme_map"))) == 1
    _call(client, "list_projects")
    assert len(book.samples(tool_kind("list_projects"))) == 1
    # a failed call and get_eta itself are not measurements
    _call(client, "get_theme_map", project_id="nope")
    assert len(book.samples(tool_kind("get_theme_map"))) == 1
    answer, is_error = _call(client, "get_eta", tools=["get_theme_map", "list_projects"])
    assert not is_error and answer["line"].startswith("ETA: ")
    assert answer["basis"] == "mixed" and len(answer["steps"]) == 3
    assert book.samples(tool_kind("get_eta")) == []
