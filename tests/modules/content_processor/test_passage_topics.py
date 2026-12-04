"""Topics of matching passages: a fitting heading first, written only when none fits."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from src.modules.content_processor.analysis.passage_topics import (
    TopicCache,
    fits,
    label_passages,
)
from src.modules.content_processor.analysis.semantic import (
    PassageMatch,
    SemanticPage,
    SemanticPair,
)

ELIGIBLE = "The Galleri test is only available to members who are 50 years of age or older."
OFFERED = "Members aged 50 or older can take the Galleri cancer test at a discount."


def page(url: str, title: str, text: str, headings: tuple[str, ...] = ()) -> SemanticPage:
    return SemanticPage(
        url=url,
        website="Acme",
        title=title,
        h1=title,
        section="",
        page_type="article",
        published="",
        robots_meta="",
        canonical_self=None,
        paragraphs=[text],
        captured_words=len(text.split()),
        placeholder=False,
        headings={text: headings},
    )


def pair(a: SemanticPage, b: SemanticPage) -> SemanticPair:
    match = PassageMatch(a.paragraphs[0], b.paragraphs[0], 0.9, "reworded (same meaning)")
    return SemanticPair(
        a.url, b.url, 0.9, 0.2, None, "High", "", passages=[match], passages_total=1
    )


class FakeChat:
    model = "fake"

    def __init__(self, *answers: str | None) -> None:
        self.answers = list(answers)
        self.asked: list[str] = []

    def ask_json(self, system: str, user: str) -> dict[str, Any] | None:
        self.asked.append(user)
        answer = self.answers.pop(0) if self.answers else None
        return None if answer is None else {"topic": answer}


def test_a_heading_is_used_only_when_it_is_about_the_passage():
    a = page("a", "Acme news", ELIGIBLE, ("Insights & Tools",))
    b = page("b", "Acme news", OFFERED, ("Galleri cancer test", "Learn more"))
    found = pair(a, b)
    report = label_passages([found], [a, b], FakeChat("Galleri test for members over 50"), None, 9)
    m = found.passages[0]
    assert (m.topic_a, m.topic_b) == ("Galleri test for members over 50", "Galleri cancer test")
    assert (m.topic_a_from, m.topic_b_from) == ("written", "heading")
    assert m.topic == "Galleri test for members over 50"
    assert report.passages == 1


def test_a_written_topic_must_be_in_the_passage_not_only_in_the_page_title():
    a = page("a", "Fund product launch", ELIGIBLE)
    b = page("b", "Fund product launch", OFFERED)
    found = pair(a, b)
    label_passages([found], [a, b], FakeChat("Fund product launch", "Galleri"), None, 2)
    m = found.passages[0]
    assert "launch" not in f"{m.topic} {m.topic_a} {m.topic_b}".lower()
    assert "galleri" in m.topic.lower(), "falls back to the words both passages share"


def test_written_topics_are_kept_for_the_next_build_and_capped(tmp_path: Path):
    a, b = page("a", "News one", ELIGIBLE), page("b", "News two", OFFERED)
    cache = TopicCache(tmp_path / "semantic.sqlite")
    first = FakeChat("Galleri test age limit", "Galleri test age limit", "Galleri cancer test")
    label_passages([pair(a, b)], [a, b], first, cache, 10)
    second = FakeChat()
    found = pair(a, b)
    report = label_passages([found], [a, b], second, cache, 10)
    assert second.asked == [] and report.reused == 3
    assert found.passages[0].topic == "Galleri test age limit"
    capped = label_passages([pair(a, b)], [a, b], FakeChat("x"), None, 1)
    assert capped.written == 1 and capped.over_cap > 0
    cache.close()


def test_a_reviewed_topic_wins_over_headings_and_the_model(tmp_path: Path):
    a = page("a", "News one", ELIGIBLE, ("Galleri test members",))
    b = page("b", "News two", OFFERED)
    cache = TopicCache(tmp_path / "semantic.sqlite")
    cache.review("Who can get the Galleri test", ELIGIBLE)
    cache.review("Galleri test age limit", ELIGIBLE, OFFERED)
    found = pair(a, b)
    label_passages([found], [a, b], FakeChat("Galleri cancer test"), cache, 9)
    cache.close()
    m = found.passages[0]
    assert (m.topic, m.topic_a) == ("Galleri test age limit", "Who can get the Galleri test")
    assert (m.topic_a_from, m.topic_b_from) == ("reviewed", "written")


def test_without_a_model_every_passage_still_has_topics():
    a, b = page("a", "News one", ELIGIBLE), page("b", "News two", OFFERED)
    for chat in (None, FakeChat()):  # off, and not answering
        found = pair(a, b)
        label_passages([found], [a, b], chat, None, 100)
        m = found.passages[0]
        assert m.topic and m.topic_a and m.topic_b and m.topic_a_from == "shared words"


def test_fits_ignores_endings_and_reads_scripts_without_spaces():
    assert fits("Electronic communication", "You consent to electronic communications.")
    assert not fits("Insights & Tools", "Acme is not affiliated with the university.")
    assert fits("人壽保險索償", "如何提交人壽保險的索償申請")
    assert not fits("退休計劃", "如何提交人壽保險的索償申請")
