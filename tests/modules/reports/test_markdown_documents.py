"""Markdown into Word and PDF: sized and styled tables, nested renumbered lists, inline marks."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from docx import Document
from docx.enum.section import WD_ORIENT
from docx.oxml.ns import qn

from src.modules.reports import writers
from src.modules.reports.writers import (
    _cells,
    _markdown_blocks,
    _plain,
    _spans,
    markdown_to_docx,
    markdown_to_pdf,
)
from tests.modules.reports.test_reports import _doc_text, _pdf_pages

LONG = "https://example.com/research-reports/a-very-long-report-address-indeed"
SAMPLE = """# Briefing with **bold** title

Text with *italic*, _under_, ***both***, ~~gone~~, `code`, \\*not italic\\* and a [link](https://example.com/a).

1. First **step**
   - sub point
2. Second step
   continued here

Between the lists.

1. Restarted list
2. Again

| Area | Evidence | Page |
|---|---|---|
| Analyst \\| recognition | **Win.** Proof [1, 6] | {LONG} |
| Short | x | y |

```mermaid
graph TD
```
""".replace("{LONG}", LONG)


def _spans_of(text: str) -> list[tuple[str, bool, bool, bool, str]]:
    return [(s.text, s.bold, s.italic, s.code, s.url) for s in _spans(text)]


def test_inline_marks_become_spans() -> None:
    assert _spans_of("**a** *b* _c_ `d` [e](https://x.io) \\*f\\*") == [
        ("a", True, False, False, ""),
        (" ", False, False, False, ""),
        ("b", False, True, False, ""),
        (" ", False, False, False, ""),
        ("c", False, True, False, ""),
        (" ", False, False, False, ""),
        ("d", False, False, True, ""),
        (" ", False, False, False, ""),
        ("e", False, False, False, "https://x.io"),
        (" ", False, False, False, ""),
        ("*", False, False, False, ""),
        ("f", False, False, False, ""),
        ("*", False, False, False, ""),
    ]
    assert _spans_of("**c *d***") == [("c ", True, False, False, ""), ("d", True, True, False, "")]
    assert _spans_of("snake_case_name and 2*3*4") == [
        ("snake_case_name and 2*3*4", False, False, False, "")
    ]
    assert _spans_of("see https://x.io/a.") == [
        ("see ", False, False, False, ""),
        ("https://x.io/a", False, False, False, "https://x.io/a"),
        (".", False, False, False, ""),
    ]


def test_escaped_pipes_stay_in_their_cell() -> None:
    assert _cells("| a \\| b | `c\\|d` | e |") == ["a | b", "`c|d`", "e"]


def test_lists_nest_by_indentation_and_continue_on_indented_lines() -> None:
    blocks = list(_markdown_blocks("1. one\n   - sub\n     more\n2. two\n    deeper text\n"))
    assert [(b.kind, b.level, b.text) for b in blocks] == [
        ("numbered", 0, "one"),
        ("bullet", 1, "sub more"),
        ("numbered", 0, "two deeper text"),
    ]


def test_word_document_is_client_ready(tmp_path: Path) -> None:
    path = markdown_to_docx(SAMPLE, tmp_path / "brief", "Briefing")
    doc = Document(str(path))
    text = _doc_text(path.read_bytes())
    assert "\u200b" not in text, "no hidden characters a client would copy with an address"
    for raw in ("**", "`", "~~", "\\|", "](", "_under_"):
        assert raw not in text, raw
    assert "Briefing with bold title" in text and "*not italic*" in text
    assert "Analyst | recognition" in text

    heading = doc.paragraphs[0]
    assert heading.style.name == "Heading 1"
    assert [r.bold for r in heading.runs if r.text == "bold"] == [True]

    links = [r.target_ref for r in doc.part.rels.values() if r.reltype.endswith("/hyperlink")]
    assert "https://example.com/a" in links
    assert LONG in links

    styles = [p.style.name for p in doc.paragraphs]
    assert "List Bullet 2" in styles
    numbered = [p for p in doc.paragraphs if p.style.name == "List Number"]
    ids = [p._p.pPr.numPr.numId.val for p in numbered]
    assert len(ids) == 4 and ids[0] == ids[1] != ids[2] == ids[3], "each list restarts"
    numbering = doc.part.numbering_part.element
    for num_id in {ids[0], ids[2]}:
        override = numbering.num_having_numId(num_id).lvlOverride_lst[0]
        assert override.startOverride.val == 1

    table = doc.tables[0]
    widths = [c.width for c in table.columns]
    assert len(set(widths)) == 3, "columns are sized by their content"
    assert widths[2] == max(widths)
    section = doc.sections[0]
    usable = section.page_width - section.left_margin - section.right_margin
    assert abs(sum(widths) - usable) < usable * 0.01
    header = table.rows[0]
    assert header._tr.trPr.find(qn("w:tblHeader")) is not None, "header repeats on each page"
    for cell in header.cells:
        assert cell._tc.tcPr.find(qn("w:shd")).get(qn("w:fill")) == "1F4E78"
        assert all(r.bold for r in cell.paragraphs[0].runs)
    sizes = {r.font.size.pt for c in table.rows[2].cells for r in c.paragraphs[0].runs}
    assert sizes == {9.0}

    code = [p for p in doc.paragraphs if p.text == "graph TD"]
    assert code and code[0].runs[0].font.name == "Consolas"
    assert section.orientation == WD_ORIENT.PORTRAIT


def test_a_wide_table_turns_the_page_landscape(tmp_path: Path) -> None:
    head = "| " + " | ".join(f"C{n}" for n in range(6)) + " |"
    wide = f"{head}\n|{'---|' * 6}\n| " + " | ".join("x" * 6) + " |\n"
    doc = Document(str(markdown_to_docx(wide, tmp_path / "wide", "Wide")))
    assert doc.sections[0].orientation == WD_ORIENT.LANDSCAPE


def test_pdf_gets_the_same_marks_lists_and_links(tmp_path: Path) -> None:
    pytest.importorskip("reportlab")
    pdf = markdown_to_pdf(SAMPLE, tmp_path / "brief", "Briefing")
    text = "\n".join(_pdf_pages(pdf.read_bytes()))
    if not text.strip():
        pytest.skip("pypdf is not installed")
    for raw in ("**", "`", "~~", "\\|"):
        assert raw not in text, raw
    assert "link (https://example.com/a)" in text
    assert "1. First step" in text and "1. Restarted list" in text
    assert "Analyst | recognition" in text
    assert "Briefing" in text and "run-" not in text


def test_a_list_split_by_a_paragraph_keeps_its_numbers(tmp_path: Path) -> None:
    split = "1. First\n\nA note between the items.\n\n2. Second\n3. Third\n"
    doc = Document(str(markdown_to_docx(split, tmp_path / "split", "Split")))
    numbered = [p for p in doc.paragraphs if p.style.name == "List Number"]
    numbering = doc.part.numbering_part.element
    starts = [
        numbering.num_having_numId(p._p.pPr.numPr.numId.val).lvlOverride_lst[0].startOverride.val
        for p in numbered
    ]
    assert starts == [1, 2, 2], "the list after the note goes on from 2"
    pytest.importorskip("reportlab")
    text = "\n".join(_pdf_pages(markdown_to_pdf(split, tmp_path / "split", "Split").read_bytes()))
    if text.strip():
        assert "2. Second" in text and "3. Third" in text and "1. Second" not in text


def test_links_keep_escaped_brackets_and_parentheses_in_the_address() -> None:
    text = "[\\[2026\\] Buyer guide](https://en.wikipedia.org/wiki/Bond_(finance)) after"
    assert _spans_of(text) == [
        ("[", False, False, False, "https://en.wikipedia.org/wiki/Bond_(finance)"),
        ("2026", False, False, False, "https://en.wikipedia.org/wiki/Bond_(finance)"),
        ("]", False, False, False, "https://en.wikipedia.org/wiki/Bond_(finance)"),
        (" Buyer guide", False, False, False, "https://en.wikipedia.org/wiki/Bond_(finance)"),
        (" after", False, False, False, ""),
    ]


def test_pdf_sizes_a_link_column_by_the_address_it_prints(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pytest.importorskip("reportlab")
    address = "https://example.com/" + "/".join(["segment-of-a-long-path"] * 11)
    assert len(address) > 250
    words = "A long sentence about the finding that fills the column. " * 6
    table = "| Finding | Detail | Notes | Link |\n|---|---|---|---|\n"
    table += f"| {words} | {words} | {words} | [Page]({address}) |\n" * 3
    widths_from: list[Any] = []
    measure = writers._column_widths

    def spy(header: Any, rows: Any, width: float) -> Any:
        widths_from.append([list(header), *[list(r) for r in rows]])
        return measure(header, rows, width)

    monkeypatch.setattr(writers, "_column_widths", spy)
    pdf = markdown_to_pdf(table, tmp_path / "links", "Links")
    assert pdf.exists() and len(widths_from) == 1, "the PDF table is sized once"
    used = widths_from[0]
    assert used[1][3] == f"Page ({address})", "the widths count the printed address"
    words_only = [row[:3] + ["Page"] for row in used[1:]]
    assert measure(used[0], used[1:], 500.0)[3] > measure(used[0], words_only, 500.0)[3]


def test_a_link_prints_its_address_once_whatever_its_marks() -> None:
    url = "https://example.com/guide"
    assert _plain(f"[\\[2026\\] Buyer guide]({url})", addresses=True) == (
        f"[2026] Buyer guide ({url})"
    )
    assert _plain(f"[**Buyer** guide]({url}) and [{url}]({url})", addresses=True) == (
        f"Buyer guide ({url}) and {url}"
    )


def test_pdf_link_address_appears_once(tmp_path: Path) -> None:
    pytest.importorskip("reportlab")
    url = "https://example.com/guide"
    pdf = markdown_to_pdf(f"1. [\\[2026\\] **Buyer** guide]({url})\n", tmp_path / "s", "S")
    text = "\n".join(_pdf_pages(pdf.read_bytes()))
    if text.strip():
        assert text.count(url) == 1 and "[2026] Buyer guide" in text


def test_headings_keep_a_closing_hash_that_is_part_of_a_word() -> None:
    blocks = list(_markdown_blocks("## Learn C#\n### Hire F# developers in C#\n## Closed ##\n"))
    assert [b.text for b in blocks] == ["Learn C#", "Hire F# developers in C#", "Closed"]


def test_double_underscores_inside_words_are_left_alone() -> None:
    for text in ("card__title and card__body", "the __utma and __utmz cookies", "__init__."):
        assert _plain(text) == text, text
    assert _spans_of("a __bold words__ here")[1] == ("bold words", True, False, False, "")


def test_a_bare_address_keeps_its_brackets() -> None:
    wiki = "https://en.wikipedia.org/wiki/Bond_(finance)"
    query = "https://example.com/list?filter[x]=1"
    assert [(x.text, x.url) for x in _spans(f"- see {wiki}, and {query}.") if x.url] == [
        (wiki, wiki),
        (query, query),
    ]
    assert [(x.text, x.url) for x in _spans(f"({wiki})") if x.url] == [(wiki, wiki)]


def test_a_relative_link_keeps_its_target_in_word_and_pdf(tmp_path: Path) -> None:
    text = "Add a link to [our pricing page](/pricing) and [the FAQ](#faq).\n"
    assert _plain(text.strip()) == "Add a link to our pricing page (/pricing) and the FAQ (#faq)."
    word = _doc_text(markdown_to_docx(text, tmp_path / "rel", "Rel").read_bytes())
    assert "our pricing page (/pricing)" in word and "the FAQ (#faq)" in word
    pytest.importorskip("reportlab")
    pdf = "\n".join(_pdf_pages(markdown_to_pdf(text, tmp_path / "rel", "Rel").read_bytes()))
    if pdf.strip():
        assert "our pricing page (/pricing)" in pdf and "(#faq)" in pdf


def test_a_line_break_inside_marks_keeps_the_marks() -> None:
    assert _spans_of("**a<br>b**") == [("a\nb", True, False, False, "")]
    assert _spans_of("[a<br>b](https://x.io)") == [("a\nb", False, False, False, "https://x.io")]
    assert _spans_of("`<h1>Foo<br>Bar</h1>`") == [("<h1>Foo<br>Bar</h1>", False, False, True, "")]


def test_code_and_links_in_a_word_header_stay_readable(tmp_path: Path) -> None:
    table = "| `title` | [Page](https://example.com/p) |\n|---|---|\n| a | b |\n"
    doc = Document(str(markdown_to_docx(table, tmp_path / "head", "Head")))
    header = doc.tables[0].rows[0]
    code_run = header.cells[0].paragraphs[0].runs[0]
    assert code_run.font.name == "Consolas" and code_run._r.rPr.find(qn("w:shd")) is None
    assert str(code_run.font.color.rgb) == "FFFFFF"
    link_colour = header.cells[1].paragraphs[0]._p.find(".//" + qn("w:color"))
    assert link_colour.get(qn("w:val")) == "FFFFFF"
    body_code = doc.tables[0].rows[1].cells[0].paragraphs[0].runs[0]
    assert body_code.text == "a"


def test_a_written_number_that_jumps_is_kept(tmp_path: Path) -> None:
    text = "1. Report A\n3. Report C\n4. Report D\n"
    doc = Document(str(markdown_to_docx(text, tmp_path / "jump", "Jump")))
    numbering = doc.part.numbering_part.element
    starts = [
        numbering.num_having_numId(p._p.pPr.numPr.numId.val).lvlOverride_lst[0].startOverride.val
        for p in doc.paragraphs
        if p.style.name == "List Number"
    ]
    assert starts == [1, 3, 3], "Report C starts a numbering at 3; D follows it"
    pytest.importorskip("reportlab")
    pdf = "\n".join(_pdf_pages(markdown_to_pdf(text, tmp_path / "jump", "Jump").read_bytes()))
    if pdf.strip():
        assert "3. Report C" in pdf and "4. Report D" in pdf and "2. Report C" not in pdf
