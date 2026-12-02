"""Shared data objects: the CanonicalPageModel that Module 0 produces and every other
module reads, and the Finding / Recommendation objects modules emit.

Field names follow the rulebook's recommendation format (CMT-004) so the output maps
straight onto a Word comment or a dashboard row.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal, Optional

from pydantic import BaseModel, Field


@dataclass
class JobInput:
    """What a person supplies for one audit job, on top of the page itself."""
    primary_keyword: Optional[str] = None
    secondary_keywords: list[str] = field(default_factory=list)
    prompts: list[str] = field(default_factory=list)      # from the Prompt Research file (FAQ-003)
    client: Optional[str] = None
    uploads: list[Path] = field(default_factory=list)   # per-module rule uploads
    project: Optional[Path] = None

SectionKind = Literal["core", "faq", "references", "consent", "related", "important_info", "nav", "other"]
Severity = Literal["blocker", "major", "minor", "info"]
Audience = Literal["seo", "content", "client", "authoring"]


class Header(BaseModel):
    level: int = Field(ge=1, le=6)
    text: str
    marker: Optional[str] = None     # how the level was written in a document: "<H3>", "H3", or None (style / HTML)


class CTA(BaseModel):
    label: str
    kind: Literal["button", "link"]
    href: Optional[str] = None


class Section(BaseModel):
    heading: Optional[Header] = None
    paragraphs: list[str] = Field(default_factory=list)
    ctas: list[CTA] = Field(default_factory=list)
    kind: SectionKind = "core"
    word_count: int = 0

    @property
    def is_core(self) -> bool:
        return self.kind in ("core", "faq")


class Link(BaseModel):
    text: str
    href: str


class Reference(BaseModel):
    index: Optional[int] = None        # the superscript number, when there is one
    text: str
    url: Optional[str] = None
    http_status: Optional[int] = None  # filled by Module 7, not Module 0


class CanonicalPageModel(BaseModel):
    url: str
    fetched_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    source: Literal["live", "file"] = "live"
    lang: Optional[str] = None

    meta_title: Optional[str] = None
    meta_description: Optional[str] = None
    canonical_url: Optional[str] = None

    headers: list[Header] = Field(default_factory=list)
    sections: list[Section] = Field(default_factory=list)
    ctas: list[CTA] = Field(default_factory=list)
    references: list[Reference] = Field(default_factory=list)

    word_count_core: int = 0
    word_count_by_kind: dict[str, int] = Field(default_factory=dict)

    page_type: Literal["product", "blog", "landing", "other"] = "other"
    # Set by a person, never inferred (rules README issue 9). Gates STAT-003.
    thought_leadership: Optional[bool] = None

    # Fields read from the content-recommendation template (the table at the top of a .docx).
    # None/empty when the input is a live URL. The job brief falls back to these.
    existing_url: Optional[str] = None
    suggested_url: Optional[str] = None
    suggested_title: Optional[str] = None
    suggested_description: Optional[str] = None
    primary_keyword: Optional[str] = None
    secondary_keywords: list[str] = Field(default_factory=list)
    template_fields_found: list[str] = Field(default_factory=list)   # which labels were recognised (for F18's integrity warning)
    tables_seen: int = 0                                              # tables in a .docx input; >0 with nothing recognised = unknown template
    document_title: Optional[str] = None                              # a Word title line that duplicated the <H1> label (dropped from headings)
    links: list[Link] = Field(default_factory=list)                   # hyperlinks in body copy (anchor text + target), for source checks

    def core_text(self) -> str:
        parts: list[str] = []
        for s in self.sections:
            if not s.is_core:
                continue
            if s.heading:
                parts.append(s.heading.text)
            parts.extend(s.paragraphs)
        return "\n".join(parts)


class Finding(BaseModel):
    """One rule check result. A module emits one Finding per rule it evaluates, pass or fail."""
    rule_id: str
    passed: bool
    severity: Severity
    module: str
    message: str
    evidence: Optional[str] = None            # the exact text the finding refers to (CMT-003)
    measured: Optional[dict] = None           # e.g. {"chars": 72, "max": 65}
    source: Literal["deterministic", "llm_judgment"] = "deterministic"


class Recommendation(BaseModel):
    """Follows the rulebook comment structure (CMT-004)."""
    module: str
    change_required: str
    format: str
    rationale: str
    inspiration: Optional[str] = None
    anchor: Optional[str] = None
    audience: Audience = "content"
    rule_ids: list[str] = Field(default_factory=list)
    proposed_text: Optional[str] = None       # e.g. the new meta title itself
    needs_client_input: bool = False          # prefixes the comment with the client tag (CMT-005)
    # Set by the Conflict Engine.
    id: Optional[str] = None                  # "M6-2": module + position
    status: Literal["open", "merged", "superseded", "needs_decision"] = "open"
    related: list[str] = Field(default_factory=list)   # ids this one was merged with / lost to / contradicts
    context: dict = Field(default_factory=dict)        # structured facts for matching: citations, keyword, action, ...


class ModuleResult(BaseModel):
    module: str
    page_url: str
    findings: list[Finding] = Field(default_factory=list)
    recommendations: list[Recommendation] = Field(default_factory=list)
    rule_conflicts: list[str] = Field(default_factory=list)
    skipped: list[str] = Field(default_factory=list)   # rules that could not be evaluated, with reason
    llm_ran: bool = False

    def failed(self) -> list[Finding]:
        return [f for f in self.findings if not f.passed]
