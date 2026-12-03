"""Tests for Bright Data Web Unlocker fallback in `LiveReader`."""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest

from src.modules.content_processor.live.reader import LiveReader, LiveRefusal
from src.modules.content_processor.scope.ssrf import EgressDecision


def _public_ok(host: str) -> EgressDecision:
    return EgressDecision(
        host=host,
        allowed=True,
        reason="ok",
        resolved=["93.184.216.34"],
        classes=[],
    )


def test_live_reader_falls_back_to_unlocker_on_403(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /\n")
        return httpx.Response(403, text="Forbidden")

    reader = LiveReader(
        tmp_path,
        http=lambda: httpx.Client(transport=httpx.MockTransport(handler)),
        resolve=_public_ok,
        unlocker=lambda _u: (
            200,
            "<html><head><title>Coupa Platform</title></head>"
            "<body><main><h1>AI Spend Management</h1><p>Full text here.</p></main></body></html>",
        ),
    )
    page = reader.read("https://www.coupa.com/")
    assert page.status == 200
    assert page.title == "Coupa Platform"
    assert page.h1 == "AI Spend Management"
    assert "Bright Data" in page.source


def test_live_reader_refuses_403_without_unlocker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("BRIGHTDATA_ENABLED", "false")

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /\n")
        return httpx.Response(403, text="Forbidden")

    reader = LiveReader(
        tmp_path,
        http=lambda: httpx.Client(transport=httpx.MockTransport(handler)),
        resolve=_public_ok,
    )
    with pytest.raises(LiveRefusal, match="403"):
        reader.read("https://www.coupa.com/")
