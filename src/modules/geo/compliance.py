"""Compliance checks on briefs and drafts for regulated content (RFC 0008 section 7).

Rules only, no model: superlatives and absolute promises, comparisons naming a
competitor, the setup's claims never to make, and figures without a source reference.
The profile adds the regime's reminders (the reviewer checks them against the primary
rules; the app does not interpret law).
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Final, Literal

from pydantic import Field

from src.core.schemas import StrictModel
from src.modules.geo.classify import names_found
from src.modules.geo.models import GeoSetup

__all__ = ["PROFILE_NOTES", "Flag", "check_text"]

_SUPERLATIVE = re.compile(
    r"\b(?:best|#\s?1|number one|no\.\s?1|leading|largest|biggest|top[- ]rated|unbeatable|"
    r"cheapest|lowest(?: price| premium| cost)?|safest|guaranteed?|guarantees|risk[- ]free|"
    r"no risk|always|never (?:fails|lose)|100% (?:safe|secure|guaranteed)|free of charge|"
    r"tax[- ]free)\b",
    re.IGNORECASE,
)
_FIGURE = re.compile(
    r"(?<![\w.])(?:[$€£¥]\s?)?\d[\d,]*(?:\.\d+)?\s?(?:%|percent|years?|x)?(?![\w])"
)
_REF = re.compile(r"\[(?:ref:\s*)?(?:chunk|fact):[^\]]+\]|\((?:chunk|fact):[^)]+\)")
_SENTENCE = re.compile(r"[^.!?\n]+[.!?]?")

PROFILE_NOTES: Final[dict[str, list[str]]] = {
    "none": [],
    "us_life_insurance": [
        "US life insurance advertising: state rules based on NAIC Model 570 (no misleading "
        "comparisons; the insurer and the policy named; benefits and limitations shown together)",
    ],
    "us_annuities_broker_dealer": [
        "FINRA Rule 2210 communications: fair and balanced, no promissory or exaggerated "
        "claims, risks shown with benefits, principal approval and record keeping before use",
        "Annuity content may also fall under state insurance advertising rules (NAIC Model 570)",
    ],
    "hk_insurance": [
        "Hong Kong Insurance Authority: advertising and sales material must not be misleading; "
        "product features, risks and exclusions shown fairly; the insurer named",
    ],
    "canada_insurance": [
        "Canadian provincial insurance advertising rules and CCIR/CISRO fair treatment guidance",
    ],
    "other": [],
}


class Flag(StrictModel):
    """One thing the reviewer must look at."""

    severity: Literal["must fix", "check"]
    rule: str
    excerpt: str = Field(default="", max_length=300)


def _excerpt(text: str, start: int, end: int) -> str:
    a, b = max(0, start - 60), min(len(text), end + 60)
    return ("…" if a else "") + " ".join(text[a:b].split()) + ("…" if b < len(text) else "")


def check_text(text: str, setup: GeoSetup, *, require_refs: bool = True) -> list[Flag]:
    """The flags of one brief or draft."""
    flags: list[Flag] = []
    regulated = setup.compliance != "none"
    for m in _SUPERLATIVE.finditer(text):
        flags.append(
            Flag(
                severity="must fix" if regulated else "check",
                rule=f"superlative or absolute claim ('{m.group(0)}'): substantiate it "
                "or remove it",
                excerpt=_excerpt(text, m.start(), m.end()),
            )
        )
    competitors: Iterable[str] = (
        n for c in setup.competitors if c.kind == "competitor" for n in c.names()
    )
    named = names_found(text, competitors)
    if named:
        flags.append(
            Flag(
                severity="must fix" if regulated else "check",
                rule="comparison naming a competitor ("
                + ", ".join(named[:4])
                + "): needs substantiation and fair balance",
            )
        )
    lowered = text.casefold()
    for claim in setup.never_claims:
        if claim and claim.casefold() in lowered:
            i = lowered.index(claim.casefold())
            flags.append(
                Flag(
                    severity="must fix",
                    rule=f"a claim the setup forbids: '{claim}'",
                    excerpt=_excerpt(text, i, i + len(claim)),
                )
            )
    if require_refs:
        for s in _SENTENCE.finditer(text):
            sentence = s.group(0)
            if (
                _FIGURE.search(sentence)
                and not _REF.search(sentence)
                and not sentence.lstrip().startswith(("#", "|", "-"))
            ):
                flags.append(
                    Flag(
                        severity="check",
                        rule="a figure without a source reference",
                        excerpt=" ".join(sentence.split())[:300],
                    )
                )
                if sum(1 for f in flags if f.rule.startswith("a figure")) >= 10:
                    break
    for note in PROFILE_NOTES.get(setup.compliance, []):
        flags.append(Flag(severity="check", rule=note))
    if regulated and not setup.reviewer_name:
        flags.append(Flag(severity="must fix", rule="no compliance reviewer is named in the setup"))
    return flags
