"""What kind of source a cited domain is, and whether an answer names a brand.

The team's labels in the setup come first (owned domains, competitors and the sources
they marked as aggregator, publisher or regulator); a short list of well-known domains
and government suffixes covers the rest; anything else is 'other', to be labelled from
the suggested competitors.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Final

from src.modules.geo.models import GeoSetup, SourceKind

__all__ = ["brand_in", "domain_matches", "kind_of", "names_found"]

_SEARCH: Final = ("google.", "bing.com", "duckduckgo.com", "yahoo.", "baidu.com", "yandex.")
_COMMUNITY: Final = frozenset(
    {
        "reddit.com", "quora.com", "youtube.com", "youtu.be", "facebook.com", "linkedin.com",
        "x.com", "twitter.com", "tiktok.com", "instagram.com", "medium.com", "lihkg.com",
        "discuss.com.hk", "baby-kingdom.com", "redflagdeals.com",
    }
)  # fmt: skip
_REFERENCE: Final = frozenset(
    {"wikipedia.org", "investopedia.com", "scribd.com", "britannica.com", "wikihow.com"}
)
_REGULATOR: Final = frozenset(
    {
        "ia.org.hk", "ifec.org.hk", "mpfa.org.hk", "sfc.hk", "hkma.gov.hk", "finra.org",
        "sec.gov", "naic.org", "consumerfinance.gov", "irs.gov", "ssa.gov", "fsra.ca",
        "osfi-bsif.gc.ca", "canada.ca", "amf.gouv.qc.ca", "fca.org.uk", "investor.gov",
    }
)  # fmt: skip
_GOVERNMENT = re.compile(r"(?:^|\.)(?:gov|gouv|gc\.ca|gov\.[a-z]{2}|go\.[a-z]{2}|mil)$")
_AGGREGATOR: Final = frozenset(
    {
        "bowtie.com.hk", "10life.com", "moneyhero.com.hk", "alea.care", "endowus.com",
        "expatinsurance.com.hk", "compareasia.com", "nerdwallet.com", "policygenius.com",
        "bankrate.com", "valuepenguin.com", "thezebra.com", "ratehub.ca", "lowestrates.ca",
        "insurdinary.ca", "policyme.com", "lifeinsure.com", "quotacy.com", "smartasset.com",
        "moneysupermarket.com", "comparethemarket.com",
    }
)  # fmt: skip
_PUBLISHER: Final = frozenset(
    {
        "kiplinger.com", "forbes.com", "cnbc.com", "reuters.com", "bloomberg.com", "wsj.com",
        "nytimes.com", "usatoday.com", "money.com", "money.ca", "scmp.com", "hk01.com",
        "thestandard.com.hk", "insuranceasia.com", "insurancebusinessmag.com",
        "theglobeandmail.com",
        "financialpost.com", "fool.com", "barrons.com", "marketwatch.com", "businessinsider.com",
    }
)  # fmt: skip


def domain_matches(domain: str, candidates: Iterable[str]) -> bool:
    """True when `domain` is one of the candidates or a subdomain of one."""
    d = domain.lower().removeprefix("www.")
    return any(d == c or d.endswith("." + c) for c in candidates)


def kind_of(domain: str, setup: GeoSetup | None = None) -> SourceKind:
    """The source type of a cited domain."""
    d = domain.lower().removeprefix("www.")
    if setup is not None:
        if domain_matches(d, setup.owned_domains):
            return "own"
        for c in setup.competitors:
            if c.domains and domain_matches(d, c.domains):
                if c.kind == "competitor":
                    return "competitor"
                if c.kind in ("aggregator", "publisher", "regulator"):
                    return c.kind
                return "other"
    if any(d.startswith(s) or ("." + s) in ("." + d) for s in _SEARCH):
        return "search_engine"
    if domain_matches(d, _REGULATOR) or _GOVERNMENT.search(d):
        return "regulator"
    if domain_matches(d, _COMMUNITY):
        return "community"
    if domain_matches(d, _REFERENCE):
        return "reference"
    if domain_matches(d, _AGGREGATOR):
        return "aggregator"
    if domain_matches(d, _PUBLISHER):
        return "publisher"
    return "other"


def _has_spaces(name: str) -> bool:
    """Latin-like scripts separate words with spaces; Chinese, Japanese and Thai do not."""
    return not re.search(r"[぀-ヿ㐀-鿿가-힯฀-๿]", name)


def brand_in(text: str, names: Iterable[str]) -> bool:
    """Whether the text names one of `names` (whole words in spaced scripts)."""
    return bool(names_found(text, names))


def names_found(text: str, names: Iterable[str]) -> list[str]:
    """The names of `names` the text contains."""
    if not text:
        return []
    found: list[str] = []
    for name in names:
        n = name.strip()
        if not n:
            continue
        if _has_spaces(n):
            if any(
                _standalone(text, m.start(), m.end()) for m in re.finditer(re.escape(n), text, re.I)
            ):
                found.append(n)
        elif n in text:
            found.append(n)
    return found


def _standalone(text: str, start: int, end: int) -> bool:
    """Whether the match stands on its own, not inside a longer word.

    Captured answers glue words ('ManulifeSun Life'), so a capital letter right after the
    name still ends it; a lower-case letter or digit does not ('Manulifes').
    """
    before = text[start - 1] if start > 0 else " "
    after = text[end] if end < len(text) else " "
    inside_before = before.isalnum() and not before.isupper()
    inside_after = after.isalnum() and not after.isupper()
    return not inside_before and not inside_after
