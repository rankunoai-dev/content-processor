"""Step 6 (RFC 0008): technical blockers, off-site targets and the measurement plan.

Technical: robots.txt of every owned domain read for the AI crawlers (and Googlebot and
Bingbot, which feed AI Overviews, AI Mode and Copilot); the client addresses the engines
cite, checked for errors and redirects (public hosts only, at most
`CP_GEO_MAX_URL_CHECKS`); Copilot readiness of the pages that matter (bingbot allowed,
indexable, canonical to itself). Bing's own index status needs Bing Webmaster Tools.

Off-site: every third-party source the engines cite, by topic, with how often the client
is absent where it is cited, which competitors it names, its Domain Rating and links when
the backlink data knows it, and whether the media-mention reports record it mentioning
the client; plus an honest angle per kind of source.

Measurement: the holdout (prompts left without action), the baseline of each group, and
what changed since the previous tracker report of the project.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Final
from urllib.parse import urljoin, urlsplit

from pydantic import Field

from src.core.schemas import StrictModel
from src.modules.content_processor.governor.robots_rules import RobotsTxt, availability
from src.modules.geo.analysis import Analysis
from src.modules.geo.classify import domain_matches, kind_of
from src.modules.geo.diagnose import in_holdout
from src.modules.geo.match import PromptMatch

__all__ = [
    "AI_BOTS",
    "MediaOutlet",
    "OffsiteRow",
    "RobotsRow",
    "UrlCheck",
    "check_urls",
    "copilot_rows",
    "fetch_text",
    "fetch_status",
    "measurement",
    "offsite_rows",
    "robots_rows",
]

# (user agent token, who uses it, what blocking it does)
AI_BOTS: Final[tuple[tuple[str, str, str], ...]] = (
    (
        "OAI-SearchBot",
        "ChatGPT Search",
        "blocking it keeps pages out of ChatGPT Search results and citations",
    ),
    (
        "ChatGPT-User",
        "ChatGPT (pages a user asks it to open)",
        "blocking it stops ChatGPT reading a page during a chat",
    ),
    ("GPTBot", "OpenAI model training", "training only; does not decide ChatGPT Search citations"),
    (
        "Googlebot",
        "Google Search, AI Overviews and AI Mode",
        "blocking it removes pages from Google Search and its AI answers",
    ),
    (
        "Google-Extended",
        "Gemini training and grounding",
        "does not affect Google Search, AI Overviews or AI Mode",
    ),
    (
        "Bingbot",
        "Bing and Microsoft Copilot",
        "blocking it keeps pages out of Bing and Copilot answers",
    ),
    ("PerplexityBot", "Perplexity search", "blocking it keeps pages out of Perplexity answers"),
    (
        "Perplexity-User",
        "Perplexity (pages a user asks it to open)",
        "blocking it stops Perplexity reading a page on request",
    ),
    ("ClaudeBot", "Anthropic model training", "training only"),
    ("Claude-SearchBot", "Claude search", "blocking it keeps pages out of Claude's search results"),
    (
        "Claude-User",
        "Claude (pages a user asks it to open)",
        "blocking it stops Claude reading a page on request",
    ),
    (
        "Applebot-Extended",
        "Apple model training",
        "training only; Applebot itself feeds Siri and Spotlight",
    ),
    ("CCBot", "Common Crawl (used to train many models)", "training only"),
)
_SEARCH_BOTS: Final = frozenset(
    {
        "OAI-SearchBot",
        "ChatGPT-User",
        "Googlebot",
        "Bingbot",
        "PerplexityBot",
        "Perplexity-User",
        "Claude-SearchBot",
        "Claude-User",
    }
)
_ANGLE: Final[dict[str, str]] = {
    "aggregator": (
        "Ask to be listed or for the comparison to be corrected and complete; give them "
        "current product facts and rates."
    ),
    "publisher": (
        "Offer data, a study or an expert to quote on this topic; correct any outdated facts "
        "about the client."
    ),
    "community": (
        "Answer the questions as the brand with the affiliation shown, or support genuine "
        "customers; never undisclosed posts."
    ),
    "reference": (
        "Check what it says about the client is correct and sourced; suggest corrections "
        "through its own process."
    ),
    "regulator": (
        "Cannot be influenced: make sure the client's pages match what it publishes and link to it."
    ),
    "other": "Label it in the setup first (competitor, comparison site, publisher), then decide.",
    "competitor": "A competitor's own page: see the content actions.",
}

_HEADERS: Final = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/130.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
}
BROKEN_STATUSES: Final = frozenset({404, 410, 500, 502, 503, 504})
"""Errors that mean the address is broken; 401/403/429 mean the site refuses checkers."""

FetchText = Callable[[str], tuple[int | None, str]]
"""url -> (HTTP status or None, body text)."""
FetchStatus = Callable[[str], tuple[int | None, str]]
"""url -> (final HTTP status or None, final url)."""


class RobotsRow(StrictModel):
    """One crawler on one owned domain."""

    domain: str
    bot: str
    used_by: str
    allowed: bool | None
    effect: str
    note: str = ""


class UrlCheck(StrictModel):
    """A client address an answer cites."""

    url: str
    status: int | None
    final_url: str = ""
    citations: int = 0
    broken: bool = False
    redirected: bool = False
    error: str = ""


class OffsiteRow(StrictModel):
    """A third-party source the engines cite."""

    domain: str
    kind: str
    citations: int
    rows: int
    rows_client_absent: int
    competitors_named: list[str] = Field(default_factory=list)
    topics: list[str] = Field(default_factory=list)
    platforms: list[str] = Field(default_factory=list)
    top_urls: list[str] = Field(default_factory=list)
    domain_rating: float | None = None
    links_to: list[str] = Field(
        default_factory=list, description="Project websites it links to (Ahrefs)"
    )
    mentions_client: str = Field(default="", description="From the media-mention reports")
    angle: str = ""


class MediaOutlet(StrictModel):
    """An outlet from the team's media-mention (brand intelligence) reports."""

    domain: str
    name: str = ""
    mentioned: bool | None = None
    recent: bool | None = None
    sentiment: str = ""
    link: str = ""


def fetch_text(url: str, timeout: float = 15.0) -> tuple[int | None, str]:
    """GET a public URL (address checked first, redirects followed and checked)."""
    import httpx

    from src.modules.content_processor.scope.ssrf import check_host

    current = url
    try:
        with httpx.Client(timeout=timeout, follow_redirects=False) as client:
            for _ in range(5):
                host = urlsplit(current).hostname or ""
                if not check_host(host).allowed:
                    return None, ""
                response = client.get(
                    current,
                    headers={"User-Agent": "Mozilla/5.0 (compatible; content-processor GEO check)"},
                )
                if response.is_redirect and "location" in response.headers:
                    current = urljoin(current, response.headers["location"])
                    continue
                return response.status_code, response.text[:500_000]
    except (httpx.HTTPError, httpx.InvalidURL, ValueError):
        return None, ""
    return None, ""


def fetch_status(url: str, timeout: float = 15.0) -> tuple[int | None, str]:
    """The final status of a public URL and where it ends (redirects followed and checked)."""
    import httpx

    from src.modules.content_processor.scope.ssrf import check_host

    current = url
    try:
        with httpx.Client(timeout=timeout, follow_redirects=False) as client:
            for _ in range(6):
                host = urlsplit(current).hostname or ""
                if not check_host(host).allowed:
                    return None, current
                response = client.head(current, headers=_HEADERS)
                if response.status_code in (403, 405, 501):
                    response = client.get(current, headers=_HEADERS)
                if response.is_redirect and "location" in response.headers:
                    current = urljoin(current, response.headers["location"])
                    continue
                return response.status_code, current
    except httpx.HTTPError:
        return None, current
    return None, current


def robots_rows(domains: Iterable[str], fetch: FetchText) -> list[RobotsRow]:
    """The AI crawlers allowed or blocked on each owned domain's home page."""
    out: list[RobotsRow] = []
    for domain in dict.fromkeys(domains):
        status, body = fetch(f"https://{domain}/robots.txt")
        rules: RobotsTxt | None = None
        note = ""
        state = availability(status)
        if state == "disallow_all":
            note = (
                "robots.txt could not be read"
                if status is None
                else f"robots.txt answered the app HTTP {status}: if crawlers get the same, "
                "they stop until it answers (check it in Search Console)"
            )
        elif state == "allow_all":
            note = f"no robots.txt (HTTP {status}): every crawler may crawl"
        else:
            rules = RobotsTxt(body)
        for bot, used_by, effect in AI_BOTS:
            allowed: bool | None
            why = note
            if rules is not None:
                decided = rules.match(bot, f"https://{domain}/")
                allowed = decided.allowed
                if decided.rule and not allowed:
                    why = f"user-agent {decided.group}: {decided.rule}"
            elif state == "allow_all":
                allowed = True
            else:
                allowed = None
            out.append(
                RobotsRow(
                    domain=domain,
                    bot=bot,
                    used_by=used_by,
                    allowed=allowed,
                    effect=effect,
                    note=why,
                )
            )
    return out


def blocked_search_bots(rows: Sequence[RobotsRow]) -> list[RobotsRow]:
    """The crawlers that feed AI answers and are blocked."""
    return [r for r in rows if r.allowed is False and r.bot in _SEARCH_BOTS]


def check_urls(analysis: Analysis, fetch: FetchStatus, *, limit: int) -> list[UrlCheck]:
    """The client addresses the answers cite, most cited first, checked for errors."""
    cited: Counter[str] = Counter()
    for row in analysis.imported.rows:
        for run in row.citations:
            for c in run:
                if domain_matches(c.domain, analysis.setup.owned_domains):
                    cited[c.url] += 1
    out: list[UrlCheck] = []
    for url, n in cited.most_common(limit):
        status, final = fetch(url)
        same = final.rstrip("/") == url.rstrip("/")
        out.append(
            UrlCheck(
                url=url,
                status=status,
                final_url="" if same else final,
                citations=n,
                broken=status in BROKEN_STATUSES,
                redirected=not same,
                error=(
                    "no answer"
                    if status is None
                    else (
                        "the site refuses automated checks; check it in a browser"
                        if status in (401, 403, 429)
                        else ""
                    )
                ),
            )
        )
    return out


def copilot_rows(
    matches: Mapping[str, PromptMatch], robots: Sequence[RobotsRow]
) -> list[dict[str, object]]:
    """Copilot readiness of the matched pages: bingbot allowed, indexable, canonical to itself."""
    bing = {r.domain: r.allowed for r in robots if r.bot == "Bingbot"}
    seen: set[str] = set()
    out: list[dict[str, object]] = []
    for m in matches.values():
        if not m.best or m.best.url in seen:
            continue
        seen.add(m.best.url)
        host = (urlsplit(m.best.url).hostname or "").removeprefix("www.")
        allowed = next((v for d, v in bing.items() if domain_matches(host, [d])), None)
        f = m.facts
        problems = []
        if allowed is False:
            problems.append("bingbot is blocked")
        if f is not None and (f.noindex or not f.indexable):
            problems.append("noindex")
        if f is not None and f.canonical_elsewhere:
            problems.append(f"canonical to {f.canonical_elsewhere}")
        out.append(
            {
                "Page": m.best.url,
                "Bingbot allowed": "yes" if allowed else ("no" if allowed is False else "unknown"),
                "Indexable": "no" if f is not None and (f.noindex or not f.indexable) else "yes",
                "Canonical": f.canonical_elsewhere
                if f is not None and f.canonical_elsewhere
                else "itself",
                "Problems": "; ".join(problems) or "none found",
                "Bing index status": (
                    "check in Bing Webmaster Tools (URL inspection); submit changes with IndexNow"
                ),
            }
        )
    return out


@dataclass
class _Outlet:
    kind: str
    citations: int = 0
    rows: set[str] = field(default_factory=set)
    absent: set[str] = field(default_factory=set)
    competitors: set[str] = field(default_factory=set)
    topics: set[str] = field(default_factory=set)
    platforms: set[str] = field(default_factory=set)
    urls: Counter[str] = field(default_factory=Counter)


def _media_words(m: MediaOutlet | None) -> str:
    if m is None:
        return ""
    words = "yes" if m.mentioned else ("no" if m.mentioned is False else "unknown")
    if m.recent:
        words += " (last 12 months)"
    if m.sentiment:
        words += f", {m.sentiment}"
    return words


def offsite_rows(
    analysis: Analysis,
    *,
    backlinks: object | None = None,
    media: Sequence[MediaOutlet] = (),
) -> list[OffsiteRow]:
    """Every third-party source the engines cite, most citations first."""
    setup = analysis.setup
    by_row = {r.row_id: r for r in analysis.rows}
    stats: dict[str, _Outlet] = {}
    for row in analysis.imported.rows:
        ra = by_row.get(row.row_id)
        if ra is None:
            continue
        for run in row.citations:
            for c in run:
                kind = kind_of(c.domain, setup)
                if kind in ("own", "search_engine", "competitor"):
                    continue
                if domain_matches(c.domain, setup.outlets_never):
                    continue
                o = stats.setdefault(c.domain, _Outlet(kind=kind))
                o.citations += 1
                o.rows.add(row.row_id)
                if row.topic:
                    o.topics.add(row.topic)
                o.platforms.add(row.platform)
                if ra.state == "neither":
                    o.absent.add(row.row_id)
                o.competitors.update(ra.competitors_mentioned)
                o.urls[c.url] += 1
    ratings: dict[str, float | None] = {}
    links: defaultdict[str, set[str]] = defaultdict(set)
    for website in getattr(backlinks, "websites", []) or []:
        for ref in getattr(website, "refdomains", []) or []:
            d = str(getattr(ref, "domain", "")).lower().removeprefix("www.")
            ratings.setdefault(d, getattr(ref, "domain_rating", None))
            links[d].add(str(getattr(website, "name", "") or getattr(website, "website", "")))
    by_media = {m.domain: m for m in media}
    out: list[OffsiteRow] = []
    for domain, o in sorted(stats.items(), key=lambda kv: -kv[1].citations):
        m = next((v for d, v in by_media.items() if domain_matches(domain, [d])), None)
        out.append(
            OffsiteRow(
                domain=domain,
                kind=o.kind,
                citations=o.citations,
                rows=len(o.rows),
                rows_client_absent=len(o.absent),
                competitors_named=sorted(o.competitors),
                topics=sorted(o.topics),
                platforms=sorted(o.platforms),
                top_urls=[u for u, _ in o.urls.most_common(3)],
                domain_rating=next(
                    (v for d, v in ratings.items() if domain_matches(domain, [d])), None
                ),
                links_to=sorted(
                    next((v for d, v in links.items() if domain_matches(domain, [d])), set())
                ),
                mentions_client=_media_words(m),
                angle=_ANGLE.get(o.kind, _ANGLE["other"]),
            )
        )
    return out


def measurement(
    analysis: Analysis,
    previous: Analysis | None,
    *,
    ai_sessions: Mapping[str, int],
    matches: Mapping[str, PromptMatch],
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    """(the plan: one row per prompt with its group and baseline; the changes since last time)."""
    from src.modules.content_processor.analysis.semantic_report import join_key

    share = analysis.setup.holdout_share
    plan: list[dict[str, object]] = []
    by_prompt: defaultdict[str, list[object]] = defaultdict(list)
    for r in analysis.rows:
        by_prompt[r.prompt].append(r)
    next_run = (analysis.imported.created_at + timedelta(days=30)).date().isoformat()
    for prompt, rows in by_prompt.items():
        cited = sum(getattr(r, "cited_runs", 0) for r in rows)
        named = sum(getattr(r, "mentioned_runs", 0) for r in rows)
        runs = sum(getattr(r, "runs", 0) for r in rows) or 1
        m = matches.get(prompt)
        page = m.best.url if m and m.best else ""
        plan.append(
            {
                "Prompt": prompt,
                "Topic": getattr(rows[0], "topic", ""),
                "Group": "held back (no action)" if in_holdout(prompt, share) else "acted on",
                "Platforms": len(rows),
                "Citation rate now %": round(100 * cited / runs, 1),
                "Mention rate now %": round(100 * named / runs, 1),
                "Matched client page": page,
                "GA4 AI-assistant sessions on it": ai_sessions.get(join_key(page), "")
                if page
                else "",
                "Next tracker run": next_run,
            }
        )
    changes: list[dict[str, object]] = []
    if previous is not None:
        before = {(r.prompt, r.platform): r for r in previous.rows}
        order = {
            "neither": 0,
            "mentioned_not_cited": 1,
            "cited_not_mentioned": 1,
            "cited_and_mentioned": 2,
        }
        for r in analysis.rows:
            old = before.get((r.prompt, r.platform))
            if old is None:
                continue
            delta = order[r.state] - order[old.state]
            changes.append(
                {
                    "Prompt": r.prompt,
                    "Platform": r.platform,
                    "Group": "held back (no action)" if in_holdout(r.prompt, share) else "acted on",
                    "Before": old.state.replace("_", " "),
                    "Now": r.state.replace("_", " "),
                    "Change": "better" if delta > 0 else ("worse" if delta < 0 else "same"),
                    "Cited runs before / now": (
                        f"{old.cited_runs}/{old.runs} -> {r.cited_runs}/{r.runs}"
                    ),
                    "Named runs before / now": (
                        f"{old.mentioned_runs}/{old.runs} -> {r.mentioned_runs}/{r.runs}"
                    ),
                }
            )
    return plan, changes


def read_media_report(rows: Iterable[Sequence[object]]) -> list[MediaOutlet]:
    """Outlets from a media-mention workbook sheet (header row first)."""
    it = iter(rows)
    header = next(it, None)
    if header is None:
        return []
    names = [" ".join(str(h or "").lower().split()) for h in header]

    def col(*keys: str) -> int | None:
        for i, n in enumerate(names):
            if any(k in n for k in keys):
                return i
        return None

    site_i = col("website address", "website", "domain")
    outlet_i = col("outlet")
    mention_i = next((i for i, n in enumerate(names) if "mentioned" in n and "12" not in n), None)
    recent_i = next((i for i, n in enumerate(names) if "12 months" in n), None)
    sentiment_i = col("sentiment")
    link_i = col("link")
    out: list[MediaOutlet] = []
    for raw in it:
        cells = list(raw)

        def cell(i: int | None, cells: list[object] = cells) -> str:
            return (
                str(cells[i]).strip()
                if i is not None and i < len(cells) and cells[i] is not None
                else ""
            )

        site = cell(site_i) or cell(link_i)
        domain = (
            (urlsplit(site if "//" in site else f"https://{site}").hostname or "")
            .lower()
            .removeprefix("www.")
        )
        if not domain or "." not in domain:
            continue

        def yes(text: str) -> bool | None:
            t = text.lower()
            return True if t.startswith("y") else (False if t.startswith("n") else None)

        out.append(
            MediaOutlet(
                domain=domain,
                name=cell(outlet_i),
                mentioned=yes(cell(mention_i)),
                recent=yes(cell(recent_i)),
                sentiment="" if cell(sentiment_i) in ("-", "") else cell(sentiment_i),
                link="" if cell(link_i) in ("-", "") else cell(link_i),
            )
        )
    return out
