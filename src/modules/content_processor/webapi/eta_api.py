"""Estimates of how long the app's slow actions take, for the web app to show before a click.

GET /api/eta?kind=theme_map&units=3   one estimate (seconds, plain words, measured or default)
GET /api/eta                          every known kind (`units`, default 1, applies to each)

Read-only and open like the other GET routes; the numbers come from the estimates book
(`src.core.eta`), which every long job writes to when it finishes.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from fastapi import FastAPI, Query
from pydantic import Field

from src.core.eta import Eta, EtaBasis, EtaBook, unit_of
from src.core.schemas import StrictModel

__all__ = ["KIND_PATTERN", "EtaOut", "EtasOut", "eta_out", "register_eta_routes"]

KIND_PATTERN = r"^[a-z0-9][a-z0-9_:.\-]{0,119}$"


class EtaOut(StrictModel):
    """One estimate."""

    kind: str
    units: float
    unit: str = Field(description="what one unit is: websites, pages, files, calls ...")
    seconds: float
    label: str = Field(description='plain words, for example "about 40 seconds"')
    basis: EtaBasis = Field(description="measured on this app, or the starting default")
    samples: int = Field(description="measurements the estimate is the median of")


class EtasOut(StrictModel):
    """Every known kind, estimated for the same number of units."""

    items: list[EtaOut]


def eta_out(eta: Eta) -> EtaOut:
    """The API shape of an estimate."""
    return EtaOut(
        kind=eta.kind,
        units=eta.units,
        unit=unit_of(eta.kind),
        seconds=round(eta.seconds, 1),
        label=eta.label,
        basis=eta.basis,
        samples=eta.samples,
    )


def register_eta_routes(app: FastAPI, *, book: Callable[[], EtaBook]) -> None:
    """Add `GET /api/eta` (before the app's catch-all routes)."""

    @app.get("/api/eta")
    def estimate(
        kind: Annotated[str | None, Query(pattern=KIND_PATTERN)] = None,
        units: Annotated[float, Query(ge=0, le=10_000_000)] = 1,
    ) -> EtaOut | EtasOut:
        current = book()
        if kind is not None:
            return eta_out(current.estimate(kind, units))
        return EtasOut(items=[eta_out(current.estimate(k, units)) for k in current.kinds()])
