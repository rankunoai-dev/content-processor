# ruff: noqa: E501 - long patterns read better on one line
"""Standing text: the sections a website repeats on purpose (disclaimers, about us, sign-up).

Disclosures, disclaimers, issuer statements ("Insurance products are issued by ..."),
the "About the company" paragraph of every press release, consent text under a sign-up
form and program small print are *meant* to be the same on every page. They are not
duplicate or similar content, and two pages that share nothing else must not be paired
because of them.

An exact paragraph repeated on many pages was already treated as site furniture. That
misses the usual case: the same disclaimer in a dozen slightly different versions ("ten
million" / "10 million", a year, a footnote number, one sentence added), each version on
a few pages only. This module groups those versions into **families** and decides per
family:

1. **Repeated family.** The versions together sit on at least `threshold(pages)` pages
   (the furniture rule: 5 pages, or 2% of the website if more): standing text, whatever
   it says (kind `template text` when nothing else names it).
2. **Standing section.** A family that reads like standing text (a disclaimer, an issuer
   or legal-entity statement, the company boilerplate, consent or sign-up wording,
   program terms, a footnote), or that sits in a block the scrape marked `legal` or under
   a heading such as "Disclosures" or "About John Hancock", needs only
   `cue_min_pages` pages (3).

Versions are grouped by MinHash over their words (digits read as one token, so years and
amounts do not split a family), verified on the real word sets (Jaccard 0.6 or more).
Paragraphs under `min_family_words` words are only grouped when identical.

The semantic and duplication reports leave standing text out before scoring. The
statement audit keeps it, labelled, so two versions of one disclaimer that state a
different address or age are still reported (the same intent, contradicting itself).
"""

from __future__ import annotations

import math
import re
import zlib
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field

import numpy as np

from src.modules.content_processor.contracts import UrlRecord
from src.modules.content_processor.export.content import DEFAULT_LAYERS

__all__ = [
    "KIND_TEMPLATE",
    "StandingConfig",
    "StandingFamily",
    "StandingText",
    "find_standing_text",
    "page_paragraphs",
    "standing_kind_of",
]

KIND_TEMPLATE = "template text (repeated on many pages)"
KIND_SHORT = "short repeated line (menu, label or heading)"

_CONTENT_ROLES = frozenset({"main", "unknown", "aside", "legal"})
_TOKEN = re.compile(r"[^\W_]+", re.UNICODE)
_DIGITS = re.compile(r"^\d[\d,.]*$")

# Ordered: the first kind that matches names the paragraph.
_CUES: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "issuer or legal-entity statement",
        re.compile(
            r"\b(is|are) (issued|underwritten|offered|distributed) by\b|\bissued by:"
            r"|\bmember (finra|sipc)\b|\bdistributors?,? (llc|inc)\b|\bpolicy forms?\b"
            r"|\b(not available|only available) in (new york|all states|puerto rico)\b"
            r"|\blicensed (insurance )?(agents?|producers?) of\b|\bin new york,? (by|issued|underwritten)\b"
            r"|\b(administrative|recordkeeping) (and/or|and|or) (investment|recordkeeping)\b"
            r"|\bregistered (investment adviser|broker[- ]dealer)\b|\bnmls\b|\b[A-Z]{2,}\d{4,}\b",
            re.IGNORECASE,
        ),
    ),
    (
        "about the company (boilerplate)",
        re.compile(
            r"^about [A-Z]|\bone of the (largest|leading|oldest)\b|\bis a (unit|division|subsidiary) of\b"
            r"|\bis the (u\.s\.|us|global|international|canadian|asian) (brand|business|arm|division)\b"
            r"|\b(leading|largest) (international )?(financial services|insurance|life insurance) "
            r"(group|company|provider|companies)\b|\b(serves|supports|helps) more than [\w,. ]+ "
            r"(customers|people|americans|clients|participants)\b|\bheadquartered in\b"
            r"|\bfor more information,? (please )?visit\b|\bassets under management\b|\bauma\b"
            r"|\bforward[- ]looking statements?\b",
            re.IGNORECASE,
        ),
    ),
    (
        "disclaimer or disclosure",
        re.compile(
            r"\bnot intended (to|as|for)\b|\bfor (general )?(information(al)?|educational) "
            r"(and educational )?purposes\b|\beducational purposes only\b|\bdoes not (constitute|provide|"
            r"represent)\b|\bshould not be (construed|relied|considered)\b|\bnot an endorsement\b"
            r"|\bconsult (with )?(your|a|an) (own )?(financial|tax|legal|medical|health|qualified)\b"
            r"|\bopinions (and views )?expressed\b|\bviews expressed\b|\bpast performance\b"
            r"|\bno guarantee\b|\bnot guaranteed\b|\bmay lose value\b|\bnot (fdic|ncua)\b"
            r"|\bsubject to change( without notice)?\b|\bfor illustrative purposes\b"
            r"|\bdoes not (offer|give) (tax|legal|investment) advice\b|\ball rights reserved\b"
            r"|\bcopyright\b|©|\bthird[- ]party (website|site|content)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "program terms or footnote",
        re.compile(
            r"^(\*+|†|‡|\(\d+\)|\d\s)|\bterms and conditions\b|\brestrictions apply\b"
            r"|\b(to be )?eligible to (earn|receive|participate)\b|\b(is|are) not insurance\b"
            r"|\bis the provider of\b|\bproducts or services offered under\b|\bsee .{0,40} for (details|more)\b"
            r"|\bparticipant counts? reflect\b|\b(was|were) conducted (online|by phone)\b"
            r"|\boffer (is )?(valid|available) (through|until|only)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "consent or sign-up text",
        re.compile(
            r"\bby (selecting|clicking|submitting|checking|providing)\b|\bexpress (written )?consent\b"
            r"|\bi (am providing|agree|consent)\b|\bunsubscribe\b|\b(sign|signing) up\b"
            r"|\breceiv(e|ing) (emails?|updates|insights|newsletters?)\b|\brequired fields?\b"
            r"|\bprivacy (policy|notice|statement)\b|\bterms of use\b|\bmessage and data rates\b",
            re.IGNORECASE,
        ),
    ),
    (
        "contact or call-to-action block",
        re.compile(
            r"\balready have an? (agent|advisor|adviser|producer|financial professional)\b"
            r"|\b(contact|call|talk to|speak (with|to)|reach out to) (your|a|an) (local )?(financial|insurance)"
            r" (professional|agent|advisor|adviser|representative|agent/producer)\b"
            r"|\bstarting the conversation with\b|\bfind (a|an) (financial )?(advisor|adviser|agent)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "related-article link",
        # a page title used as a link card ("Should you buy ...? | John Hancock")
        re.compile(r"^(learn more about |read more about |related: )?[^|]{8,160}\s\|\s[^|]{2,40}$"),
    ),
)
_HEADINGS = re.compile(
    r"^(about (us|the company|[\w&.,' -]{2,40})|(important |additional )?(disclosures?|disclaimers?|"
    r"information|notes?)|legal( notices?| information)?|footnotes?|fine print|terms( and conditions| of use)?|"
    r"privacy( policy| notice)?|media (contacts?|inquiries)|contacts?|forward[- ]looking statements?|"
    r"sources?|methodology)$",
    re.IGNORECASE,
)
_SIGNUP_HEADINGS = re.compile(
    r"^(receive|get|sign up|subscribe|stay connected|stay in touch|join (our|the) (mailing|email)|"
    r"get more information|more on this topic|related (articles|content|posts|stories)|you may also like)\b",
    re.IGNORECASE,
)


def standing_kind_of(text: str, role: str = "", heading: str = "") -> str | None:
    """The kind of standing text a paragraph reads as, or None (by its words, role or heading)."""
    for kind, pattern in _CUES:
        if pattern.search(text):
            return kind
    if role == "legal":
        return "disclaimer or disclosure"
    head = " ".join(heading.split()).strip(" :")
    if head and _HEADINGS.match(head):
        return (
            "about the company (boilerplate)"
            if head.lower().startswith("about")
            else "disclaimer or disclosure"
        )
    if head and _SIGNUP_HEADINGS.match(head):
        return (
            "related-article link"
            if re.match(r"(?i)(more on|related|you may)", head)
            else "consent or sign-up text"
        )
    return None


@dataclass(frozen=True)
class StandingConfig:
    """Thresholds (see the module docstring)."""

    min_pages: int = 5
    share: float = 0.02
    cue_min_pages: int = 3
    family_jaccard: float = 0.6
    min_family_words: int = 8
    perms: int = 64
    bands: int = 16
    bucket_cap: int = 60
    """A bucket larger than this compares its members with its first `bucket_cap` only."""

    def threshold(self, pages: int) -> int:
        """Pages a family must cover to be standing text without a cue."""
        return max(self.min_pages, math.ceil(pages * self.share))


@dataclass
class StandingFamily:
    """Versions of one standing paragraph."""

    family_id: int
    kind: str
    pages: int
    versions: list[str]
    """Every version, most common first."""
    example_url: str = ""

    @property
    def text(self) -> str:
        """The most common version."""
        return self.versions[0]


@dataclass
class StandingText:
    """Which paragraphs are standing text, by their whitespace-collapsed text."""

    families: list[StandingFamily] = field(default_factory=list)
    _by_text: dict[str, int] = field(default_factory=dict)
    pages: int = 0
    threshold: int = 0

    @staticmethod
    def key(text: str) -> str:
        """The lookup key of a paragraph (whitespace collapsed)."""
        return " ".join(text.split())

    def family(self, text: str) -> StandingFamily | None:
        """The family a paragraph belongs to, or None when it is the page's own content."""
        index = self._by_text.get(self.key(text))
        return self.families[index] if index is not None else None

    def kind(self, text: str) -> str | None:
        """The kind of standing text, or None."""
        found = self.family(text)
        return found.kind if found else None

    def __contains__(self, text: object) -> bool:
        """`text in standing`: the paragraph is standing text."""
        return isinstance(text, str) and self.key(text) in self._by_text

    def is_boilerplate(self, text: str) -> bool:
        """Standing text that reads as such (a cue, legal block or heading), not only repeated.

        The duplication report drops only these: an instruction repeated on 30 form pages is
        what makes those pages duplicates, a disclaimer is not.
        """
        found = self.family(text)
        return found is not None and found.kind not in (KIND_TEMPLATE, KIND_SHORT)

    def counts(self) -> Counter[str]:
        """Families per kind."""
        return Counter(f.kind for f in self.families)


def page_paragraphs(
    records: Iterable[UrlRecord],
) -> Iterable[tuple[str, list[tuple[str, str, str]]]]:
    """(url, [(text, role, heading)]) of every page's content blocks, in reading order."""
    seen: set[str] = set()
    for record in records:
        url = record.requested_url
        if url in seen:
            continue
        seen.add(url)
        out: list[tuple[str, str, str]] = []
        for block in sorted(record.blocks, key=lambda b: b.reading_order):
            if block.layer not in DEFAULT_LAYERS or block.role not in _CONTENT_ROLES:
                continue
            text = " ".join(block.normalized_text.split())
            if text:
                heading = block.heading_path[-1] if block.heading_path else ""
                out.append((text, block.role, heading))
        yield url, out


def _tokens(text: str) -> frozenset[str]:
    return frozenset("#" if _DIGITS.match(t) else t for t in _TOKEN.findall(text.lower()))


class _Union:
    def __init__(self, n: int) -> None:
        self.parent = list(range(n))

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[max(ra, rb)] = min(ra, rb)


_PRIME = (1 << 31) - 1


def _signatures(token_sets: Sequence[frozenset[str]], perms: int) -> np.ndarray:
    rng = np.random.default_rng(20261202)
    a = rng.integers(1, _PRIME, size=perms, dtype=np.int64)
    b = rng.integers(0, _PRIME, size=perms, dtype=np.int64)
    out = np.zeros((len(token_sets), perms), dtype=np.int64)
    for row, tokens in enumerate(token_sets):
        hashes = np.fromiter(
            (zlib.crc32(t.encode("utf-8")) % _PRIME for t in tokens), dtype=np.int64
        )
        if not len(hashes):
            continue
        out[row] = ((a[:, None] * hashes[None, :] + b[:, None]) % _PRIME).min(axis=1)
    return out


def find_standing_text(
    pages: Iterable[tuple[str, Sequence[tuple[str, str, str]]]],
    config: StandingConfig | None = None,
) -> StandingText:
    """Group repeated paragraphs into families and keep the standing ones."""
    cfg = config or StandingConfig()
    holders: dict[str, set[int]] = defaultdict(set)
    hints: dict[str, Counter[str]] = defaultdict(Counter)
    first_url: dict[str, str] = {}
    urls: list[str] = []
    for url, paragraphs in pages:
        index = len(urls)
        urls.append(url)
        for text, role, heading in paragraphs:
            holders[text].add(index)
            first_url.setdefault(text, url)
            hint = standing_kind_of(text, role, heading)
            if hint:
                hints[text][hint] += 1
    threshold = cfg.threshold(len(urls))
    texts = list(holders)
    uf = _Union(len(texts))
    long_rows = [i for i, t in enumerate(texts) if len(t.split()) >= cfg.min_family_words]
    token_sets = [_tokens(texts[i]) for i in long_rows]
    if long_rows:
        sigs = _signatures(token_sets, cfg.perms)
        rows_per_band = cfg.perms // cfg.bands
        for band in range(cfg.bands):
            buckets: dict[bytes, list[int]] = defaultdict(list)
            part = sigs[:, band * rows_per_band : (band + 1) * rows_per_band]
            for k in range(len(long_rows)):
                buckets[part[k].tobytes()].append(k)
            for members in buckets.values():
                if len(members) < 2:
                    continue
                anchors = members[: cfg.bucket_cap]
                for k in members:
                    if uf.find(long_rows[k]) == uf.find(long_rows[anchors[0]]):
                        continue
                    for anchor in anchors:
                        if anchor == k:
                            continue
                        x, y = token_sets[k], token_sets[anchor]
                        union = len(x | y)
                        if union and len(x & y) / union >= cfg.family_jaccard:
                            uf.union(long_rows[k], long_rows[anchor])
                            break
    groups: dict[int, list[int]] = defaultdict(list)
    for i in range(len(texts)):
        groups[uf.find(i)].append(i)
    result = StandingText(pages=len(urls), threshold=threshold)
    for members in groups.values():
        covered: set[int] = set()
        for i in members:
            covered |= holders[texts[i]]
        if len(covered) < cfg.cue_min_pages:
            continue
        votes: Counter[str] = Counter()
        for i in members:
            votes.update(hints.get(texts[i], Counter()))
            if texts[i] not in hints:
                found = standing_kind_of(texts[i])
                if found:
                    votes[found] += 1
        short = all(len(texts[i].split()) < cfg.min_family_words for i in members)
        kind = None if short else (votes.most_common(1)[0][0] if votes else None)
        if kind is None:
            if len(covered) < threshold:
                continue
            kind = KIND_SHORT if short else KIND_TEMPLATE
        versions = sorted((texts[i] for i in members), key=lambda t: (-len(holders[t]), t))
        family = StandingFamily(
            family_id=len(result.families),
            kind=kind,
            pages=len(covered),
            versions=versions,
            example_url=first_url.get(versions[0], ""),
        )
        result.families.append(family)
        for text in versions:
            result._by_text[text] = family.family_id
    result.families.sort(key=lambda f: (-f.pages, f.text))
    remap = {f.family_id: n for n, f in enumerate(result.families)}
    for f in result.families:
        f.family_id = remap[f.family_id]
    result._by_text = {t: remap[i] for t, i in result._by_text.items()}
    return result
