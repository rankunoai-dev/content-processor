"""Read a prompt-tracker report (Excel or CSV) into tracker rows.

Known layouts are recognised by their headers (the team's Hong Kong and Canada reports);
any other layout is read with a column mapping given by the person (field -> header).
Rates such as "1 of 2 (50%)" give the number of runs; citation cells such as
"1. hsbc.com.hk - https://..." give each run's sources in order.
"""

from __future__ import annotations

import csv
import hashlib
import io
import re
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime
from typing import Any, Final
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from src.modules.geo.models import CitedUrl, TrackerImport, TrackerRow

__all__ = [
    "FIELDS",
    "TrackerImportError",
    "detect_mapping",
    "domain_of",
    "normalise_url",
    "parse_citations",
    "parse_rate",
    "read_tracker",
]

_MAX_ROWS: Final = 20_000


class TrackerImportError(ValueError):
    """The file cannot be read as a tracker report (the message says why, in plain words)."""


# Field -> header names that mean it (compared lower-case, spaces collapsed).
FIELDS: Final[dict[str, tuple[str, ...]]] = {
    "topic": ("section", "topic", "category", "theme", "prompt group"),
    "prompt": ("prompt", "query", "question", "prompt text"),
    "platform": ("platform", "engine", "ai platform", "llm", "surface"),
    "client_cited": ("client brand cited", "brand cited", "client cited", "cited"),
    "client_cited_rate": ("client brand citation rate", "citation rate", "client citation rate"),
    "client_mentioned": (
        "client brand mentioned",
        "brand mentioned",
        "client mentioned",
        "mentioned",
    ),
    "client_mentioned_rate": ("client brand mention rate", "mention rate", "client mention rate"),
    "competitor_cited": ("competitor brand cited", "competitor cited"),
    "competitor_cited_rate": ("competitor brand citation rate", "competitor citation rate"),
    "competitor_mentioned": ("competitor brand mentioned", "competitor mentioned"),
    "competitor_mentioned_rate": ("competitor brand mention rate", "competitor mention rate"),
    "citations_1": (
        "citations - first run",
        "citations run 1",
        "citations (run 1)",
        "citations 1",
        "sample 1 citations",
    ),
    "citations_2": (
        "citations - second run",
        "citations run 2",
        "citations (run 2)",
        "citations 2",
        "sample 2 citations",
    ),
    "citations_both": ("citations in both", "common citations"),
    "overlap": ("citation overlap (%)", "citation overlap", "overlap"),
    "client_snippet_1": ("client brand mention snippet - first run", "client snippet run 1"),
    "client_snippet_2": ("client brand mention snippet - second run", "client snippet run 2"),
    "competitor_snippet_1": ("competitor brand mention snippet - first run",),
    "competitor_snippet_2": ("competitor brand mention snippet - second run",),
    "answer_1": (
        "full response - first run",
        "response run 1",
        "answer run 1",
        "full response 1",
        "response 1",
    ),
    "answer_2": (
        "full response - second run",
        "response run 2",
        "answer run 2",
        "full response 2",
        "response 2",
    ),
    "media_outlet": ("media outlet",),
    "note": ("note", "notes", "comment"),
}
_REQUIRED: Final = ("prompt", "platform")
_LAYOUTS: Final = {
    "prompt tracker (Hong Kong layout)": (
        "citations - first run",
        "full response - first run",
        "client brand citation rate",
    ),
}
_TRACKING_PARAMS = re.compile(r"^(utm_[a-z]+|gclid|fbclid|msclkid|srsltid|mc_[a-z]+|ref|ref_src)$")
_RATE = re.compile(r"(\d+)\s*(?:of|/)\s*(\d+)")
_CITE_LINE = re.compile(r"^\s*(?:(\d+)[.)]\s*)?(?:([^\s]+)\s+[-–—]\s+)?(https?://\S+)")
_PLATFORM_NAMES: Final = {
    "chatgpt": "ChatGPT Search",
    "chatgpt search": "ChatGPT Search",
    "openai": "ChatGPT Search",
    "google ai overview": "Google AI Overview",
    "google ai overviews": "Google AI Overview",
    "ai overview": "Google AI Overview",
    "aio": "Google AI Overview",
    "google ai mode": "Google AI Mode",
    "ai mode": "Google AI Mode",
    "copilot": "Copilot",
    "microsoft copilot": "Copilot",
    "bing copilot": "Copilot",
    "perplexity": "Perplexity",
    "gemini": "Gemini",
    "claude": "Claude",
}


def _key(header: object) -> str:
    return " ".join(str(header or "").lower().split())


def detect_mapping(headers: Iterable[object]) -> tuple[dict[str, str], str]:
    """Field -> header for the headers given, and the layout's name."""
    by_key = {_key(h): str(h) for h in headers if h is not None and str(h).strip()}
    mapping: dict[str, str] = {}
    for field, names in FIELDS.items():
        for name in names:
            if name in by_key and by_key[name] not in mapping.values():
                mapping[field] = by_key[name]
                break
    layout = next(
        (n for n, keys in _LAYOUTS.items() if all(k in by_key for k in keys)), "detected by header"
    )
    return mapping, layout


def normalise_url(url: str) -> str:
    """Lower-case host, no fragment, no tracking parameters, no trailing punctuation."""
    url = url.strip().rstrip(").,;]>\"'")
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        return url
    query = urlencode(
        [
            (k, v)
            for k, v in parse_qsl(parts.query, keep_blank_values=True)
            if not _TRACKING_PARAMS.match(k.lower())
        ]
    )
    return urlunsplit((parts.scheme, parts.netloc.lower(), parts.path or "/", query, ""))


def domain_of(url: str) -> str:
    """The host without www."""
    return (urlsplit(url).hostname or "").lower().removeprefix("www.")


def parse_citations(cell: object) -> list[CitedUrl]:
    """'1. hsbc.com.hk - https://...' lines (or bare URLs) as cited sources, in order."""
    out: list[CitedUrl] = []
    seen: set[str] = set()
    for line in str(cell or "").splitlines():
        m = _CITE_LINE.match(line)
        if not m:
            continue
        url = normalise_url(m.group(3))
        if url in seen:
            continue
        seen.add(url)
        out.append(
            CitedUrl(
                url=url,
                domain=domain_of(url),
                position=int(m.group(1)) if m.group(1) else len(out) + 1,
            )
        )
    return out


def parse_rate(cell: object) -> tuple[int, int] | None:
    """'1 of 2 (50%)' as (1, 2); None when the cell holds no rate."""
    m = _RATE.search(str(cell or ""))
    if not m:
        return None
    hits, runs = int(m.group(1)), int(m.group(2))
    return (min(hits, runs), runs) if runs > 0 else None


def _yes(cell: object) -> bool | None:
    text = str(cell or "").strip().lower()
    if text in ("yes", "y", "true", "1", "cited", "mentioned"):
        return True
    if text in ("no", "n", "false", "0"):
        return False
    return None


def _overlap(cell: object) -> float | None:
    m = re.search(r"(\d+(?:\.\d+)?)", str(cell or ""))
    return float(m.group(1)) if m else None


def _platform(cell: object) -> str:
    text = " ".join(str(cell or "").split())
    return _PLATFORM_NAMES.get(text.lower(), text)


def _text(cell: object) -> str:
    text = str(cell or "").strip()
    return "" if text in ("-", "n/a", "N/A", "None", "no data") else text


def _rows_of(file_name: str, data: bytes) -> Iterable[list[Any]]:
    name = file_name.lower()
    if name.endswith((".xlsx", ".xlsm")):
        import openpyxl  # type: ignore[import-untyped]

        try:
            book = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        except Exception as exc:  # noqa: BLE001 - any unreadable workbook
            raise TrackerImportError(
                f"The workbook could not be opened: {type(exc).__name__}"
            ) from None
        sheet = max(book.worksheets, key=lambda ws: ws.max_row or 0)
        return ([*r] for r in sheet.iter_rows(values_only=True))
    if name.endswith((".csv", ".tsv", ".txt")):
        text = data.decode("utf-8-sig", errors="replace")
        dialect = csv.excel_tab if name.endswith(".tsv") else csv.excel
        return csv.reader(io.StringIO(text), dialect)
    raise TrackerImportError("Upload the tracker as .xlsx or .csv.")


def read_tracker(
    project_id: str,
    file_name: str,
    data: bytes,
    *,
    mapping: Mapping[str, str] | None = None,
    created_by: str = "",
    now: datetime | None = None,
) -> TrackerImport:
    """The tracker rows of a report; raises `TrackerImportError` in plain words."""
    rows = iter(_rows_of(file_name, data))
    header: list[Any] | None = None
    for candidate in rows:
        if sum(1 for c in candidate if c not in (None, "")) >= 2:
            header = candidate
            break
    if header is None:
        raise TrackerImportError("The file has no header row.")
    detected, layout = detect_mapping(header)
    if mapping:
        detected = {**detected, **{k: v for k, v in mapping.items() if k in FIELDS and v}}
        layout = "mapped by hand"
    missing = [f for f in _REQUIRED if f not in detected]
    if missing:
        raise TrackerImportError(
            "No column found for " + " and ".join(missing) + ". Map the columns by hand "
            "(field -> header) and upload again."
        )
    position = {str(h): i for i, h in enumerate(header) if h is not None}
    index = {field: position[col] for field, col in detected.items() if col in position}

    def cell(raw: list[Any], field: str) -> object:
        i = index.get(field)
        return raw[i] if i is not None and i < len(raw) else None

    out: list[TrackerRow] = []
    warnings: list[str] = []
    for raw in rows:
        prompt = _text(cell(raw, "prompt"))
        platform = _platform(cell(raw, "platform"))
        if not prompt or not platform:
            continue
        if len(out) >= _MAX_ROWS:
            warnings.append(f"Only the first {_MAX_ROWS:,} rows were read.")
            break
        runs_cited = [parse_citations(cell(raw, f)) for f in ("citations_1", "citations_2")]
        answers = [_text(cell(raw, f)) for f in ("answer_1", "answer_2")]
        rate_c = parse_rate(cell(raw, "client_cited_rate"))
        rate_m = parse_rate(cell(raw, "client_mentioned_rate"))
        rate_cc = parse_rate(cell(raw, "competitor_cited_rate"))
        rate_cm = parse_rate(cell(raw, "competitor_mentioned_rate"))
        present = sum(
            1
            for i in range(2)
            if runs_cited[i] or answers[i] or (f"citations_{i + 1}" in index and i == 0)
        )
        runs = max([r[1] for r in (rate_c, rate_m, rate_cc, rate_cm) if r] or [max(present, 1)])

        def count(
            rate: tuple[int, int] | None, flag: str, raw: list[Any] = raw, runs: int = runs
        ) -> int | None:
            if rate is not None:
                return rate[0]
            yes = _yes(cell(raw, flag))
            return None if yes is None else (runs if yes else 0)

        row_id = "tr-" + hashlib.sha256(f"{prompt}\x1f{platform}".encode()).hexdigest()[:14]
        out.append(
            TrackerRow(
                row_id=row_id,
                topic=_text(cell(raw, "topic")),
                prompt=prompt,
                platform=platform,
                runs=runs,
                client_cited_runs=count(rate_c, "client_cited"),
                client_mentioned_runs=count(rate_m, "client_mentioned"),
                competitor_cited_runs=count(rate_cc, "competitor_cited"),
                competitor_mentioned_runs=count(rate_cm, "competitor_mentioned"),
                citations=[c for c in runs_cited[:runs] if c] if any(runs_cited) else [],
                both_runs=[c.url for c in parse_citations(cell(raw, "citations_both"))],
                overlap_pct=_overlap(cell(raw, "overlap")),
                client_snippets=[
                    s
                    for s in (_text(cell(raw, f)) for f in ("client_snippet_1", "client_snippet_2"))
                    if s
                ],
                competitor_snippets=[
                    s
                    for s in (
                        _text(cell(raw, f))
                        for f in ("competitor_snippet_1", "competitor_snippet_2")
                    )
                    if s
                ],
                answers=[a for a in answers[:runs] if a],
                media_outlets=[
                    m.strip() for m in _text(cell(raw, "media_outlet")).split(",") if m.strip()
                ],
                note=_text(cell(raw, "note")),
            )
        )
    if not out:
        raise TrackerImportError("No prompt rows were found under the header.")
    seen: dict[str, int] = {}
    for r in out:
        seen[r.row_id] = seen.get(r.row_id, 0) + 1
    repeated = sum(1 for n in seen.values() if n > 1)
    if repeated:
        warnings.append(
            f"{repeated} prompt and platform pair(s) appear more than once; each is kept."
        )
        counter: dict[str, int] = {}
        for r in out:
            counter[r.row_id] = counter.get(r.row_id, 0) + 1
            if seen[r.row_id] > 1:
                r.row_id = f"{r.row_id}-{counter[r.row_id]}"
    if "citations_1" not in index:
        warnings.append("No citation column was found: cited sources cannot be read.")
    if "answer_1" not in index:
        warnings.append("No answer column was found: mentions are taken from the tracker's flags.")
    moment = now or datetime.now(UTC)
    return TrackerImport(
        import_id=f"geo-{moment:%Y%m%d-%H%M%S}-{moment.microsecond // 1000:03d}",
        project_id=project_id,
        created_at=moment,
        created_by=created_by,
        file_name=file_name,
        layout=layout,
        mapping=detected,
        rows=out,
        warnings=warnings,
    )
