"""How long things take: a small, durable book of measured job times, and estimates from it.

Every long-running job of the app (a theme map build, a gap build, a monitoring check,
a research or backlinks pull, a project report, an analyst card, a Claude Desktop tool
call...) is timed when it succeeds and written down as seconds per unit of work (per
website, per page, per file). A new job of the same kind is estimated as the median of
the last `KEEP` rates times its units, so one slow outlier does not move the estimate
much. Before a kind has been measured, `DEFAULTS` gives a cautious starting value.

The book lives in `<app data>/eta.json`. Writes are serialised by a thread lock and
written through a temporary file that is swapped in, and each write re-reads the file
first, so a child process (the project report builder) and the web app can both add
to it. A missing, unreadable or corrupt file is treated as empty: an estimate is a
convenience and must never stop a job.

Kinds are plain strings. A `DEFAULTS` key may hold `*` wildcards (`tool:*`,
`card:*:claude`); a kind with no measurements of its own then borrows the pooled
measurements of every kind matching the same pattern before falling back to the
default (a card never run on Claude is estimated from the other cards run on Claude).
"""

from __future__ import annotations

import json
import os
import statistics
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any, Final, Literal

from src.core.logger import get_logger

__all__ = [
    "DEFAULTS",
    "GENERIC_DEFAULT",
    "KEEP",
    "UNITS",
    "Eta",
    "EtaBasis",
    "EtaBook",
    "eta_book",
    "eta_label",
    "reset_eta_books",
    "timed",
    "unit_of",
    "use_root",
]

_logger = get_logger("core.eta")

EtaBasis = Literal["measured", "default"]

FILE_NAME: Final = "eta.json"
KEEP: Final = 20
"""Rates kept per kind (the newest); the estimate is their median."""
GENERIC_DEFAULT: Final = 30.0
"""Seconds per unit for a kind that is neither measured nor in `DEFAULTS`."""

# Seconds per unit before anything was measured. Cautious on purpose: finishing early
# reassures, running past the estimate worries.
DEFAULTS: Final[dict[str, float]] = {
    "theme_map": 20.0,
    "gaps": 15.0,
    "monitoring_check": 20.0,
    "research_pull": 30.0,
    "research_import": 10.0,
    "page_report": 15.0,
    "backlinks_pull": 20.0,
    "ga4_pull": 15.0,
    "gsc_pull": 15.0,
    "project_reports": 0.5,
    "semantic_workbook": 0.3,
    "scrape": 30.0,
    "scrape_reports": 0.1,
    "knowledge_index": 0.5,
    "lite_scan": 30.0,
    "recrawl_plan": 20.0,
    "backlinks_import": 10.0,
    "ga4_import": 10.0,
    "gsc_import": 10.0,
    "competitors_import": 5.0,
    "urls_import": 5.0,
    "link_audit": 5.0,
    "vitals": 20.0,
    "download:*zip": 60.0,
    "download:*": 10.0,
    "card:*:pack": 15.0,
    "card:*:claude": 120.0,
    "tool:*": 3.0,
    "claude:compose": 20.0,
    "geo_build": 4.0,
    "geo_capture": 45.0,
    "topical_map": 300.0,
}

UNITS: Final[dict[str, str]] = {
    "theme_map": "websites",
    "gaps": "websites",
    "monitoring_check": "websites",
    "research_pull": "websites",
    "research_import": "files",
    "page_report": "reports",
    "backlinks_pull": "websites",
    "ga4_pull": "pulls",
    "gsc_pull": "pulls",
    "project_reports": "pages",
    "semantic_workbook": "pages",
    "scrape": "pages",
    "scrape_reports": "pages",
    "knowledge_index": "pages",
    "lite_scan": "scans",
    "recrawl_plan": "plans",
    "backlinks_import": "files",
    "ga4_import": "files",
    "gsc_import": "files",
    "competitors_import": "files",
    "urls_import": "files",
    "link_audit": "audits",
    "vitals": "pages",
    "download:*zip": "downloads",
    "download:*": "downloads",
    "card:*:pack": "runs",
    "card:*:claude": "runs",
    "tool:*": "calls",
    "claude:compose": "answers",
    "geo_build": "prompts",
    "geo_capture": "answers",
    "topical_map": "maps",
}
"""What one unit of each kind is (for people reading the estimates list)."""


def _pattern_of(kind: str) -> str | None:
    """The `DEFAULTS` key that covers this kind: itself, else the first wildcard match."""
    if kind in DEFAULTS:
        return kind
    return next((p for p in DEFAULTS if "*" in p and fnmatchcase(kind, p)), None)


def unit_of(kind: str) -> str:
    """What one unit of this kind is ("websites", "pages", ...; "units" when unknown)."""
    return UNITS.get(_pattern_of(kind) or "", "units")


def eta_label(seconds: float) -> str:
    """Plain words for a duration: "about 40 seconds", "about 3 minutes", "about 2 hours"."""
    s = max(float(seconds), 0.0)
    if s < 8:
        return "a few seconds"
    if s < 57.5:
        rounded = int(round(s / 5.0) * 5) if s >= 12.5 else int(round(s))
        return f"about {rounded} seconds"
    minutes = round(s / 60.0)
    if minutes < 60:
        return "about 1 minute" if minutes <= 1 else f"about {minutes} minutes"
    hours = round(s / 3600.0)
    if hours < 48:
        return "about 1 hour" if hours <= 1 else f"about {hours} hours"
    return f"about {round(s / 86400.0)} days"


@dataclass(frozen=True)
class Eta:
    """An estimate of how long a job of `kind` with `units` of work takes."""

    kind: str
    units: float
    seconds: float
    basis: EtaBasis
    samples: int

    @property
    def label(self) -> str:
        """The estimate in plain words."""
        return eta_label(self.seconds)

    def left(self, elapsed: float) -> float:
        """Seconds still to go after `elapsed` seconds (never below zero)."""
        return max(self.seconds - max(elapsed, 0.0), 0.0)

    def as_dict(self) -> dict[str, Any]:
        """For API answers and run events."""
        return {
            "kind": self.kind,
            "units": self.units,
            "seconds": round(self.seconds, 1),
            "label": self.label,
            "basis": self.basis,
            "samples": self.samples,
        }


class EtaBook:
    """Measured seconds per unit, per kind of job, kept in one JSON file."""

    def __init__(self, path: Path, *, keep: int = KEEP) -> None:
        """Bind to a file (created on the first record)."""
        self.path = Path(path)
        self.keep = keep
        self._lock = threading.Lock()
        self._cache: dict[str, list[float]] | None = None
        self._stamp: tuple[int, int] | None = None

    # -- the file ---------------------------------------------------------------------

    def _file_stamp(self) -> tuple[int, int] | None:
        try:
            stat = self.path.stat()
        except OSError:
            return None
        return (stat.st_mtime_ns, stat.st_size)

    def _read(self) -> dict[str, list[float]]:
        """Every kind's rates from the file; empty when missing or not readable."""
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        kinds = data.get("kinds") if isinstance(data, dict) else None
        if not isinstance(kinds, dict):
            return {}
        out: dict[str, list[float]] = {}
        for kind, rows in kinds.items():
            if not isinstance(kind, str) or not isinstance(rows, list):
                continue
            rates = [
                float(r[0])
                for r in rows
                if isinstance(r, list) and r and isinstance(r[0], int | float) and r[0] >= 0
            ]
            if rates:
                out[kind] = rates[-self.keep :]
        return out

    def _rates(self) -> dict[str, list[float]]:
        """The file's rates, re-read only when the file changed (caller holds the lock)."""
        stamp = self._file_stamp()
        if self._cache is None or stamp != self._stamp:
            self._cache = self._read()
            self._stamp = stamp
        return self._cache

    def _write(self, rates: dict[str, list[float]]) -> None:
        now = datetime.now(UTC).isoformat(timespec="seconds")
        body = {
            "version": 1,
            "kinds": {k: [[round(r, 4), now] for r in v] for k, v in sorted(rates.items())},
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(f"{self.path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
        tmp.write_text(json.dumps(body, indent=1), encoding="utf-8")
        for attempt in range(10):
            try:
                os.replace(tmp, self.path)
                break
            except PermissionError:  # Windows: a reader has the file open for a moment
                if attempt == 9:
                    tmp.unlink(missing_ok=True)
                    raise
                time.sleep(0.02 * (attempt + 1))

    # -- recording and estimating ----------------------------------------------------

    def record(self, kind: str, seconds: float, units: float = 1) -> None:
        """Write down that a job of `kind` took `seconds` for `units` of work.

        Never raises: a book that cannot be written only loses this measurement.
        """
        if not kind or seconds < 0:
            return
        rate = float(seconds) / max(float(units), 1.0)
        with self._lock:
            try:
                rates = self._read()  # the newest file: another process may have added to it
                kept = [*rates.get(kind, []), rate][-self.keep :]
                rates[kind] = kept
                self._write(rates)
                self._cache = rates
                self._stamp = self._file_stamp()
            except (OSError, ValueError, TypeError):
                _logger.warning("eta book %s not written for %s", self.path, kind, exc_info=True)

    def samples(self, kind: str) -> list[float]:
        """The kept rates of exactly this kind, oldest first."""
        with self._lock:
            return list(self._rates().get(kind, []))

    def estimate(self, kind: str, units: float = 1) -> Eta:
        """How long a job of `kind` with `units` of work should take."""
        amount = max(float(units), 1.0)
        pattern = _pattern_of(kind)
        with self._lock:
            rates = self._rates()
            own = rates.get(kind, [])
            if not own and pattern is not None and "*" in pattern:
                own = [r for k, v in rates.items() if fnmatchcase(k, pattern) for r in v]
        if own:
            return Eta(kind, float(units), statistics.median(own) * amount, "measured", len(own))
        default = DEFAULTS.get(pattern, GENERIC_DEFAULT) if pattern else GENERIC_DEFAULT
        return Eta(kind, float(units), default * amount, "default", 0)

    def kinds(self) -> list[str]:
        """Every kind measured so far plus every exact (non-wildcard) default kind, sorted."""
        with self._lock:
            measured = set(self._rates())
        return sorted(measured | {k for k in DEFAULTS if "*" not in k})


# -- the process-wide books ----------------------------------------------------------

_BOOKS: dict[str, EtaBook] = {}
_BOOKS_LOCK = threading.Lock()
_ROOT_OVERRIDE: Path | None = None


def use_root(root: Path | None) -> None:
    """Make `eta_book()` without a root use this folder (tests); None restores the setting."""
    global _ROOT_OVERRIDE  # noqa: PLW0603 - one switch for the whole process
    _ROOT_OVERRIDE = Path(root) if root is not None else None


def reset_eta_books() -> None:
    """Forget every open book (tests)."""
    with _BOOKS_LOCK:
        _BOOKS.clear()


def eta_book(root: Path | None = None) -> EtaBook:
    """The book of an app data folder (default: the override, else `CP_APP_DATA_ROOT`).

    Jobs that know their project store pass its root, so tests with a temporary store
    keep their measurements there.
    """
    if root is None:
        if _ROOT_OVERRIDE is not None:
            root = _ROOT_OVERRIDE
        else:
            from src.core.config import get_settings

            root = get_settings().cp_app_data_root
    key = str(Path(root))
    with _BOOKS_LOCK:
        book = _BOOKS.get(key)
        if book is None:
            book = EtaBook(Path(root) / FILE_NAME)
            _BOOKS[key] = book
        return book


@contextmanager
def timed(
    kind: str,
    units: float = 1,
    *,
    book: EtaBook | None = None,
    clock: Callable[[], float] = time.monotonic,
) -> Iterator[Eta]:
    """Time the block and record it when it ends without an error; yields the estimate."""
    target = book if book is not None else eta_book()
    estimate = target.estimate(kind, units)
    started = clock()
    yield estimate
    target.record(kind, clock() - started, units)
