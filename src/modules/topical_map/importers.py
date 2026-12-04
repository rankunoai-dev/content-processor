"""Keyword exports people upload: Semrush, Ahrefs, Google Ads, Search Console, any list.

The file's kind is read from its column names, so nobody has to say which report it is.
Title lines above the header (Google Ads) and total rows below are skipped. CSV (UTF-8 or
UTF-16, comma, semicolon or tab) and XLSX (the first sheet with a keyword column).
"""

from __future__ import annotations

import csv
import io
import re
import zipfile
from collections.abc import Iterable
from datetime import datetime
from typing import Final, Literal
from urllib.parse import urlsplit

from pydantic import Field

from src.core.schemas import StrictModel

__all__ = ["KIND_WORDS", "ExportError", "ExportRow", "KeywordExport", "read_export"]

Kind = Literal["ads_terms", "ads_keywords", "positions", "search_console", "keywords", "pages"]
KIND_WORDS: Final[dict[str, str]] = {
    "ads_terms": "Google Ads search terms",
    "ads_keywords": "Google Ads keywords",
    "positions": "Organic positions (Semrush or Ahrefs)",
    "search_console": "Search Console queries",
    "keywords": "Keyword list",
    "pages": "List of website pages",
}
MAX_ROWS: Final = 300_000
_HEADER_LINES: Final = 25

_ALIASES: Final[dict[str, tuple[str, ...]]] = {
    "term": ("search term", "search terms"),
    "keyword": ("keyword", "keywords", "phrase", "query", "top queries", "search query"),
    "volume": ("search volume", "volume", "avg. monthly searches", "monthly searches", "sv"),
    "difficulty": ("keyword difficulty", "kd", "kd%", "kd %", "difficulty"),
    "cpc": ("cpc", "cpc (usd)", "cpc $", "avg. cpc"),
    "position": (
        "position",
        "current position",
        "best position",
        "average position",
        "avg. position",
        "avg position",
    ),
    "url": ("url", "current url", "best position url", "landing page", "page", "top pages"),
    "title": ("title", "page title"),
    "group": ("pillar (l2)", "cluster", "theme", "cluster name", "suite", "category"),
    "clicks": ("clicks", "url clicks"),
    "impressions": ("impressions", "impr."),
    "cost": ("cost", "cost (usd)", "spend"),
    "conversions": ("conversions", "conv."),
    "intent": ("intent", "intents", "keyword intents", "keyword intent"),
}


class ExportError(ValueError):
    """The file has no keyword column, or cannot be read."""


class ExportRow(StrictModel):
    """One keyword of an export (a value the file does not give stays `None`)."""

    keyword: str
    volume: int | None = None
    difficulty: float | None = None
    cpc: float | None = None
    position: float | None = None
    url: str = ""
    clicks: int | None = None
    impressions: int | None = None
    cost: float | None = None
    conversions: float | None = None
    title: str = ""
    group: str = ""


class KeywordExport(StrictModel):
    """One uploaded file, read."""

    upload_id: str = ""
    file_name: str
    kind: Kind
    website: str = Field(default="", description="Whose positions these are")
    uploaded_at: datetime
    rows: list[ExportRow] = Field(default_factory=list)
    skipped: int = 0

    @property
    def floor(self) -> int | None:
        """The lowest volume a list sorted by volume reaches (None when it is not sorted so).

        A website's positions sorted by volume hold every search it ranks for down to there:
        a bigger search missing from the list is not in the top 100.
        """
        volumes = [r.volume for r in self.rows if r.volume is not None]
        if self.kind != "positions" or len(volumes) < 500:
            return None
        return volumes[-1] if volumes == sorted(volumes, reverse=True) else None

    @property
    def kind_words(self) -> str:
        """The kind as people call it."""
        return KIND_WORDS[self.kind]


def _key(text: object) -> str:
    return re.sub(r"\s+", " ", str(text or "").strip().strip("﻿\"'").casefold())


def _number(value: object) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int | float):
        return float(value)
    text = str(value).strip()
    text = re.sub(r"[%$€£₹,\s]", "", text)
    if not text or text in {"-", "--", "n/a", "N/A"}:
        return None
    try:
        return float(text.lstrip("<>"))
    except ValueError:
        return None


def _csv_rows(data: bytes) -> list[list[object]]:
    utf16 = data[:2] in (b"\xff\xfe", b"\xfe\xff")
    text = data.decode("utf-16" if utf16 else "utf-8-sig", errors="replace")
    head = "\n".join(text.splitlines()[:_HEADER_LINES])
    delimiter = max((",", ";", "\t"), key=head.count)
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    out: list[list[object]] = []
    for row in reader:
        out.append(list(row))
        if len(out) > MAX_ROWS + _HEADER_LINES:
            break
    return out


def _xlsx_sheets(data: bytes) -> Iterable[list[list[object]]]:
    import openpyxl  # type: ignore[import-untyped]

    try:
        book = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except (zipfile.BadZipFile, KeyError, ValueError, OSError) as exc:
        raise ExportError("the Excel file could not be read") from exc
    for sheet in book:
        rows: list[list[object]] = []
        for row in sheet.iter_rows(values_only=True):
            rows.append(list(row))
            if len(rows) > MAX_ROWS + _HEADER_LINES:
                break
        yield rows


def _columns(header: list[object]) -> dict[str, int]:
    names = {_key(h): i for i, h in reversed(list(enumerate(header))) if _key(h)}
    found: dict[str, int] = {}
    for field, aliases in _ALIASES.items():
        for alias in aliases:
            if alias in names:
                found[field] = names[alias]
                break
    return found


def _find_header(rows: list[list[object]]) -> tuple[int, dict[str, int]] | None:
    for i, row in enumerate(rows[:_HEADER_LINES]):
        columns = _columns(row)
        if "url" in columns and "title" in columns:
            return i, columns
        if ("term" in columns or "keyword" in columns) and len(
            [c for c in row if str(c or "").strip()]
        ) >= 1:
            return i, columns
    return None


def _kind(columns: dict[str, int]) -> Kind:
    figures = {"volume", "position", "impressions", "cost", "term"} & set(columns)
    if "url" in columns and "title" in columns and not figures:
        return "pages"
    if "term" in columns:
        return "ads_terms"
    if "cost" in columns:
        return "ads_keywords"
    if "impressions" in columns and "volume" not in columns:
        return "search_console"
    if "position" in columns and "volume" in columns:
        return "positions"
    return "keywords"


def _host(url: str) -> str:
    return (urlsplit(url).hostname or "").removeprefix("www.")


def read_export(file_name: str, data: bytes, *, website: str = "", now: datetime) -> KeywordExport:
    """Read one upload; raises `ExportError` when it has no keyword column."""
    sheets = _xlsx_sheets(data) if data[:2] == b"PK" else [_csv_rows(data)]
    for rows in sheets:
        found = _find_header(rows)
        if found is None:
            continue
        start, columns = found
        kind = _kind(columns)
        out: list[ExportRow] = []
        skipped = 0
        for row in rows[start + 1 :]:

            def get(
                field: str, row: list[object] = row, columns: dict[str, int] = columns
            ) -> object:
                i = columns.get(field)
                return row[i] if i is not None and i < len(row) else None

            word = " ".join(str(get("term") or get("keyword") or "").split()).strip('"[]+')
            if kind == "pages":
                address = str(get("url") or "").split("#:~:")[0].strip()
                if address.startswith("http"):
                    count = _number(get("keyword"))
                    out.append(
                        ExportRow(
                            keyword="",
                            url=address,
                            title=" ".join(str(get("title") or "").split())[:300],
                            clicks=int(count) if count is not None else None,
                        )
                    )
                continue
            if not word or len(word) > 200 or word.casefold().startswith("total"):
                skipped += 1
                continue
            volume, clicks, impressions = (
                _number(get(f)) for f in ("volume", "clicks", "impressions")
            )
            url = str(get("url") or "").split("#:~:")[0].strip()
            out.append(
                ExportRow(
                    keyword=word.casefold(),
                    volume=int(volume) if volume is not None else None,
                    difficulty=_number(get("difficulty")),
                    cpc=_number(get("cpc")),
                    position=_number(get("position")),
                    url=url if url.startswith("http") else "",
                    clicks=int(clicks) if clicks is not None else None,
                    impressions=int(impressions) if impressions is not None else None,
                    cost=_number(get("cost")),
                    conversions=_number(get("conversions")),
                    group=" ".join(str(get("group") or "").split())[:120],
                )
            )
        if not out:
            continue
        site = website.casefold().removeprefix("www.")
        if not site and kind in ("positions", "search_console", "pages"):
            hosts = [_host(r.url) for r in out[:500] if r.url]
            site = max(set(hosts), key=hosts.count) if hosts else ""
        return KeywordExport(
            file_name=file_name[:300],
            kind=kind,
            website=site,
            uploaded_at=now,
            rows=out,
            skipped=skipped,
        )
    msg = (
        "no keyword column was found: upload a Semrush, Ahrefs, Google Ads or Search Console "
        "export, or a list with a Keyword column"
    )
    raise ExportError(msg)
