"""Disk-backed shared capture cache across projects, plus business-line slicing.

Stores full, unfiltered platform responses by `(platform, key)` under
`<app_data>/capture_cache/<platform>/<key>.json` so multiple projects targeting
different business lines of the same website reuse recent captures at $0.
"""

from __future__ import annotations

import os
import re
import threading
import time
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from pydantic import Field

from src.core.schemas import StrictModel

__all__ = [
    "CaptureCache",
    "CaptureEntry",
    "cache_for",
    "domain_key",
    "slice_keywords_for_project",
]

_SAFE = re.compile(r"[^a-z0-9._-]+")


def domain_key(website: str, scope: str = "") -> str:
    """Normalized filename stem for a domain (and optional scope like `us`)."""
    raw = website.strip().lower()
    if "://" in raw:
        raw = urlsplit(raw).hostname or raw
    raw = raw.split("/", 1)[0].removeprefix("www.")
    base = _SAFE.sub("-", raw).strip("-") or "site"
    if scope:
        sc = _SAFE.sub("-", scope.strip().lower()).strip("-")
        return f"{base}__{sc}" if sc else base
    return base


class CaptureEntry(StrictModel):
    """One cached platform response."""

    platform: str
    key: str
    domain: str
    scope: str = ""
    captured_at: datetime
    ttl_days: int = Field(default=14, ge=0)
    source: str = "api"
    payload: dict[str, Any]


class CaptureCache:
    """Thread-safe, atomic JSON store under `<app_data>/capture_cache`."""

    def __init__(self, root: Path) -> None:
        """Bind to `<root>` (typically `<app_data>/capture_cache`)."""
        self.root = Path(root)
        self._lock = threading.Lock()

    def _path(self, platform: str, key: str) -> Path:
        p_clean = _SAFE.sub("-", platform.strip().lower()).strip("-") or "other"
        k_clean = _SAFE.sub("-", key.strip().lower()).strip("-") or "item"
        return self.root / p_clean / f"{k_clean}.json"

    def get_fresh(
        self,
        platform: str,
        key: str,
        *,
        max_age_days: int | None = None,
        now: datetime | None = None,
    ) -> CaptureEntry | None:
        """Return the cached entry when within TTL, else None."""
        path = self._path(platform, key)
        if not path.is_file():
            return None
        try:
            with self._lock:
                entry = CaptureEntry.model_validate_json(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        ttl = entry.ttl_days if max_age_days is None else max_age_days
        if ttl <= 0:
            return None
        moment = now or datetime.now(UTC)
        captured = (
            entry.captured_at
            if entry.captured_at.tzinfo is not None
            else entry.captured_at.replace(tzinfo=UTC)
        )
        if moment - captured > timedelta(days=ttl):
            return None
        return entry

    def put(self, entry: CaptureEntry) -> Path:
        """Write `entry` atomically."""
        path = self._path(entry.platform, entry.key)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
        with self._lock:
            tmp.write_text(entry.model_dump_json(), encoding="utf-8")
            for attempt in range(8):
                try:
                    os.replace(tmp, path)
                    break
                except PermissionError:
                    if attempt == 7:
                        tmp.unlink(missing_ok=True)
                        raise
                    time.sleep(0.02 * (attempt + 1))
        return path


def cache_for(projects_root: Path) -> CaptureCache:
    """Return the shared `CaptureCache` next to `<app_data>/projects`."""
    return CaptureCache(Path(str(projects_root)) / "capture_cache")


def _norm_url_path(url: str) -> str:
    parts = urlsplit(url.strip())
    host = (parts.hostname or "").lower().removeprefix("www.")
    path = (parts.path or "/").rstrip("/") or "/"
    return f"{host}{path}" if host else path


def slice_keywords_for_project(
    keywords: Sequence[Any],
    *,
    scraped_urls: Iterable[str] = (),
    topic_terms: Iterable[str] = (),
) -> list[Any]:
    """Filter a full domain keyword list to a project's business line when narrowed.

    Matches keywords whose ranking URL matches one of `scraped_urls` (or falls under
    its path prefixes) or whose keyword text contains one of `topic_terms`.
    If neither filter is non-empty, or if nothing matches at all, returns the full list
    so no project is left empty by an overly strict filter.
    """
    urls = {_norm_url_path(u) for u in scraped_urls if u}
    prefixes = tuple(
        sorted({p for u in urls if (p := u.split("/", 1)[1] if "/" in u else "") and p != "/"})
    )
    terms = tuple(t.strip().lower() for t in topic_terms if len(t.strip()) >= 3)
    if not urls and not terms:
        return list(keywords)
    matched: list[Any] = []
    for kw in keywords:
        kw_url = getattr(kw, "url", None) or (kw.get("url") if isinstance(kw, dict) else None)
        kw_text = (
            getattr(kw, "keyword", None)
            or (kw.get("keyword") if isinstance(kw, dict) else "")
            or ""
        ).lower()
        if kw_url:
            norm = _norm_url_path(str(kw_url))
            if norm in urls or (prefixes and any(f"/{p}" in norm for p in prefixes)):
                matched.append(kw)
                continue
        if terms and any(term in kw_text for term in terms):
            matched.append(kw)
    return matched if matched else list(keywords)
