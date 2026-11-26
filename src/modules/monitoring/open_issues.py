"""Ranking drops and client SEO regressions that are still true now (for Gaps).

A check reports what *changed* between two scrapes or two research snapshots, so the
next check says nothing about a page that stayed broken. Gaps tracks findings until
they are fixed, so it needs what is still wrong:

- **drops**: every client ranking drop in the project's recent checks (newest first,
  one per keyword), kept while the newest research snapshot still shows it down (out
  of the top 10 when it left the top 10; still `RANK_STEP`+ places below where it
  was). A keyword missing from a list cut at a line limit stays, marked uncertain.
- **regressions**: every client page regression in recent checks (newest first, one
  per page), kept while the client's latest scrape still shows it: noindex, the
  canonical pointing elsewhere, the structured-data types still absent, a block still
  unreadable. A page gone from the latest scrape is left out (that is a removed page).
  Images without alt text cannot be re-read without an inventory, so they are kept only
  from the newest comparison of that website.

Nothing is fetched; it reads saved checks, the latest research snapshot and the stamps
of the client's latest scrape.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from src.modules.content_processor.knowledge.catalog import url_key
from src.modules.content_processor.knowledge.models import PageStamp
from src.modules.monitoring.models import MonitorCheck, PageChange, RankSignal
from src.modules.monitoring.signals import RANK_STEP, TOP
from src.modules.research.models import ResearchSnapshot

__all__ = ["RECENT_CHECKS", "OpenIssues", "PageRegression", "open_issues", "still_dropped"]

RECENT_CHECKS = 12


@dataclass
class PageRegression:
    """A client page that is still worse for search engines than it was."""

    website: str
    url: str
    title: str | None
    regressions: list[str]
    severe: bool  # noindex or a canonical moved away
    is_pillar: bool
    seen_in: str  # the newest check that reported it


@dataclass
class OpenIssues:
    """What Gaps tracks from monitoring."""

    drops: list[RankSignal] = field(default_factory=list)
    regressions: list[PageRegression] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def _key(url: str | None) -> str:
    if not url:
        return ""
    return url_key(url if "://" in url else "https://" + url) or url


def still_dropped(drop: RankSignal, latest: ResearchSnapshot | None) -> RankSignal | None:
    """The drop as the newest snapshot shows it, or None when it recovered."""
    if latest is None or drop.before is None:
        return drop
    site = next((w for w in latest.websites if w.website == drop.website), None)
    if site is None:
        return drop  # the client website is not in this snapshot: nothing says it recovered
    row = next((r for r in site.keywords if r.keyword.casefold() == drop.keyword.casefold()), None)
    if row is None:
        return drop.model_copy(update={"after": None, "uncertain": not site.complete})
    # left the top 10: down while still outside it; otherwise: down while 5+ places lower
    down = row.position > TOP if drop.before <= TOP else row.position - drop.before >= RANK_STEP
    if not down:
        return None
    return drop.model_copy(update={"after": row.position, "url_after": row.url, "uncertain": False})


def _current(change: PageChange, stamp: PageStamp, newest: bool) -> list[str]:
    """The page's regressions that the latest scrape still shows."""
    if stamp.metadata_source != "stored_html":
        return []  # cannot tell from this scrape: not claimed either way
    out: list[str] = []
    if change.noindex == "added" and "noindex" in (stamp.robots_meta or "").casefold():
        out.append("now noindex")
    if change.canonical_moved and stamp.canonical and _key(stamp.canonical) != _key(stamp.url):
        out.append(f"canonical now points to {stamp.canonical}")
    if change.schema_broken and stamp.schema_org.unreadable_blocks > 0:
        out.append("structured data no longer readable")
    gone = [t for t in change.schema_removed if t not in set(stamp.schema_org.types)]
    if gone:
        out.append("structured data removed: " + ", ".join(gone))
    alt = change.images_missing_alt
    if newest and alt and alt[1] - alt[0] >= 3:
        out.append(f"images without alt text {alt[0]} → {alt[1]}")
    return out


def _stamps(path: Path | None) -> dict[str, PageStamp] | None:
    if path is None or not path.exists():
        return None
    out: dict[str, PageStamp] = {}
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                stamp = PageStamp.model_validate_json(line)
                out[_key(stamp.url)] = stamp
    return out


def open_issues(
    checks: list[MonitorCheck],
    latest_research: ResearchSnapshot | None,
    client_stamps: dict[str, Path | None],
) -> OpenIssues:
    """Drops and regressions still true now; `checks` newest first.

    `client_stamps` maps each client website to its latest scrape's stamps file (None
    when it has no scrape).
    """
    found = OpenIssues()
    seen_drops: set[tuple[str, str]] = set()
    for check in checks:
        signals = check.signals
        if signals is None or not signals.research_before:
            continue
        for drop in signals.rankings:
            key = (drop.website, drop.keyword.casefold())
            if drop.role != "client" or key in seen_drops:
                continue
            seen_drops.add(key)
            now = still_dropped(drop, latest_research)
            if now is not None:
                found.drops.append(now)
    loaded: dict[str, dict[str, PageStamp] | None] = {}
    newest_compared: dict[str, str] = {}
    seen_pages: set[str] = set()
    for check in checks:
        for diff in check.websites:
            if diff.role != "client" or diff.baseline_run is None:
                continue
            newest = newest_compared.setdefault(diff.website, check.check_id) == check.check_id
            if diff.website not in loaded:
                loaded[diff.website] = _stamps(client_stamps.get(diff.website))
                if loaded[diff.website] is None:
                    found.notes.append(
                        f"{diff.website}: no scrape to re-check SEO regressions against"
                    )
            stamps = loaded[diff.website]
            for change in diff.changed_pages:
                page = _key(change.url)
                if not change.seo_regressions or page in seen_pages:
                    continue
                seen_pages.add(page)
                if stamps is None:
                    continue
                stamp = stamps.get(page)
                if stamp is None:
                    continue  # no longer in the latest scrape
                still = _current(change, stamp, newest)
                if still:
                    found.regressions.append(
                        PageRegression(
                            website=diff.website,
                            url=change.url,
                            title=stamp.title or change.title,
                            regressions=still,
                            severe=any(
                                r == "now noindex" or r.startswith("canonical") for r in still
                            ),
                            is_pillar=change.is_pillar,
                            seen_in=check.check_id,
                        )
                    )
    return found
