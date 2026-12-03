"""Tests for the Google Search Console Search Analytics API client and routes."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.modules.content_processor.projects.security import TokenSigner
from src.modules.content_processor.projects.store import ProjectStore, SiteSpec
from src.modules.research.api import register_research_routes
from src.modules.research.gsc_api import (
    GscApiError,
    GscClient,
    GscSettings,
    address_refusal,
    candidate_site_urls,
)


def _write_sa_key(path: Path) -> Path:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode("ascii")
    path.write_text(
        json.dumps(
            {
                "type": "service_account",
                "client_email": "gsc-bot@example.iam.gserviceaccount.com",
                "private_key": pem,
                "token_uri": "http://127.0.0.1:8792/token",
            }
        ),
        encoding="utf-8",
    )
    return path


def test_candidate_site_urls_and_address_refusal() -> None:
    assert candidate_site_urls("www.example.com") == [
        "sc-domain:www.example.com",
        "sc-domain:example.com",
        "https://www.example.com/",
    ]
    assert candidate_site_urls("example.com", "sc-domain:custom.com") == ["sc-domain:custom.com"]
    assert (
        address_refusal(
            "https://www.googleapis.com/webmasters/v3/", "https://oauth2.googleapis.com/token"
        )
        is None
    )
    assert (
        address_refusal("https://evil.example.com/", "https://oauth2.googleapis.com/token")
        is not None
    )


def test_gsc_settings_refusal(tmp_path: Path) -> None:
    assert "switched off" in (GscSettings().refusal() or "")
    assert "No Google service account key" in (GscSettings(enabled=True).refusal() or "")
    missing = tmp_path / "missing.json"
    assert "missing" in (GscSettings(enabled=True, credentials_file=missing).refusal() or "")


def test_gsc_client_pulls_queries_pages_and_pairs_with_fallback(tmp_path: Path) -> None:
    key_path = _write_sa_key(tmp_path / "sa.json")
    seen_urls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_urls.append(str(request.url))
        if request.url.path == "/token":
            return httpx.Response(200, json={"access_token": "tok-gsc"})
        if "sc-domain" in request.url.path:
            return httpx.Response(
                403, json={"error": {"message": "User does not have sufficient permission"}}
            )
        body = json.loads(request.content.decode("utf-8"))
        dims = body["dimensions"]
        if dims == ["query"]:
            return httpx.Response(
                200,
                json={
                    "rows": [
                        {
                            "keys": ["life insurance"],
                            "clicks": 12,
                            "impressions": 400,
                            "ctr": 0.03,
                            "position": 4.2,
                        }
                    ]
                },
            )
        if dims == ["page"]:
            return httpx.Response(
                200,
                json={
                    "rows": [
                        {
                            "keys": ["https://example.com/life"],
                            "clicks": 10,
                            "impressions": 300,
                            "ctr": 0.033,
                            "position": 5.0,
                        }
                    ]
                },
            )
        return httpx.Response(
            200,
            json={
                "rows": [
                    {
                        "keys": ["life insurance", "https://example.com/life"],
                        "clicks": 10,
                        "impressions": 300,
                        "ctr": 0.033,
                        "position": 5.0,
                    }
                ]
            },
        )

    settings = GscSettings(
        credentials_file=key_path,
        enabled=True,
        base_url="http://127.0.0.1:8792/webmasters/v3/",
        token_url="http://127.0.0.1:8792/token",
        period_days=28,
        min_interval_ms=0,
    )
    snap = GscClient(settings, transport=httpx.MockTransport(handler)).pull(
        "example.com",
        project_id="p1",
        now=datetime(2026, 12, 2, tzinfo=UTC),
    )
    assert snap.period == "2026-11-03..2026-11-30"
    assert len(snap.queries) == 1 and snap.queries[0].query == "life insurance"
    assert len(snap.pages) == 1 and snap.pages[0].page == "https://example.com/life"
    assert len(snap.pairs) == 1 and snap.pairs[0].query == "life insurance"
    assert any("https%3A" in u or "https://example.com/" in u for u in seen_urls[1:])


def test_gsc_routes_status_and_disabled_pull(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CP_GSC_ENABLED", "false")
    store = ProjectStore(tmp_path / "projects")
    pid = store.create(
        name="Test",
        owner_name="Owner",
        client_name="Client",
        password="secret-password-1",
        client_site=SiteSpec(name="Main", website="example.com"),
    ).project_id
    signer = TokenSigner(b"k" * 32)
    app = FastAPI()
    register_research_routes(app, projects=store, access=None, signer=signer)  # type: ignore[arg-type]
    client = TestClient(app)
    status = client.get("/api/research/gsc/status")
    assert status.status_code == 200
    assert status.json()["enabled"] is False
    token, _ = signer.issue(pid)
    res = client.post(
        f"/api/projects/{pid}/research/gsc/pull",
        json={"website": "example.com"},
        headers={"X-Project-Token": token},
    )
    assert res.status_code == 409
    assert "switched off" in res.json()["detail"]


def test_gsc_status_route_reads_the_app_settings(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Switched on in the environment shows as switched on (it once read the Semrush settings)."""
    from src.core.config import reset_settings_cache

    key_path = _write_sa_key(tmp_path / "sa.json")
    monkeypatch.setenv("CP_GSC_ENABLED", "true")
    monkeypatch.setenv("GSC_CREDENTIALS_FILE", str(key_path))
    reset_settings_cache()
    try:
        app = FastAPI()
        store = ProjectStore(tmp_path / "projects")
        register_research_routes(app, projects=store, access=None, signer=TokenSigner(b"k" * 32))  # type: ignore[arg-type]
        status = TestClient(app).get("/api/research/gsc/status").json()
    finally:
        reset_settings_cache()
    assert status["enabled"] is True and status["credentials_set"] is True
    assert status["refusal"] is None


def test_gsc_client_raises_on_all_candidates_failing(tmp_path: Path) -> None:
    key_path = _write_sa_key(tmp_path / "sa.json")

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/token":
            return httpx.Response(200, json={"access_token": "tok"})
        return httpx.Response(403, json={"error": {"message": "Forbidden"}})

    settings = GscSettings(
        credentials_file=key_path,
        enabled=True,
        base_url="http://127.0.0.1:8792/webmasters/v3/",
        token_url="http://127.0.0.1:8792/token",
        min_interval_ms=0,
    )
    with pytest.raises(GscApiError, match="Forbidden"):
        GscClient(settings, transport=httpx.MockTransport(handler)).pull(
            "example.com", project_id="p1"
        )


def test_every_page_of_rows_is_read_within_the_request_cap(tmp_path: Path) -> None:
    total = 25

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/token"):
            return httpx.Response(200, json={"access_token": "t"})
        body = json.loads(request.content)
        start, size = body["startRow"], body["rowLimit"]
        keys = len(body["dimensions"])
        rows = [
            {"keys": [f"k{i}"] * keys, "clicks": 1, "impressions": 2, "ctr": 0.5, "position": 3}
            for i in range(start, min(start + size, total))
        ]
        return httpx.Response(200, json={"rows": rows})

    def pull(max_requests: int) -> tuple[int, int, int, bool]:
        settings = GscSettings(
            enabled=True,
            credentials_file=_write_sa_key(tmp_path / "sa.json"),
            base_url="http://127.0.0.1:8792/v3/",
            token_url="http://127.0.0.1:8792/token",
            row_limit=10,
            max_requests=max_requests,
            min_interval_ms=0,
        )
        client = GscClient(settings, transport=httpx.MockTransport(handler))
        snap = client.pull("example.com", project_id="p1", now=datetime(2026, 12, 3, tzinfo=UTC))
        return len(snap.queries), len(snap.pages), len(snap.pairs), snap.truncated

    assert pull(20) == (25, 25, 25, False)
    queries, pages, pairs, cut = pull(6)
    assert cut and min(queries, pages, pairs) >= 10  # every table gets its share
