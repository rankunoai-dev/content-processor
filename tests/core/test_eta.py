"""The estimates book: medians of measured rates, cold-start defaults, a damaged file, labels."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.core.eta import (
    DEFAULTS,
    GENERIC_DEFAULT,
    EtaBook,
    eta_book,
    eta_label,
    timed,
    unit_of,
    use_root,
)


def test_estimate_is_the_median_rate_times_the_units(tmp_path: Path) -> None:
    book = EtaBook(tmp_path / "eta.json")
    for seconds in (10.0, 30.0, 1000.0):  # one outlier: the median ignores it
        book.record("theme_map", seconds, units=2)
    eta = book.estimate("theme_map", units=3)
    assert eta.basis == "measured" and eta.samples == 3
    assert eta.seconds == pytest.approx(15.0 * 3)
    assert eta.label == "about 45 seconds"
    # the file is durable: a new book reads the same rates
    again = EtaBook(tmp_path / "eta.json").estimate("theme_map", units=3)
    assert again.seconds == pytest.approx(45.0)


def test_only_the_newest_rates_are_kept(tmp_path: Path) -> None:
    book = EtaBook(tmp_path / "eta.json", keep=3)
    for seconds in (100.0, 100.0, 100.0, 1.0, 1.0, 1.0):
        book.record("gaps", seconds)
    assert book.samples("gaps") == [1.0, 1.0, 1.0]
    assert book.estimate("gaps").seconds == pytest.approx(1.0)


def test_defaults_before_anything_is_measured(tmp_path: Path) -> None:
    book = EtaBook(tmp_path / "eta.json")
    gaps = book.estimate("gaps", units=4)
    assert gaps.basis == "default" and gaps.samples == 0
    assert gaps.seconds == pytest.approx(DEFAULTS["gaps"] * 4)
    # a wildcard default covers every matching kind
    assert book.estimate("tool:get_theme_map").seconds == pytest.approx(DEFAULTS["tool:*"])
    assert book.estimate("card:gap-brief:claude").seconds == pytest.approx(
        DEFAULTS["card:*:claude"]
    )
    assert book.estimate("something_new").seconds == pytest.approx(GENERIC_DEFAULT)
    # zero units still estimate one (a job always takes some time)
    assert book.estimate("gaps", units=0).seconds == pytest.approx(DEFAULTS["gaps"])
    assert not (tmp_path / "eta.json").exists(), "estimating never writes"


def test_an_unmeasured_kind_borrows_its_pattern_s_measurements(tmp_path: Path) -> None:
    book = EtaBook(tmp_path / "eta.json")
    book.record("tool:search_knowledge", 2.0)
    book.record("tool:get_gaps", 4.0)
    borrowed = book.estimate("tool:get_theme_map")
    assert borrowed.basis == "measured" and borrowed.samples == 2
    assert borrowed.seconds == pytest.approx(3.0)
    assert book.estimate("tool:get_gaps").seconds == pytest.approx(4.0)  # its own first


@pytest.mark.parametrize(
    "content", ["", "not json", "[1, 2]", '{"kinds": 3}', '{"kinds": {"gaps": [["x"]]}}']
)
def test_a_missing_or_damaged_file_counts_as_empty(tmp_path: Path, content: str) -> None:
    path = tmp_path / "eta.json"
    path.write_text(content, encoding="utf-8")
    book = EtaBook(path)
    assert book.estimate("gaps").basis == "default"
    book.record("gaps", 5.0)  # and the next record repairs it
    assert json.loads(path.read_text(encoding="utf-8"))["kinds"]["gaps"][0][0] == 5.0
    assert EtaBook(tmp_path / "missing" / "eta.json").estimate("gaps").basis == "default"


def test_a_book_that_cannot_be_written_never_raises(tmp_path: Path) -> None:
    blocker = tmp_path / "a-file"
    blocker.write_text("x", encoding="utf-8")
    book = EtaBook(blocker / "eta.json")  # its folder is a file
    book.record("gaps", 5.0)
    assert book.estimate("gaps").basis == "default"


def test_negative_or_nameless_measurements_are_ignored(tmp_path: Path) -> None:
    book = EtaBook(tmp_path / "eta.json")
    book.record("gaps", -1.0)
    book.record("", 3.0)
    assert book.kinds() == sorted(k for k in DEFAULTS if "*" not in k)


@pytest.mark.parametrize(
    ("seconds", "label"),
    [
        (0, "a few seconds"),
        (5, "a few seconds"),
        (9, "about 9 seconds"),
        (40, "about 40 seconds"),
        (43, "about 45 seconds"),
        (59, "about 1 minute"),
        (100, "about 2 minutes"),
        (180, "about 3 minutes"),
        (3500, "about 58 minutes"),
        (3600, "about 1 hour"),
        (7200, "about 2 hours"),
        (3 * 86400, "about 3 days"),
    ],
)
def test_labels_are_plain_words(seconds: float, label: str) -> None:
    assert eta_label(seconds) == label


def test_timed_records_only_on_success(tmp_path: Path) -> None:
    book = EtaBook(tmp_path / "eta.json")
    ticks = iter([10.0, 16.0, 20.0, 99.0])
    with timed("gaps", 2, book=book, clock=lambda: next(ticks)) as before:
        assert before.basis == "default"
    assert book.samples("gaps") == [3.0]
    with pytest.raises(RuntimeError), timed("gaps", 1, book=book, clock=lambda: next(ticks)):
        raise RuntimeError("the job failed")
    assert book.samples("gaps") == [3.0], "a failed job is not a measurement"


def test_the_process_book_follows_the_root(tmp_path: Path) -> None:
    use_root(tmp_path / "data")
    book = eta_book()
    assert book.path == tmp_path / "data" / "eta.json"
    assert eta_book() is book and eta_book(tmp_path / "other") is not book
    assert unit_of("theme_map") == "websites" and unit_of("tool:x") == "calls"
    assert unit_of("nothing_known") == "units"
