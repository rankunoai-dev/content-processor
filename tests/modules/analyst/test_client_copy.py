"""The client copy: numbered sources, no citation codes, ids or internal checks."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from pathlib import Path

from src.modules.analyst.client_copy import client_copy, client_text
from src.modules.analyst.models import RunRecord, Verification
from src.modules.analyst.playground import EvidenceLedger, LedgerEntry
from src.modules.analyst.runs import RunStore
from src.modules.analyst.verify import (
    UNRECORDED_SOURCE,
    normalize_citations,
    readable_version,
    sources_section,
    verify_deliverable,
)
from src.modules.reports.writers import _spans

_ADDRESS = re.compile(r"https?://\S+")
_LEAKS = re.compile(
    r"(?:fact|chunk):|\b(?:run|page|offering|evidence)[-:][0-9a-f]{6,}|\b[0-9a-f]{16,}\b"
    r"|Verification \(by code\)|Uncited:|\| Ref \|"
)


def leaks(text: str) -> list[str]:
    """Codes, ids and internal sections a client would see (web addresses aside)."""
    return _LEAKS.findall(_ADDRESS.sub("", text))


def ledger() -> EvidenceLedger:
    led = EvidenceLedger()
    led.entries = {
        "fact:page-2736e96a7a1c": LedgerEntry(
            ref="fact:page-2736e96a7a1c",
            kind="page",
            website="example.com",
            url="https://example.com/report",
            title="Analyst report 2026 | Example",
            evidence_ids=["evidence:3b4f7174eb28d969e550"],
        ),
        "chunk:c-1a2b3c4d5e6f": LedgerEntry(
            ref="chunk:c-1a2b3c4d5e6f",
            kind="chunk",
            website="example.com",
            url="https://example.com/report",
            title="• Why it matters > Details",
        ),
        "fact:issue-9f8e7d6c5b4a": LedgerEntry(
            ref="fact:issue-9f8e7d6c5b4a",
            kind="issue",
            website="example.com",
            title="h1_multiple: More than one main heading (h1).",
        ),
        "fact:search-0a1b2c3d4e5f": LedgerEntry(
            ref="fact:search-0a1b2c3d4e5f",
            kind="search",
            website="example.com",
            title='search "agentic procurement" (role proof_point)',
        ),
    }
    return led


DRAFT = (
    "# Briefing\n\n"
    "The report leads [fact:page-2736e96a7a1c][chunk:c-1a2b3c4d5e6f]. Pages repeat h1 "
    "(`fact:issue-9f8e7d6c5b4a`), see also fact:search-0a1b2c3d4e5f.\n\n"
    "Internal ids page-2736e96a7a1c and run-098e7f3814e4 (offering-bf63cb3271d3) leak.\n\n"
    "| Area | Evidence |\n|---|---|\n| Proof | [fact:page-2736e96a7a1c] |\n\n"
    "Unknown [fact:theme-aaaaaaaaaaa1].\n\n"
    "```mermaid\ngraph TD\n```\n\n"
    "Address https://example.com/files/a1b2c3d4e5f6a7b8c9d0 stays.\n"
)


def stored(draft: str = DRAFT) -> str:
    """A card run's deliverable as stored: the draft plus the sections code appends."""
    led = ledger()
    check = Verification(
        references=5,
        resolved=4,
        unknown_refs=["fact:theme-aaaaaaaaaaa1"],
        quotes_checked=0,
        quotes_failed=[],
        uncited_lines=["Internal ids page-2736e96a7a1c leak."],
        passed=False,
    )
    return draft.rstrip() + "\n" + sources_section(draft, led, check)


def test_codes_become_numbers_one_per_page_with_linked_sources() -> None:
    out = client_copy(stored(), ledger().entries)
    assert not leaks(out), leaks(out)
    assert "The report leads [1]." in out
    assert "Pages repeat h1 ([2]), see also [3]." in out
    assert "| Proof | [1] |" in out
    assert "## Sources" in out
    assert "1. [Analyst report 2026 | Example (example.com)](https://example.com/report)" in out
    assert "2. More than one main heading (h1). (example.com)" in out
    assert '3. Search results for "agentic procurement" (example.com)' in out
    assert "4. a source this run did not record" in out


def test_internal_ids_go_but_addresses_and_code_fences_stay() -> None:
    out = client_copy(stored(), ledger().entries)
    assert "Internal ids and leak." in out
    assert "https://example.com/files/a1b2c3d4e5f6a7b8c9d0 stays." in out
    assert "```mermaid\ngraph TD\n```" in out


def test_without_a_ledger_the_internal_table_names_the_sources() -> None:
    draft = "Claim [fact:page-2736e96a7a1c].\n"
    led = ledger()
    led.entries["fact:page-2736e96a7a1c"].title = "Suites | Example"
    check = Verification(references=1, resolved=1, quotes_checked=0, passed=True)
    out = client_copy(draft + sources_section(draft, led, check))
    assert "Claim [1]." in out
    assert "1. [Suites | Example (example.com)](https://example.com/report)" in out
    assert not leaks(out)


def test_a_desktop_deliverable_keeps_one_source_list() -> None:
    draft = "Claim [fact:page-2736e96a7a1c].\n"
    led = ledger()
    check = Verification(references=1, resolved=1, quotes_checked=0, passed=True)
    saved = readable_version(draft, led).rstrip() + "\n" + sources_section(draft, led, check)
    out = client_copy(saved, led.entries)
    assert out.count("Sources") == 1 and "## Sources" in out
    assert "---" not in out and not leaks(out)


def test_text_without_citations_is_left_alone() -> None:
    assert client_copy("# Plain\r\n\r\nNothing cited.") == "# Plain\n\nNothing cited.\n"


def test_client_text_reads_the_run_and_its_ledger(tmp_path: Path) -> None:
    runs = RunStore(tmp_path)
    record = RunRecord(
        run_id="run-0123456789ab",
        card_id="executive-briefing",
        card_version=1,
        backend="claude",
        status="finished",
        created_at=datetime.now(UTC),
        files={"deliverable": "deliverable.md", "ledger": "ledger.json"},
    )
    runs.save(record)
    folder = runs.folder(record.run_id)
    (folder / "deliverable.md").write_text(stored(), encoding="utf-8")
    (folder / "ledger.json").write_text(ledger().to_json(), encoding="utf-8")
    text = client_text(runs, record)
    assert text is not None and "The report leads [1]." in text and not leaks(text)
    pack = record.model_copy(update={"files": {"context_pack": "deliverable.md"}})
    assert client_text(runs, pack) == stored(), "a context pack is not a client deliverable"
    # a damaged ledger does not stop the report: the text's own Sources table names them
    (folder / "ledger.json").write_text('{"cut sh', encoding="utf-8")
    damaged = client_text(runs, record)
    assert damaged is not None and "The report leads [1" in damaged and not leaks(damaged)
    assert damaged.count("## Sources") == 1


def test_a_list_of_codes_in_one_bracket_becomes_numbers() -> None:
    text = "Both [fact:page-2736e96a7a1c, chunk:c-1a2b3c4d5e6f]; two [fact:page-2736e96a7a1c; "
    text += "fact:issue-9f8e7d6c5b4a].\n"
    out = client_copy(text, ledger().entries)
    assert "Both [1]; two [1, 2]." in out
    assert UNRECORDED_SOURCE not in out and not leaks(out)


def test_ordinary_text_and_code_are_left_as_written() -> None:
    text = (
        "The page /news/launch-20250101 has no H1. Call tel:18005551234 about sku-12345678 "
        "and report-20240115. Add an .htaccess rule; the site uses .NET; call `init()`.\n\n"
        '- [ ] task\n\n```json\n{"sameAs": [], "id": "run-098e7f3814e4"}\n```\n'
    )
    assert client_copy(text) == text


def test_titles_and_addresses_that_hold_brackets_keep_their_link() -> None:
    led = ledger()
    entry = led.entries["fact:page-2736e96a7a1c"]
    entry.title, entry.url = "[2026] Buyer guide", "https://en.wikipedia.org/wiki/Bond_(finance)"
    out = client_copy("Claim [fact:page-2736e96a7a1c].\n", led.entries)
    line = next(x for x in out.splitlines() if x.startswith("1. "))
    spans = _spans(line.removeprefix("1. "))
    assert "".join(s.text for s in spans).startswith("[2026] Buyer guide")
    assert {s.url for s in spans} == {"https://en.wikipedia.org/wiki/Bond_%28finance%29"}


def test_a_numbered_desktop_answer_goes_on_from_its_own_numbers() -> None:
    led = ledger()
    check = Verification(references=1, resolved=1, quotes_checked=0, passed=True)
    draft = "Claim [fact:page-2736e96a7a1c]. Heading count `fact:issue-9f8e7d6c5b4a`.\n"
    first = "Claim [fact:page-2736e96a7a1c].\n"
    numbered = readable_version(first, led).rstrip()
    saved = numbered.replace("Claim [1].", draft.strip().replace("[fact:page-2736e96a7a1c]", "[1]"))
    saved += "\n" + sources_section(draft, led, check)
    out = client_copy(saved, led.entries)
    assert "Claim [1]. Heading count [2]." in out
    assert out.count("Sources") == 1 and "\n2. More than one main heading" in out
    assert not leaks(out)


def test_an_old_unknown_source_line_is_reworded_not_renumbered() -> None:
    saved = (
        "Claim [1]. Other [2].\n\n**Sources**\n\n"
        "1. [Analyst report (example.com)](https://example.com/report)\n"
        "2. unknown source (chunk:invented-1)\n"
    )
    out = client_copy(saved)
    assert "Claim [1]. Other [2]." in out
    assert f"2. {UNRECORDED_SOURCE}" in out and "\n1. " in out and out.count("\n1. ") == 1
    assert not leaks(out)


def test_different_findings_on_one_page_keep_their_own_numbers() -> None:
    led = ledger()
    url = "https://example.com/a"
    for ref, kind, title in (
        ("fact:pair-aaaaaaaaaaa1", "pair", "https://example.com/a ~ https://example.com/b"),
        ("fact:pair-aaaaaaaaaaa2", "pair", "https://example.com/a ~ https://example.com/c"),
        ("fact:ranking-aaaaaaaaaaa3", "ranking", "savings rates 2026: #3 (5400/month)"),
        ("fact:ranking-aaaaaaaaaaa4", "ranking", "best savings: #12 (900/month)"),
    ):
        led.entries[ref] = LedgerEntry(
            ref=ref, kind=kind, website="example.com", url=url, title=title
        )
    text = (
        "A and B [fact:pair-aaaaaaaaaaa1]. A and C [fact:pair-aaaaaaaaaaa2]. "
        "Ranks [fact:ranking-aaaaaaaaaaa3] and [fact:ranking-aaaaaaaaaaa4].\n"
    )
    out = client_copy(text, led.entries)
    assert "A and B [1]. A and C [2]. Ranks [3] and [4]." in out
    assert "Pages compared: https://example.com/a and https://example.com/c" in out
    assert "savings rates 2026: #3 (5400/month)" in out and "best savings: #12" in out


def test_codes_in_a_bracket_with_other_words_still_become_numbers() -> None:
    led = ledger().entries
    out = client_copy(
        "One [see fact:page-2736e96a7a1c]. Two [1, fact:issue-9f8e7d6c5b4a]. "
        "Three [fact:search-0a1b2c3d4e5f, 1].\n",
        led,
    )
    assert "One see [1]." in out and "Two [1] [2]." in out and "Three [1] [3]." in out
    assert not leaks(out)


def test_a_sources_list_the_model_wrote_with_codes_is_numbered_too() -> None:
    text = "Claim [fact:page-2736e96a7a1c].\n\n**Sources**\n\n"
    text += "1. Analyst report [fact:page-2736e96a7a1c]\n"
    out = client_copy(text, ledger().entries)
    assert "Claim [1]." in out and out.count("## Sources") == 1
    assert "Analyst report [1]" not in out, "the generated list replaces the model's"
    assert not leaks(out)


def test_several_codes_with_words_or_in_one_code_span_are_numbered() -> None:
    out = client_copy(
        "A [see fact:page-2736e96a7a1c, fact:issue-9f8e7d6c5b4a]. "
        "B [1, fact:page-2736e96a7a1c, fact:search-0a1b2c3d4e5f]. "
        "C `fact:issue-9f8e7d6c5b4a, fact:search-0a1b2c3d4e5f`.\n",
        ledger().entries,
    )
    assert "A see [1, 2]." in out and "B [1] [1, 3]." in out and "C [2, 3]." in out
    assert not leaks(out)


def test_a_page_pair_source_has_no_outer_link() -> None:
    led = ledger()
    ref = "fact:pair-aaaaaaaaaaa1"
    led.entries[ref] = LedgerEntry(
        ref=ref,
        kind="pair",
        website="example.com",
        url="https://example.com/a",
        title="https://example.com/a ~ https://example.com/b",
    )
    out = client_copy(f"Twins [{ref}].\n", led.entries)
    line = "1. Pages compared: https://example.com/a and https://example.com/b (example.com)"
    assert line in out
    spans = _spans(line.removeprefix("1. "))
    assert [s.url for s in spans if s.url] == ["https://example.com/a", "https://example.com/b"]


def test_a_text_numbered_by_the_model_keeps_its_own_sources_list() -> None:
    text = (
        "Claim [1].\n\n**Sources**\n\n1. Analyst report [fact:page-2736e96a7a1c]\n"
        "2. Note `fact:theme-ffffffffff01`\n"
    )
    out = client_copy(text, ledger().entries)
    assert "Claim [1]." in out and out.count("## Sources") == 1
    assert "1. Analyst report ([Analyst report 2026 | Example (example.com)]" in out
    assert "2. Note\n" in out + "\n" and not leaks(out)


def test_values_that_only_look_like_ids_stay() -> None:
    text = (
        "Product sku-1a2b3c4d5e6f is out of stock. Use the IndexNow key "
        "`0f8e7d6c5b4a39281706f5e4d3c2b1a0`. Key fact:72% of buyers agree.\n\n"
        "```yaml\nsplit: chunk:2\n```\n"
    )
    assert client_copy(text, ledger().entries) == text


def test_a_recorded_evidence_hash_is_removed() -> None:
    out = client_copy("Proof (3b4f7174eb28d969e550) holds.\n", ledger().entries)
    assert out == "Proof holds.\n"


def test_plain_numbers_keep_the_model_s_list_when_codes_are_mixed_in() -> None:
    text = (
        "Claim [1]. Other [fact:issue-9f8e7d6c5b4a].\n\n**Sources**\n\n"
        "1. Analyst report [fact:page-2736e96a7a1c]\n2. H1 issue [fact:issue-9f8e7d6c5b4a]\n"
    )
    out = client_copy(text, ledger().entries)
    assert "Claim [1]. Other [3]." in out and out.count("## Sources") == 1
    assert "1. Analyst report ([Analyst report 2026" in out
    assert "\n3. More than one main heading" in out and not leaks(out)


def test_a_replaced_model_list_keeps_its_sources_without_a_code() -> None:
    text = (
        "Claim [fact:page-2736e96a7a1c].\n\n**Sources**\n\n"
        "1. Analyst report [fact:page-2736e96a7a1c]\n2. Gartner Magic Quadrant 2025\n"
    )
    out = client_copy(text, ledger().entries)
    assert "Claim [1]." in out and out.count("## Sources") == 1
    assert "\n2. Gartner Magic Quadrant 2025" in out and not leaks(out)


def test_code_blocks_are_not_tidied() -> None:
    sample = "```python\nprint( [1, 2])\n**Sources**\n```\n"
    out = client_copy("Claim [fact:page-2736e96a7a1c].\n\n" + sample, ledger().entries)
    assert sample in out and out.count("## Sources") == 1


def test_a_desktop_answer_with_its_own_list_and_a_later_section_stays_in_order() -> None:
    led = ledger()
    check = Verification(references=1, resolved=1, quotes_checked=0, passed=True)
    draft = (
        "Claim [fact:page-2736e96a7a1c].\n\n**Sources**\n\n1. Gartner 2025\n2. Forrester\n\n"
        "## Next steps\n\nDo X.\n"
    )
    saved = readable_version(draft, led).rstrip() + "\n" + sources_section(draft, led, check)
    out = client_copy(saved, led.entries)
    assert out.index("1. Gartner 2025") < out.index("## Next steps") < out.index("## Sources")
    assert "2. Forrester" in out and out.count("## Sources") == 1 and not leaks(out)


def test_a_model_list_under_a_sources_heading_is_recognised() -> None:
    coded = "Claim [fact:page-2736e96a7a1c].\n\n## Sources\n\n1. Report [fact:page-2736e96a7a1c]\n"
    out = client_copy(coded, ledger().entries)
    assert out.count("## Sources") == 1 and "Report [1]" not in out and not leaks(out)
    numbered = "Claim [1]. Other [fact:issue-9f8e7d6c5b4a].\n\n## Sources\n\n1. Gartner 2025\n"
    out = client_copy(numbered, ledger().entries)
    assert "Claim [1]. Other [2]." in out and out.count("## Sources") == 1
    assert "1. Gartner 2025" in out and "\n2. More than one main heading" in out


def test_backticked_codes_inside_brackets_and_codes_beside_their_words() -> None:
    out = client_copy(
        "One [`fact:page-2736e96a7a1c`]. "
        "Two [`fact:page-2736e96a7a1c`, `fact:issue-9f8e7d6c5b4a`]. "
        "Three [Revenue fact:page-2736e96a7a1c; Headcount fact:issue-9f8e7d6c5b4a].\n",
        ledger().entries,
    )
    assert "One [1]. Two [1, 2]." in out and "[ [" not in out
    assert "Three Revenue [1]; Headcount [2]." in out and not leaks(out)


def test_an_invented_code_beside_a_real_one_in_words_is_reported() -> None:
    led = ledger()
    text = "Rated A+ [see chunk:c-1a2b3c4d5e6f, chunk:nope].\n"
    check = verify_deliverable(normalize_citations(text, led.entries), led)
    assert check.unknown_refs == ["chunk:nope"] and not check.passed
    out = client_copy(text, led.entries)
    assert "chunk:nope" not in out and UNRECORDED_SOURCE in out


def test_punctuation_after_a_code_in_words_is_not_part_of_the_code() -> None:
    led = ledger()
    text = "A [fact:page-2736e96a7a1c: pricing page]. B [see fact:page-2736e96a7a1c.]\n"
    check = verify_deliverable(normalize_citations(text, led.entries), led)
    assert check.unknown_refs == [] and check.passed
    out = client_copy(text, led.entries)
    assert "A [1]: pricing page." in out and "B see [1]." in out
    assert UNRECORDED_SOURCE not in out and not leaks(out)


def test_a_geo_brief_source_never_shows_the_project_id() -> None:
    led = ledger()
    brief = LedgerEntry(
        ref="fact:geo_brief-0a0b0c0d0e0f",
        kind="geo_brief",
        website="acme-1a2b3c",
        title="GEO brief A001",
    )
    led.entries[brief.ref] = brief
    out = client_copy(f"Plan [{brief.ref}].\n", led.entries)
    assert "GEO brief A001" in out and "acme-1a2b3c" not in out and not leaks(out)


def test_a_mistyped_code_beside_a_real_one_outside_brackets_is_reported() -> None:
    led = ledger()
    for text in (
        "Rated A+ fact:page-2736e96a7a1c, fact:page-2736e96a7a1.\n",
        "Rated A+ `fact:page-2736e96a7a1c, fact:page-2736e96a7a1`.\n",
    ):
        check = verify_deliverable(normalize_citations(text, led.entries), led)
        assert check.unknown_refs == ["fact:page-2736e96a7a1"] and not check.passed
        out = client_copy(text, led.entries)
        assert "fact:" not in out and UNRECORDED_SOURCE in out
    plain = "Growth fact:72%, fact:other.\n"
    assert normalize_citations(plain, led.entries) == plain, "no real code: left as written"


def test_a_source_only_the_model_list_names_is_kept() -> None:
    text = "Claim [fact:page-2736e96a7a1c].\n\n**Sources**\n\n"
    text += "1. Model note [fact:page-2736e96a7a1c]\n"
    text += "2. Pricing comparison [fact:issue-9f8e7d6c5b4a]\n"
    out = client_copy(text, ledger().entries)
    assert "Claim [1]." in out and out.count("## Sources") == 1
    assert "2. Pricing comparison (" in out and "Model note" not in out and not leaks(out)


def test_a_bulleted_model_list_is_replaced_too() -> None:
    text = "Claim [fact:page-2736e96a7a1c].\n\n## Sources\n\n"
    text += "- Analyst report [fact:page-2736e96a7a1c]\n"
    out = client_copy(text, ledger().entries)
    assert out.count("## Sources") == 1 and "- Analyst report" not in out and not leaks(out)
