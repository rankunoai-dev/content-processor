"""Query traits: what a good result for a search must do (the raters' cues)."""

from __future__ import annotations

from src.modules.research.intent import traits_of


def test_traits_of_common_searches() -> None:
    assert traits_of("what is term life insurance").labels() == ["know simple", "YMYL"]
    assert traits_of("life insurance near me").labels() == ["local", "YMYL"]
    assert traits_of("best mortgage rates 2026").labels() == ["current", "YMYL"]
    assert traits_of("stock market news today").freshness == "breaking"
    assert traits_of("procurement software").labels() == []
    assert traits_of("how to tie a tie").labels() == []
    assert not traits_of("office 365 new york").local
