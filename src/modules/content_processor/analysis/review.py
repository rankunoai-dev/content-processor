# ruff: noqa: E501 - reasons are plain sentences for the client
"""A first review of every row of the three content reports, the way the analysts do it.

The similarity, duplication and statement contradiction workbooks list every pair the
checks find. Most are expected (monthly fund notices, one help page per form, the same
disclaimer on every page, two dated press releases), and the analysts used to mark each
row by hand. This module marks them first, with the rules the analysts used on John
Hancock (1 Dec 2026), so the client sees what to work on:

- **Worth working**: a real duplicate, a real contradiction, a page to merge or fix.
- **Needs analyst review**: the checks cannot decide alone (a phone number that may be a
  different service line, a score on the edge between two tiers, pages of different
  types). Highlighted yellow.
- **Low priority**: true but no fix needed (two pages on one topic to link).
- **False positive**: expected by design (dated notices, a template, a file, a wording
  variation).

Every verdict comes with a reason in plain words and the rule that gave it; each report's
"Logic used" sheet lists its rules (`SEMANTIC_RULES`, `DUPLICATION_RULES`,
`STATEMENT_RULES`), in the order they are applied. The verdict cell is a drop-down: an
analyst can change it and the row colour and Summary counts follow.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from urllib.parse import unquote, urlsplit

__all__ = [
    "DUPLICATION_RULES",
    "FALSE",
    "LOW",
    "REVIEW",
    "SEMANTIC_RULES",
    "STATEMENT_RULES",
    "VERDICTS",
    "WORTH",
    "PageFacts",
    "ReviewRule",
    "Verdict",
    "duplication_verdict",
    "same_address",
    "semantic_verdict",
    "statement_verdict",
]

WORTH = "Worth working"
REVIEW = "Needs analyst review"
LOW = "Low priority"
FALSE = "False positive"
VERDICTS: tuple[str, ...] = (WORTH, REVIEW, LOW, FALSE)
VERDICT_COLUMN = "Worth working?"
REASON_COLUMN = "Reason"


@dataclass(frozen=True)
class ReviewRule:
    """One rule of the first review, for the Logic used sheet."""

    key: str
    name: str
    catches: str
    verdict: str


@dataclass(frozen=True)
class Verdict:
    """The first review of one row."""

    value: str
    reason: str
    rule: str


@dataclass(frozen=True)
class PageFacts:
    """What the review needs to know about one page."""

    url: str
    title: str = ""
    h1: str = ""
    published: str = ""
    page_type: str = ""
    series: str = ""
    """The recurring series (same title once dates and figures are replaced), '' if none."""
    is_file: bool = False
    """An image, PDF or other file rather than a web page."""
    placeholder: bool = False
    error: bool = False
    """An error page ('page not found', /errors)."""
    news: bool = False
    """A news or press page (dated by design)."""
    noindex: bool = False


def _rules(*rows: tuple[str, str, str, str]) -> tuple[ReviewRule, ...]:
    return tuple(ReviewRule(*row) for row in rows)


# --------------------------------------------------------------------------------------
# helpers

_FILE_EXT = re.compile(
    r"\.(pdf|jpe?g|png|gif|svg|webp|bmp|tiff?|ico|docx?|xlsx?|pptx?|csv|zip|mp3|mp4|mov)$", re.I
)
_REISSUE = re.compile(
    r"^\W*(correction|corrected|clarification|update|updated|revised|reissued)\b", re.I
)
_FUND = re.compile(
    r"\b(fund|funds|distribution|distributions|dividend|shareholders?|nav|closed-end|"
    r"earnings data|section 19)\b",
    re.I,
)
_BRAND_TAIL = re.compile(r"\s+[|–—-]\s+[^|–—-]{2,40}$")
_WORDS = re.compile(r"[^\W_]+", re.UNICODE)
_CODE = re.compile(
    r"\b(?=[\w.-]*\d)(?=[\w.-]*[a-z])[\w]+[.-][\w.-]{3,}\b|\b[a-z]{2,}\d{4,}\w*\b", re.I
)
_FOOTNOTE = re.compile(r"[¹²³⁴⁵⁶⁷⁸⁹⁰*†‡§]+|\(\d\)|\[\d\]")
_DOMAIN = re.compile(r"\b[\w-]+\.(com|org|net|gov|edu|io|co|us|ca|uk)\b", re.I)


def is_file_url(url: str) -> bool:
    """An address that names a file rather than a page."""
    return bool(_FILE_EXT.search(urlsplit(url).path))


def _slug_key(url: str) -> str:
    """The address reduced to letters and digits: '--' and '-' and case do not count."""
    parts = urlsplit(unquote(url))
    host = (parts.hostname or "").removeprefix("www.")
    return host + re.sub(r"[^a-z0-9/]", "", parts.path.lower()).rstrip("/")


def same_address(a: str, b: str) -> bool:
    """Two addresses of one page (they differ only by punctuation, case or encoding)."""
    return _slug_key(a) == _slug_key(b)


def _garbled(url: str) -> bool:
    path = unquote(urlsplit(url).path)
    return bool(
        re.search(
            r"(?:^|[/-])(?:[a-z0-9]-){3,}[a-z0-9](?=$|[/-])|-and-x[0-9a-f]{2,5}-|-amp-|--",
            path,
            re.I,
        )
    )


def _title_words(title: str) -> frozenset[str]:
    return frozenset(
        w for w in _WORDS.findall(_BRAND_TAIL.sub("", title or "").lower()) if len(w) > 2
    )


def _jaccard(a: frozenset[str], b: frozenset[str]) -> float:
    union = len(a | b)
    return len(a & b) / union if union else 0.0


def _parent(url: str) -> str:
    path = urlsplit(url).path.rstrip("/")
    return path.rsplit("/", 1)[0].lower()


def _letters(text: str) -> str:
    """Letters and digits only, lower case, brand suffix dropped ('C O R R E C T I O N')."""
    folded = unicodedata.normalize("NFKD", _BRAND_TAIL.sub("", text or ""))
    plain = "".join(c for c in folded if not unicodedata.combining(c))
    return re.sub(r"[^0-9a-z]", "", plain.lower())


_REISSUE_LETTERS = re.compile(
    r"^(correction|corrected|clarification|update|updated|revised|reissued)"
)


def _reissue(a: PageFacts, b: PageFacts) -> bool:
    marked = [
        bool(_REISSUE_LETTERS.match(_letters(p.title)) or _REISSUE_LETTERS.match(_letters(p.h1)))
        for p in (a, b)
    ]
    return marked.count(True) == 1


def _same_heading(a: PageFacts, b: PageFacts) -> bool:
    return bool(
        (_letters(a.title) and _letters(a.title) == _letters(b.title))
        or (_letters(a.h1) and _letters(a.h1) == _letters(b.h1))
    )


def _siblings(a: PageFacts, b: PageFacts) -> bool:
    """One page per item on one template (a help page per form, a page per fund)."""
    if _parent(a.url) != _parent(b.url) or not a.title or not b.title:
        return False
    ta, tb = _title_words(a.title), _title_words(b.title)
    same_h1 = bool(_letters(a.h1)) and _letters(a.h1) == _letters(b.h1)
    return ta != tb and (same_h1 or _jaccard(ta, tb) >= 0.25)


# --------------------------------------------------------------------------------------
# semantic similarity

SEMANTIC_RULES = _rules(
    (
        "handled",
        "Already handled",
        "One page is hidden from search (noindex) or already names the other as its canonical",
        FALSE,
    ),
    (
        "same_target_moderate",
        "Same search target, different content",
        "Different content, but both titles or H1s target the same search (cannibalisation risk)",
        REVIEW,
    ),
    (
        "topic",
        "Same topic, different content",
        "Two pages on one subject: link them or give them a hub page; never merge",
        LOW,
    ),
    (
        "intent",
        "Different buying stage",
        "The theme map puts the two pages at different buying stages (learn / compare / decide)",
        REVIEW,
    ),
    (
        "types",
        "Different page types",
        "One is a product or landing page, the other an article, podcast or help page",
        REVIEW,
    ),
    (
        "no_evidence",
        "No paragraph evidence",
        "A High or Copy score without one matching paragraph",
        REVIEW,
    ),
    (
        "edge",
        "Score on a tier edge",
        "The meaning score is within 0.015 of the 0.85 or 0.95 tier line",
        REVIEW,
    ),
    (
        "template",
        "Shared template wording",
        "Word overlap 0.40 to 0.60: the pages share a template with different figures",
        REVIEW,
    ),
    (
        "inside",
        "One page inside the other",
        "Most of the shorter page's paragraphs say what the longer page says",
        WORTH,
    ),
    (
        "same_content",
        "The same content in other words",
        "Everything left: the same content said again",
        WORTH,
    ),
)
_TYPE_GROUPS = {
    "product": "commercial",
    "landing": "commercial",
    "category": "commercial",
    "service": "commercial",
    "home": "commercial",
}


def semantic_verdict(
    *,
    tier: str,
    meaning: float,
    overlap: float,
    coverage_a: float | None,
    coverage_b: float | None,
    passages: int,
    same_target: bool,
    intent: str,
    canonical_status: str,
    indexable: str,
    type_a: str,
    type_b: str,
) -> Verdict:
    """The first review of one Similar content row (High, Copy or Moderate)."""
    if canonical_status.startswith("Canonicalised") or indexable != "both indexable":
        what = (
            "already names the other as its canonical"
            if canonical_status.startswith("Canonicalised")
            else "is hidden from search (noindex)"
        )
        return Verdict(
            FALSE,
            f"Already handled: one page {what}, so the two do not compete in search",
            "handled",
        )
    if tier == "Moderate":
        if same_target:
            return Verdict(
                REVIEW,
                "Different content, but both pages target the same title or H1 search. Decide which page should rank and retitle the other",
                "same_target_moderate",
            )
        return Verdict(
            LOW,
            "Same topic, different content: link the two pages (or a hub). Do not merge",
            "topic",
        )
    if intent.startswith("Different intent"):
        return Verdict(REVIEW, f"{intent}. Check the search intent before merging", "intent")
    ga, gb = _TYPE_GROUPS.get(type_a, "editorial"), _TYPE_GROUPS.get(type_b, "editorial")
    if ga != gb:
        return Verdict(
            REVIEW,
            f"Different page types ({type_a} / {type_b}): one may sell, the other inform. Check the intent before merging",
            "types",
        )
    if not passages:
        return Verdict(
            REVIEW,
            "The pages read alike overall, but no single paragraph matches. Read both before acting",
            "no_evidence",
        )
    if abs(meaning - 0.85) < 0.015 or abs(meaning - 0.95) < 0.015:
        return Verdict(
            REVIEW,
            f"Meaning score {meaning:.3f} sits on the edge between two tiers. Read both before acting",
            "edge",
        )
    if 0.4 <= overlap < 0.6:
        return Verdict(
            REVIEW,
            "The pages share template wording with different figures. Check whether one is an older version of the other",
            "template",
        )
    ca, cb = coverage_a or 0.0, coverage_b or 0.0
    if max(ca, cb) >= 0.7 and min(ca, cb) < 0.4:
        small = "A" if ca >= cb else "B"
        return Verdict(
            WORTH,
            f"Page {small} sits mostly inside the other page ({max(ca, cb):.0%} of it is covered). Merge it into the larger page",
            "inside",
        )
    return Verdict(
        WORTH,
        "The same content said again in other words. Merge into the survivor and 301, or rewrite one page for its own intent",
        "same_content",
    )


# --------------------------------------------------------------------------------------
# duplication

DUPLICATION_RULES = _rules(
    ("file", "Non-page files", "An image, PDF or other file rather than a web page", FALSE),
    (
        "error_pair",
        "Two error or placeholder pages",
        "Both pages are error or placeholder pages (lorem ipsum, 'page not found')",
        WORTH,
    ),
    (
        "error_page",
        "A page showing the error page's text",
        "One page is an error or placeholder page and the other shows the same text: a soft 404, or content the scrape did not capture",
        REVIEW,
    ),
    (
        "address",
        "One page on two URLs",
        "The two addresses differ only by punctuation, case or a garbled slug",
        WORTH,
    ),
    (
        "reissue",
        "Correction or update notice",
        "A correction or update repeats the original release",
        WORTH,
    ),
    (
        "series",
        "Fund notices and recurring releases",
        "Both pages belong to one recurring series (the same title once dates and figures are replaced): the same legal wording each time",
        FALSE,
    ),
    (
        "press",
        "Press release template",
        "Two news or press pages sharing only the standard release wording",
        FALSE,
    ),
    (
        "siblings",
        "Templated sibling pages",
        "One page per form or item in the same folder, the same steps by design",
        WORTH,
    ),
    ("strong", "Same text", "80% or more of the text is the same", WORTH),
    ("partial", "Large part reused", "50% to 80% of the text is the same", REVIEW),
    (
        "contained",
        "Short page inside a longer one",
        "80% or more of the shorter page is inside the longer page",
        REVIEW,
    ),
    (
        "meaning_check",
        "Found by the similarity check",
        "The same wording found by the meaning check, which the five-word phrase check did not list",
        WORTH,
    ),
)


def duplication_verdict(a: PageFacts, b: PageFacts, *, band: str, jaccard: float = 0.0) -> Verdict:
    """The first review of one duplication row; `band` is 'strong', 'partial', 'contained' or 'meaning_check'."""
    if a.is_file or b.is_file:
        what = "files" if a.is_file and b.is_file else "a file"
        return Verdict(FALSE, f"Image or PDF {what}, not a web page", "file")
    bad_a, bad_b = a.placeholder or a.error, b.placeholder or b.error
    if bad_a and bad_b:
        return Verdict(
            WORTH,
            "Two error or placeholder pages (lorem ipsum or 'page not found') are live. Keep one real 404 page and fix the other",
            "error_pair",
        )
    if bad_a or bad_b:
        ok = b if bad_a else a
        return Verdict(
            REVIEW,
            f"{ok.url} shows the same text as an error or placeholder page: it may be a soft 404, or its content was not captured. Check it live",
            "error_page",
        )
    if same_address(a.url, b.url) or (
        jaccard >= 0.8 and _same_heading(a, b) and (_garbled(a.url) or _garbled(b.url))
    ):
        return Verdict(
            WORTH,
            "Same page live on two URLs (the addresses differ only by punctuation or a garbled slug). Keep one, redirect the other",
            "address",
        )
    if _reissue(a, b):
        return Verdict(
            WORTH,
            "A correction or update repeats the original release. Review whether it needs its own page, or link it from the original",
            "reissue",
        )
    if a.series and a.series == b.series and a.news and b.news:
        return Verdict(
            FALSE,
            "Recurring notice: the same standard legal wording each time, for a different fund or date. Not a duplicate page",
            "series",
        )
    if a.news and b.news and (band != "strong" or a.title != b.title):
        if _FUND.search(a.title) and _FUND.search(b.title):
            return Verdict(
                FALSE,
                "Fund notice: the same standard legal wording for a different fund or date. Not a duplicate page",
                "series",
            )
        return Verdict(
            FALSE, "Press release template: only the standard release wording is shared", "press"
        )
    if _siblings(a, b):
        return Verdict(
            WORTH,
            "Templated sibling pages: one page per form or item, the same steps by design. Consider one shared page, or text that is specific to each",
            "siblings",
        )
    if band == "meaning_check":
        return Verdict(
            WORTH,
            "The same wording on both pages (found by the similarity check). Keep one, redirect the other, or give each its own content",
            "meaning_check",
        )
    if band == "strong":
        if a.title and a.title == b.title:
            return Verdict(
                WORTH,
                "Same page live on two URLs with the same title. Keep one, redirect the other",
                "strong",
            )
        return Verdict(
            WORTH,
            "Most of the text is the same. Keep one page and redirect the other, or give each its own content",
            "strong",
        )
    if band == "contained":
        return Verdict(
            REVIEW,
            "The shorter page sits inside the longer one. Check whether it needs to exist on its own",
            "contained",
        )
    return Verdict(
        REVIEW,
        "A large part of the text is reused. Check whether the shared part should live on one page and be linked from the other",
        "partial",
    )


# --------------------------------------------------------------------------------------
# statement contradictions

STATEMENT_RULES = _rules(
    (
        "condition",
        "Different conditions",
        "The statements are for different products, audiences, places, fund codes or websites",
        FALSE,
    ),
    (
        "dated_series",
        "Dated figures",
        "Both statements are dated and sit on fund notices or news pages: each is right for its own date",
        FALSE,
    ),
    (
        "dated",
        "Dated statements",
        "Both are dated, on ordinary pages: check the older one is not presented as current",
        REVIEW,
    ),
    ("hours", "Different business hours", "Two sets of opening hours for the same thing", WORTH),
    ("code", "Compliance codes", "Only a compliance approval code differs", FALSE),
    (
        "footnote",
        "Footnote marker only",
        "The same statement, only a footnote number or symbol differs",
        FALSE,
    ),
    ("scope", "Different scope", "The same sentence with all / certain / some swapped", WORTH),
    (
        "wording",
        "Wording only",
        "A one-word swap with the same meaning (registered representatives / licensed agents)",
        FALSE,
    ),
    (
        "phone",
        "Different service lines",
        "Only a phone number or e-mail differs: often a different team",
        REVIEW,
    ),
    (
        "standing",
        "Same standing text, different detail",
        "Two versions of one disclaimer or issuer statement give a different figure, address or web address",
        WORTH,
    ),
    (
        "same_offer",
        "Same offer",
        "No rule sees a difference and the figures are the same: only the wording or a footnote differs",
        FALSE,
    ),
    (
        "model_only",
        "Model only",
        "Only the contradiction model reads a conflict, no rule does",
        REVIEW,
    ),
    (
        "outdated",
        "Outdated page still live",
        "An undated page still says what a dated page has since changed",
        WORTH,
    ),
    (
        "conflict",
        "Real conflict",
        "A different figure, address, web address, hours, or opposite answers",
        WORTH,
    ),
)


_SCOPE = frozenset(
    {"all", "certain", "some", "most", "every", "any", "many", "few", "only", "none", "each"}
)
_TIME = re.compile(
    r"\b(\d{1,2})(?::(\d{2}))?\s*(a\.?\s?m\.?|p\.?\s?m\.?)?\s*(?:-|–|to|until)\s*"
    r"(\d{1,2})(?::(\d{2}))?\s*(a\.?\s?m\.?|p\.?\s?m\.?)?",
    re.I,
)
_SUPERSCRIPT = str.maketrans("", "", "¹²³⁴⁵⁶⁷⁸⁹⁰")


def _hours(text: str) -> frozenset[str]:
    """Opening-hour ranges in a sentence ('9:00 A.M. - 5:00 P.M.' -> '9:00-5:00')."""
    out = set()
    for m in _TIME.finditer(text):
        if not (m.group(3) or m.group(6) or m.group(2) or m.group(5)):
            continue  # "2-3 days" is not a time
        out.add(f"{int(m.group(1))}:{m.group(2) or '00'}-{int(m.group(4))}:{m.group(5) or '00'}")
    return frozenset(out)


def _figures(text: str) -> frozenset[str]:
    """The figures of a sentence, footnote markers left out."""
    return frozenset(re.findall(r"\d(?:[\d,.]*\d)?", text.translate(_SUPERSCRIPT)))


def _without(pattern: re.Pattern[str], text: str) -> str:
    return " ".join(_WORDS.findall(pattern.sub(" ", text).lower()))


def statement_verdict(
    *,
    verdict: str,
    text_a: str,
    text_b: str,
    signals: Sequence[str],
    why: str,
    same_series: bool,
    both_news: bool,
    standing_a: str | None = None,
    standing_b: str | None = None,
) -> Verdict:
    """The first review of one statement pair. `verdict` is the audit's sheet key."""
    if verdict == "condition":
        return Verdict(
            FALSE,
            f"Meant to differ ({why}). Check the condition is visible on each page",
            "condition",
        )
    if verdict == "superseded":
        if same_series or both_news:
            return Verdict(
                FALSE,
                "Dated statements (fund notices, news releases, 'as of' figures): each is right for its own date",
                "dated_series",
            )
        return Verdict(
            REVIEW,
            f"Dated statements ({why}). Check the older page does not present its figure as current",
            "dated",
        )
    hours_a, hours_b = _hours(text_a), _hours(text_b)
    if hours_a and hours_b and hours_a != hours_b:
        return Verdict(
            REVIEW,
            f"Business hours differ ({' / '.join(sorted(hours_a))} vs {' / '.join(sorted(hours_b))}). Check whether they are for the same team before choosing one",
            "hours",
        )
    if _without(_CODE, text_a) == _without(_CODE, text_b):
        return Verdict(
            FALSE,
            "Only a compliance approval code differs (it changes by page and date). Not a content conflict",
            "code",
        )
    if _without(_FOOTNOTE, text_a) == _without(_FOOTNOTE, text_b):
        return Verdict(
            FALSE, "The same statement; only a footnote number or symbol differs", "footnote"
        )
    kinds = [s.split(":", 1)[0] for s in signals]
    swapped = {
        w
        for s in signals
        if s.startswith("different wording in the same sentence")
        for w in _WORDS.findall(s.split(":", 1)[-1].lower())
    }
    if swapped and swapped <= _SCOPE:
        return Verdict(
            WORTH,
            f"The scope differs ({' vs '.join(sorted(swapped))}): it changes who or what the statement covers. Use one wording",
            "scope",
        )
    detail = "; ".join(s.split(":", 1)[1].strip() for s in signals if ":" in s)
    swap_has_detail = any(
        _DOMAIN.search(s) or re.search(r"\d", s.split(":", 1)[-1]) for s in signals
    )
    if (
        signals
        and all(k == "different wording in the same sentence" for k in kinds)
        and not swap_has_detail
    ):
        return Verdict(FALSE, f"Wording variation only ({detail}). Same meaning", "wording")
    if signals and all(k == "different contact details" for k in kinds):
        return Verdict(
            REVIEW,
            f"Different phone numbers or e-mails ({detail}): often a different service line. Confirm each sits on the right page",
            "phone",
        )
    if standing_a and standing_a == standing_b and signals:
        return Verdict(
            WORTH,
            f"The same {standing_a} on both pages gives a different detail ({detail}). Keep one version everywhere",
            "standing",
        )
    if not signals and _figures(text_a) and _figures(text_a) == _figures(text_b):
        return Verdict(
            FALSE,
            "The same offer and figures on both pages; only the wording or a footnote number differs",
            "same_offer",
        )
    if not signals:
        return Verdict(
            REVIEW,
            "Only the contradiction model reads a conflict. Read both pages before acting",
            "model_only",
        )
    if verdict == "outdated_live":
        return Verdict(
            REVIEW,
            f"An undated page and a dated page disagree ({detail}). Check which one is current before changing either",
            "outdated",
        )
    if verdict == "probable" and all(
        k in ("different wording in the same sentence", "different contact details") for k in kinds
    ):
        return Verdict(
            REVIEW,
            f"A different word or detail ({detail}). Check whether it is the same thing said two ways",
            "phone",
        )
    return Verdict(
        WORTH,
        f"The pages disagree ({detail or 'opposite answers'}). Confirm the correct statement and update the other page",
        "conflict",
    )


def rule_names(rules: Sequence[ReviewRule]) -> Mapping[str, ReviewRule]:
    """Rules by key."""
    return {r.key: r for r in rules}
