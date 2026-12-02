"""Route timing for ETAs: actions and downloads are recorded; the download estimate matches."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Response
from fastapi.testclient import TestClient

from src.core.eta import DEFAULTS, EtaBook, unit_of
from src.modules.content_processor.webapi.eta_timing import (
    download_kind,
    register_eta_timing,
    route_of,
)


def _app(book: EtaBook) -> FastAPI:
    app = FastAPI()
    register_eta_timing(app, book=lambda: book)

    @app.post("/api/projects/{project_id}/monitoring/recrawl")
    def recrawl(project_id: str) -> dict[str, str]:
        return {"ok": project_id}

    @app.post("/api/projects/{project_id}/research/gsc/import")
    def gsc(project_id: str) -> Response:
        return Response(status_code=409)

    @app.get("/api/projects/{project_id}/exports/{file_name}")
    def export(project_id: str, file_name: str) -> Response:
        return Response(
            b"x", headers={"Content-Disposition": f'attachment; filename="{file_name}"'}
        )

    @app.get("/api/projects/{project_id}/research")
    def research(project_id: str) -> dict[str, str]:
        return {"p": project_id}

    @app.get("/api/{rest:path}")
    def missing(rest: str) -> Response:
        return Response(status_code=404)

    return app


def test_timed_action_and_download_are_recorded(tmp_path: Path) -> None:
    book = EtaBook(tmp_path / "eta.json")
    client = TestClient(_app(book))
    assert client.post("/api/projects/p1/monitoring/recrawl").status_code == 200
    assert client.get("/api/projects/p1/exports/themes.xlsx").status_code == 200
    assert client.get("/api/projects/p1/research").status_code == 200  # not a download
    assert client.post("/api/projects/p1/research/gsc/import").status_code == 409  # failed
    measured = {k for k in book.kinds() if book.samples(k)}
    assert measured == {"recrawl_plan", "download:projects:exports:themes.xlsx"}


def test_download_kind_drops_ids_and_keeps_file_names() -> None:
    kind = download_kind(
        "/api/projects/{project_id}/exports/{file_name}",
        {"project_id": "abc", "file_name": "All.ZIP"},
    )
    assert kind == "download:projects:exports:all.zip"
    assert download_kind("/api/projects/{project_id}/analytics/workbook", {"project_id": "x"}) == (
        "download:projects:analytics:workbook"
    )


def test_download_estimate_uses_the_same_kind(tmp_path: Path) -> None:
    book = EtaBook(tmp_path / "eta.json")
    app = _app(book)
    client = TestClient(app)
    client.get("/api/projects/p1/exports/all.zip")
    answer = client.get(
        "/api/eta/download", params={"path": "/api/projects/p2/exports/all.zip"}
    ).json()
    assert answer["kind"] == "download:projects:exports:all.zip"
    assert answer["known"] is True and answer["samples"] == 1
    assert route_of(app, "GET", "/api/nothing/here") is None
    unknown = client.get("/api/eta/download", params={"path": "/api/nothing/here"}).json()
    assert unknown["kind"] == "download:other" and unknown["known"] is False


def test_new_kinds_have_cautious_defaults() -> None:
    for kind in ("lite_scan", "recrawl_plan", "gsc_import", "link_audit", "vitals"):
        assert kind in DEFAULTS
    book = EtaBook(Path("unused-eta.json"))
    assert (
        book.estimate("download:projects:exports:all.zip", 1).seconds == DEFAULTS["download:*zip"]
    )
    assert (
        book.estimate("download:projects:exports:themes.xlsx", 1).seconds == DEFAULTS["download:*"]
    )
    assert unit_of("vitals") == "pages"
