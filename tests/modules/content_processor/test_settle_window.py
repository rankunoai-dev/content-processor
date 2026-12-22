"""Render settle: a page that goes quiet just before the window closes is confirmed.

Time is faked: the renderer's clock and its sleep are replaced, and the page reads the
same clock, so every poll lands at an exact millisecond and a busy machine cannot change
the outcome. `_settle` itself is the real code.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from src.integrations import browser_client
from src.integrations.browser_client import BrowserRenderer, RenderLimits

LIMITS = RenderLimits(
    settle_window_s=0.6, settle_stable_polls=2, settle_min_quiet_s=0.3, poll_interval_s=0.05
)


class _Clock:
    """Whole milliseconds, so 9 polls of 50 ms are exactly 0.45 s."""

    def __init__(self) -> None:
        self.ms = 0
        self.sleeps = 0
        self.slow_sleeps: dict[int, int] = {}
        """Number of a sleep (from 0) -> how long it really took, in ms."""

    def perf_counter(self) -> float:
        return self.ms / 1000

    async def sleep(self, seconds: float) -> None:
        self.ms += self.slow_sleeps.get(self.sleeps, round(seconds * 1000))
        self.sleeps += 1


class _Page:
    """Text length changes until `stops_at` ms, and again inside each `(from, to)` burst."""

    def __init__(
        self,
        clock: _Clock,
        stops_at: int | None,
        bursts: tuple[tuple[int, int], ...] = (),
        evaluate_ms: int = 0,
    ) -> None:
        self._clock = clock
        self._stops_at = stops_at
        self._bursts = bursts
        self._evaluate_ms = evaluate_ms
        self.polled_at: list[int] = []

    async def evaluate(self, _script: str) -> dict[str, Any]:
        self._clock.ms += self._evaluate_ms
        now = self._clock.ms
        self.polled_at.append(now)
        changing = self._stops_at is None or now < self._stops_at
        if changing or any(start <= now < end for start, end in self._bursts):
            return {"text": now, "nodes": 10}
        return {"text": 999_999, "nodes": 10}


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> _Clock:
    fake = _Clock()
    monkeypatch.setattr(browser_client, "time", SimpleNamespace(perf_counter=fake.perf_counter))
    monkeypatch.setattr(browser_client, "asyncio", SimpleNamespace(sleep=fake.sleep))
    return fake


def _renderer(limits: RenderLimits = LIMITS) -> BrowserRenderer:
    return BrowserRenderer(
        user_agent="t", host_checker=lambda _h: (True, "t"), limits=limits, channel=None
    )


async def test_late_but_quiet_page_is_confirmed_with_one_extension(clock: _Clock) -> None:
    # Quiet from 0.45 s; a 0.3 s quiet period cannot fit in the 0.6 s window.
    page = _Page(clock, stops_at=450)
    result = await _renderer()._settle(page)
    assert result["stable"] is True
    assert result["window_extended"] is True
    assert result["quiet_s"] >= LIMITS.settle_min_quiet_s
    # Confirmed by the first poll a full quiet period after the last change, no later.
    assert page.polled_at[-1] == 750


async def test_slow_probes_do_not_lose_the_confirmation(clock: _Clock) -> None:
    # Every probe takes 80 ms, so polls are 130 ms apart: more than two poll intervals.
    page = _Page(clock, stops_at=300, evaluate_ms=80)
    result = await _renderer()._settle(page)
    assert result["stable"] is True
    assert result["window_extended"] is True
    assert result["quiet_s"] >= LIMITS.settle_min_quiet_s


async def test_page_seen_quiet_only_once_when_the_window_closes_gets_no_extension(
    clock: _Clock,
) -> None:
    # Quiet from 0.52 s: the poll at 0.55 s is the first to see the final text, and the
    # window closes at 0.6 s before a second poll can agree. One sample is no evidence
    # of quiet, so the page runs out. (On a real clock a busy machine produced this
    # case for the 0.45 s page above, which is why time is faked here.)
    page = _Page(clock, stops_at=520)
    result = await _renderer()._settle(page)
    assert result["stable"] is False
    assert result["window_extended"] is False
    assert page.polled_at[-1] == 550


async def test_page_that_keeps_changing_stays_unstable(clock: _Clock) -> None:
    page = _Page(clock, stops_at=None)
    result = await _renderer()._settle(page)
    assert result["stable"] is False
    assert result["window_extended"] is False
    # It runs out with the window: no poll at or after 0.6 s.
    assert page.polled_at[-1] == 550


async def test_page_that_settles_early_needs_no_extension(clock: _Clock) -> None:
    result = await _renderer()._settle(_Page(clock, stops_at=50))
    assert result["stable"] is True
    assert result["window_extended"] is False


async def test_quiet_needs_the_configured_number_of_unchanged_polls(clock: _Clock) -> None:
    # No quiet period, three unchanged polls: final text first seen at 0.05 s, then
    # unchanged at 0.10, 0.15 and 0.20 s. Not confirmed a poll early.
    limits = LIMITS.model_copy(update={"settle_stable_polls": 3, "settle_min_quiet_s": 0.0})
    page = _Page(clock, stops_at=50)
    result = await _renderer(limits)._settle(page)
    assert result["stable"] is True
    assert page.polled_at[-1] == 200
