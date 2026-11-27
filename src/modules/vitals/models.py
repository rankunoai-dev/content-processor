"""Contracts of the Core Web Vitals module: one page's speed figures and one measuring run.

Two kinds of figures come back from PageSpeed Insights for each page:

- **Field data** (Chrome UX Report): what real Chrome visitors experienced over the last 28
  days, at the 75th percentile. Only pages (or, failing that, origins) with enough traffic
  have it. This is what Google's page experience signals use.
- **Lab data** (Lighthouse): one simulated load on a mid-range phone or a desktop. Always
  present, useful to find causes, but it is not what visitors saw.

Each metric is rated with Google's thresholds, from field data when there is some, else
from lab data (and the rating says which).
"""

from __future__ import annotations

from datetime import datetime
from typing import Final, Literal

from pydantic import Field

from src.core.schemas import StrictModel

__all__ = [
    "THRESHOLDS",
    "PageVitals",
    "Rating",
    "Strategy",
    "VitalsRun",
    "rate",
]

Strategy = Literal["mobile", "desktop"]
Rating = Literal["good", "needs_improvement", "poor"]

# Google's Core Web Vitals thresholds: (good up to, poor above).
THRESHOLDS: Final[dict[str, tuple[float, float]]] = {
    "lcp_ms": (2500.0, 4000.0),
    "inp_ms": (200.0, 500.0),
    "cls": (0.1, 0.25),
}


def rate(metric: str, value: float | None) -> Rating | None:
    """Google's rating of one metric value (None when there is no value or no threshold)."""
    if value is None or metric not in THRESHOLDS:
        return None
    good, poor = THRESHOLDS[metric]
    if value <= good:
        return "good"
    if value <= poor:
        return "needs_improvement"
    return "poor"


class FieldData(StrictModel):
    """Real-visitor figures (Chrome UX Report, 75th percentile, last 28 days)."""

    lcp_ms: float | None = None
    inp_ms: float | None = None
    cls: float | None = None
    scope: Literal["page", "origin"] = Field(
        default="page", description="origin: the page had too few visits, so the site's figures"
    )


class LabData(StrictModel):
    """One simulated load (Lighthouse)."""

    performance_score: float | None = Field(default=None, ge=0, le=100)
    lcp_ms: float | None = None
    cls: float | None = None
    tbt_ms: float | None = Field(
        default=None, description="Total blocking time: lab stand-in for INP"
    )
    fcp_ms: float | None = None
    speed_index_ms: float | None = None
    total_bytes: int | None = Field(
        default=None, ge=0, description="Everything the page downloaded"
    )
    image_savings_bytes: int | None = Field(
        default=None, ge=0, description="Bytes saved by modern formats (WebP/AVIF) and sizing"
    )
    viewport_ok: bool | None = Field(default=None, description="Has a mobile viewport tag")


class PageVitals(StrictModel):
    """One page measured once."""

    url: str
    strategy: Strategy
    measured_at: datetime
    field: FieldData | None = None
    lab: LabData | None = None
    ratings: dict[str, Rating] = Field(default_factory=dict)
    rated_from: dict[str, Literal["field", "lab"]] = Field(default_factory=dict)
    error: str | None = Field(default=None, description="Why the page could not be measured")


class VitalsRun(StrictModel):
    """One measuring run of a project's client website."""

    run_id: str
    project_id: str
    website: str
    strategy: Strategy
    built_at: datetime
    source: Literal["pagespeed", "standin"] = "pagespeed"
    requested: int = Field(ge=0)
    pages: list[PageVitals]
    notes: list[str] = Field(default_factory=list)

    @property
    def measured(self) -> int:
        """Pages measured without an error."""
        return sum(1 for p in self.pages if p.error is None)
