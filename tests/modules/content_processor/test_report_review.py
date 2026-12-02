"""Standing text, the first review of every report row, and the finished workbook."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.modules.content_processor.analysis.review import (
    FALSE,
    LOW,
    REVIEW,
    VERDICTS,
    WORTH,
    PageFacts,
    duplication_verdict,
    same_address,
    semantic_verdict,
    statement_verdict,
)
from src.modules.content_processor.analysis.standing_text import (
    KIND_TEMPLATE,
    find_standing_text,
    page_paragraphs,
    standing_kind_of,
)
from src.modules.content_processor.export.review_book import BookGuide, SheetGuide, finish_workbook
from src.modules.content_processor.export.tabular import Table, write_xlsx
from src.modules.content_processor.projects.project_reports import _duplication_tables
from tests.modules.content_processor.test_project_reports import page

H = "https://www.example.com"
ISSUER = (
    "Insurance products are issued by: Example Life Insurance Company (U.S.A.), Boston, MA "
    "{zip} (not licensed in New York) and Example Life Insurance Company of New York, "
    "Valhalla, NY 10595."
)
ABOUT = (
    "One of the largest life insurers in the United States, Example supports more than "
    "{n} Americans with a broad range of financial products."
)


def _words(prefix: str, n: int) -> str:
    return " ".join(f"{prefix}{i}" for i in range(n)) + "."


def _pages(
    n: int, *, zips: tuple[str, ...] = ("02116",)
) -> list[tuple[str, list[tuple[str, str, str]]]]:
    out = []
    for i in range(n):
        zip_code = zips[i % len(zips)]
        paragraphs = [
            (_words(f"own{i}x", 40), "main", "Story"),
            (ISSUER.format(zip=zip_code), "main", ""),
            (ABOUT.format(n="ten million" if i % 2 else "10 million"), "main", "About Example"),
        ]
        out.append((f"{H}/news/{i}", paragraphs))
    return out


def test_versions_of_one_disclaimer_are_one_family_of_standing_text() -> None:
    standing = find_standing_text(_pages(4, zips=("02116", "02210")))
    issuer_new = ISSUER.format(zip="02116")
    issuer_old = ISSUER.format(zip="02210")
    assert issuer_new in standing and issuer_old in standing
    assert standing.family(issuer_new) is standing.family(issuer_old), (
        "a ZIP code does not split it"
    )
    assert standing.kind(issuer_new) == "issuer or legal-entity statement"
    about = ABOUT.format(n="10 million")
    assert standing.kind(about) == "about the company (boilerplate)"
    assert standing.is_boilerplate(about)
    assert _words("own0x", 40) not in standing, "a page's own story is never standing text"


def test_a_cue_needs_three_pages_and_plain_repeats_need_the_furniture_threshold() -> None:
    two = find_standing_text(_pages(2))
    assert ISSUER.format(zip="02116") not in two, "a disclaimer on two pages only is left alone"
    template = "Step one: open the form. Step two: sign it. Step three: send it to us today please."
    pages = [
        (f"{H}/forms/{i}", [(template, "main", ""), (_words(f"f{i}x", 30), "main", "")])
        for i in range(6)
    ]
    standing = find_standing_text(pages)
    assert standing.kind(template) == KIND_TEMPLATE
    assert not standing.is_boilerplate(template), (
        "repeated instructions make form pages duplicates: the duplication check keeps them"
    )


def test_kinds_by_words_role_and_heading() -> None:
    assert (
        standing_kind_of("This material is not intended to provide advice.")
        == "disclaimer or disclosure"
    )
    assert standing_kind_of(
        "By selecting Stay Connected I am providing my express written consent."
    ) == ("consent or sign-up text")
    assert standing_kind_of("Anything at all here.", role="legal") == "disclaimer or disclosure"
    assert standing_kind_of("Founded long ago and proud of it.", heading="About Example") == (
        "about the company (boilerplate)"
    )
    assert standing_kind_of("Should you buy life insurance for family members? | Example") == (
        "related-article link"
    )
    assert standing_kind_of("Term life insurance covers you for a set number of years.") is None


def test_the_duplication_check_ignores_a_shared_disclaimer() -> None:
    disclaimer = (
        "This material is not intended to provide advice. It is intended to promote awareness "
        "and is for educational purposes only. Consult your financial professional before acting "
        "on anything you read here, and read every prospectus carefully before investing."
    )
    records = [
        page(
            f"{H}/a{i}",
            [f"A{i}"],
            _words(f"story{i}x", 31),
            disclaimer,
            ISSUER.format(zip="02116") + " " + ABOUT.format(n="10 million"),
        )
        for i in range(4)
    ]
    plain, _ = _duplication_tables(records, {})
    standing = find_standing_text(page_paragraphs(records))
    cleaned, summary = _duplication_tables(records, {}, standing)
    assert sum(len(t.rows) for t in plain) > 0, "without standing text the disclaimer pairs pages"
    assert sum(len(t.rows) for t in cleaned) == 0 and summary["standing_text_left_out"]


def facts(url: str, **kw: object) -> PageFacts:
    return PageFacts(url=url, **kw)  # type: ignore[arg-type]


def test_duplication_review_rules() -> None:
    v = duplication_verdict
    assert (
        v(facts(f"{H}/a.pdf", is_file=True), facts(f"{H}/b.pdf", is_file=True), band="strong").value
        == FALSE
    )
    assert (
        v(
            facts(f"{H}/errors", error=True), facts(f"{H}/errors/404", error=True), band="strong"
        ).value
        == WORTH
    )
    soft = v(facts(f"{H}/errors", error=True), facts(f"{H}/individual"), band="meaning_check")
    assert soft.value == REVIEW and "soft 404" in soft.reason
    assert (
        v(facts(f"{H}/news/john--hancock-x"), facts(f"{H}/news/john-hancock-x"), band="strong").rule
        == "address"
    )
    assert same_address(f"{H}/A-B/", f"{H}/a--b")
    fund = {"news": True, "series": "s1"}
    assert (
        v(
            facts(f"{H}/news/2024/01/x", title="Fund declares distribution", **fund),
            facts(f"{H}/news/2024/02/x", title="Fund declares distribution", **fund),
            band="strong",
        ).value
        == FALSE
    )
    forms = v(
        facts(
            f"{H}/help/forms/esign-change-of-beneficiary",
            title="Online form (change of beneficiary) | Ex",
            series="s2",
        ),
        facts(
            f"{H}/help/forms/esign-defer-maturity",
            title="Online form (defer maturity date) | Ex",
            series="s2",
        ),
        band="strong",
    )
    assert forms.value == WORTH and forms.rule == "siblings", "help pages are never fund notices"
    assert (
        v(
            facts(f"{H}/x", title="CORRECTION - Release"),
            facts(f"{H}/y", title="Release"),
            band="strong",
        ).rule
        == "reissue"
    )
    assert v(facts(f"{H}/p"), facts(f"{H}/q/r"), band="partial").value == REVIEW


def test_statement_review_rules() -> None:
    sv = statement_verdict
    base = {"why": "", "same_series": False, "both_news": False}
    assert sv(verdict="condition", text_a="a", text_b="b", signals=["x"], **base).value == FALSE
    assert (
        sv(
            verdict="superseded",
            text_a="a",
            text_b="b",
            signals=["x"],
            why="",
            same_series=True,
            both_news=False,
        ).value
        == FALSE
    )
    assert sv(verdict="superseded", text_a="a", text_b="b", signals=["x"], **base).value == REVIEW
    code = sv(
        verdict="outdated_live",
        text_a="Products issued by Example. 10595.MLINY080124 approved.",
        text_b="Products issued by Example. 10595.MLINY111125 approved.",
        signals=["different figures: 080124 vs 111125"],
        **base,
    )
    assert code.rule == "code" and code.value == FALSE
    wording = sv(
        verdict="probable",
        text_a="Ask your registered representatives today.",
        text_b="Ask your licensed agents today.",
        signals=[
            "different wording in the same sentence: registered representatives / licensed agents"
        ],
        **base,
    )
    assert wording.value == FALSE
    domain = sv(
        verdict="contradiction",
        text_a="Visit ExampleInsurance.com for more information.",
        text_b="Visit Example.com for more information.",
        signals=["different wording in the same sentence: exampleinsurance.com / example.com"],
        **base,
    )
    assert domain.value == WORTH, "a different web address is a real conflict"
    phone = sv(
        verdict="probable",
        text_a="Call 800-111-2222 Monday to Friday.",
        text_b="Call 888-333-4444 Monday to Friday.",
        signals=["different contact details: 800-111-2222 vs 888-333-4444"],
        **base,
    )
    assert phone.value == REVIEW
    same_disclaimer = sv(
        verdict="probable",
        text_a=ISSUER.format(zip="02116"),
        text_b=ISSUER.format(zip="02210"),
        signals=["different figures: 02116 vs 02210"],
        standing_a="issuer or legal-entity statement",
        standing_b="issuer or legal-entity statement",
        **base,
    )
    assert same_disclaimer.value == WORTH and same_disclaimer.rule == "standing", (
        "two versions of one disclaimer that disagree are a real conflict"
    )


def test_semantic_review_rules() -> None:
    common = {
        "meaning": 0.9,
        "overlap": 0.2,
        "coverage_a": 0.6,
        "coverage_b": 0.6,
        "passages": 3,
        "same_target": False,
        "intent": "",
        "canonical_status": "Competing: both self-canonical",
        "indexable": "both indexable",
        "type_a": "article",
        "type_b": "article",
    }
    assert semantic_verdict(tier="Moderate", **common).value == LOW
    assert semantic_verdict(tier="Moderate", **{**common, "same_target": True}).value == REVIEW
    assert semantic_verdict(tier="High", **common).value == WORTH
    assert semantic_verdict(tier="High", **{**common, "type_b": "product"}).value == REVIEW
    assert semantic_verdict(tier="High", **{**common, "meaning": 0.855}).rule == "edge"
    assert semantic_verdict(tier="High", **{**common, "indexable": "A noindex"}).value == FALSE


def test_finished_workbook_has_summary_logic_dropdown_and_colours(tmp_path: Path) -> None:
    openpyxl = pytest.importorskip("openpyxl")
    path = tmp_path / "book.xlsx"
    rows = [
        {"url_a": f"{H}/a", "url_b": f"{H}/b", "Worth working?": WORTH, "Reason": "same"},
        {"url_a": f"{H}/c", "url_b": f"{H}/d", "Worth working?": FALSE, "Reason": "notice"},
    ]
    write_xlsx(path, [Table("Pairs", ["url_a", "url_b", "Worth working?", "Reason"], rows)])
    finish_workbook(
        path,
        BookGuide(
            title="Example website: check",
            does="We compared pages.",
            point="Most are expected.",
            recommend="Start with green rows.",
            sheets=[SheetGuide("Pairs", "Pairs of pages.", "A pair", {"url_a": "First page."})],
            method=[("1. Read", "Pages read.")],
            rules=[],
        ),
    )
    wb = openpyxl.load_workbook(path)
    assert wb.sheetnames == ["Summary", "Logic used", "Pairs"]
    pairs = wb["Pairs"]
    assert pairs["A1"].value == "url_a" and pairs["A2"].value == "First page."
    assert pairs["C3"].value == WORTH
    assert pairs.data_validations.dataValidation, "the verdict is a drop-down"
    assert all(v in pairs.data_validations.dataValidation[0].formula1 for v in VERDICTS)
    formulas = [
        c.value for row in wb["Summary"].iter_rows() for c in row if isinstance(c.value, str)
    ]
    assert any(f.startswith("=COUNTIF('Pairs'!C:C") for f in formulas), "live counts"
