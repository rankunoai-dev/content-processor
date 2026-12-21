"""AI answer readiness: eight checks by code, on every page."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from src.modules.analyst.playground import Playground
from src.modules.analyst.tools import TOOLS, ToolError
from src.modules.geo.readiness import CHECKS, PageFacts, check_page
from tests.modules.analyst.conftest import World
from tests.modules.analyst.conftest import world as world  # noqa: F401 - the fixture

NOW = datetime(2026, 12, 4, tzinfo=UTC)


def test_a_quotable_page_passes_and_a_vague_one_fails() -> None:
    good = PageFacts(
        url="https://gep.com/spend-analysis",
        h1="Spend analysis software",
        text="Spend analysis software is a tool that shows what a company buys and from whom. "
        "GEP customers cut 12% of cost in 90 days across $4 billion of spend. "
        + "More text. "
        * 60,
        words=200,
        headings=["What is spend analysis?", "How it works"],
        schema_types=["BreadcrumbList", "SoftwareApplication"],
        updated=datetime(2026, 6, 1, tzinfo=UTC),
    )
    found = check_page(good, ["GEP"], NOW)
    assert all(found.passed.values()) and found.score == 5.0
    assert found.opening.startswith("Spend analysis software is")
    vague = PageFacts(
        url="https://gep.com/x",
        h1="Spend analysis",
        text="Welcome! Discover more in 2025. " * 40,
        words=200,
        headings=["Overview"],
        schema_types=["BreadcrumbList"],
        robots_meta="index, max-snippet:0",
    )
    assert check_page(vague, ["GEP"], NOW).score == 0.0
    # a live read cannot say when the page changed: the check is left out, not failed
    live = check_page(PageFacts(url="u", text="x", updated_known=False), ["GEP"], NOW)
    assert live.passed["Fresh"] is None and set(live.passed) == set(CHECKS)


def test_the_tool_scores_the_whole_website(world: World) -> None:  # noqa: F811
    play = Playground(world.store, world.access, [world.project_id])
    tool = TOOLS["get_answer_readiness"]
    site = play.websites()[0].key
    try:
        out = tool.handler(play, tool.input_model(website=site))
    except ToolError as exc:
        assert "no page" in str(exc)
        return
    assert out["pages_scored"] >= out["pages_matching"] >= len(out["pages"])
    with pytest.raises(ToolError, match="no check"):
        tool.handler(play, tool.input_model(website=site, failing="Nonsense"))


def test_snippet_allowed_follows_the_robots_meta_tag() -> None:
    def snippet(meta: str) -> bool:
        page = PageFacts(url="u", text="x", robots_meta=meta)
        return check_page(page, ["GEP"], NOW).passed["Snippet allowed"]

    assert snippet("") and snippet("index, follow") and snippet("max-snippet:50")
    assert not snippet("nosnippet") and not snippet("max-snippet: 0") and not snippet("none")
    # a "none" value of another directive does not stop text snippets
    assert snippet("index, follow, max-image-preview:none") and snippet("max-video-preview: none")
    assert not snippet("index, NoSnippet") and not snippet("max-snippet : 0, follow")
