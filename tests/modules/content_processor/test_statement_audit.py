"""Statement contradiction audit: statements, pairs by meaning, breaking points, verdicts."""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from pathlib import Path

import numpy as np
import pytest

from src.modules.content_processor.analysis.nli_local import NliScores
from src.modules.content_processor.analysis.semantic import VectorCache
from src.modules.content_processor.analysis.statements import (
    AUDIT_SHEETS,
    AuditConfig,
    Statement,
    audit_statements,
    audit_tables,
    signals_of,
)
from src.modules.content_processor.contracts import UrlRecord
from tests.modules.content_processor.l5_factory import block, record

HOST = "https://www.insurer.com"


class WordEmbedder:
    """Bag of words (stop words out): sentences sharing most words land close together."""

    model = "cpu:fake-words"
    _stop = frozenset("the a an of to in is are for and with by on our your".split())  # noqa: SIM905

    def embed(self, texts: list[str]) -> list[list[float]] | None:
        out = []
        for text in texts:
            vector = np.zeros(128, dtype=np.float32)
            for word in text.lower().replace(",", " ").replace(".", " ").split():
                if word in self._stop:
                    continue
                seed = int(hashlib.sha256(word.encode()).hexdigest()[:8], 16)
                vector += np.random.default_rng(seed).standard_normal(128).astype(np.float32)
            norm = float(np.linalg.norm(vector))
            out.append((vector / norm if norm else vector).tolist())
        return out

    def close(self) -> None:
        return None


def judge_by(rules: dict[str, tuple[float, float]]):  # type: ignore[no-untyped-def]
    """A judge answering (contradiction, entailment) for pairs containing a marker word."""

    def judge(pairs: Sequence[tuple[str, str]]) -> list[NliScores]:
        out = []
        for a, b in pairs:
            hit = next((v for k, v in rules.items() if k in a.lower() or k in b.lower()), None)
            contra, entail = hit or (0.05, 0.1)
            out.append(NliScores(contra, entail, max(0.0, 1 - contra - entail)))
        return out

    return judge


def page(path: str, *texts: str, title: str = "") -> UrlRecord:
    rid = "res-" + path.strip("/").replace("/", "-")
    heading = [title or path.strip("/").replace("-", " ").title()]
    return record(
        HOST + path, blocks=[block(rid, i, t, heading=heading) for i, t in enumerate(texts)]
    )


def run(records: list[UrlRecord], tmp_path: Path, judge=None, **config):  # type: ignore[no-untyped-def]
    cache = VectorCache(tmp_path / "v.sqlite")
    try:
        return audit_statements(
            records,
            {r.requested_url: "Insurer" for r in records},
            {},
            WordEmbedder(),
            cache,
            judge=judge,
            judge_name="fake-nli" if judge else "",
            config=AuditConfig(min_similarity=config.pop("min_similarity", 0.6), **config),
        )
    finally:
        cache.close()


def _st(text: str, url: str = HOST + "/a", **kw: object) -> Statement:
    from src.modules.content_processor.analysis.statements import _tokens

    base: dict[str, object] = {
        "sid": "s",
        "url": url,
        "website": "Insurer",
        "page": "P",
        "page_type": "article",
        "published": "",
        "text": text,
        "negated": " not " in f" {text} ",
        "hedged": False,
        "attributed": False,
        "years": frozenset(),
        "as_of": None,
        "codes": frozenset(),
        "geography": "",
        "audience": "",
        "tokens": _tokens(text),
    }
    base.update(kw)
    return Statement(**base)  # type: ignore[arg-type]


# -- rule signals and breaking points -----------------------------------------------------


def test_rule_signals_and_what_rules_a_pair_out() -> None:
    swap, why = signals_of(
        _st("Manulife found the disease ends through Covaxin treatment."),
        _st("Manulife found the disease ends through XYZ treatment."),
    )
    assert swap == ["different answer in the same sentence: covaxin / xyz"] and not why
    neg, _ = signals_of(
        _st("Whole life insurance builds cash value over time."),
        _st("Whole life insurance does not build cash value over time."),
    )
    assert "one says not, the other does not" in neg
    figures, _ = signals_of(
        _st("Death claims are paid within 7-10 business days after good order."),
        _st("Death claims are typically paid within 60 days of filing."),
    )
    assert figures and figures[0].startswith("different figures")
    opposite, _ = signals_of(
        _st("A medical exam is required for this policy."),
        _st("A medical exam is optional for this policy."),
    )
    assert opposite == ["opposite words: required / optional"] or any(
        s.startswith("different answer") for s in opposite
    )
    _none, subject = signals_of(
        _st("Fund Alpha pays a monthly distribution to shareholders."),
        _st("Fund Beta pays a monthly distribution to shareholders."),
    )
    assert subject.startswith("different subject")
    _none, ranged = signals_of(
        _st("Members save up to 15% on premiums with Vitality."),
        _st("Members save 10% on premiums with Vitality."),
    )
    assert ranged.startswith("a range and a figure inside it")
    _none, same = signals_of(
        _st("Term life covers you for a set number of years."),
        _st("Term life covers you for a set number of years!"),
    )
    assert same.startswith("the same statement")


# -- the audit end to end -----------------------------------------------------------------


COVAXIN_A = "Research by the insurer found the disease ends through Covaxin treatment."
COVAXIN_B = "Research by the insurer found the disease ends through XYZ treatment."


def test_a_swapped_answer_confirmed_by_the_model_is_a_contradiction(tmp_path: Path) -> None:
    records = [
        page("/health/study", COVAXIN_A, "Read more about our health research today."),
        page("/insights/health-findings", COVAXIN_B),
        page("/about", "The insurer has served families since 1862 across the country."),
    ]
    result = run(records, tmp_path, judge=judge_by({"covaxin": (0.9, 0.02)}))
    [pair] = result.on("contradiction")
    assert {pair.a.text, pair.b.text} == {COVAXIN_A, COVAXIN_B}
    assert pair.signals == ["different answer in the same sentence: covaxin / xyz"]
    assert pair.reason == "rule signal confirmed by the model" and pair.contradiction == 0.9
    assert result.breaking_points["call to action (not a statement)"] == 1
    sheets = [t.name for t in audit_tables(result)]
    assert sheets == [*AUDIT_SHEETS.values(), "Breaking points", "How to read"]


def test_without_a_model_rule_pairs_are_probable_and_the_audit_says_so(tmp_path: Path) -> None:
    records = [page("/a", COVAXIN_A), page("/b", COVAXIN_B)]
    result = run(records, tmp_path)
    assert [p.verdict for p in result.pairs] == ["probable"]
    assert any("no contradiction model ran" in n for n in result.notes)


def test_dates_and_conditions_come_before_any_verdict(tmp_path: Path) -> None:
    older = page(
        "/about-us/news/2022/11/fund-notice",
        "The fund pays a monthly distribution of $0.1380 per share to holders.",
    )
    newer = page(
        "/about-us/news/2024/04/fund-notice",
        "The fund pays a monthly distribution of $0.1580 per share to holders.",
    )
    states = [
        page("/ny/claims", "In New York, claims are reviewed within 10 business days of filing."),
        page("/tx/claims", "In Texas, claims are reviewed within 30 business days of filing."),
    ]
    live = [
        page("/products/vitality", "Vitality members pay $25 for the watch at the start."),
        page(
            "/about-us/news/2025/01/vitality-update",
            "Vitality members pay $0 for the watch at the start.",
        ),
    ]
    judge = judge_by({"distribution": (0.99, 0.0), "claims": (0.95, 0.0), "watch": (0.9, 0.0)})
    result = run([older, newer, *states, *live], tmp_path, judge=judge)
    verdicts = {p.verdict for p in result.pairs}
    assert "contradiction" not in verdicts, [(p.a.text, p.b.text, p.reason) for p in result.pairs]
    by = {p.verdict: p for p in result.pairs}
    assert by["superseded"].reason == "both are news or press pages (figures of their time)"
    assert by["condition"].reason == "different places (New York / Texas)" or (
        "different places" in by["condition"].reason
    )
    assert by["outdated_live"].reason == "an undated page disagrees with a dated one"


def test_rules_the_model_reads_as_agreement_are_dropped_and_counted(tmp_path: Path) -> None:
    records = [
        page("/a", "A medical exam is required before the policy is issued to you."),
        page("/b", "A medical exam is needed before the policy is issued to you."),
    ]
    result = run(records, tmp_path, judge=judge_by({"exam": (0.02, 0.95)}))
    assert result.pairs == []
    assert result.breaking_points["rules saw a difference the model reads as agreement"] == 1


def test_hedged_or_quoted_statements_are_never_high(tmp_path: Path) -> None:
    records = [
        page("/a", "Death claim payments are made 7-10 business days after good order."),
        page("/b", "Death claim payments are typically made 60 days after good order."),
    ]
    result = run(records, tmp_path, judge=judge_by({"death": (0.9, 0.01)}))
    [pair] = result.on("contradiction")
    assert "hedged wording" in pair.reason and pair.severity != "High"


def test_the_model_alone_is_probable_and_weak_signals_are_left_out(tmp_path: Path) -> None:
    records = [
        page("/a", "Our advisors recommend reviewing coverage every single year carefully."),
        page("/b", "Our advisors recommend reviewing coverage every five years carefully."),
    ]
    strong = run(records, tmp_path, judge=judge_by({"advisors": (0.92, 0.01)}))
    assert [p.verdict for p in strong.pairs] in (["probable"], ["contradiction"])
    weak = run(records, tmp_path / "w", judge=judge_by({"advisors": (0.3, 0.1)}))
    assert all(p.verdict != "probable" or p.signals for p in weak.pairs)


@pytest.mark.parametrize(
    "bad", ["What does term life cover for my family?", "Call us today to get a free quote now."]
)
def test_questions_and_calls_to_action_are_not_statements(tmp_path: Path, bad: str) -> None:
    result = run([page("/a", bad), page("/b", bad.replace("today", "now"))], tmp_path)
    assert result.statements == 0 and result.pairs == []


# -- breaking points found on John Hancock's real pages -----------------------------------


def test_statements_about_the_page_s_own_item_are_set_aside(tmp_path: Path) -> None:
    records = [
        page("/podcasts/sleep-with-dr-walker", "In the eleventh episode of Longer, we talk sleep."),
        page("/podcasts/food-with-josh", "In the sixth episode of Longer, we talk sleep."),
    ]
    result = run(records, tmp_path, judge=judge_by({"episode": (0.99, 0.0)}))
    assert result.pairs == []
    assert result.breaking_points["about the page's own item (this episode, the 5th issue)"] == 2


def test_a_swap_naming_each_page_s_own_subject_is_not_a_contradiction(tmp_path: Path) -> None:
    records = [
        page(
            "/podcasts/food-insecurity-with-josh-trautwein",
            "Our host David talks with Josh about healthy aging.",
        ),
        page(
            "/podcasts/healthspan-with-dr-katie-tryon",
            "Our host David talks with Katie about healthy aging.",
        ),
    ]
    result = run(records, tmp_path, judge=judge_by({"david": (0.99, 0.0)}))
    assert result.pairs == []
    assert result.breaking_points["names each page's own subject (a page-specific detail)"] == 1


def test_dates_win_over_conditions_and_state_abbreviations_are_not_codes(tmp_path: Path) -> None:
    a = _st(
        "BOSTON, MA, Aug. 31, 2021 - The Fund pays $0.0975 per share.",
        years=frozenset({2021}),
        codes=frozenset({"MA"}),
    )
    b = _st(
        "BOSTON, Aug. 31, 2023 - The Fund pays $0.0825 per share.",
        url=HOST + "/b",
        years=frozenset({2023}),
    )
    from src.modules.content_processor.analysis.statements import AuditConfig, _context_break

    assert _context_break(a, b, AuditConfig()) == (
        "superseded",
        "the sentences name different years",
    )
    c = _st("The MA plan pays out in 10 days.", codes=frozenset({"MA"}))
    d = _st("The plan pays out in 30 days.", url=HOST + "/d", codes=frozenset({"TX"}))
    assert _context_break(c, d, AuditConfig()) == (None, ""), "postal codes are places, not codes"


def test_typography_spelling_and_weak_swaps_found_on_john_hancock_27_nov(tmp_path: Path) -> None:
    def sig(x: str, y: str) -> tuple[list[str], str]:
        return signals_of(_st(x), _st(y, url=HOST + "/b"))

    grail = (
        "Test eligibility is also subject to Grail{} clinically informed criteria for ages 40-49."
    )
    assert sig(grail.format("’s"), grail.format("'s"))[1].startswith("the same statement")
    fdic = "Assets are swept into interest-bearing {} deposit accounts as described below."
    assert sig(fdic.format("FDIC-insured"), fdic.format("FDIC- insured"))[1].startswith("the same")
    benefit = "The amount of benefits {} with the premium you pay each year."
    assert sig(benefit.format("corresponds"), benefit.format("correspond"))[1].startswith(
        "the same word"
    )
    ltc = "Most policies define eligibility in terms of your {} to perform daily activities."
    assert sig(ltc.format("inability"), ltc.format("ability"))[0] == [
        "opposite words: inability / ability"
    ]
    street = "Products are issued by John Hancock Life Insurance Company, {} Street, Boston."
    assert sig(street.format("200 Berkeley"), street.format("197 Clarendon"))[0][0].startswith(
        "different answer"
    )
    forms = "Provide copies of the MEDICARE UB04 forms and submit those for {}."
    assert sig(forms.format("processing"), forms.format("review"))[0][0].startswith(
        "different wording"
    )
    phone = "Call {}, Monday through Friday, Eastern Time Business Hours."
    assert sig(phone.format("888-887-2739"), phone.format("800-732-5543"))[0][0].startswith(
        "different contact details"
    )
    records = [page("/a", forms.format("processing")), page("/b", forms.format("review"))]
    result = run(records, tmp_path, judge=judge_by({"medicare": (0.94, 0.01)}))
    assert [p.verdict for p in result.pairs] == ["probable"], (
        "a synonym alone is never a contradiction"
    )
