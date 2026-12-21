"""The Indexability Gate: can Google index this page, and if not, why (Search Console's words)."""

from __future__ import annotations

from src.modules.content_processor.knowledge.indexability import (
    REASONS,
    RobotsFile,
    index_verdict,
    robots_files,
    summarise,
)

URL = "https://example.com/page"
ROBOTS = {"example.com": RobotsFile(200, "User-agent: *\nDisallow: /private/\n")}


def verdict(url: str = URL, **kw: object):  # type: ignore[no-untyped-def]
    args: dict[str, object] = {"status": 200, "final_url": url, "robots": ROBOTS}
    args.update(kw)
    return index_verdict(url, **args)  # type: ignore[arg-type]


def test_a_plain_page_is_indexable() -> None:
    v = verdict()
    assert v.indexable and v.reason == "indexable"


def test_each_reason_in_order() -> None:
    assert verdict("https://example.com/private/x").reason == "blocked_by_robots"
    down = {"example.com": RobotsFile(503, "")}
    assert verdict(robots=down).reason == "robots_unreachable"
    assert verdict(robots={"example.com": RobotsFile(404, "")}).indexable  # no file: all allowed
    assert verdict(status=500).reason == "server_error"
    assert verdict(status=404).reason == "not_found"
    assert verdict(status=403).reason == "forbidden"
    assert verdict(final_url="https://example.com/other").reason == "redirect"
    assert verdict(exclusion="soft_404").reason == "soft_404"
    assert verdict(robots_meta={"googlebot": ["noindex"]}).reason == "noindex"
    assert verdict(robots_meta={"bingbot": ["noindex"]}).indexable  # not Google's tag
    other = verdict(canonical_status="other_page", canonical="https://example.com/main")
    assert other.reason == "canonical_elsewhere" and "main" in other.detail
    assert verdict(fetched=False).reason == "not_fetched"


def test_robots_txt_comes_first_and_an_unknown_host_is_not_guessed() -> None:
    blocked = verdict("https://example.com/private/x", status=404)
    assert blocked.reason == "blocked_by_robots" and "Disallow: /private/" in blocked.detail
    assert verdict("https://other.org/private/x").indexable


def test_every_reason_has_search_console_wording_and_summary_counts() -> None:
    assert all(REASONS[r] for r in REASONS)
    found = summarise(
        [verdict(), verdict(status=404), verdict("https://example.com/b", status=404)]
    )
    assert found == {REASONS["not_found"]: 2, REASONS["indexable"]: 1}
    assert list(found)[0] == REASONS["not_found"]  # most pages first
    assert verdict(status=404).label == REASONS["not_found"]


def test_robots_files_reads_each_host_once() -> None:
    asked: list[str] = []

    def fetch(url: str) -> tuple[int | None, str]:
        asked.append(url)
        return 200, "User-agent: *\nDisallow:\n"

    found = robots_files(["https://a.com/1", "https://a.com/2", "http://b.com/x"], fetch)
    assert asked == ["https://a.com/robots.txt", "http://b.com/robots.txt"]
    assert set(found) == {"a.com", "b.com"}


def test_a_canonical_on_another_site_is_elsewhere_too() -> None:
    partner = verdict(canonical_status="other_site", canonical="https://partner.com/article")
    assert not partner.indexable and partner.reason == "canonical_elsewhere"
    assert "partner.com" in partner.detail


def test_our_own_failed_request_says_nothing_about_google() -> None:
    unread = {"example.com": RobotsFile(None, "")}
    assert verdict(robots=unread).indexable  # timeout, refused address, too many redirects
    limited = verdict(robots={"example.com": RobotsFile(429, "")})
    assert limited.reason == "robots_unreachable" and "429" in limited.detail
