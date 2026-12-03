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
    "Fit",
    "Keyword",
    "PageType",
    "PlannedPage",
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
    competitors_top10: int = 0
    ads_cost: float | None = None
    extra_visits: float = 0.0
    priority: float = 0.0
    factors: dict[str, float] = Field(default_factory=dict)
    phase: Literal["Do first", "Next", "Later"] = "Later"
    why: str = ""
    notes: list[str] = Field(default_factory=list)


class TopicalMap(StrictModel):
    """One finished map (its keywords are in `keywords.jsonl` next to it)."""

    map_id: str
    project_id: str
    built_at: datetime
    seconds: float = 0.0
    database: str = "us"
    themes: ThemeList
    pages: list[PlannedPage] = Field(default_factory=list)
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
