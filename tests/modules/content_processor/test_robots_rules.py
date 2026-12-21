"""robots.txt read the way Google reads it (RFC 9309 and Google's documented rules)."""

from __future__ import annotations

from src.modules.content_processor.governor.robots_rules import (
    MAX_ROBOTS_BYTES,
    RobotsTxt,
    availability,
)

BODY = """\
User-agent: *
Disallow: /private/
Allow: /private/public-page
Disallow: /*.pdf$
Crawl-delay: 9

User-agent: Googlebot
Disallow: /no-google/

User-agent: Googlebot-News
Disallow: /

User-agent: GPTBot
Disallow: /
Crawl-delay: 5

Sitemap: https://example.com/sitemap.xml
Noindex: /old/
"""
SITE = "https://example.com"


def test_the_most_specific_group_wins_and_star_is_the_fallback() -> None:
    rules = RobotsTxt(BODY)
    # Googlebot has its own group: the * rules do not apply to it
    assert rules.allowed("Googlebot", f"{SITE}/private/x")
    assert not rules.allowed("Googlebot", f"{SITE}/no-google/x")
    # Googlebot-Image has no group: the googlebot group is the most specific match
    assert not rules.allowed("Googlebot-Image", f"{SITE}/no-google/x")
    assert not rules.allowed("googlebot-news", f"{SITE}/anything")
    # a bot with no group of its own falls back to *
    assert not rules.allowed("bingbot", f"{SITE}/private/x")
    assert not rules.allowed("GPTBot", f"{SITE}/")


def test_longest_rule_wins_and_wildcards_work() -> None:
    rules = RobotsTxt(BODY)
    assert rules.allowed("bingbot", f"{SITE}/private/public-page")  # the robotparser got this wrong
    assert not rules.allowed("bingbot", f"{SITE}/files/report.pdf")
    assert rules.allowed("bingbot", f"{SITE}/files/report.pdf?x=1")  # $ anchors the end
    match = RobotsTxt(BODY).match("bingbot", f"{SITE}/private/x")
    assert not match.allowed and match.rule == "Disallow: /private/" and match.group == "*"


def test_a_tie_goes_to_allow_and_an_empty_disallow_blocks_nothing() -> None:
    rules = RobotsTxt("User-agent: *\nDisallow: /page\nAllow: /page\n")
    assert rules.allowed("x", f"{SITE}/page")
    assert RobotsTxt("User-agent: *\nDisallow:\n").allowed("x", f"{SITE}/a")


def test_groups_of_the_same_name_are_combined() -> None:
    rules = RobotsTxt("User-agent: a\nDisallow: /one/\n\nUser-agent: a\nDisallow: /two/\n")
    assert not rules.allowed("a", f"{SITE}/one/") and not rules.allowed("a", f"{SITE}/two/")


def test_robots_txt_itself_extras_and_crawl_delay() -> None:
    rules = RobotsTxt("User-agent: *\nDisallow: /\n" + BODY)
    assert rules.allowed("bingbot", f"{SITE}/robots.txt")
    rules = RobotsTxt(BODY)
    assert rules.sitemaps == ["https://example.com/sitemap.xml"]
    assert any("noindex" in line.casefold() for line in rules.ignored)
    assert rules.crawl_delay("gptbot") == 5.0 and rules.crawl_delay("bingbot") == 9.0


def test_only_the_first_500_kib_is_read() -> None:
    padding = "# " + "x" * (MAX_ROBOTS_BYTES + 10) + "\n"
    rules = RobotsTxt(padding + "User-agent: *\nDisallow: /\n")
    assert rules.allowed("x", f"{SITE}/a")


def test_answer_status_decides_before_the_rules() -> None:
    assert availability(200) == "rules"
    assert availability(404) == "allow_all" and availability(403) == "allow_all"
    assert availability(429) == "disallow_all" and availability(503) == "disallow_all"
    assert availability(None) == "disallow_all"


def test_names_match_whole_with_googles_fallbacks_only() -> None:
    rules = RobotsTxt("User-agent: Applebot\nDisallow: /\n\nUser-agent: Claude\nDisallow: /\n")
    # a shorter look-alike name does not govern another crawler
    assert rules.allowed("Applebot-Extended", f"{SITE}/a")
    assert rules.allowed("ClaudeBot", f"{SITE}/a")
    assert not rules.allowed("Applebot", f"{SITE}/a")
    google = RobotsTxt("User-agent: Googlebot\nDisallow: /g/\n\nUser-agent: *\nDisallow: /all/\n")
    assert not rules.allowed("applebot/1.0", f"{SITE}/a")  # the version is not the name
    assert not google.allowed("Googlebot-Video", f"{SITE}/g/x")  # documented fallback
    assert google.allowed("Googlebot-Video", f"{SITE}/all/x")
    assert not google.allowed("Storebot-Google", f"{SITE}/all/x")  # no fallback: *


def test_many_wildcards_on_a_long_address_stay_fast() -> None:
    import time

    rules = RobotsTxt("User-agent: *\nDisallow: /" + "*" * 40 + "x$\nDisallow: /a**b*c\n")
    started = time.perf_counter()
    assert rules.allowed("bot", f"{SITE}/" + "y" * 20_000)
    assert time.perf_counter() - started < 1.0
    assert not rules.allowed("bot", f"{SITE}/a/q/bzc")
    assert rules.allowed("bot", f"{SITE}/ya/q/bzc")  # rules match from the start
    assert not rules.allowed("bot", f"{SITE}/abc")
    assert rules.allowed("bot", f"{SITE}/acb")
    assert not rules.allowed("bot", f"{SITE}/longpathx")
    assert rules.allowed("bot", f"{SITE}/longpathx/more")
    exact = RobotsTxt("User-agent: *\nDisallow: /*.pdf$\nDisallow: /only$\n")
    assert not exact.allowed("bot", f"{SITE}/a.pdf") and exact.allowed("bot", f"{SITE}/a.pdf.html")
    assert not exact.allowed("bot", f"{SITE}/only") and exact.allowed("bot", f"{SITE}/only/")


def test_non_finite_or_negative_crawl_delay_is_ignored() -> None:
    rules = RobotsTxt("User-agent: *\nCrawl-delay: nan\n\nUser-agent: Googlebot\nCrawl-delay: -2\n")
    assert rules.crawl_delay("bot") is None
    assert rules.crawl_delay("Googlebot") is None
    assert len(rules.ignored) == 2
