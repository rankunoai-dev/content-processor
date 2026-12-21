"""Can Google index this page? The Indexability Gate.

Every recommendation that picks a page (the page to keep, the page that should rank, the
page an AI answer should cite) is only worth making if Google can index that page. This
decides it for each scraped page, from what the scrape already holds plus the website's
robots.txt, and names the reason the way Search Console's Page Indexing report does, so an
analyst can check it there.

The checks run in the order Google meets them: robots.txt (Googlebot never fetches the
page, so a noindex on it is never seen), the answer status, a redirect, a soft 404, a
noindex, then a canonical that points elsewhere. The first that applies is the reason.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Final
from urllib.parse import urlsplit

from src.modules.content_processor.governor.robots_rules import RobotsTxt, availability

__all__ = [
    "GOOGLEBOT",
    "REASONS",
    "IndexVerdict",
    "RobotsFile",
    "index_verdict",
    "robots_files",
    "unread_robots",
]

GOOGLEBOT: Final = "Googlebot"
REASONS: Final[dict[str, str]] = {
    "indexable": "Can be indexed",
    "blocked_by_robots": "Blocked by robots.txt",
    "server_error": "Server error (5xx)",
    "unauthorized": "Blocked due to unauthorized request (401)",
    "forbidden": "Blocked due to access forbidden (403)",
    "not_found": "Not found (404)",
    "other_4xx": "Blocked due to other 4xx issue",
    "redirect": "Page with redirect",
    "soft_404": "Soft 404",
    "noindex": "Excluded by 'noindex' tag",
    "canonical_elsewhere": "Alternate page with proper canonical tag",
    "not_fetched": "Not fetched by the scrape (unknown)",
}
"""Reason code -> the words of Search Console's Page Indexing report."""


@dataclass(frozen=True)
class RobotsFile:
    """A host's robots.txt as fetched: the HTTP status (None: no answer) and its text."""

    status: int | None
    body: str = ""

    @property
    def unread(self) -> bool:
        """No usable answer to our request: none, 401, 403, 429 or a 5xx.

        Google itself would stop crawling the site on 429/5xx, and bot protection often
        answers the app with 401/403/429/5xx while Googlebot gets the file, so the app
        cannot tell: the robots.txt check is then left out and the report says so.
        """
        return self.status in (None, 401, 403, 429) or (
            self.status is not None and self.status >= 500
        )


@dataclass(frozen=True)
class IndexVerdict:
    """One page: whether Google can index it, and the first reason it cannot."""

    url: str
    indexable: bool
    reason: str
    detail: str = ""

    @property
    def label(self) -> str:
        """The reason in Search Console's words."""
        return REASONS[self.reason]


@lru_cache(maxsize=256)
def _parsed_robots(body: str) -> RobotsTxt:
    """Parse each robots.txt body once across all URLs on the host."""
    return RobotsTxt(body)


def _robots_verdict(url: str, robots: Mapping[str, RobotsFile]) -> tuple[str, str] | None:
    host = (urlsplit(url).hostname or "").lower()
    found = robots.get(host)
    if found is None or found.unread:
        # not checked, or our own request got no usable answer: that says nothing about
        # Google, so say nothing rather than guess (see RobotsFile.unread)
        return None
    if availability(found.status) == "allow_all":
        return None
    decided = _parsed_robots(found.body).match(GOOGLEBOT, url)
    if decided.allowed:
        return None
    return "blocked_by_robots", f"user-agent {decided.group or '*'}: {decided.rule}"


def _status_reason(status: int) -> str | None:
    if status >= 500:
        return "server_error"
    if status == 401:
        return "unauthorized"
    if status == 403:
        return "forbidden"
    if status in (404, 410):
        return "not_found"
    if status >= 400:
        return "other_4xx"
    return None


def index_verdict(
    url: str,
    *,
    status: int | None,
    final_url: str | None,
    robots: Mapping[str, RobotsFile],
    exclusion: str | None = None,
    robots_meta: Mapping[str, Iterable[str]] | None = None,
    canonical_status: str | None = None,
    canonical: str | None = None,
    fetched: bool = True,
) -> IndexVerdict:
    """The verdict for one page.

    `status` is the page's HTTP status (None when the scrape kept none: older scrapes),
    `exclusion` the stamp's reason a page left the knowledge base ('soft_404',
    'error_page'...), `robots_meta` the robots meta tags by bot name.
    """
    blocked = _robots_verdict(url, robots)
    if blocked is not None:
        return IndexVerdict(url, False, *blocked)
    if not fetched:
        return IndexVerdict(url, False, "not_fetched", "the scrape did not capture this page")
    if status is not None and (reason := _status_reason(status)) is not None:
        return IndexVerdict(url, False, reason, f"HTTP {status}")
    if final_url and final_url.rstrip("/") != url.rstrip("/"):
        return IndexVerdict(url, False, "redirect", f"ends at {final_url}")
    if exclusion == "soft_404":
        return IndexVerdict(url, False, "soft_404", "the page says it was not found")
    if exclusion == "error_page" and status is None:
        return IndexVerdict(url, False, "not_found", "the page is an error page")
    tags = {
        value.strip().lower()
        for bot, values in (robots_meta or {}).items()
        if bot.lower() in ("robots", "googlebot")
        for value in values
    }
    if tags & {"noindex", "none"}:
        return IndexVerdict(url, False, "noindex", ", ".join(sorted(tags)))
    if canonical_status in ("other_page", "other_site"):
        return IndexVerdict(url, False, "canonical_elsewhere", f"canonical: {canonical or '?'}")
    return IndexVerdict(url, True, "indexable")


def robots_files(
    urls: Iterable[str],
    fetch: Callable[[str], tuple[int | None, str]],
    *,
    pause_s: float = 2.0,
) -> dict[str, RobotsFile]:
    """The robots.txt of every host among `urls` (one request per host).

    An answer that is no use (none, a 429, a 5xx) is asked for once more after `pause_s`.
    """
    out: dict[str, RobotsFile] = {}
    for url in urls:
        parts = urlsplit(url)
        host = (parts.hostname or "").lower()
        if not host or host in out:
            continue
        where = f"{parts.scheme or 'https'}://{parts.netloc}/robots.txt"
        found = RobotsFile(*fetch(where))
        if found.unread:
            time.sleep(pause_s)
            found = RobotsFile(*fetch(where))
        out[host] = found
    return out


def unread_robots(robots: Mapping[str, RobotsFile]) -> list[str]:
    """The hosts whose robots.txt the app could not read, with the answer it got."""
    return [
        f"{host} ({'no answer' if f.status is None else f'HTTP {f.status}'})"
        for host, f in sorted(robots.items())
        if f.unread
    ]


def summarise(verdicts: Iterable[IndexVerdict]) -> dict[str, Any]:
    """Pages per reason, Search Console's words first."""
    counts: dict[str, int] = {}
    for v in verdicts:
        counts[v.label] = counts.get(v.label, 0) + 1
    return dict(sorted(counts.items(), key=lambda kv: -kv[1]))
