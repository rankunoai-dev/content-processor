"""The GEO setup form, imported tracker rows, and the analysis of one import."""

from __future__ import annotations

from datetime import datetime
from typing import Final, Literal

from pydantic import Field, field_validator

from src.core.schemas import StrictModel

__all__ = [
    "PLATFORMS",
    "CitedUrl",
    "Competitor",
    "GeoSetup",
    "PromptState",
    "RowAnalysis",
    "SourceKind",
    "TrackerImport",
    "TrackerRow",
]

PLATFORMS: Final = (
    "ChatGPT Search",
    "Google AI Overview",
    "Google AI Mode",
    "Copilot",
    "Perplexity",
    "Gemini",
    "Claude",
)
SourceKind = Literal[
    "own",
    "competitor",
    "aggregator",
    "regulator",
    "publisher",
    "community",
    "reference",
    "search_engine",
    "other",
]
PromptState = Literal[
    "cited_and_mentioned", "cited_not_mentioned", "mentioned_not_cited", "neither"
]
Stage = Literal["learn", "compare", "decide", "onboard", "support"]
ContentType = Literal[
    "faq_answers", "guides", "comparisons", "product_updates", "calculators", "news", "other"
]
Compliance = Literal[
    "none",
    "us_life_insurance",
    "us_annuities_broker_dealer",
    "hk_insurance",
    "canada_insurance",
    "other",
]


_DEFAULT_TYPES: Final[tuple[ContentType, ...]] = (
    "faq_answers",
    "guides",
    "comparisons",
    "product_updates",
)


def _clean_list(values: list[str]) -> list[str]:
    out: list[str] = []
    for v in values:
        v = " ".join(str(v).split())
        if v and v.casefold() not in {o.casefold() for o in out}:
            out.append(v)
    return out


def _clean_domains(values: list[str]) -> list[str]:
    out: list[str] = []
    for v in values:
        d = str(v).strip().lower()
        for prefix in ("https://", "http://"):
            d = d.removeprefix(prefix)
        d = d.split("/")[0].split("?")[0].removeprefix("www.")
        if d and "." in d and d not in out:
            out.append(d)
    return out


class Competitor(StrictModel):
    """A competitor, or another cited source the team has labelled."""

    name: str = Field(min_length=1, max_length=120)
    domains: list[str] = Field(default_factory=list, max_length=20)
    aliases: list[str] = Field(default_factory=list, max_length=40)
    kind: Literal["competitor", "aggregator", "publisher", "regulator", "ignore"] = "competitor"
    read: Literal["track", "live_read", "focused_scan"] = Field(
        default="track",
        description="track only, read its cited pages live, or scrape its key pages",
    )

    @field_validator("domains")
    @classmethod
    def _domains(cls, v: list[str]) -> list[str]:
        return _clean_domains(v)

    @field_validator("aliases")
    @classmethod
    def _aliases(cls, v: list[str]) -> list[str]:
        return _clean_list(v)

    def names(self) -> list[str]:
        """Every name that counts as a mention of it."""
        return _clean_list([self.name, *self.aliases])


class GeoSetup(StrictModel):
    """The setup form (RFC 0008 section 11): what the module needs from the team."""

    project_id: str
    # A. brand and market
    brand_names: list[str] = Field(min_length=1, max_length=40)
    product_names: list[str] = Field(default_factory=list, max_length=200)
    owned_domains: list[str] = Field(min_length=1, max_length=40)
    market: str = Field(default="", max_length=80)
    languages: list[str] = Field(default_factory=list, max_length=10)
    compliance: Compliance = "none"
    country: str = Field(
        default="", pattern=r"^([A-Za-z]{2})?$", description="Two letters, for captures (HK, US)"
    )
    # B. competitors
    competitors: list[Competitor] = Field(default_factory=list, max_length=60)
    # C. prompts
    prompt_source: Literal["upload", "capture", "both"] = "upload"
    # D. platforms
    platforms: list[str] = Field(
        default_factory=lambda: list(PLATFORMS[:4]), min_length=1, max_length=len(PLATFORMS)
    )
    # E. content scope and rules
    focus_topics: list[str] = Field(default_factory=list, max_length=60)
    stages: list[Stage] = Field(default_factory=list)
    protected_paths: list[str] = Field(default_factory=list, max_length=100)
    new_page_folders: list[str] = Field(default_factory=list, max_length=40)
    content_types: list[ContentType] = Field(default_factory=lambda: list(_DEFAULT_TYPES))
    guidelines: str = Field(default="", max_length=20_000)
    approved_claims: list[str] = Field(default_factory=list, max_length=500)
    never_claims: list[str] = Field(default_factory=list, max_length=500)
    reviewer_name: str = Field(default="", max_length=120)
    reviewer_email: str = Field(default="", max_length=200)
    # F. off-site
    offsite: bool = True
    outlets_never: list[str] = Field(default_factory=list, max_length=200)
    # G. output
    output: Literal["diagnosis", "briefs", "drafts"] = "briefs"
    writer: Literal["context_pack", "claude"] = "context_pack"
    max_cost_usd: float = Field(default=10.0, ge=0.0, le=500.0)
    draft_languages: list[str] = Field(default_factory=list, max_length=10)
    holdout_share: float = Field(default=0.2, ge=0.0, le=0.5)
    # record
    saved: bool = Field(default=False, description="False: a draft prefilled from the project")
    updated_at: datetime | None = None
    updated_by: str = ""

    @field_validator("brand_names", "product_names", "focus_topics")
    @classmethod
    def _names(cls, v: list[str]) -> list[str]:
        return _clean_list(v)

    @field_validator("owned_domains", "outlets_never")
    @classmethod
    def _owned(cls, v: list[str]) -> list[str]:
        return _clean_domains(v)

    @field_validator("platforms")
    @classmethod
    def _known_platforms(cls, v: list[str]) -> list[str]:
        unknown = [p for p in v if p not in PLATFORMS]
        if unknown:
            msg = f"unknown platform(s): {', '.join(unknown)}; known: {', '.join(PLATFORMS)}"
            raise ValueError(msg)
        return list(dict.fromkeys(v))

    @field_validator("reviewer_email")
    @classmethod
    def _email(cls, v: str) -> str:
        v = v.strip()
        if v and ("@" not in v or "." not in v.rsplit("@", 1)[-1]):
            raise ValueError("the reviewer's email address is not valid")
        return v

    def problems(self) -> list[str]:
        """Checks across fields: alias collisions and domains claimed twice."""
        out: list[str] = []
        brand = {n.casefold() for n in self.brand_names}
        owned = set(self.owned_domains)
        for c in self.competitors:
            clash = sorted({n for n in c.names() if n.casefold() in brand})
            if clash:
                out.append(f"{c.name}: {', '.join(clash)} is also a name of the client")
            both = sorted(owned & set(c.domains))
            if both:
                out.append(f"{c.name}: {', '.join(both)} is also an owned domain")
        return out


class CitedUrl(StrictModel):
    """One source an answer cited."""

    url: str
    domain: str
    position: int | None = None


class TrackerRow(StrictModel):
    """One prompt on one platform, with every run (from a tracker report or a capture)."""

    row_id: str
    topic: str = ""
    prompt: str
    platform: str
    runs: int = Field(ge=1)
    client_cited_runs: int | None = None
    client_mentioned_runs: int | None = None
    competitor_cited_runs: int | None = None
    competitor_mentioned_runs: int | None = None
    citations: list[list[CitedUrl]] = Field(
        default_factory=list, description="One list per run, in the order the answer gave them"
    )
    both_runs: list[str] = Field(default_factory=list, description="URLs cited in every run")
    overlap_pct: float | None = None
    client_snippets: list[str] = Field(default_factory=list)
    competitor_snippets: list[str] = Field(default_factory=list)
    answers: list[str] = Field(default_factory=list, description="The full answer of each run")
    media_outlets: list[str] = Field(default_factory=list)
    note: str = ""
    method: Literal["imported", "captured_ui", "captured_api"] = "imported"


class TrackerImport(StrictModel):
    """One tracker report as imported."""

    import_id: str
    project_id: str
    created_at: datetime
    created_by: str = ""
    file_name: str
    layout: str = Field(description="The column layout recognised, or 'mapped by hand'")
    mapping: dict[str, str] = Field(default_factory=dict, description="Field -> column header")
    rows: list[TrackerRow]
    warnings: list[str] = Field(default_factory=list)


class RowAnalysis(StrictModel):
    """One tracker row read with the setup: the client's state and what surrounds it."""

    row_id: str
    topic: str
    prompt: str
    platform: str
    runs: int
    cited_runs: int
    mentioned_runs: int
    state: PromptState
    steady: bool = Field(description="The client's presence (or absence) is the same in every run")
    competitors_cited: list[str] = Field(default_factory=list)
    competitors_mentioned: list[str] = Field(default_factory=list)
    overlap_pct: float | None = None
    open_slot: bool = Field(default=False, description="Under 30% of sources repeat between runs")
    client_urls: list[str] = Field(default_factory=list)
    source_kinds: dict[str, int] = Field(default_factory=dict)
    top_sources: list[str] = Field(default_factory=list)
    disagreements: list[str] = Field(
        default_factory=list, description="Where the tracker's own flags differ from what we read"
    )
    first_step: str = ""
