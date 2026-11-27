"""How long a scrape still takes, from the pages done, the pages left and the measured rate.

A scrape's own rate (its running seconds over the pages it has finished) is trusted more
the more pages it has done; until then the instance's rate over recent scrapes
(`ScrapeRunner.seconds_per_url`) fills in. The time since the runner last counted the
pages (the batch being worked on now) is taken off, so the estimate counts down between
batches instead of jumping once per batch. The reports and the knowledge space built
after the last page are added as a `tail` (see `src.core.eta`, kinds `scrape_reports`
and `knowledge_index`).

Pure functions: the runner gives the numbers, nothing is read here.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from src.core.eta import eta_label
from src.modules.content_processor.projects.models import RunState

__all__ = ["TRUST_PAGES", "ScrapeEta", "queue_etas", "run_eta"]

TRUST_PAGES = 50
"""Pages after which a scrape's own rate fully replaces the instance's rate."""

EtaBasis = Literal["measured", "history", "blended"]


@dataclass(frozen=True)
class ScrapeEta:
    """Time left for one scrape (`seconds`) and how it was worked out."""

    seconds: float
    seconds_per_page: float
    pages_left: int
    basis: EtaBasis

    @property
    def label(self) -> str:
        """The time left in plain words."""
        return eta_label(self.seconds)


def run_eta(
    state: RunState,
    *,
    history_rate: float,
    running_for: float = 0.0,
    tail_seconds: float = 0.0,
) -> ScrapeEta:
    """Seconds until this scrape is done (its pages, then its reports and knowledge space).

    `running_for` is how long it has run since its pages were last counted (only for a
    running scrape); `tail_seconds` the estimate of what follows the last page. A queued
    or ready scrape gets its whole expected duration.
    """
    done = max(state.pages_done, 0)
    left = max(state.url_count - done, 0)
    rate = max(history_rate, 0.0)
    basis: EtaBasis = "history"
    if done > 0 and state.active_seconds > 0:
        own = state.active_seconds / done
        weight = min(done / TRUST_PAGES, 1.0)
        rate = weight * own + (1 - weight) * rate
        basis = "measured" if weight >= 1.0 else "blended"
    pages = left * rate
    tail = 0.0 if state.knowledge_status in ("ready", "failed", "skipped") else tail_seconds
    tail = max(tail, 0.0)
    if state.status == "running":
        # time spent since the last count goes first to the pages, then to the tail
        spent = max(running_for, 0.0)
        overflow = max(spent - pages, 0.0)
        pages = max(pages - spent, 0.0)
        tail = max(tail - overflow, 0.0)
    return ScrapeEta(
        seconds=round(pages + tail, 1),
        seconds_per_page=round(rate, 2),
        pages_left=left,
        basis=basis,
    )


def queue_etas(
    running: Sequence[ScrapeEta], waiting: Sequence[ScrapeEta]
) -> tuple[list[float], float]:
    """(wait before each waiting scrape starts, time until the whole queue is done).

    A waiting scrape starts when the running one and every scrape ahead of it are done:
    its wait is the sum of their times.
    """
    ahead = sum(e.seconds for e in running)
    waits: list[float] = []
    for eta in waiting:
        waits.append(round(ahead, 1))
        ahead += eta.seconds
    return waits, round(ahead, 1)
