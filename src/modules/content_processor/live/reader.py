"""The live page reader: one public page, read now, within the scraper's rules."""

from __future__ import annotations

import hashlib
import json
import re
import threading
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Final
from urllib.parse import urljoin, urlsplit

import httpx
from pydantic import Field, ValidationError
from selectolax.parser import HTMLParser

from src.core.config import get_settings
from src.core.schemas import StrictModel
from src.modules.content_processor.adapters.html_source import DiscoveredLink
from src.modules.content_processor.enums import RobotsPolicy
from src.modules.content_processor.governor.robots import BOT_PRODUCT_NAME, evaluate_robots
from src.modules.content_processor.knowledge.html_facts import page_ctas, schema_facts
from src.modules.content_processor.knowledge.models import Cta
from src.modules.content_processor.scope.ssrf import EgressDecision, check_host

__all__ = ["LivePage", "LiveReader", "LiveRefusal", "live_reader"]

_MAX_REDIRECTS: Final = 4
_MAX_TEXT: Final = 20_000
_MAX_HEADINGS: Final = 60
_DROP: Final = "script,style,noscript,template,svg,iframe,nav,footer,header,aside,form"
_SPACE: Final = re.compile(r"[ \t\r\f\v]+")
_LINES: Final = re.compile(r"\n\s*\n+")
_ROBOTS_TTL_S: Final = 3600.0


class LiveRefusal(Exception):  # noqa: N818 - a refusal in plain words, not a crash
    """The page may not, or could not, be read live (the message says why)."""


class LivePage(StrictModel):
    """What one live read found on a page (main text clipped)."""

    url: str
    final_url: str
    status: int
    fetched_at: datetime
    title: str = ""
    meta_description: str = ""
    h1: str = ""
    headings: list[str] = Field(default_factory=list, description="h1-h3 in page order")
    text: str = Field(default="", description="The main text, at most 20,000 characters")
    word_count: int = 0
    ctas: list[Cta] = Field(default_factory=list)
    schema_types: list[str] = Field(default_factory=list)
    from_cache: bool = False
    seconds: float = Field(default=0.0, description="Time the download and reading took")
    source: str = "live read (not scraped)"


Http = Callable[[], httpx.Client]
Resolver = Callable[[str], EgressDecision]


def _client() -> httpx.Client:
    from src.modules.content_processor.workers.fetch_worker import visitor_user_agent

    s = get_settings()
    return httpx.Client(
        timeout=s.cp_live_read_timeout_s,
        follow_redirects=False,
        headers={"User-Agent": visitor_user_agent(), "Accept": "text/html,*/*;q=0.5"},
    )


def _clean(text: str) -> str:
    return _SPACE.sub(" ", text).strip()


def parse_page(url: str, final_url: str, status: int, html: str) -> LivePage:
    """The title, description, headings, main text, calls to action and schema types."""
    tree = HTMLParser(html)
    title_node = tree.css_first("title")
    meta = tree.css_first('meta[name="description"]') or tree.css_first(
        'meta[property="og:description"]'
    )
    blobs = [n.text(deep=True) for n in tree.css('script[type="application/ld+json"]')]
    facts = schema_facts(blobs)
    links = [
        DiscoveredLink(url=urljoin(final_url, href), text=_clean(a.text(deep=True)))
        for a in tree.css("a[href]")
        if (href := (a.attributes.get("href") or "").strip())
        and not href.startswith(("#", "javascript:", "mailto:", "tel:"))
    ]
    ctas = page_ctas(links)[:20]
    for node in tree.css(_DROP):
        node.decompose()
    main = tree.css_first("main") or tree.css_first("article") or tree.body
    headings = [
        _clean(h.text(deep=True))
        for h in (main.css("h1,h2,h3") if main is not None else [])
        if _clean(h.text(deep=True))
    ][:_MAX_HEADINGS]
    h1_node = tree.css_first("h1")
    raw = main.text(deep=True, separator="\n") if main is not None else ""
    lines = [_clean(line) for line in raw.splitlines()]
    text = _LINES.sub("\n\n", "\n".join(line for line in lines if line)).strip()
    return LivePage(
        url=url,
        final_url=final_url,
        status=status,
        fetched_at=datetime.now(UTC),
        title=_clean(title_node.text()) if title_node is not None else "",
        meta_description=_clean(meta.attributes.get("content") or "") if meta else "",
        h1=_clean(h1_node.text(deep=True)) if h1_node is not None else "",
        headings=headings,
        text=text[:_MAX_TEXT],
        word_count=len(text.split()),
        ctas=ctas,
        schema_types=facts.types,
    )


class LiveReader:
    """Reads pages live: public hosts only, robots.txt respected, capped, cached."""

    def __init__(
        self,
        cache_root: Path,
        *,
        http: Http | None = None,
        resolve: Resolver = check_host,
        max_bytes: int | None = None,
        cache_hours: float | None = None,
        unlocker: Callable[[str], tuple[int, str]] | None = None,
    ) -> None:
        """A reader caching under `cache_root` (one JSON file per page)."""
        s = get_settings()
        self._root = cache_root
        self._http = http or _client
        self._resolve = resolve
        self._max_bytes = max_bytes or s.cp_live_read_max_bytes
        self._ttl = timedelta(
            hours=cache_hours if cache_hours is not None else s.cp_live_read_cache_hours
        )
        self._unlocker = unlocker
        self._robots: dict[str, tuple[float, int | None, str | None]] = {}
        self._lock = threading.Lock()

    def _spend_path(self) -> Path:
        return self._root / "brightdata_live_spend.json"

    def _unlocker_fetch(self, url: str) -> tuple[int, str] | None:
        """Fetch `url` through Bright Data's Web Unlocker API when enabled and under cap."""
        if self._unlocker is not None:
            return self._unlocker(url)
        s = get_settings()
        token = s.brightdata_api_token.get_secret_value() if s.brightdata_api_token else ""
        if not (s.brightdata_enabled and s.brightdata_monthly_cap_usd > 0 and token):
            return None
        month = datetime.now(UTC).strftime("%Y-%m")
        unit_cost = max(0.001, s.brightdata_unlocker_usd_per_1k / 1000.0)
        with self._lock:
            spent = 0.0
            try:
                data = json.loads(self._spend_path().read_text(encoding="utf-8"))
                if isinstance(data, dict) and data.get("month") == month:
                    spent = float(data.get("usd", 0.0))
            except (OSError, ValueError, TypeError):
                pass
            if spent + unit_cost > s.brightdata_monthly_cap_usd:
                raise LiveRefusal(
                    f"{url} blocked (403) and Bright Data monthly cap "
                    f"(${s.brightdata_monthly_cap_usd:.2f}) reached"
                )
        zone = s.brightdata_unlocker_zone or "web_unlocker1"
        try:
            with httpx.Client(timeout=30.0) as api:
                resp = api.post(
                    "https://api.brightdata.com/request",
                    headers={"Authorization": f"Bearer {token}"},
                    json={"zone": zone, "url": url, "format": "raw"},
                )
        except httpx.HTTPError:
            return None
        with self._lock:
            try:
                self._root.mkdir(parents=True, exist_ok=True)
                self._spend_path().write_text(
                    json.dumps({"month": month, "usd": round(spent + unit_cost, 6)}),
                    encoding="utf-8",
                )
            except OSError:
                pass
        return resp.status_code, resp.text[: self._max_bytes]

    def _cache_path(self, url: str) -> Path:
        return self._root / f"{hashlib.sha256(url.encode()).hexdigest()[:32]}.json"

    def cached(self, url: str) -> LivePage | None:
        """The page from the cache when it is fresh enough, else None."""
        path = self._cache_path(url)
        try:
            page = LivePage.model_validate_json(path.read_text(encoding="utf-8"))
        except (OSError, ValidationError, ValueError):
            return None
        if datetime.now(UTC) - page.fetched_at > self._ttl:
            return None
        return page.model_copy(update={"from_cache": True, "seconds": 0.0})

    def _check(self, url: str) -> str:
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            raise LiveRefusal(f"not a web address: {url}")
        decision = self._resolve(parts.hostname)
        if not decision.allowed:
            raise LiveRefusal(f"{parts.hostname} is not a public website ({decision.reason})")
        return parts.hostname

    def _robots_allow(self, client: httpx.Client, url: str) -> None:
        parts = urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        now = time.monotonic()
        with self._lock:
            known = self._robots.get(origin)
        if known is None or now - known[0] > _ROBOTS_TTL_S:
            status: int | None
            body: str | None
            try:
                response = client.get(origin + "/robots.txt")
                status = response.status_code
                body = response.text[:500_000] if 200 <= status < 300 else None
            except httpx.HTTPError:
                status, body = None, None
            with self._lock:
                self._robots[origin] = (now, status, body)
        else:
            _at, status, body = known
        verdict = evaluate_robots(
            url=url,
            user_agent_token=BOT_PRODUCT_NAME,
            policy=RobotsPolicy.RESPECT,
            robots_body=body,
            robots_status=status,
        )
        if not verdict.allowed:
            raise LiveRefusal(
                f"robots.txt of {parts.netloc} does not allow {url} ({verdict.reason})"
            )

    def read(self, url: str, *, use_cache: bool = True) -> LivePage:
        """The page read now (or from a fresh cache); raises `LiveRefusal` in plain words."""
        if use_cache and (hit := self.cached(url)) is not None:
            return hit
        started = time.monotonic()
        self._check(url)
        current = url
        source = "live read (not scraped)"
        with self._http() as client:
            self._robots_allow(client, url)
            for _hop in range(_MAX_REDIRECTS + 1):
                try:
                    with client.stream("GET", current) as response:
                        if response.is_redirect and "location" in response.headers:
                            current = urljoin(current, response.headers["location"])
                            self._check(current)
                            continue
                        kind = response.headers.get("content-type", "")
                        if response.status_code in (403, 429):
                            unblocked = self._unlocker_fetch(current)
                            if unblocked is not None and 200 <= unblocked[0] < 400 and unblocked[1]:
                                status, html = unblocked
                                source = "live read via Bright Data (not scraped)"
                                break
                        if response.status_code >= 400:
                            raise LiveRefusal(f"{current} answered {response.status_code}")
                        if "html" not in kind.lower():
                            raise LiveRefusal(
                                f"{current} is not an HTML page ({kind or 'no type'})"
                            )
                        body = bytearray()
                        for part in response.iter_bytes():
                            body += part
                            if len(body) > self._max_bytes:
                                raise LiveRefusal(
                                    f"{current} is larger than {self._max_bytes:,} bytes"
                                )
                        html = body.decode(response.encoding or "utf-8", errors="replace")
                        status = response.status_code
                        break
                except httpx.HTTPError as exc:
                    raise LiveRefusal(
                        f"{current} could not be read: {type(exc).__name__}"
                    ) from None
            else:
                raise LiveRefusal(f"{url} redirects more than {_MAX_REDIRECTS} times")
        page = parse_page(url, current, status, html)
        page = page.model_copy(
            update={"seconds": round(time.monotonic() - started, 2), "source": source}
        )
        try:
            self._root.mkdir(parents=True, exist_ok=True)
            self._cache_path(url).write_text(page.model_dump_json(), encoding="utf-8")
        except OSError:
            pass  # a cache miss next time, never a failed read
        return page


_READER: LiveReader | None = None
_READER_LOCK = threading.Lock()


def live_reader() -> LiveReader:
    """The app's shared reader (cache under `<app data>/live_cache`)."""
    global _READER  # noqa: PLW0603 - one reader per process keeps the robots cache
    with _READER_LOCK:
        if _READER is None:
            _READER = LiveReader(get_settings().cp_app_data_root / "live_cache")
        return _READER
