"""Data types of the topical map.

Unknown is never zero: a search volume, difficulty or price no source gave stays `None`
all the way to the workbook, where it is shown blank.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any, Final, Literal

from pydantic import Field

from src.core.schemas import StrictModel

__all__ = [
    "FIT_WEIGHT",
    "Action",
    "BuildStatus",
    "ClientPage",
    "Confidence",
    "CoverageRow",
    "Fit",
    "Keyword",
    "PageType",
    "PlannedPage",
    "SitePage",
    "SourceState",
    "ThemeDef",
    "ThemeList",
    "TopicalMap",
    "TopicalSetup",
]

Fit = Literal["High", "Medium", "Low"]
PageType = Literal[
    "Service page",
    "Product page",
    "Comparison",
    "Guide",
    "How-to",
    "Definition",
    "Template or tool",
    "Industry page",
    "Local page",
]
Action = Literal["Build", "Improve", "Defend", "Fix"]
FIT_WEIGHT: Final[dict[str, float]] = {"High": 1.0, "Medium": 0.6, "Low": 0.3}


class TopicalSetup(StrictModel):
    """What the team tells the topical map (prefilled from the project)."""

    project_id: str
    database: str = Field(default="us", pattern=r"^[a-z]{2}(-[a-z]+)?$", description="Market")
    brand_terms: list[str] = Field(default_factory=list, max_length=100)
    business: str = Field(default="", max_length=2000, description="What the client sells")
    audience: str = Field(default="", max_length=1000, description="Who buys it, and who does not")
    suites: list[str] = Field(
        default_factory=list, max_length=12, description="The client's product lines (level 0)"
    )
    not_offered: list[str] = Field(default_factory=list, max_length=200)
    section: str = Field(
        default="", max_length=200, description="Only this folder of the website, e.g. /software"
    )
    max_semrush_units: int = Field(default=10_000, ge=0, le=1_000_000)
    use_claude: bool = True
    max_claude_usd: float = Field(default=2.0, ge=0, le=100)
    saved: bool = False
    updated_at: datetime | None = None
    updated_by: str = Field(default="", max_length=120)


class ThemeDef(StrictModel):
    """One theme of the approved list."""

    theme_id: str = Field(pattern=r"^t\d{1,3}$")
    name: str = Field(min_length=2, max_length=80)
    description: str = Field(default="", max_length=400)
    fit: Fit = "Medium"
    suite: str = Field(default="", max_length=80, description="Level 0: the product line")


class ThemeList(StrictModel):
    """The project's themes: suggested by the engine, then approved by a person."""

    themes: list[ThemeDef] = Field(default_factory=list, max_length=60)
    approved: bool = False
    source: str = Field(default="", max_length=200)
    updated_at: datetime | None = None
    updated_by: str = Field(default="", max_length=120)


class SourceState(StrictModel):
    """One data source on the readiness screen and in the workbook's last sheet."""

    key: str
    name: str
    state: Literal["used", "ready", "missing", "refused"]
    detail: str = ""
    keywords: int = 0
    gives: str = Field(default="", description="What the report loses without it")


@dataclass(slots=True)
class Keyword:
    """One search, with everything the sources say about it."""

    keyword: str
    volume: int | None = None
    difficulty: float | None = None
    cpc: float | None = None
    intent: str = ""
    sources: list[str] = field(default_factory=list)
    positions: dict[str, tuple[int, str]] = field(default_factory=dict)
    """domain -> (position, URL)"""
    gsc_impressions: int | None = None
    gsc_clicks: int | None = None
    gsc_position: float | None = None
    gsc_url: str = ""
    ads_cost: float | None = None
    ads_clicks: int | None = None
    ads_conversions: float | None = None
    group: str = ""
    """Plurals and other word orders of one search share a group; its demand counts once."""
    brand: str = ""
    team_group: str = ""
    """The group a person gave it in an uploaded list."""
    checked: bool = False
    """A ranking list of the client has it with no position: it was checked and not found."""
    list_volume: int | None = None
    """Its volume in an uploaded ranking list: the same source knows this search."""
    near_me: bool = False
    theme_id: str = ""
    page_id: str = ""
    excluded: str = ""
    review: str = ""

    def to_json(self) -> dict[str, Any]:
        """Plain data (tuples become lists)."""
        return asdict(self)

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> Keyword:
        """Read `to_json` back."""
        out = cls(**data)
        out.positions = {k: (int(v[0]), str(v[1])) for k, v in out.positions.items()}
        return out


class ClientPage(StrictModel):
    """One address of the client's websites, and how much is known about it."""

    url: str
    key: str
    title: str = ""
    h1: str = ""
    words: int = 0
    read: bool = Field(default=False, description="Scraped: its text is known")
    problem: str = Field(default="", description="noindex, canonical elsewhere, unreadable")
    sources: list[str] = Field(default_factory=list)
    canonical_key: str = Field(default="", description="The page this one points to")
    listing: bool = Field(default=False, description="A tag, category or search page")


class PlannedPage(StrictModel):
    """One page of the map: the searches it should answer and what to do."""

    page_id: str
    theme_id: str
    theme: str
    suite: str = ""
    subtheme: str = ""
    h1: str = ""
    tier: Literal["Tier 1", "Tier 2", "Tier 3"] = "Tier 3"
    build: int = 0
    score: float = Field(default=0.0, description="Searches in reach x (100 - difficulty) / 100")
    buyer: str = ""
    value: str = ""
    focus: list[str] = Field(default_factory=list)
    name: str
    page_type: PageType
    funnel: Literal["TOFU", "MOFU", "BOFU"]
    fit: Fit
    action: Action
    url: str = ""
    url_basis: str = ""
    url_read: bool = False
    suggested_path: str = ""
    primary_keyword: str = ""
    also_targets: list[str] = Field(default_factory=list)
    keywords: int = 0
    demand: int = Field(default=0, description="Monthly searches, variants counted once")
    demand_unknown: int = Field(default=0, description="Searches no source gave a volume for")
    difficulty: float | None = Field(default=None, description="Volume-weighted average")
    client_position: int | None = None
    client_top10: int = 0
    competitor: str = ""
    competitor_position: int | None = None
    competitor_url: str = ""
    closest: str = Field(default="", description="To build: the nearest client page today")
    closest_kind: str = ""
    overlap: bool = Field(default=False, description="The nearest page may already cover this")
    missing: bool = Field(
        default=False, description="A competitor has a page for this and the client has none"
    )
    competitors_top10: int = 0
    rivals_top: dict[str, int] = Field(
        default_factory=dict, description="competitor -> searches on page one"
    )
    ads_cost: float | None = None
    extra_visits: float = 0.0
    priority: float = 0.0
    factors: dict[str, float] = Field(default_factory=dict)
    phase: Literal["Do first", "Next", "Later"] = "Later"
    why: str = ""
    notes: list[str] = Field(default_factory=list)


class SitePage(StrictModel):
    """One address of the client or a competitor, and the subject it is about."""

    website: str
    url: str
    title: str = ""
    kind: Literal["main", "article", "company"] = "main"
    theme_id: str = Field(default="", description="Empty: no theme (company pages, odd ones)")
    subtheme: str = ""
    keywords: int = Field(default=0, description="Searches it ranks for, when a list says so")
    sources: list[str] = Field(default_factory=list)


class CoverageRow(StrictModel):
    """One sub-theme: the client's pages against each competitor's."""

    suite: str
    theme_id: str
    theme: str
    subtheme: str
    client_main: int = 0
    client_articles: int = 0
    rivals: dict[str, tuple[int, int]] = Field(
        default_factory=dict, description="competitor -> (main pages, articles)"
    )
    client_top10: int = 0
    rivals_top10: int = 0
    searches: int = 0
    selling: bool = Field(default=False, description="People here look for a product or service")
    demand: int = 0
    status: Literal[
        "Missing",
        "Articles only",
        "Competitors stronger",
        "Ranks poorly",
        "Covered",
        "Only the client",
        "No pages",
    ] = "No pages"
    why: str = ""
    proof: dict[str, str] = Field(
        default_factory=dict, description="competitor -> one of its pages on this"
    )
    closest: str = Field(default="", description="The client page nearest to a gap")
    confidence: Literal["High", "Medium", "Low"] = "Medium"


class Confidence(StrictModel):
    """How sure the theme list is, from checks that can be repeated."""

    reruns: list[int] = Field(default_factory=list, description="Themes found by each fresh run")
    rerun_agreement: list[float] = Field(default_factory=list, description="Share sorted alike")
    local_agreement: float | None = None
    team_agreement: float | None = Field(
        default=None, description="Share placed as in a keyword list the team had grouped itself"
    )
    team_keywords: int = 0
    team_groups: int = 0
    pages_placed: float | None = Field(
        default=None, description="Share of the client's subject pages that fit a theme"
    )
    leftovers: list[str] = Field(default_factory=list)
    themes: dict[str, float] = Field(default_factory=dict, description="theme id -> agreement")
    moved: dict[str, str] = Field(
        default_factory=dict, description="theme id -> where fresh runs put its searches"
    )


class TopicalMap(StrictModel):
    """One finished map (its keywords are in `keywords.jsonl` next to it)."""

    map_id: str
    project_id: str
    built_at: datetime
    seconds: float = 0.0
    database: str = "us"
    themes: ThemeList
    pages: list[PlannedPage] = Field(default_factory=list)
    coverage: list[CoverageRow] = Field(default_factory=list)
    confidence: Confidence = Field(default_factory=Confidence)
    sources: list[SourceState] = Field(default_factory=list)
    client_domains: list[str] = Field(default_factory=list)
    competitor_domains: dict[str, str] = Field(default_factory=dict)
    stats: dict[str, float] = Field(default_factory=dict)
    notes: list[str] = Field(default_factory=list)


class BuildStatus(StrictModel):
    """A background build's state."""

    state: Literal["idle", "running", "done", "failed"] = "idle"
    step: str = ""
    message: str = ""
    started_at: datetime | None = None
    finished_at: datetime | None = None
    eta_seconds: float | None = None
