"""Contracts of a monitoring check: what changed on each website, theme drift, alerts.

A check compares, for every website of a project's scope, its latest scrape with
the scrape before it, places new pages into the project's current theme map, and
compares that map with the one used by the previous check. Alerts rank what an
analyst should look at first. Everything is computed on this machine from stored
scrapes; nothing is fetched.
"""

from __future__ import annotations

from datetime import datetime
from typing import Final, Literal

from pydantic import Field

from src.core.schemas import StrictModel

__all__ = [
    "CHECK_VERSION",
    "Alert",
    "AlertKind",
    "MonitorCheck",
    "PageChange",
    "PageRef",
    "PriceChange",
    "Severity",
    "SiteDiff",
    "TemplateChange",
    "ThemeDrift",
    "WatchSettings",
    "PageDecision",
    "RecrawlPlan",
    "SitePlan",
    "DigestLevel",
    "LinkSignal",
    "RankSignal",
    "SearchSignals",
]

CHECK_VERSION: Final = "monitor-v1"

Severity = Literal["high", "medium", "low", "info"]
AlertKind = Literal[
    "competitor_push_in_client_theme",
    "competitor_new_theme",
    "ownership_shift",
    "price_change",
    "client_pages_removed",
    "competitor_pages_removed",
    "competitor_rewrites",
    "pillar_drift",
    "client_content_change",
    "competitor_content_growth",
    "competitor_messaging_shift",
    "competitor_new_tables",
    "competitor_topic_drift",
    "ranking_drop",
    "competitor_ranking_gain",
    "backlinks_lost",
    "authority_shift",
    "client_seo_regression",
    "competitor_schema_added",
    "competitor_intent_shift",
    "client_traffic_decay",
    "client_conversion_drop",
    "client_ranking_drop",  # no longer raised (ranking_drop replaced it); old checks still load
]
DigestLevel = Literal["off", "high", "medium"]


class PageRef(StrictModel):
    """A page, with the theme it sits in when known."""

    url: str
    title: str | None = None
    theme_id: str | None = None
    theme: str | None = None


class PriceChange(StrictModel):
    """An amount that changed in the same wording on a page."""

    before: str
    after: str
    context: str = Field(description="The words around the amount")


class PageChange(StrictModel):
    """How one page changed between two scrapes."""

    url: str
    title: str | None = None
    theme_id: str | None = None
    theme: str | None = None
    head_changes: dict[str, dict[str, str | None]] = Field(default_factory=dict)
    sections_added: int = Field(default=0, ge=0)
    sections_removed: int = Field(default=0, ge=0)
    added_text: list[str] = Field(default_factory=list)
    removed_text: list[str] = Field(default_factory=list)
    drift: float = Field(ge=0.0, le=1.0, description="Share of the page's sections that changed")
    prices: list[PriceChange] = Field(default_factory=list)
    new_numbers: list[str] = Field(default_factory=list)
    is_pillar: bool = False
    words_before: int = Field(default=0, ge=0, description="Main-content words before")
    words_after: int = Field(default=0, ge=0, description="Main-content words after")
    headings_added: list[str] = Field(default_factory=list, description="New H2/H3 headings")
    headings_removed: list[str] = Field(default_factory=list, description="H2/H3 headings gone")
    new_terms: list[str] = Field(
        default_factory=list, description="Words in the new headings (and H1) not in the old ones"
    )
    dropped_terms: list[str] = Field(
        default_factory=list, description="Words of the old headings (and H1) no longer there"
    )
    blocks_added: dict[str, int] = Field(
        default_factory=dict, description="Tables, pricing blocks, FAQs, forms: how many more"
    )
    blocks_removed: dict[str, int] = Field(default_factory=dict, description="How many fewer")
    meaning: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="How close the new version's meaning is to the old (1 = same topic); "
        "None when no meaning model scored it or the page is too thin",
    )
    schema_added: list[str] = Field(
        default_factory=list, description="Structured-data types the page gained"
    )
    schema_removed: list[str] = Field(
        default_factory=list, description="Structured-data types the page lost"
    )
    schema_broken: bool = Field(
        default=False, description="A structured-data block that was readable no longer is"
    )
    noindex: Literal["added", "removed"] | None = Field(
        default=None, description="The robots meta tag started (or stopped) saying noindex"
    )
    canonical_moved: bool = Field(
        default=False, description="The canonical pointed at the page itself and now elsewhere"
    )
    ctas_added: list[str] = Field(
        default_factory=list, description="Strong calls to action new on this page"
    )
    ctas_removed: list[str] = Field(default_factory=list, description="Strong ones gone")
    strong_ctas_before: int = Field(
        default=0, ge=0, description="Strong calls to action the page had before"
    )
    images_missing_alt: tuple[int, int] | None = Field(
        default=None,
        description="Images without alt text before and after; None when either scrape has "
        "no inventory",
    )

    @property
    def seo_regressions(self) -> list[str]:
        """What got worse for search engines, in plain words."""
        out: list[str] = []
        if self.noindex == "added":
            out.append("now noindex")
        if self.canonical_moved:
            after = (self.head_changes.get("canonical") or {}).get("after")
            out.append(f"canonical now points to {after}" if after else "canonical moved away")
        if self.schema_broken:
            out.append("structured data no longer readable")
        if self.schema_removed:
            out.append("structured data removed: " + ", ".join(self.schema_removed))
        if self.images_missing_alt and self.images_missing_alt[1] - self.images_missing_alt[0] >= 3:
            out.append(
                f"images without alt text {self.images_missing_alt[0]} → "
                f"{self.images_missing_alt[1]}"
            )
        return out

    @property
    def words_delta(self) -> int:
        """Main-content words added (negative: removed)."""
        return self.words_after - self.words_before


class TemplateChange(StrictModel):
    """A line added or removed on many pages at once (template, navigation, related links)."""

    line: str
    added_on: int = Field(default=0, ge=0, description="Pages it appeared on")
    removed_on: int = Field(default=0, ge=0, description="Pages it disappeared from")
    urls: list[str] = Field(default_factory=list, description="Those pages")


class SiteDiff(StrictModel):
    """One website: its latest scrape against the one before."""

    website: str
    name: str
    role: Literal["client", "competitor"]
    baseline_run: str | None = None
    latest_run: str | None = None
    baseline_at: datetime | None = None
    latest_at: datetime | None = None
    note: str = ""
    new_pages: list[PageRef] = Field(default_factory=list)
    removed_pages: list[PageRef] = Field(default_factory=list)
    changed_pages: list[PageChange] = Field(default_factory=list)
    unchanged_pages: int = Field(default=0, ge=0)
    template_changes: list[TemplateChange] = Field(default_factory=list)
    drift: float = Field(default=0.0, ge=0.0, le=1.0, description="Share of pages that changed")
    meaning_model: str | None = Field(
        default=None, description="The model that scored the changed pages' meaning"
    )
    meaning_note: str = Field(default="", description="Why meaning was not scored, when not")


class ThemeDrift(StrictModel):
    """How one theme moved: new and removed pages per website, ownership before and after."""

    theme_id: str
    label: str
    status: Literal["new", "gone", "existing"] = "existing"
    ownership_before: str | None = None
    ownership_after: str | None = None
    new_pages: dict[str, int] = Field(default_factory=dict, description="Website -> new pages")
    removed_pages: dict[str, int] = Field(default_factory=dict)
    pages_before: dict[str, int] = Field(default_factory=dict)
    pages_after: dict[str, int] = Field(default_factory=dict)


class Alert(StrictModel):
    """Something an analyst should look at, most important first."""

    alert_id: str
    severity: Severity
    kind: AlertKind
    website: str
    title: str
    detail: str
    theme_id: str | None = None
    urls: list[str] = Field(default_factory=list)


class RankSignal(StrictModel):
    """A keyword whose position moved enough to matter, with what changed on its page."""

    website: str
    name: str
    role: Literal["client", "competitor"]
    keyword: str
    before: int | None = Field(description="Position at the earlier snapshot (None: not ranked)")
    after: int | None = Field(description="Position now (None: not in the list any more)")
    volume: int = Field(default=0, ge=0)
    intent: str | None = None
    theme: str | None = None
    url_before: str | None = None
    url_after: str | None = None
    uncertain: bool = Field(
        default=False,
        description="The list it is missing from was cut at a line limit, so it may still rank",
    )
    page_change: str = Field(
        default="", description="What a scrape saw change on the ranking page in the same window"
    )
    client_position: int | None = Field(
        default=None, description="Competitor gains: the client's position now on that keyword"
    )


class LinkSignal(StrictModel):
    """A website's authority and referring domains between two backlink snapshots."""

    website: str
    name: str
    role: Literal["client", "competitor"]
    dr_before: float | None = None
    dr_after: float | None = None
    refdomains_before: int | None = None
    refdomains_after: int | None = None
    lost: list[str] = Field(default_factory=list, description="Referring domains gone (no spam)")
    lost_strong: list[str] = Field(
        default_factory=list, description="Lost domains of DR 50+, with their DR"
    )
    note: str = ""


class SearchSignals(StrictModel):
    """Rankings and links compared between the snapshots seen by two checks."""

    research_before: str | None = None
    research_after: str | None = Field(
        default=None, description="The research snapshot this check read (the next one's base)"
    )
    research_note: str = ""
    backlinks_before: str | None = None
    backlinks_after: str | None = None
    backlinks_note: str = ""
    dummy: bool = Field(default=False, description="Either snapshot came from a stand-in")
    rankings: list[RankSignal] = Field(default_factory=list)
    links: list[LinkSignal] = Field(default_factory=list)


class MonitorCheck(StrictModel):
    """One monitoring check of a project."""

    check_version: Literal["monitor-v1"] = CHECK_VERSION
    check_id: str
    project_id: str
    created_at: datetime
    trigger: Literal["manual", "auto"] = "manual"
    previous_check_id: str | None = None
    theme_map_id: str | None = None
    previous_theme_map_id: str | None = None
    websites: list[SiteDiff]
    theme_drift: list[ThemeDrift] = Field(default_factory=list)
    alerts: list[Alert] = Field(default_factory=list)
    stats: dict[str, int] = Field(default_factory=dict)
    signals: SearchSignals | None = Field(
        default=None, description="Ranking and link changes (Research and Backlinks)"
    )
    notes: list[str] = Field(default_factory=list)


class WatchSettings(StrictModel):
    """How a project is watched."""

    auto_check: bool = Field(
        default=True, description="Check by itself after each new scrape (local, no traffic)"
    )
    rescrape_every_days: int = Field(
        default=0,
        ge=0,
        le=90,
        description="Scheduled re-scrape this often (core pages are checked on every pass); "
        "0 = off (it contacts the websites)",
    )
    smart_recrawl: bool = Field(
        default=True,
        description="Scheduled passes check core pages and pages the sitemap shows changed; "
        "other pages only when older than other_every_days (off: every page every pass)",
    )
    other_every_days: int = Field(
        default=30, ge=1, le=365, description="How often pages that are not core are checked"
    )
    use_sitemaps: bool = Field(
        default=True, description="Read each website's sitemap last-modified dates"
    )
    core_urls: list[str] = Field(
        default_factory=list, max_length=200, description="Pages always treated as core"
    )
    core_limit: int = Field(default=50, ge=1, le=500, description="Core pages per website")
    push_threshold: int = Field(
        default=3, ge=1, le=100, description="New competitor pages in a client theme that alert"
    )
    rank_min_volume: int = Field(
        default=50,
        ge=0,
        le=1_000_000,
        description="Ranking alerts: keywords with fewer monthly searches are left out "
        "unless they are buyer searches (commercial or transactional)",
    )
    digest_level: DigestLevel = Field(
        default="off", description="Email the new alerts of this severity and above"
    )
    digest_to: list[str] = Field(
        default_factory=list,
        description="Who gets the digest, partly hidden (the addresses are kept apart)",
    )
    last_rescrape_at: datetime | None = None
    last_auto_check_at: datetime | None = None
    last_digest_at: datetime | None = None
    last_digest_note: str = ""


class PageDecision(StrictModel):
    """What a scheduled pass does with one page, and why."""

    url: str
    tier: Literal["core", "other"]
    action: Literal["check", "skip"]
    reason: str
    sitemap_lastmod: datetime | None = None
    last_captured: datetime | None = None


class SitePlan(StrictModel):
    """One website's recrawl plan."""

    site_id: str
    name: str
    role: Literal["client", "competitor"]
    website: str
    baseline_run: str | None = None
    sitemap_files: list[str] = Field(default_factory=list)
    sitemap_addresses: int = Field(default=0, ge=0)
    sitemap_dates: int = Field(default=0, ge=0, description="Addresses with a last-modified date")
    sitemap_note: str = ""
    core: int = Field(default=0, ge=0)
    check: int = Field(default=0, ge=0)
    skip: int = Field(default=0, ge=0)
    run_id: str | None = Field(default=None, description="The scrape queued for it, if any")
    note: str = ""
    pages: list[PageDecision] = Field(default_factory=list)


class RecrawlPlan(StrictModel):
    """Which pages a scheduled re-scrape checks and which it carries forward."""

    plan_id: str
    project_id: str
    created_at: datetime
    trigger: str = Field(description="preview, scheduled or manual")
    core_every_days: int = Field(ge=0)
    other_every_days: int = Field(ge=1)
    sites: list[SitePlan] = Field(default_factory=list)
