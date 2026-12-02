"""Duplication bands below 80%: partial overlap (50-80%) and short pages inside long ones."""

from __future__ import annotations

from src.modules.content_processor.projects.project_reports import _duplication_tables
from tests.modules.content_processor.test_project_reports import page

H = "https://www.example.com"


def _words(prefix: str, n: int) -> str:
    return " ".join(f"{prefix}{i}" for i in range(n)) + "."


def test_partial_and_contained_pairs_get_their_own_sheets() -> None:
    shared = _words("shared", 120)
    teaser = _words("teaser", 60)
    records = [
        # 80%+: the same text twice
        page(f"{H}/copy-1", ["Copy"], _words("same", 80)),
        page(f"{H}/copy-2", ["Copy"], _words("same", 80)),
        # 50-80%: a large shared part plus some text of their own
        page(f"{H}/part-1", ["Part"], shared, _words("alpha", 25)),
        page(f"{H}/part-2", ["Part"], shared, _words("beta", 25)),
        # a short page inside a longer one
        page(f"{H}/short", ["Short"], teaser),
        page(f"{H}/long", ["Long"], teaser, _words("more", 150)),
    ]
    sheets, summary = _duplication_tables(records, {})
    by_name = {t.name: t for t in sheets}
    assert list(by_name) == [
        "Duplicate pages (80%+)",
        "Duplicate groups (80%+)",
        "Partial overlap (50-80%)",
        "Contained pages (80%+ inside)",
    ]
    for sheet in sheets:
        assert sheet.columns[-2:] == ["Worth working?", "Reason"]
        assert all(r["Worth working?"] and r["Reason"] for r in sheet.rows)
    strict = {(r["url_a"], r["url_b"]) for r in by_name["Duplicate pages (80%+)"].rows}
    assert strict == {(f"{H}/copy-1", f"{H}/copy-2")}
    partial = by_name["Partial overlap (50-80%)"].rows
    assert [(r["url_a"], r["url_b"]) for r in partial] == [(f"{H}/part-1", f"{H}/part-2")]
    assert 50 <= float(str(partial[0]["jaccard_pct"])) < 80
    contained = by_name["Contained pages (80%+ inside)"].rows
    assert len(contained) == 1
    row = contained[0]
    assert {row["url_a"], row["url_b"]} == {f"{H}/short", f"{H}/long"}
    assert float(str(row["jaccard_pct"])) < 50
    short_side = "A" if row["url_a"] == f"{H}/short" else "B"
    assert str(row["inside"]).startswith(f"{short_side} inside")
    assert by_name["Contained pages (80%+ inside)"].columns[:2] == ["pair_kind", "inside"]
    assert partial[0]["pair_kind"] == "content"
    assert summary["partial_pairs_50_80"] == 1 and summary["contained_pairs"] == 1
