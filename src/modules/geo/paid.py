"""Paid calls of the GEO module, all through Bright Data, all capped.

Two uses: reading a cited page that refuses the free live reader (Web Unlocker, through
Bright Data's request API), and capturing AI answers in the app (Web Scraper API
datasets, see `capture.py`). Both follow the rules of the other paid modules:

- off until `BRIGHTDATA_API_TOKEN` is set and `CP_GEO_CAPTURE_MONTHLY_CAP_USD` is above 0
  (0 means unset); capture also needs `CP_GEO_CAPTURE_ENABLED=true`;
- every call is priced at its worst case before it is sent and reserved under a file
  lock against the month's cap and the job's cap, so two jobs at once cannot pass a cap;
- a pacer keeps calls apart; 429 answers are retried after the wait they ask for;
- requests go only to Bright Data's API or to a stand-in on this computer;
- every call is logged (`<app data>/geo/spend.jsonl`), in cents.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final
from urllib.parse import urlsplit

import httpx

from src.modules.research.semrush import Pacer, UnitEntry, UnitLog

__all__ = [
    "GeoBudget",
    "GeoPaidError",
    "address_refusal",
    "brightdata_client",
    "post_json",
    "unlocker_reader",
]

_REAL_HOST: Final = "api.brightdata.com"
_LOCAL: Final = frozenset({"127.0.0.1", "localhost", "::1"})
SHARED_PACER: Final = Pacer(1.0)


class GeoPaidError(RuntimeError):
    """A paid call was refused (switched off, no cap, cap reached) or failed."""


def address_refusal(base_url: str) -> str | None:
    """None when the base address is Bright Data's API or a stand-in on this computer."""
    parts = urlsplit(base_url)
    host = (parts.hostname or "").lower()
    if host == _REAL_HOST and parts.scheme == "https":
        return None
    if host in _LOCAL:
        return None
    return (
        f"CP_BRIGHTDATA_API_BASE must be https://{_REAL_HOST} or a stand-in on this computer, "
        f"not {base_url}"
    )


class GeoBudget:
    """What one job may spend, in cents: the smaller of its cap and the month's room."""

    def __init__(
        self,
        root: Path,
        *,
        monthly_usd: float,
        job_usd: float,
        project_id: str,
        enabled: bool = True,
    ) -> None:
        """Read the month's spend once (it is checked again under the lock at each call)."""
        self.log = UnitLog(root)
        self.monthly = round(monthly_usd * 100)
        self.job = round(job_usd * 100)
        self.project_id = project_id
        self.enabled = enabled
        self.spent = 0
        self._pending: list[int] = []
        now = datetime.now(UTC)
        self._month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        import os
        import uuid

        self.key = f"{os.getpid()}-{uuid.uuid4().hex[:8]}"

    def _room(self, pending: int) -> int:
        used = self.log.used(self._month) + self.log.reserved(except_key=self.key)
        return min(self.job - self.spent - pending, self.monthly - used - pending)

    def refusal(self) -> str | None:
        """Why the job may not start, or None."""
        if not self.enabled:
            return "GEO paid calls are switched off"
        if self.monthly <= 0:
            return (
                "no monthly cap is set for GEO paid calls "
                "(CP_GEO_CAPTURE_MONTHLY_CAP_USD=0 means unset)"
            )
        with self.log.lock():
            if self._room(0) <= 0:
                return "the GEO monthly cap (or this job's cap) is used up"
        return None

    def reserve(self, what: str, cents: int) -> None:
        """Reserve a call's worst-case price; raises `GeoPaidError` when it does not fit."""
        with self.log.lock():
            pending = sum(self._pending)
            room = self._room(pending)
            if cents > room:
                msg = (
                    f"{what} could cost {cents / 100:.2f} USD; only {max(room, 0) / 100:.2f} "
                    "USD are left (job cap or monthly cap)"
                )
                raise GeoPaidError(msg)
            self._pending.append(cents)
            self.log.set_reservation(self.key, pending + cents)

    def charge(self, what: str, target: str, cents: int) -> None:
        """Log a call's price and let its reservation go."""
        self.spent += cents
        self.log.add(
            UnitEntry(
                at=datetime.now(UTC),
                project_id=self.project_id,
                report=what,
                target=target[:300],
                lines=1,
                units=cents,
            )
        )
        with self.log.lock():
            if self._pending:
                self._pending.pop(0)
            self.log.set_reservation(self.key, sum(self._pending))

    def release(self) -> None:
        """Drop what is still reserved (end of the job)."""
        self._pending.clear()
        with self.log.lock():
            self.log.set_reservation(self.key, 0)


def brightdata_client(timeout: float) -> httpx.Client:
    """An HTTP client for Bright Data's API (the token is added per request)."""
    return httpx.Client(timeout=timeout, follow_redirects=False)


def post_json(
    client: httpx.Client,
    url: str,
    token: str,
    body: Any,
    *,
    pacer: Pacer = SHARED_PACER,
    retries: int = 3,
    sleep: Callable[[float], None] = time.sleep,
) -> httpx.Response:
    """POST to Bright Data with the token, paced, retrying 429s; raises `GeoPaidError`."""
    refusal = address_refusal(url)
    if refusal:
        raise GeoPaidError(refusal)
    for attempt in range(retries + 1):
        pacer.wait()
        try:
            response = client.post(url, json=body, headers={"Authorization": f"Bearer {token}"})
        except httpx.HTTPError as exc:
            raise GeoPaidError(f"Bright Data could not be reached: {type(exc).__name__}") from None
        if response.status_code == 429 and attempt < retries:
            wait = float(response.headers.get("retry-after", "0") or 0) or 5.0 * (attempt + 1)
            pacer.hold(wait)
            sleep(min(wait, 60.0))
            continue
        return response
    raise GeoPaidError("Bright Data kept answering 429 (too many requests)")


def unlocker_reader(
    projects_root: Path, project_id: str
) -> Callable[[str], tuple[str, str, list[str], str]] | None:
    """A reader, through Bright Data's Web Unlocker, for cited pages refusing the free one.

    None when it is not configured (token, unlocker zone, monthly cap).
    """
    from src.core.config import get_settings
    from src.modules.content_processor.live.reader import parse_page

    s = get_settings()
    token = s.brightdata_api_token.get_secret_value() if s.brightdata_api_token else ""
    zone = s.brightdata_unlocker_zone or ""
    if not token or not zone or s.cp_geo_capture_monthly_cap_usd <= 0:
        return None
    if address_refusal(s.cp_brightdata_api_base):
        return None
    budget = GeoBudget(
        projects_root / "geo",
        monthly_usd=s.cp_geo_capture_monthly_cap_usd,
        job_usd=s.cp_geo_capture_run_cap_usd,
        project_id=project_id,
    )
    cents = max(1, round(s.brightdata_unlocker_usd_per_1k / 10))

    def read(url: str) -> tuple[str, str, list[str], str]:
        budget.reserve("unlocker", cents)
        try:
            with brightdata_client(60.0) as client:
                response = post_json(
                    client, s.cp_brightdata_api_base.rstrip("/") + "/request", token,
                    {"zone": zone, "url": url, "format": "raw"},
                )  # fmt: skip
        except GeoPaidError:
            budget.release()
            raise
        budget.charge("unlocker", url, cents)
        if response.status_code >= 400:
            raise GeoPaidError(f"Bright Data answered {response.status_code} for {url}")
        page = parse_page(url, url, 200, response.text)
        return page.title, page.text, page.headings, page.final_url

    return read
