"""Keyword intent by rules: informational, navigational, commercial or transactional ($0).

Every keyword of a snapshot is tagged while the snapshot is finished, from the words it
contains (English modifiers; a keyword in another language falls to the length rule):

1. **navigational** when it asks for a place on a website (login, account, contact,
   customer service, careers, phone number...);
2. **transactional** when it asks to act (buy, price, quote, apply, sign up, demo,
   free trial, near me, coupon...);
3. **navigational** when it names one of the project's websites (their domain or name);
4. **commercial** when it compares or chooses (best, top, vs, review, alternatives,
   companies, providers, software, rates, calculator...);
5. **informational** when it asks a question or wants to learn (what, how, why, guide,
   examples, definition...);
6. otherwise by length: a short head term (three words or fewer, such as "term life
   insurance" or "procurement software") is usually a buyer narrowing a choice, so
   **commercial**; a longer one is **informational**.

Each keyword also gets **query traits** (`traits_of`), the cues Google's quality raters
use for what a good result must be:

- **know simple**: a short factual question that one sentence answers (what is, how much,
  when...): the page must answer it in its first lines;
- **local** (Visit-in-Person): the searcher wants a place nearby (near me, nearby, open
  now, directions...);
- **freshness**: ``current`` when the answer changes over time (rates, prices, latest,
  this year, a year number...), ``breaking`` for news, otherwise ``evergreen``;
- **ymyl**: the topic touches money, health, safety or legal rights, where raters ask for
  the most trust.

Demand is also given **weighted by intent** (`WEIGHTS`), so 1,000 "what is" searches do
not count as much as 1,000 "best provider" searches when gaps are ranked.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Final, Literal

__all__ = [
    "INTENTS",
    "WEIGHTS",
    "Intent",
    "QueryTraits",
    "brand_terms",
    "intent_of",
    "names_brand",
    "traits_of",
    "weighted",
]

Intent = Literal["informational", "navigational", "commercial", "transactional"]
INTENTS: Final[tuple[Intent, ...]] = (
    "commercial",
    "transactional",
    "informational",
    "navigational",
)
WEIGHTS: Final[dict[str, float]] = {
    "transactional": 1.2,
    "commercial": 1.0,
    "informational": 0.5,
    "navigational": 0.4,
}

_WORD = re.compile(r"[a-z0-9]+(?:'[a-z]+)?")
_PLACE = (
    "login", "log in", "sign in", "signin", "account", "my account", "contact", "contact us",
    "customer service", "customer support", "phone number", "address", "careers", "jobs",
    "headquarters", "portal", "app", "website", "official site",
)  # fmt: skip
_ACT = (
    "buy", "price", "prices", "pricing", "quote", "quotes", "coupon",
    "discount", "deal", "deals", "order online", "subscribe", "sign up", "signup",
    "apply", "application", "download", "free trial", "trial", "demo", "hire", "near me",
    "cheap", "affordable", "for sale", "book", "enroll", "get started",
)  # fmt: skip
_CHOOSE = (
    "best", "top", "vs", "versus", "compare", "comparison", "review", "reviews", "rating",
    "ratings", "alternative", "alternatives", "provider", "providers", "company",
    "companies", "vendor", "vendors", "software", "tool", "tools", "platform", "platforms",
    "agency", "agencies", "service", "services", "solution", "solutions", "rates", "plans",
    "calculator", "options",
)  # fmt: skip
_LEARN = (
    "what", "how", "why", "when", "who", "which", "where", "is", "are", "does", "do", "can",
    "should", "guide", "tutorial", "definition", "meaning", "define", "examples", "example",
    "ideas", "tips", "learn", "history", "explained", "types", "benefits", "pros and cons",
)  # fmt: skip
_QUESTION = frozenset(
    ("what", "how", "why", "when", "who", "which", "where", "is", "are", "does", "do", "can")
)
_SHORT = 3


def _has(words: list[str], text: str, phrases: Iterable[str]) -> bool:
    """A one-word cue must be a whole word; a phrase must appear as words in a row."""
    padded = f" {text} "
    for phrase in phrases:
        if " " in phrase:
            if f" {phrase} " in padded:
                return True
        elif phrase in words:
            return True
    return False


def brand_terms(names: Iterable[str]) -> list[str]:
    """Brand words from websites' domains and names ("johnhancock.com" -> "johnhancock")."""
    out: list[str] = []
    for name in names:
        low = name.casefold().removeprefix("www.")
        stem = low.split(".")[0] if "." in low and " " not in low else low
        for term in {stem, stem.replace("-", " "), " ".join(_WORD.findall(stem))}:
            if len(term) >= 3 and term not in out:
                out.append(term)
    return out


def names_brand(keyword: str, brands: Iterable[str]) -> bool:
    """Whether a search names one of the brands.

    Short names must be whole words: "sap" is not in "saas app".
    """
    text = " ".join(_WORD.findall(keyword.casefold()))
    joined = text.replace(" ", "")
    return any(
        f" {b} " in f" {text} " or (len(b) >= 5 and b.replace(" ", "") in joined) for b in brands
    )


def intent_of(keyword: str, brands: Iterable[str] = ()) -> Intent:
    """The keyword's intent by the rules above (see the module text)."""
    text = " ".join(_WORD.findall(keyword.casefold()))
    words = text.split()
    if not words:
        return "informational"
    if _has(words, text, _PLACE):
        return "navigational"
    if words[0] in _QUESTION and not _has(words, text, ("near me", "buy", "hire")):
        return "informational"
    if _has(words, text, _ACT) or words[-1] in ("cost", "costs"):
        return "transactional"
    if names_brand(text, brands):
        return "navigational"
    if _has(words, text, _CHOOSE):
        return "commercial"
    if _has(words, text, _LEARN):
        return "informational"
    return "commercial" if len(words) <= _SHORT else "informational"


def weighted(volume_by_intent: dict[str, int]) -> int:
    """Demand weighted by intent (commercial searches count fully, "what is" half)."""
    return round(sum(WEIGHTS.get(k, 0.5) * v for k, v in volume_by_intent.items()))


_SIMPLE_START = (
    "what is", "what are", "what does", "who is", "when is", "when does", "how much",
    "how many", "how long", "how old", "how far", "define", "meaning of",
)  # fmt: skip
_LOCAL = (
    "near me", "nearby", "near by", "open now", "directions", "closest", "nearest",
    "open today", "opening hours", "store hours", "locations",
)  # fmt: skip
_BREAKING = ("news", "today", "announced", "announcement", "breaking", "outage")
_CURRENT = (
    "rate", "rates", "price", "prices", "pricing", "cost", "costs", "latest", "current",
    "this year", "trends", "forecast", "schedule", "deadline", "limit", "limits", "best",
    "top", "review", "reviews",
)  # fmt: skip
_YMYL = (
    "insurance", "loan", "loans", "mortgage", "credit", "debt", "tax", "taxes", "invest",
    "investment", "investing", "retirement", "pension", "annuity", "bank", "banking", "stock",
    "stocks", "crypto", "health", "medical", "medicine", "symptoms", "disease", "treatment",
    "drug", "dosage", "pregnancy", "doctor", "legal", "lawyer", "attorney", "divorce", "visa",
    "immigration", "emergency",
)  # fmt: skip
_YEAR = re.compile(r"^(19|20)\d\d$")


@dataclass(frozen=True)
class QueryTraits:
    """What a good result for the search must do (see the module text)."""

    know_simple: bool
    local: bool
    freshness: Literal["evergreen", "current", "breaking"]
    ymyl: bool

    def labels(self) -> list[str]:
        """Plain labels for a table cell (an evergreen, non-YMYL search has none)."""
        out = ["know simple"] if self.know_simple else []
        out += ["local"] if self.local else []
        out += [self.freshness] if self.freshness != "evergreen" else []
        out += ["YMYL"] if self.ymyl else []
        return out


def traits_of(keyword: str) -> QueryTraits:
    """The keyword's traits by the cues above."""
    text = " ".join(_WORD.findall(keyword.casefold()))
    words = text.split()
    simple = any(f"{text} ".startswith(f"{p} ") for p in _SIMPLE_START) and len(words) <= 8
    if _has(words, text, _BREAKING):
        fresh: Literal["evergreen", "current", "breaking"] = "breaking"
    elif _has(words, text, _CURRENT) or any(_YEAR.match(w) for w in words):
        fresh = "current"
    else:
        fresh = "evergreen"
    return QueryTraits(
        know_simple=simple,
        local=_has(words, text, _LOCAL),
        freshness=fresh,
        ymyl=_has(words, text, _YMYL),
    )
