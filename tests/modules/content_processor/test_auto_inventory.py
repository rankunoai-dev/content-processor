"""Tests for automatic post-scrape SEO inventory and streaming/parallel inventory builds."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from src.modules.content_processor.knowledge.commands import inventory_file
from src.modules.content_processor.projects import runner
from tests.modules.content_processor.test_project_reports import page


def _write_records(path: Path) -> None:
    records = [
        page("https://www.example.com/a", ["Alpha"], "First page text about procurement."),
        page("https://www.example.com/b", ["Beta"], "Second page text about sourcing."),
        page("https://www.example.com/c", ["Gamma"], "Third page text about contracts."),
    ]
    path.write_text(
        "\n".join(r.model_dump_json() for r in records) + "\n",
        encoding="utf-8",
    )


def test_knowledge_subprocess_includes_inventory_step(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    records = tmp_path / "demo.records.jsonl"
    records.write_text("", encoding="utf-8")
    seen: list[tuple[str, list[str]]] = []

    def fake_run_cli(argv: list[str], **kwargs: Any) -> tuple[int, str]:
        seen.append((str(kwargs.get("step")), argv))
        return 0, ""

    monkeypatch.setattr(runner, "_run_cli", fake_run_cli)
    ok, msg = runner._knowledge_subprocess(records, "ns-demo")
    assert ok is True
    assert "ns-demo" in msg
    assert [step for step, _argv in seen] == ["stamp", "catalog", "index", "inventory"]
    assert seen[-1][1][:3] == ["inventory", "--records", str(records)]


def test_inventory_file_streaming_and_parallel_match(tmp_path: Path) -> None:
    records = tmp_path / "site.records.jsonl"
    _write_records(records)
    evidence_root = tmp_path / "evidence"
    evidence_root.mkdir()

    single = inventory_file(records, root=evidence_root, tenant="demo", workers=1)
    parallel = inventory_file(records, root=evidence_root, tenant="demo", workers=2)
    assert single is not None and parallel is not None
    assert [p.url for p in single.pages] == [
        "https://www.example.com/a",
        "https://www.example.com/b",
        "https://www.example.com/c",
    ]
    assert [p.url for p in parallel.pages] == [p.url for p in single.pages]
    assert [p.status for p in parallel.pages] == [p.status for p in single.pages]
