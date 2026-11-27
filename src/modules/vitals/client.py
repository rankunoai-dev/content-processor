"""PageSpeed Insights API v5 client: one request per page, field and lab figures out ($0).

    GET {base}runPagespeed?url=<page>&strategy=mobile|desktop&category=performance&key=<key>

The API is free within Google's quota (about 25,000 requests a day per key); every request
is paced and a 429 or 503 is retried twice after the server's `Retry-After`. The key goes
only in the query string to Google itself or to the stand-in on this computer
(`service.address_refusal`), and it never appears in an error message: failures are
reported by status code and Google's own sentence, with the key scrubbed out.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import httpx

from src.modules.vitals.models import FieldData, LabData, PageVitals, Strategy, rate

__all__ = ["PsiClient", "parse_result"]

_FIELD_KEYS = {
    "lcp_ms": "LARGEST_CONTENTFUL_PAINT_MS",
    "inp_ms": "INTERACTION_TO_NEXT_PAINT",
    "cls": "CUMULATIVE_LAYOUT_SHIFT_SCORE",
}
_RETRIES = 2


def _number(value: Any) -> float | None:
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _field(experience: dict[str, Any] | None) -> dict[str, float | None]:
    metrics = (experience or {}).get("metrics") or {}
    out: dict[str, float | None] = {}
    for name, key in _FIELD_KEYS.items():
        value = _number((metrics.get(key) or {}).get("percentile"))
        if name == "cls" and value is not None:
            value = value / 100.0  # the API reports CLS x 100
        out[name] = value
    return out


def _audit(audits: dict[str, Any], name: str) -> dict[str, Any]:
    found = audits.get(name)
    return found if isinstance(found, dict) else {}


def parse_result(url: str, strategy: Strategy, data: dict[str, Any], now: datetime) -> PageVitals:
    """One page's figures from a PageSpeed answer."""
    page = data.get("loadingExperience") or {}
    origin = data.get("originLoadingExperience") or {}
    field_values = _field(page)
    scope = "page"
    if page.get("origin_fallback") or not any(v is not None for v in field_values.values()):
        origin_values = _field(origin)
        if any(v is not None for v in origin_values.values()):
            field_values, scope = origin_values, "origin"
    field = (
        FieldData(**field_values, scope=scope)
        if any(v is not None for v in field_values.values())
        else None
    )

    result = data.get("lighthouseResult") or {}
    audits = result.get("audits") or {}
    score = _number(((result.get("categories") or {}).get("performance") or {}).get("score"))
    savings = 0
    found_savings = False
    for name in ("modern-image-formats", "uses-responsive-images", "uses-optimized-images"):
        value = _number((_audit(audits, name).get("details") or {}).get("overallSavingsBytes"))
        if value is not None:
            savings += int(value)
            found_savings = True
    viewport = _number(_audit(audits, "viewport").get("score"))
    total = _number(_audit(audits, "total-byte-weight").get("numericValue"))
    lab = (
        LabData(
            performance_score=round(score * 100, 1) if score is not None else None,
            lcp_ms=_number(_audit(audits, "largest-contentful-paint").get("numericValue")),
            cls=_number(_audit(audits, "cumulative-layout-shift").get("numericValue")),
            tbt_ms=_number(_audit(audits, "total-blocking-time").get("numericValue")),
            fcp_ms=_number(_audit(audits, "first-contentful-paint").get("numericValue")),
            speed_index_ms=_number(_audit(audits, "speed-index").get("numericValue")),
            total_bytes=int(total) if total is not None else None,
            image_savings_bytes=savings if found_savings else None,
            viewport_ok=(viewport >= 1) if viewport is not None else None,
        )
        if result
        else None
    )

    ratings: dict[str, Any] = {}
    rated_from: dict[str, Any] = {}
    for metric in ("lcp_ms", "inp_ms", "cls"):
        value = getattr(field, metric) if field else None
        source = "field"
        if value is None and lab is not None and metric != "inp_ms":
            value, source = getattr(lab, metric), "lab"  # INP has no lab value
        verdict = rate(metric, value)
        if verdict is not None:
            ratings[metric] = verdict
            rated_from[metric] = source
    return PageVitals(
        url=url,
        strategy=strategy,
        measured_at=now,
        field=field,
        lab=lab,
        ratings=ratings,
        rated_from=rated_from,
    )


class PsiClient:
    """Measures pages one at a time, paced; never raises for one page's failure."""

    def __init__(
        self,
        api_key: str,
        *,
        base_url: str,
        client: httpx.Client | None = None,
        min_interval_ms: int = 1000,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """Bind to a key and an address (`service.address_refusal` has checked it)."""
        self._key = api_key
        self._base = base_url if base_url.endswith("/") else base_url + "/"
        self._client = client or httpx.Client(timeout=90.0)
        self._interval = min_interval_ms / 1000
        self._sleep = sleep
        self._clock = clock
        self._last = -1e9
        self.requests = 0

    def _pace(self) -> None:
        wait = self._last + self._interval - self._clock()
        if wait > 0:
            self._sleep(wait)
        self._last = self._clock()

    def _reason(self, response: httpx.Response) -> str:
        message = ""
        try:
            body = response.json()
            message = str(((body or {}).get("error") or {}).get("message") or "")
        except ValueError:
            message = ""
        message = message.replace(self._key, "***") if self._key else message
        return f"PageSpeed answered {response.status_code}" + (
            f": {message[:200]}" if message else ""
        )

    def measure(self, url: str, strategy: Strategy, *, now: datetime | None = None) -> PageVitals:
        """One page's figures, or a PageVitals with `error` set."""
        moment = now or datetime.now(UTC)
        params = {"url": url, "strategy": strategy, "category": "performance", "key": self._key}
        for attempt in range(_RETRIES + 1):
            self._pace()
            self.requests += 1
            try:
                response = self._client.get(self._base + "runPagespeed", params=params)
            except httpx.HTTPError as exc:
                return PageVitals(
                    url=url,
                    strategy=strategy,
                    measured_at=moment,
                    error=f"PageSpeed could not be reached ({type(exc).__name__})",
                )
            if response.status_code in (429, 503) and attempt < _RETRIES:
                wait = _number(response.headers.get("retry-after")) or 5.0
                self._sleep(min(wait, 60.0))
                continue
            if response.status_code != 200:
                return PageVitals(
                    url=url, strategy=strategy, measured_at=moment, error=self._reason(response)
                )
            try:
                data = response.json()
            except ValueError:
                return PageVitals(
                    url=url,
                    strategy=strategy,
                    measured_at=moment,
                    error="PageSpeed sent an answer that is not JSON",
                )
            return parse_result(url, strategy, data, moment)
        return PageVitals(  # pragma: no cover - the loop always returns
            url=url, strategy=strategy, measured_at=moment, error="PageSpeed kept refusing"
        )
