"""Download what a screen shows: POST /api/exports/view.{format}.

The web app sends the tables on the screen (headings and cells as shown, every row and
not just the visible page) and gets them back as Excel, CSV, Word, PDF or JSON from the
same writers as the module reports. Nothing is read from the projects or stored, so any
signed-in viewer may use it; what they can download is what they could already see.

The body is read with a size limit, so one very large table cannot exhaust a small
server's memory.
"""

from __future__ import annotations

import shutil
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, ValidationError
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool

from src.modules.content_processor.export.tabular import (
    XLSX_CELL_LIMIT,
    Table,
    expand_split_column,
    utf16_len,
)
from src.modules.reports.writers import Format, Report, file_slug, write_report

__all__ = ["MAX_VIEW_BYTES", "VIEW_PATH", "ViewIn", "register_view_route", "view_report"]

VIEW_PATH: Final = "/api/exports/view"
MAX_VIEW_BYTES: Final = 20 * 1024 * 1024
"""Largest set of tables accepted (about 100,000 rows of a few short columns)."""


class ViewTable(BaseModel):
    """One table as the screen shows it."""

    name: str = Field(max_length=200)
    columns: list[str] = Field(min_length=1, max_length=200)
    rows: list[list[str | int | float | bool | None]]


class ViewIn(BaseModel):
    """The tables of one screen."""

    title: str = Field(max_length=300)
    tables: list[ViewTable] = Field(min_length=1, max_length=100)


def _headings(columns: list[str]) -> list[str]:
    """Headings made unique: rows are keyed by them."""
    out: list[str] = []
    for column in columns:
        name, n = column, 2
        while name in out:
            name, n = f"{column} ({n})", n + 1
        out.append(name)
    return out


def view_report(view: ViewIn) -> Report:
    """The screen's tables as a report the writers take."""
    tables = []
    for t in view.tables:
        columns = _headings(t.columns)
        rows = [dict(zip(columns, row, strict=False)) for row in t.rows]
        for column in list(columns):  # an Excel cell holds only so much text
            cells = (row.get(column) for row in rows)
            if any(isinstance(c, str) and utf16_len(c) > XLSX_CELL_LIMIT for c in cells):
                columns = expand_split_column(rows, columns, column)
        tables.append(Table(t.name, columns, rows))
    made = f"Downloaded {datetime.now(UTC):%d %b %Y %H:%M} UTC"
    return Report("view", view.title, made, tables=tables)


def register_view_route(app: FastAPI, *, offered: list[Format], media: dict[str, str]) -> None:
    """Add the route (before the app's catch-all routes)."""

    def write(body: bytes, fmt: Format, folder: Path) -> Path:
        view = ViewIn.model_validate_json(body)
        name = f"{file_slug(view.title)}_{datetime.now(UTC):%Y-%m-%d}"
        return write_report(view_report(view), fmt, folder, name)

    @app.post(VIEW_PATH + ".{fmt}")
    async def download_view(fmt: str, request: Request) -> FileResponse:
        chosen = next((f for f in offered if f == fmt), None)
        if chosen is None:
            raise HTTPException(status_code=404, detail="There is no such download format.")
        body = bytearray()
        async for chunk in request.stream():
            body += chunk
            if len(body) > MAX_VIEW_BYTES:
                raise HTTPException(
                    status_code=413,
                    detail="This table is too large to download in one go. Filter it first.",
                )
        folder = Path(tempfile.mkdtemp(prefix="cp-view-"))
        try:
            path = await run_in_threadpool(write, bytes(body), chosen, folder)
        except ValidationError:
            shutil.rmtree(folder, ignore_errors=True)
            raise HTTPException(
                status_code=422,
                detail="The table could not be read. Reload the page and try again.",
            ) from None
        except BaseException:
            shutil.rmtree(folder, ignore_errors=True)
            raise
        return FileResponse(
            path,
            filename=path.name,
            media_type=media.get(path.suffix.lstrip("."), "application/octet-stream"),
            content_disposition_type="attachment",
            background=BackgroundTask(shutil.rmtree, folder, ignore_errors=True),
        )
