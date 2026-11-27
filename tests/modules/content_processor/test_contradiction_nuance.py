"""Contradictions with nuance: dated updates, revised figures, page dates, hedges, units."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from src.modules.content_processor.analysis.topics import (
    dates_in,
    facts_from_records,
    facts_in_sentence,
    find_topics,
    per_units,
    topic_rows,
)
from tests.modules.content_processor.test_project_reports import page

H = "https://www.example.com"


def test_full_dates_and_counts_are_read() -> None:
    assert sorted(dates_in("On 26 Nov 2025, Nov 28, 2025, 2025-11-30, 12/01/2025, March 2026")) == [
        "2025-11-26",
        "2025-11-28",
        "2025-11-30",
        "2025-12-01",
        "2026-03",
    ]
    assert dates_in("on Nov 26 and 3 May") == frozenset({"--11-26", "--05-03"})
    assert dates_in("You may 5 times") == frozenset()  # 'may' the verb is never a date
    assert (
        facts_in_sentence("On 26 Nov 2025 people affected were 26 on the road.")["quantity"].key
        == "26 people"
    )
    assert (
        facts_in_sentence("We serve 1,200 clients in 12 countries since 1862.")["quantity"].key
        == "12 countries; 1200 customers"
    )
    assert "quantity" not in facts_in_sentence("Plans for 2025 people.")  # a year, not a count
    assert per_units("$20 per month, or $200 a year in total") == frozenset(
        {"per month", "per year", "in total"}
    )


def test_a_dated_update_in_the_same_year_is_time_bound_not_a_contradiction() -> None:
    records = [
        page(
            f"{H}/blog/xyz-road-accident",
            ["XYZ road accident"],
            "On 26 Nov 2025 people affected were 26 on xyz road accident.",
        ),
        page(
            f"{H}/updates/xyz-road-accident-report",
            ["XYZ road accident report"],
            "Later report on 28 Nov 2025 reported 36 people affected on xyz road accident.",
        ),
    ]
    result = find_topics(facts_from_records(records))
    assert not result.on("contradiction")
    [topic] = result.on("time_bound")
    assert "different date" in topic.time_bound
    assert topic.audit_note.startswith(
        "Chronological update: 26 Nov 2025 (people affected were 26) → 28 Nov 2025 (36 people)."
    )
    assert "later report" in topic.audit_note
    row = topic_rows([topic])[0]
    assert row["Dates in text A"] in ("26 Nov 2025", "28 Nov 2025")
    assert row["Recommended action"].startswith("Keep the latest figure")


def test_a_revised_figure_is_an_update() -> None:
    records = [
        page(
            f"{H}/a",
            ["Storm damage"],
            "Initial reports said 120 households lost power in the storm.",
        ),
        page(
            f"{H}/b",
            ["Storm damage"],
            "Revised reports said 180 households lost power in the storm.",
        ),
    ]
    [topic] = find_topics(facts_from_records(records)).on("time_bound")
    assert "updated figure" in topic.time_bound


def test_audit_notes_explain_page_dates_hedges_and_units() -> None:
    old = page(f"{H}/old", ["Advisors"], "We work with nearly 30 advisors across the region.")
    new = page(f"{H}/new", ["Advisors"], "We work with 26 advisors across the region.")
    old = old.model_copy(update={"page_modified_at": datetime(2025, 1, 12, tzinfo=UTC)})
    new = new.model_copy(update={"page_published_at": datetime(2026, 3, 3, tzinfo=UTC)})
    [topic] = find_topics(facts_from_records([old, new])).on("contradiction")
    note = topic.audit_note
    assert "approximate ('nearly')" in note and "rounding" in note
    assert "published 2026-03-03" in note and "updated 2025-01-12" in note and "stale" in note
    row = topic_rows([topic])[0]
    assert {row["Page date A"], row["Page date B"]} == {
        "updated 2025-01-12",
        "published 2026-03-03",
    }

    monthly = page(f"{H}/m", ["Fees"], "The service fee is $20 per month for members.")
    yearly = page(f"{H}/y", ["Fees"], "The service fee is $200 a year for members.")
    [split] = find_topics(facts_from_records([monthly, yearly])).on("condition")
    assert split.condition.startswith("Counted per")
    assert "Counted differently" in split.audit_note


def test_two_values_stated_together_on_the_same_pages_are_not_a_contradiction() -> None:
    """John Hancock's investor and media phone lines sit on the same fund notices."""
    from src.modules.content_processor.analysis.topics import facts_from_records, find_topics
    from tests.modules.content_processor.test_project_reports import page

    notice = "Fund notice to shareholders"
    pages = [
        page(
            f"https://www.insurer.com/funds/notice-{i}",
            ["Fund notice", notice],
            "For fund questions call the shareholder line at 800-843-0090 any weekday.",
            "For fund questions from reporters call the line at 617-572-0034 any weekday.",
        )
        for i in range(3)
    ]
    result = find_topics(facts_from_records(pages))
    assert not result.on("contradiction"), [t.label for t in result.topics]
    together = [t for t in result.on("condition") if t.condition.startswith("Stated together")]
    assert together and "two different things" in together[0].condition


def test_a_topic_on_hundreds_of_pages_spills_into_extra_columns_not_an_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """John Hancock, 27 Nov: 'Other versions' of the fund notices held 76,956 characters."""
    from src.modules.content_processor.analysis import topics
    from src.modules.content_processor.export.tabular import write_xlsx

    long_row = dict.fromkeys(topics.TOPIC_COLUMNS, "")
    long_row.update(
        {"Topic": "Fund distribution", "Other versions": "$0.0825 on 40 pages; " * 3700}
    )

    class OneTopic:
        def on(self, sheet: str) -> list[object]:
            return [object()] if sheet == "time_bound" else []

    monkeypatch.setattr(topics, "topic_rows", lambda found: [dict(long_row)] if found else [])
    sheets = topics.topic_tables(OneTopic())  # type: ignore[arg-type]
    write_xlsx(tmp_path / "topics.xlsx", sheets)  # raised "cell exceeds 32767 characters" before
    bound = next(s for s in sheets if s.name == "Time-bound figures")
    assert "Other versions_part_2" in bound.columns and "Other versions_part_3" in bound.columns
    row = bound.rows[0]
    joined = "".join(
        str(row.get(c, ""))
        for c in ("Other versions", "Other versions_part_2", "Other versions_part_3")
    )
    assert joined == long_row["Other versions"], "the parts join back exactly"
