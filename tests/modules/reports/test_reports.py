"""Downloads: every report in Excel, CSV, Word, PDF and JSON, one by one or all in a zip."""

from __future__ import annotations

import io
import json
import re
import time
import zipfile
from pathlib import Path

import pytest
from docx import Document
from fastapi.testclient import TestClient

from src.modules.content_processor.export.tabular import Table
from src.modules.content_processor.projects.runner import ScrapeRunner
from src.modules.content_processor.projects.security import TokenSigner
from src.modules.content_processor.webapi.app import create_app
from src.modules.gaps.service import build_project_gaps
from src.modules.monitoring.service import run_project_check
from src.modules.reports import writers
from src.modules.reports.catalog import REPORTS, build_report
from src.modules.reports.writers import Report, markdown_to_docx, markdown_to_pdf, write_report
from src.modules.research.service import pull_project
from src.modules.theming.service import build_project_themes
from tests.modules.analyst.conftest import World
from tests.modules.analyst.conftest import world as world  # noqa: F401 - the fixture
from tests.modules.research.test_research import ON, semrush
from tests.modules.theming.test_theming import themed as themed  # noqa: F401 - the fixture

WRITE = {"X-Requested-With": "content-processor"}


def _doc_text(data: bytes) -> str:
    doc = Document(io.BytesIO(data))
    cells = [c.text for t in doc.tables for r in t.rows for c in r.cells]
    return "\n".join([p.text for p in doc.paragraphs] + cells)


def _pdf_pages(data: bytes) -> list[str]:
    """The text of each page (pypdf), or one empty entry per page without it."""
    assert data.startswith(b"%PDF-")
    try:
        from pypdf import PdfReader
    except ImportError:  # pragma: no cover - pypdf is in the docs extra
        return [""] * len(re.findall(rb"/Type\s*/Page[^s]", data))
    return [page.extract_text() for page in PdfReader(io.BytesIO(data)).pages]


def test_writers_keep_every_row_in_excel_and_csv_and_say_what_word_shortens(
    tmp_path: Path,
) -> None:
    long = "x" * (writers.WORD_CELL + 50)
    rows = [{"Name": f"row {i}", "Text": long if i == 0 else "short"} for i in range(400)]
    wide = Table("Wide", [f"C{i}" for i in range(8)], [{f"C{i}": i for i in range(8)}])
    report = Report(
        "demo",
        "Demo report",
        "Built today",
        ["One line."],
        [Table("Rows", ["Name", "Text"], rows), wide],
    )

    xlsx = write_report(report, "xlsx", tmp_path, "demo")
    with zipfile.ZipFile(xlsx) as book:
        assert "Rows" in book.read("xl/workbook.xml").decode()
        assert "row 399" in book.read("xl/worksheets/sheet1.xml").decode()
    csvs = write_report(report, "csv", tmp_path, "demo")
    assert csvs.suffix == ".zip"
    with zipfile.ZipFile(csvs) as archive:
        assert archive.namelist() == ["01_Rows.csv", "02_Wide.csv"]
        assert archive.read("01_Rows.csv").decode("utf-8-sig").count("\n") == 401
    single = Report("one", "One", "now", tables=[Table("Only", ["A"], [{"A": "=1+1"}])])
    one = write_report(single, "csv", tmp_path, "one")
    assert one.suffix == ".csv" and "'=1+1" in one.read_text(encoding="utf-8-sig")

    docx = write_report(report, "docx", tmp_path, "demo")
    text = _doc_text(docx.read_bytes())
    assert "Demo report" in text and "One line." in text and "row 299" in text
    assert "row 300" not in text
    assert f"first {writers.WORD_ROWS:,} of 400 rows" in text and "1 long cell(s) shortened" in text
    ids = Report(
        "ids",
        "Ids",
        "now",
        tables=[Table("T", ["Theme", "Theme id"], [{"Theme": "Pet", "Theme id": "th-1"}])],
    )
    id_text = _doc_text(write_report(ids, "docx", tmp_path, "ids").read_bytes())
    assert "Pet" in id_text and "th-1" not in id_text and "Theme id" not in id_text
    section = Document(str(docx)).sections[0]
    assert section.page_width > section.page_height  # an 8-column table turns the page


def test_json_keeps_every_row_the_full_text_and_the_raw_record(tmp_path: Path) -> None:
    long = "y" * (writers.WORD_CELL + 50)
    rows = [{"Name": f"row {i}", "Text": long if i == 0 else "short €"} for i in range(400)]
    report = Report(
        "demo",
        "Demo report",
        "Built today",
        ["One line."],
        [Table("Rows", ["Name", "Text", "Row id"], rows), Table("No columns", [], [])],
        data={"raw": [1, 2, 3]},
    )
    path = write_report(report, "json", tmp_path, "demo")
    assert path.suffix == ".json"
    body = json.loads(path.read_text(encoding="utf-8"))
    assert body["report"] == "demo" and body["summary"] == ["One line."]
    assert body["data"] == {"raw": [1, 2, 3]} and body["generated_at"]
    assert [t["name"] for t in body["tables"]] == ["Rows"]
    first = body["tables"][0]
    assert first["columns"] == ["Name", "Text", "Row id"] and len(first["rows"]) == 400
    assert first["rows"][0]["Text"] == long and first["rows"][1]["Text"] == "short €"
    bare = write_report(Report("x", "X", "now"), "json", tmp_path, "x")
    assert "data" not in json.loads(bare.read_text(encoding="utf-8"))


def test_pdf_has_the_word_limits_landscape_repeated_headers_and_page_numbers(
    tmp_path: Path,
) -> None:
    long = "x" * (writers.WORD_CELL + 50)
    rows = [{"Name": f"row {i}", "Text": long if i == 0 else "short"} for i in range(400)]
    wide = Table(
        "Wide",
        [f"Column {i}" for i in range(8)] + ["Row id"],
        [{f"Column {i}": i * 1.5 for i in range(8)} | {"Row id": "r1"}],
    )
    report = Report(
        "demo",
        "Demo & report",
        "Built today",
        ["One line."],
        [Table("Rows", ["Name", "Text"], rows), wide, Table("Empty", ["A"], [])],
    )
    pdf = write_report(report, "pdf", tmp_path, "demo")
    assert pdf.suffix == ".pdf"
    pages = _pdf_pages(pdf.read_bytes())
    assert len(pages) >= 5
    text = "\n".join(pages)
    if not text.strip():  # pragma: no cover - no pypdf
        return
    assert "Demo & report" in text and "One line." in text and "Built today" in text
    assert "row 299" in text and "row 300" not in text
    assert f"first {writers.WORD_ROWS:,} of 400 rows" in text and "1 long cell(s) shortened" in text
    assert "Row id" not in text and "r1" not in text and "Nothing to list" in text
    assert all("Name" in page and "Text" in page for page in pages[:4])  # header on every page
    assert all(f"Page {n}" in page for n, page in enumerate(pages, start=1))
    from pypdf import PdfReader

    box = PdfReader(str(pdf)).pages[0].mediabox
    assert box.width > box.height  # a 9-column table turns the page

    portrait = write_report(Report("p", "Portrait", "now", tables=[]), "pdf", tmp_path, "p")
    box = PdfReader(str(portrait)).pages[0].mediabox
    assert box.height > box.width


def test_pdf_shows_missing_glyphs_as_question_marks_and_says_so(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(writers.PDF_FONT_SETTING, raising=False)
    report = Report(
        "hi",
        "\u0928\u092e\u0938\u094d\u0924\u0947 \u0926\u0941\u0928\u093f\u092f\u093e",
        "Built today",
        ["Chinese: \u4f60\u597d; fine: caf\u00e9 & <tag>"],
        [Table("T", ["Word"], [{"Word": "\u3053\u3093\u306b\u3061\u306f"}])],
    )
    pdf = write_report(report, "pdf", tmp_path, "hi")
    text = "\n".join(_pdf_pages(pdf.read_bytes()))
    if text.strip():
        assert "?????" in text and "<tag>" in text
        assert "character(s) in a script this PDF's font does not include" in text
    md_pdf = markdown_to_pdf(
        "# T\u00edtulo\n\n\u0391\u03bb\u03c6\u03b1 and **bold**\n", tmp_path / "md", "T\u00edtulo"
    )
    text = "\n".join(_pdf_pages(md_pdf.read_bytes()))
    if text.strip():
        assert "???? and bold" in text and "Markdown download has the full text" in text


def test_markdown_becomes_a_word_document(tmp_path: Path) -> None:
    md = (
        "# Executive briefing\n\n> **In short:** the client trails on pet insurance [1].\n\n"
        "## Findings\n- **Pet** cover missing\n1. Write a pillar\n\n"
        "| Theme | Pages |\n|---|---|\n| Pet | 3 |\n\n"
        "Plain text with a [link](https://example.com/pet) and `code`.\n---\n"
    )
    path = markdown_to_docx(md, tmp_path / "brief", "Briefing")
    doc = Document(str(path))
    styles = [p.style.name for p in doc.paragraphs]
    assert "Heading 1" in styles and "List Bullet" in styles and "List Number" in styles
    text = _doc_text(path.read_bytes())
    assert "a link and code." in text and "Pet" in text and "3" in text
    assert "**" not in text and "`" not in text and "|" not in text
    links = [r.target_ref for r in doc.part.rels.values() if r.reltype.endswith("/hyperlink")]
    assert links == ["https://example.com/pet"], "the link is a real hyperlink"

    pdf = markdown_to_pdf(md + "```\nx = 1 < 2\n```\n", tmp_path / "brief", "Briefing")
    text = "\n".join(_pdf_pages(pdf.read_bytes()))
    if text.strip():
        assert "Executive briefing" in text and "In short:" in text and "1. Write a pillar" in text
        assert "link (https://example.com/pet)" in text and "x = 1 < 2" in text
        assert "**" not in text and "|" not in text and "Page 1" in text


def test_catalog_builds_from_each_module_and_says_what_is_missing(themed: World) -> None:
    pid = themed.project_id
    assert build_report("themes", themed.store, pid) is None
    overview = build_report("overview", themed.store, pid)
    assert overview is not None and {t.name for t in overview.tables} == {"Websites", "Scrapes"}
    assert {r["Website"] for r in overview.tables[0].rows} == {"Example Life", "Rival"}
    build_project_themes(themed.store, themed.access, pid)
    pull_project(themed.store, themed.access, pid, ON, http=semrush)
    run_project_check(themed.store, themed.access, pid)
    build_project_gaps(themed.store, themed.access, pid)
    for key in ("themes", "research", "competitors", "monitoring", "monitoring_history", "gaps"):
        report = build_report(key, themed.store, pid)
        assert report is not None and report.tables and report.subtitle, key
    competitors = build_report("competitors", themed.store, pid)
    assert competitors is not None
    assert {r["Website"] for r in competitors.tables[0].rows} >= {"bigsure.com", "rival.com"}
    monitoring = build_report("monitoring", themed.store, pid)
    assert monitoring is not None and monitoring.data["check_id"]
    names = [t.name for t in monitoring.tables]
    for sheet in ("Competitor moves", "Price changes", "Template changes"):
        assert sheet in names
    run_project_check(themed.store, themed.access, pid)
    history = build_report("monitoring_history", themed.store, pid)
    assert history is not None
    assert [t.name for t in history.tables] == ["Checks", "All alerts", "Recurring alerts"]
    assert len(history.tables[0].rows) == 2 and "2 check(s)" in history.summary[0]
    assert build_report("analyst", themed.store, pid) is None  # no runner given
    with pytest.raises(KeyError):
        build_report("nope", themed.store, pid)
    assert all(d.missing for d in REPORTS if d.key != "overview")


def test_api_downloads(themed: World, tmp_path: Path) -> None:
    signer = TokenSigner(b"k" * 32)
    exports = tmp_path / "exports"
    exports.mkdir()
    app = create_app(
        exports,
        projects=(themed.store, ScrapeRunner(themed.store), signer),
        knowledge=themed.access,
        analyst=themed.runner(enabled=False),
    )
    client = TestClient(app, base_url="http://127.0.0.1")
    pid = themed.project_id
    base = f"/api/projects/{pid}/exports"
    listed = client.get(base).json()
    assert [f["key"] for f in listed["formats"]] == ["xlsx", "csv", "docx", "pdf", "json"]
    assert [f["label"] for f in listed["formats"]] == ["Excel", "CSV", "Word", "PDF", "JSON"]
    by = {r["key"]: r for r in listed["reports"]}
    assert set(by) == {d.key for d in REPORTS}
    assert by["overview"]["available"] and not by["themes"]["available"]
    assert by["themes"]["missing"].startswith("Build the theme map")
    missing = client.get(f"{base}/themes.xlsx")
    assert missing.status_code == 404 and "Build the theme map" in missing.json()["detail"]
    assert client.get(f"{base}/nope.xlsx").status_code == 404
    assert client.get(f"{base}/overview.html").status_code == 404
    assert client.get("/api/projects/zzz/exports").status_code == 404

    build_project_themes(themed.store, themed.access, pid)
    excel = client.get(f"{base}/themes.xlsx")
    assert excel.status_code == 200 and excel.content[:2] == b"PK"
    assert "_themes_" in excel.headers["content-disposition"]
    word = client.get(f"{base}/themes.docx")
    assert word.status_code == 200 and "themes" in _doc_text(word.content).lower()
    pdf = client.get(f"{base}/themes.pdf")
    assert pdf.status_code == 200 and pdf.headers["content-type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF-") and ".pdf" in pdf.headers["content-disposition"]
    data = client.get(f"{base}/themes.json")
    assert data.status_code == 200 and data.headers["content-type"] == "application/json"
    assert data.json()["report"] == "themes" and data.json()["tables"]
    csv = client.get(f"{base}/overview.csv")
    assert csv.status_code == 200 and csv.headers["content-type"] == "application/zip"

    token, _ = signer.issue(pid)
    started = client.post(
        f"/api/projects/{pid}/analyst/runs",
        json={"card": "eeat-trust-audit"},
        headers={**WRITE, "X-Project-Token": token},
    ).json()
    run_base = f"/api/projects/{pid}/analyst/runs/{started['run_id']}"
    for _ in range(100):
        if client.get(run_base).json()["record"]["status"] == "finished":
            break
        time.sleep(0.05)
    md = client.get(f"{run_base}/result/result.md")
    assert md.status_code == 200 and b"# Context pack" in md.content
    card_word = client.get(f"{run_base}/result/result.docx")
    assert card_word.status_code == 200 and "Context pack" in _doc_text(card_word.content)
    card_pdf = client.get(f"{run_base}/result/result.pdf")
    assert card_pdf.status_code == 200 and card_pdf.content.startswith(b"%PDF-")
    assert client.get(f"{run_base}/result/result.html").status_code == 404

    # what a screen shows: allowed from the web app only
    view = {"title": "T", "tables": [{"name": "A", "columns": ["B"], "rows": [[1]]}]}
    assert client.post("/api/exports/view.csv", json=view, headers=WRITE).status_code == 200
    assert client.post("/api/exports/view.csv", json=view).status_code == 403

    everything = client.get(f"{base}/all.zip")
    assert everything.status_code == 200
    with zipfile.ZipFile(io.BytesIO(everything.content)) as archive:
        names = archive.namelist()
        readme = archive.read("README.txt").decode()
    assert sum(1 for n in names if "_themes_" in n) == 5  # xlsx, csv, docx, pdf, json
    assert sum(1 for n in names if "_analyst_" in n) == 5
    assert any(n.endswith(".pdf") for n in names) and "PDF are for reading" in readme
    assert any(n.endswith(".json") for n in names)
    assert "Not included yet:" in readme and "Gaps: Build the gap analysis" in readme
