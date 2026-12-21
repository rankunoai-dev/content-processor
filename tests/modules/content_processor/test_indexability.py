"""The Indexability Gate: can Google index this page, and if not, why (Search Console's words)."""

from __future__ import annotations

from src.modules.content_processor.knowledge.indexability import (
    REASONS,
    RobotsFile,
    index_verdict,
    robots_files,
    summarise,
    unread_robots,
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
    # timeout, refused address, too many redirects; 401/403/429/5xx sent to the app
    # (bot protection often answers us so while Googlebot gets the file)
    assert RobotsFile(403, "").unread
    assert RobotsFile(401, "").unread
    assert RobotsFile(503, "").unread
    assert verdict(robots={"example.com": RobotsFile(403, "")}).indexable
    for status in (None, 429, 503):
        down = {"example.com": RobotsFile(status, "")}
        assert verdict(robots=down).indexable
        assert verdict("https://example.com/private/x", robots=down).indexable
    robots = {
        "a.com": RobotsFile(None),
        "b.com": RobotsFile(429),
        "c.com": RobotsFile(200),
        "d.com": RobotsFile(404),
    }
    assert unread_robots(robots) == ["a.com (no answer)", "b.com (HTTP 429)"]


def test_an_unusable_answer_is_asked_for_once_more() -> None:
    answers = {"https://a.com/robots.txt": [(503, ""), (200, "User-agent: *\nDisallow: /x\n")]}
    answers["https://b.com/robots.txt"] = [(429, ""), (429, "")]
    answers["https://c.com/robots.txt"] = [(404, "")]
    asked: list[str] = []

    def fetch(url: str) -> tuple[int | None, str]:
        asked.append(url)
        return answers[url].pop(0)

    found = robots_files(
        ["https://a.com/1", "https://b.com/1", "https://c.com/1"], fetch, pause_s=0
    )
    assert found["a.com"].status == 200 and "Disallow" in found["a.com"].body
    assert found["b.com"].status == 429 and found["b.com"].unread
    assert found["c.com"].status == 404  # a definite answer is not asked again
    assert asked.count("https://a.com/robots.txt") == 2
    assert asked.count("https://c.com/robots.txt") == 1
