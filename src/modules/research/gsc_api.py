"""Google Search Console Search Analytics API client.

Performance ZIP/CSV imports are always free. API pulls are off until switched on
(`CP_GSC_ENABLED=true`) and a Google Cloud service account key is configured
(`GSC_CREDENTIALS_FILE`, or falling back to `GA4_CREDENTIALS_FILE`). Add that service
account's `client_email` as a Restricted or Full user in Google Search Console
(Settings -> Users and permissions).
"""

from __future__ import annotations

import base64
import json
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Final
from urllib.parse import quote, urlsplit

import httpx

from src.modules.research.gsc import GscRow, GscSnapshot

__all__ = [
    "BASE_URL",
    "SCOPE",
    "TOKEN_URL",
    "GscApiError",
    "GscClient",
    "GscSettings",
    "address_refusal",
    "candidate_site_urls",
]

BASE_URL: Final = "https://www.googleapis.com/webmasters/v3/"
TOKEN_URL: Final = "https://oauth2.googleapis.com/token"  # noqa: S105 - public OAuth endpoint
SCOPE: Final = "https://www.googleapis.com/auth/webmasters.readonly"

_JWT_LIFETIME_S: Final = 300
_TIMEOUT_S: Final = 30.0
_MAX_ATTEMPTS: Final = 3
_MAX_ROWS: Final = 50_000  # Google returns no more than this per search type
_BACKOFF_S: Final = 1.0
_MAX_RETRY_AFTER_S: Final = 15.0
_ALLOWED_HOSTS: Final = frozenset({"www.googleapis.com", "searchconsole.googleapis.com"})


class GscApiError(RuntimeError):
    """A Search Console API pull could not run or failed."""


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def address_refusal(base_url: str, token_url: str) -> str | None:
    """Why the API addresses may not be called (None when valid)."""
    for label, url, allowed in (
        ("CP_GSC_BASE_URL", base_url, _ALLOWED_HOSTS),
        ("CP_GSC_TOKEN_URL", token_url, frozenset({"oauth2.googleapis.com"})),
    ):
        parts = urlsplit(url)
        host = (parts.hostname or "").casefold()
        if parts.scheme == "https" and host in allowed:
            continue
        if parts.scheme in ("http", "https") and host in ("127.0.0.1", "localhost", "::1"):
            continue
        return f"{label} {url!r} is refused: credentials are sent only to Google APIs or localhost."
    return None


@dataclass(frozen=True)
class GscSettings:
    """The Search Console API settings from `.env`."""

    credentials_file: Path | None = None
    enabled: bool = False
    base_url: str = BASE_URL
    token_url: str = TOKEN_URL
    period_days: int = 90
    row_limit: int = 25000
    max_requests: int = 10
    min_interval_ms: int = 300

    @classmethod
    def from_env(cls, settings: object | None = None) -> GscSettings:
        """Read `GSC_CREDENTIALS_FILE` (falling back to `GA4_CREDENTIALS_FILE`) and `CP_GSC_*`."""
        if settings is None:
            from src.core.config import get_settings

            settings = get_settings()
        raw = getattr(settings, "gsc_credentials_file", None) or getattr(
            settings, "ga4_credentials_file", None
        )
        return cls(
            credentials_file=Path(raw) if raw else None,
            enabled=bool(getattr(settings, "cp_gsc_enabled", False)),
            base_url=str(getattr(settings, "cp_gsc_base_url", BASE_URL)),
            token_url=str(getattr(settings, "cp_gsc_token_url", TOKEN_URL)),
            period_days=int(getattr(settings, "cp_gsc_period_days", 90)),
            row_limit=int(getattr(settings, "cp_gsc_row_limit", 25000)),
            max_requests=int(getattr(settings, "cp_gsc_max_requests", 10)),
            min_interval_ms=int(getattr(settings, "cp_gsc_min_interval_ms", 300)),
        )

    def refusal(self) -> str | None:
        """Why a pull may not start, or None."""
        if not self.enabled:
            return (
                "Search Console API is switched off: set CP_GSC_ENABLED=true and "
                "GSC_CREDENTIALS_FILE (or GA4_CREDENTIALS_FILE) in .env"
            )
        if self.credentials_file is None:
            return (
                "No Google service account key is set "
                "(GSC_CREDENTIALS_FILE or GA4_CREDENTIALS_FILE in .env)"
            )
        if not self.credentials_file.is_file():
            return f"The Google service account key file {str(self.credentials_file)!r} is missing"
        if self.max_requests < 1:
            return "CP_GSC_MAX_REQUESTS is 0: no Search Console request may be sent"
        return address_refusal(self.base_url, self.token_url)


def _make_jwt(client_email: str, private_key_pem: str, audience: str, now: float) -> str:
    """Create an RS256-signed JWT assertion for Google OAuth2."""
    try:
        from cryptography.exceptions import UnsupportedAlgorithm
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import padding, rsa
    except ImportError as exc:  # pragma: no cover - cryptography is a dependency
        msg = "the cryptography library is needed to sign in to Search Console"
        raise GscApiError(msg) from exc
    try:
        key = serialization.load_pem_private_key(private_key_pem.encode("utf-8"), password=None)
    except (ValueError, TypeError, UnsupportedAlgorithm):
        raise GscApiError(
            "The Google service account key file has an unreadable private key"
        ) from None
    if not isinstance(key, rsa.RSAPrivateKey):
        raise GscApiError("The Google service account key is not an RSA key")
    iat = int(now)
    header = {"alg": "RS256", "typ": "JWT"}
    claims = {
        "iss": client_email,
        "scope": SCOPE,
        "aud": audience,
        "iat": iat,
        "exp": iat + _JWT_LIFETIME_S,
    }
    signing_input = ".".join(
        _b64(json.dumps(part, separators=(",", ":")).encode("utf-8")) for part in (header, claims)
    )
    signature = key.sign(signing_input.encode("ascii"), padding.PKCS1v15(), hashes.SHA256())
    return f"{signing_input}.{_b64(signature)}"


def _load_key(path: Path) -> tuple[str, str, str]:
    """Read (client_email, private_key, token_uri) from a service account JSON file."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError:
        raise GscApiError(f"Cannot read Google service account key file {str(path)!r}") from None
    except ValueError:
        raise GscApiError(f"Google service account key file {str(path)!r} is not JSON") from None
    if not isinstance(data, dict):
        raise GscApiError(f"Google service account key file {str(path)!r} is invalid")
    email = data.get("client_email")
    key = data.get("private_key")
    if not isinstance(email, str) or not email or not isinstance(key, str) or not key:
        raise GscApiError(
            f"The file {str(path)!r} is not a service account key: missing client_email/private_key"
        )
    uri = data.get("token_uri")
    return email, key, uri if isinstance(uri, str) and uri else TOKEN_URL


def candidate_site_urls(website: str, explicit: str | None = None) -> list[str]:
    """Candidate Search Console property URLs (`sc-domain:...` and `https://.../`) to try."""
    if explicit and explicit.strip():
        return [explicit.strip()]
    raw = website.strip()
    if "://" in raw:
        host = (urlsplit(raw).hostname or "").casefold()
    else:
        host = raw.split("/", 1)[0].casefold()
    if not host:
        return []
    candidates = [f"sc-domain:{host}"]
    if host.startswith("www."):
        candidates.append(f"sc-domain:{host[4:]}")
    candidates.append(f"https://{host}/")
    if not host.startswith("www."):
        candidates.append(f"https://www.{host}/")
    return list(dict.fromkeys(candidates))


def _google_message(response: httpx.Response) -> str:
    try:
        body = response.json()
    except ValueError:
        return response.text.strip()[:200] or f"HTTP {response.status_code}"
    if isinstance(body, dict):
        err = body.get("error")
        if isinstance(err, dict) and isinstance(err.get("message"), str):
            return str(err["message"])[:240]
        if isinstance(body.get("error_description"), str):
            return str(body["error_description"])[:240]
    return f"HTTP {response.status_code}"


class GscClient:
    """Bounded client for Google Search Console `searchAnalytics/query`."""

    def __init__(
        self, settings: GscSettings, *, transport: httpx.BaseTransport | None = None
    ) -> None:
        """Bind to `settings` and an optional test `transport`."""
        self.settings = settings
        self._transport = transport
        self._requests = 0
        self._last_at = 0.0
        self.truncated = False
        """True when a table was cut short (Google's limit, the request cap, an error)."""

    def _pace(self) -> None:
        if self._requests >= self.settings.max_requests:
            raise GscApiError(
                f"Stopped at CP_GSC_MAX_REQUESTS={self.settings.max_requests} requests."
            )
        wait_s = self.settings.min_interval_ms / 1000.0
        if wait_s > 0 and self._last_at > 0:
            rem = wait_s - (time.monotonic() - self._last_at)
            if rem > 0:
                time.sleep(rem)
        self._last_at = time.monotonic()
        self._requests += 1

    def _post(
        self,
        client: httpx.Client,
        url: str,
        *,
        json_body: dict[str, Any] | None = None,
        data: dict[str, str] | None = None,
        headers: dict[str, str] | None = None,
    ) -> httpx.Response:
        for attempt in range(1, _MAX_ATTEMPTS + 1):
            self._pace()
            try:
                resp = client.post(
                    url, json=json_body, data=data, headers=headers, timeout=_TIMEOUT_S
                )
            except httpx.HTTPError as exc:
                if attempt == _MAX_ATTEMPTS:
                    raise GscApiError(f"Search Console request failed: {exc}") from None
                time.sleep(_BACKOFF_S * attempt)
                continue
            if resp.status_code in (429, 500, 502, 503, 504) and attempt < _MAX_ATTEMPTS:
                retry_after = resp.headers.get("retry-after", "")
                try:
                    delay = min(_MAX_RETRY_AFTER_S, max(0.0, float(retry_after)))
                except ValueError:
                    delay = _BACKOFF_S * attempt
                time.sleep(delay)
                continue
            return resp
        raise GscApiError("Search Console request failed after retries")  # pragma: no cover

    def _access_token(self, client: httpx.Client) -> str:
        if self.settings.credentials_file is None:
            raise GscApiError("No Google service account key is set")
        email, key, token_uri = _load_key(self.settings.credentials_file)
        token_url = self.settings.token_url or token_uri
        assertion = _make_jwt(email, key, token_url, time.time())
        resp = self._post(
            client,
            token_url,
            data={
                "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                "assertion": assertion,
            },
        )
        if resp.status_code != 200:
            raise GscApiError(f"Google sign-in failed: {_google_message(resp)}")
        token = resp.json().get("access_token")
        if not isinstance(token, str) or not token:
            raise GscApiError("Google sign-in returned no access_token")
        return token

    def _query(
        self,
        client: httpx.Client,
        token: str,
        site_url: str,
        start_date: str,
        end_date: str,
        dimensions: list[str],
        *,
        keep: int = 0,
    ) -> list[GscRow]:
        """One table, page after page; `keep` requests are left for the tables after it."""
        base = self.settings.base_url.rstrip("/") + "/"
        url = f"{base}sites/{quote(site_url, safe='')}/searchAnalytics/query"
        rows: list[dict[str, Any]] = []
        while True:
            body = {
                "startDate": start_date,
                "endDate": end_date,
                "dimensions": dimensions,
                "rowLimit": self.settings.row_limit,
                "startRow": len(rows),
            }
            resp = self._post(
                client,
                url,
                json_body=body,
                headers={"Authorization": f"Bearer {token}"},
            )
            if resp.status_code != 200:
                if rows:  # keep what was read: a later page failing must not lose it
                    self.truncated = True
                    break
                raise GscApiError(f"{site_url}: {_google_message(resp)}")
            page = resp.json().get("rows") or []
            rows += page
            if len(page) < self.settings.row_limit:
                break
            if len(rows) >= _MAX_ROWS or self.settings.max_requests - self._requests <= keep:
                self.truncated = True
                break
        out: list[GscRow] = []
        for row in rows:
            keys = row.get("keys") or []
            query_val = str(keys[0]) if "query" in dimensions and len(keys) > 0 else None
            page_idx = dimensions.index("page") if "page" in dimensions else -1
            page_val = str(keys[page_idx]) if 0 <= page_idx < len(keys) else None
            out.append(
                GscRow(
                    query=query_val,
                    page=page_val,
                    clicks=max(0, int(round(float(row.get("clicks", 0))))),
                    impressions=max(0, int(round(float(row.get("impressions", 0))))),
                    ctr=min(1.0, max(0.0, float(row.get("ctr", 0.0)))),
                    position=max(0.0, float(row.get("position", 0.0))),
                )
            )
        return out

    def pull(
        self,
        website: str,
        *,
        project_id: str,
        site_url: str | None = None,
        now: datetime | None = None,
    ) -> GscSnapshot:
        """Pull queries, pages, and query-page pairs from Search Console."""
        refusal = self.settings.refusal()
        if refusal is not None:
            raise GscApiError(refusal)
        candidates = candidate_site_urls(website, site_url)
        if not candidates:
            raise GscApiError(f"Cannot determine Search Console property URL for {website!r}")
        moment = now or datetime.now(UTC)
        end_date = (moment.date() - timedelta(days=2)).isoformat()
        start_date = (moment.date() - timedelta(days=2 + self.settings.period_days - 1)).isoformat()

        with httpx.Client(transport=self._transport) as client:
            token = self._access_token(client)
            chosen: str | None = None
            queries: list[GscRow] = []
            last_error = ""
            for candidate in candidates:
                try:
                    queries = self._query(
                        client, token, candidate, start_date, end_date, ["query"], keep=4
                    )
                    chosen = candidate
                    break
                except GscApiError as exc:
                    last_error = str(exc)
            if chosen is None:
                raise GscApiError(
                    f"Could not access Search Console property for {website} ({last_error})"
                )
            pages = self._query(client, token, chosen, start_date, end_date, ["page"], keep=3)
            pairs = self._query(client, token, chosen, start_date, end_date, ["query", "page"])

        return GscSnapshot(
            project_id=project_id,
            website=website,
            imported_at=moment,
            period=f"{start_date}..{end_date}",
            queries=queries,
            pages=pages,
            pairs=pairs,
            truncated=self.truncated,
        )
