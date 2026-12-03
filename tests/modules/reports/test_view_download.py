"""Downloading what a screen shows, in each format."""

from __future__ import annotations

import io
import json
import zipfile
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.modules.reports import view
from src.modules.reports.api import _MEDIA, formats
from src.modules.reports.view import register_view_route

VIEW: dict[str, Any] = {
    "title": "GEP, Research",
    "tables": [
        {
            "name": "Keywords",
            "columns": ["Keyword", "Searches", "Searches"],
            "rows": [["procurement", 5400, 1.5], ["=1+1", None, True]],
        }
    ],
}


@pytest.fixture
def client() -> TestClient:
    app = FastAPI()
    register_view_route(app, offered=formats(), media=_MEDIA)
    return TestClient(app)


def test_every_format_carries_the_rows(client: TestClient) -> None:
    excel = client.post("/api/exports/view.xlsx", json=VIEW)
    assert excel.status_code == 200
    assert "GEP_Research_" in excel.headers["content-disposition"]
    with zipfile.ZipFile(io.BytesIO(excel.content)) as book:
        assert "procurement" in book.read("xl/worksheets/sheet1.xml").decode()
    text = client.post("/api/exports/view.csv", json=VIEW).content.decode("utf-8-sig")
    assert text.splitlines()[0] == "Keyword,Searches,Searches (2)"
    assert "procurement,5400,1.5" in text
    assert "'=1+1" in text  # would run as a formula in Excel
    assert client.post("/api/exports/view.pdf", json=VIEW).content.startswith(b"%PDF-")
    data = json.loads(client.post("/api/exports/view.json", json=VIEW).content)
    assert data["tables"][0]["rows"][0]["Searches"] == 5400


def test_several_tables_as_csv_come_in_a_zip(client: TestClient) -> None:
    two = {**VIEW, "tables": VIEW["tables"] * 2}
    reply = client.post("/api/exports/view.csv", json=two)
    assert reply.headers["content-type"] == "application/zip"
    with zipfile.ZipFile(io.BytesIO(reply.content)) as archive:
        assert len(archive.namelist()) == 2


def test_text_longer_than_an_excel_cell_is_split_not_refused(client: TestClient) -> None:
    table = {"name": "Text", "columns": ["Text"], "rows": [["x" * 40_000], ["short"]]}
    reply = client.post("/api/exports/view.xlsx", json={"title": "t", "tables": [table]})
    assert reply.status_code == 200
    with zipfile.ZipFile(io.BytesIO(reply.content)) as book:
        assert "Text_part_2" in book.read("xl/worksheets/sheet1.xml").decode()


def test_refusals(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    assert client.post("/api/exports/view.exe", json=VIEW).status_code == 404
    assert client.post("/api/exports/view.csv", json={"title": "x"}).status_code == 422
    monkeypatch.setattr(view, "MAX_VIEW_BYTES", 10)
    assert client.post("/api/exports/view.csv", json=VIEW).status_code == 413
