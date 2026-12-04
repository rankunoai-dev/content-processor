# ruff: noqa: E501 - sheet notes and actions are plain sentences
"""Statement contradiction audit: the same thing said differently on two or more pages.

The topic report (`analysis.topics`) compares *values* (amounts, times, phone numbers).
This audit compares *statements*, so "the claim is paid within 7-10 business days"
against "claims are typically paid within 60 days", or "covered" against "not
covered", or one answer swapped for another in the same sentence, are found even with
no number in them. Rules first, a model second, dates and conditions before both:

1. **Statements.** Every sentence of every client page's own content (the semantic
   module's reader: main content, site furniture such as menus, footers and
   disclaimers removed). Set aside, and counted on the Breaking points sheet:
   questions, calls to action, worked examples and hypotheticals, fragments.
2. **Same-topic pairs by meaning.** The knowledge base's embedding model places every
   statement; each one's nearest statements on *other* pages above
   `min_similarity` are paired. Meaning search finds statements about the same thing;
   it cannot tell agreement from disagreement (both sit close together), so it only
   pairs. A statement repeated word for word is agreement, not a pair.
3. **Context before any verdict** (each a breaking point of a naive comparison):
   - *Different conditions*: geography, audience, product or fund codes, or the
     client's other website (brand) differ -> **Differs by condition**.
   - *Dates*: both pages dated differently, or the sentences name different years or
     "as of" points, or both are news/press pages -> **Superseded by date**, never a
     contradiction. One page undated (an evergreen page) disagreeing with a newer
     dated page -> **Outdated but still live**: the evergreen page needs updating.
   - *Different subject*: the sentences differ in their subject ("Fund A pays" /
     "Fund B pays") -> not a pair.
4. **Signals** (rules): different figures for the same thing (ranges such as "up to"
   and "as little as" checked as ranges, units compared), a negation flip, opposite
   words (required/optional, included/excluded...), one answer swapped in the same
   sentence ("ends through Covaxin" / "ends through XYZ").
5. **Judge.** The local NLI model (`analysis.nli_local`), both ways round. A rule
   signal the model agrees with (contradiction >= 0.5) is a **Contradiction**; the
   model alone (>= `model_threshold`) or a rule alone when no model ran is
   **Probable**; a rule signal the model reads as agreement (entailment >= 0.6) is
   dropped and counted. Without a model the audit still runs and says so.
6. **Wording that softens.** Hedged statements ("typically", "may") and statements
   attributed to a person ("said", quotes) are kept, marked, and never rated High.

Contradictions are grouped into topics (statements linked through contradicting
pairs). Rules and a local model only, $0; every snippet is the page's own text.
"""

from __future__ import annotations

import difflib
import hashlib
import re
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Literal

import numpy as np

from src.modules.content_processor.analysis.claims import (
    _AUDIENCE,
    _GEO_RE,
    _GEOGRAPHY,
    _NEGATION,
    _YEAR,
    _as_of,
    codes_of,
    split_sentences,
)
from src.modules.content_processor.analysis.nli_local import NliScores
from src.modules.content_processor.analysis.review import (
    FALSE,
    LOW,
    REASON_COLUMN,
    REVIEW,
    VERDICT_COLUMN,
    WORTH,
    statement_verdict,
)
from src.modules.content_processor.analysis.semantic import (
    SemanticConfig,
    SemanticPage,
    VectorCache,
    _assign_series,
    _pages_from,
    _remove_furniture,
)
from src.modules.content_processor.analysis.standing_text import StandingText
from src.modules.content_processor.analysis.topics import (
    facts_in_sentence,
    is_time_bound_url,
    severity_of,
)
from src.modules.content_processor.contracts import UrlRecord
from src.modules.content_processor.export.tabular import Cell, Table
from src.modules.content_processor.knowledge.embedders import Embedder
from src.modules.content_processor.knowledge.models import PageStamp

__all__ = [
    "AUDIT_SHEETS",
    "AuditConfig",
    "AuditPair",
    "AuditResult",
    "Judge",
    "Statement",
    "audit_statements",
    "audit_tables",
    "signals_of",
]

Verdict = Literal["contradiction", "probable", "outdated_live", "superseded", "condition"]
AUDIT_SHEETS: dict[Verdict, str] = {
    "contradiction": "Contradictions",
    "probable": "Probable (check)",
    "outdated_live": "Outdated but still live",
    "superseded": "Superseded by date",
    "condition": "Differs by condition",
}
# (premise, hypothesis) pairs -> scores, both ways round
Judge = Callable[[Sequence[tuple[str, str]]], list[NliScores]]

_WORD = re.compile(r"\$?\d{1,3}(?:,\d{3})+(?:\.\d+)?%?|[A-Za-z0-9$%][A-Za-z0-9$%.'/-]*")
_CTA = re.compile(
    r"^(learn|read|call|contact|click|get|start|sign|log|find|see|visit|download|"
    r"discover|explore|apply|request|watch|listen|subscribe|join|email|chat|view|"
    r"shop|buy|book|schedule|talk|speak|follow|share|go|check out|let us|tune in)\b",
    re.IGNORECASE,
)
_EXAMPLE = re.compile(
    r"\b(for example|for instance|e\.g\.|hypothetical|illustrative|assum(e|es|ing)|"
    r"suppose|imagine|let's say|this example)\b",
    re.IGNORECASE,
)
# A statement about the page's own item: each episode, issue or article page says which
# one it is, so "the sixth episode" against "the eleventh episode" is not a contradiction.
_ITEM = r"(episode|edition|issue|part|chapter|volume|season|installment|instalment|series)"
_SELF = re.compile(
    r"\b(this|today's|our latest|the latest)\s+(episode|edition|issue|article|post|blog|"
    r"podcast|webinar|video|guide|report|page|newsletter|interview|story|release)\b"
    rf"|\b(first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|eleventh|"
    rf"twelfth|thirteenth|fourteenth|fifteenth|\d+(st|nd|rd|th))\s+{_ITEM}\b"
    rf"|\b{_ITEM}\s+(no\.?|number|#)?\s*\d+\b",
    re.IGNORECASE,
)
_HEDGE = re.compile(
    r"\b(typically|usually|generally|often|may|might|could|can vary|in most cases|"
    r"in some cases|approximately|about|around|roughly|up to|as little as|depending)\b",
    re.IGNORECASE,
)
_ATTRIBUTED = re.compile(
    r"(\b(said|says|stated|according to|noted|added|explained|commented)\b|[“\"].{12,}[”\"])",
    re.IGNORECASE,
)
_BOUND = re.compile(
    r"\b(up to|as little as|as much as|starting at|from|at least|at most|minimum|maximum|"
    r"no more than|no less than|more than|less than|over|under)\b",
    re.IGNORECASE,
)
_OPPOSITES: tuple[tuple[str, str], ...] = (
    ("always", "never"),
    ("required", "optional"),
    ("mandatory", "optional"),
    ("included", "excluded"),
    ("includes", "excludes"),
    ("available", "unavailable"),
    ("eligible", "ineligible"),
    ("guaranteed", "not guaranteed"),
    ("free", "fee"),
    ("taxable", "tax-free"),
    ("permanent", "temporary"),
    ("increase", "decrease"),
    ("increases", "decreases"),
    ("before", "after"),
    ("allowed", "prohibited"),
    ("refundable", "non-refundable"),
)
_STATES = (
    "alabama|alaska|arizona|arkansas|california|colorado|connecticut|delaware|florida|georgia|"
    "hawaii|idaho|illinois|indiana|iowa|kansas|kentucky|louisiana|maine|maryland|massachusetts|"
    "michigan|minnesota|mississippi|missouri|montana|nebraska|nevada|new hampshire|new jersey|"
    "new mexico|new york|north carolina|north dakota|ohio|oklahoma|oregon|pennsylvania|"
    "rhode island|south carolina|south dakota|tennessee|texas|utah|vermont|virginia|washington|"
    "west virginia|wisconsin|wyoming|puerto rico|district of columbia|ontario|quebec|"
    "british columbia|alberta|manitoba|saskatchewan|nova scotia|new brunswick"
)
# a state or province named as where a rule applies ("In New York, ...", "New York residents")
_PLACE = re.compile(rf"\b({_STATES})\b", re.IGNORECASE)
_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")


def _numbers(text: str) -> list[float]:
    return [float(n.replace(",", "")) for n in _NUMBER.findall(text)]


_STOP = frozenset(
    [
        "a",
        "an",
        "the",
        "of",
        "to",
        "in",
        "on",
        "for",
        "and",
        "or",
        "with",
        "by",
        "at",
        "from",
        "is",
        "are",
        "was",
        "were",
        "be",
        "been",
        "it",
        "its",
        "this",
        "that",
        "these",
        "those",
        "as",
        "your",
        "our",
        "you",
        "we",
        "they",
        "their",
        "his",
        "her",
        "he",
        "she",
        "them",
        "us",
    ]
)


@dataclass(frozen=True)
class AuditConfig:
    """Thresholds of the audit (settings `CP_STATEMENT_*`)."""

    min_similarity: float = 0.80
    neighbours: int = 5
    max_pairs: int = 20_000
    model_threshold: float = 0.85
    agree_entailment: float = 0.6
    min_words: int = 6
    max_words: int = 70
    max_statements: int = 60_000
    embed_batch: int = 64
    date_gap_days: int = 31
    model_only_similarity: float = 0.88
    max_judged: int = 3000


@dataclass
class Statement:
    """One factual sentence of one page."""

    sid: str
    url: str
    website: str
    page: str
    page_type: str
    published: str
    text: str
    negated: bool
    hedged: bool
    attributed: bool
    years: frozenset[int]
    as_of: date | None
    codes: frozenset[str]
    geography: str
    audience: str
    tokens: tuple[str, ...]
    series: str = ""
    """The page's recurring series (fund notices and the like), '' if none."""
    standing: str = ""
    """The kind of standing text the sentence sits in (a disclaimer ...), '' if own content."""
    standing_family: int = -1

    @property
    def dated(self) -> bool:
        """The statement or its page carries a date."""
        return bool(self.published or self.years or self.as_of or is_time_bound_url(self.url))


@dataclass
class AuditPair:
    """Two statements about the same thing, and what the audit made of them."""

    a: Statement
    b: Statement
    similarity: float
    signals: list[str]
    verdict: Verdict
    reason: str
    contradiction: float | None = None
    entailment: float | None = None
    severity: str = "Medium"
    topic: str = ""

    @property
    def pair_id(self) -> str:
        """Stable across rebuilds: the two pages and sentences."""
        key = "\x1f".join(sorted([f"{self.a.url}|{self.a.text}", f"{self.b.url}|{self.b.text}"]))
        return "sp-" + hashlib.sha1(key.encode()).hexdigest()[:12]  # noqa: S324


@dataclass
class AuditResult:
    """Everything the audit found, and what it set aside."""

    pairs: list[AuditPair] = field(default_factory=list)
    statements: int = 0
    pages: int = 0
    breaking_points: Counter[str] = field(default_factory=Counter)
    examples: dict[str, str] = field(default_factory=dict)
    model: str = ""
    judge: str = ""
    notes: list[str] = field(default_factory=list)

    def on(self, verdict: Verdict) -> list[AuditPair]:
        """Pairs with one verdict, most severe and most certain first."""
        order = {"High": 0, "Medium": 1, "Low": 2}
        return sorted(
            (p for p in self.pairs if p.verdict == verdict),
            key=lambda p: (order.get(p.severity, 1), p.topic, -(p.contradiction or 0.0)),
        )

    def summary(self) -> dict[str, Any]:
        """Counts for the manifest and the Downloads module."""
        return {
            "pages": self.pages,
            "statements": self.statements,
            **{v: len(self.on(v)) for v in AUDIT_SHEETS},
            "topics": len({p.topic for p in self.on("contradiction")}),
            "embedding_model": self.model,
            "judge": self.judge,
            "notes": self.notes,
        }


def _tokens(text: str) -> tuple[str, ...]:
    return tuple(w.lower().strip(".'") for w in _WORD.findall(text))


def _set_aside(result: AuditResult, reason: str, text: str) -> None:
    result.breaking_points[reason] += 1
    result.examples.setdefault(reason, text[:200])


def _statements(
    pages: Sequence[SemanticPage],
    config: AuditConfig,
    result: AuditResult,
    standing: StandingText | None = None,
) -> list[Statement]:
    out: list[Statement] = []
    for page in pages:
        if page.placeholder:
            _set_aside(result, "placeholder page left out", page.url)
            continue
        seen: set[str] = set()
        for paragraph in page.own:
            family = standing.family(paragraph) if standing is not None else None
            for start, end in split_sentences(paragraph):
                text = paragraph[start:end].strip()
                words = len(text.split())
                if words < config.min_words:
                    _set_aside(result, "fragment (fewer than 6 words)", text)
                    continue
                if words > config.max_words:
                    _set_aside(result, "run-on text (over 70 words, likely a list)", text)
                    continue
                if text.endswith("?"):
                    _set_aside(result, "question (not a statement)", text)
                    continue
                if _CTA.match(text):
                    _set_aside(result, "call to action (not a statement)", text)
                    continue
                if _EXAMPLE.search(text):
                    _set_aside(result, "worked example or hypothetical", text)
                    continue
                if _SELF.search(text):
                    _set_aside(
                        result, "about the page's own item (this episode, the 5th issue)", text
                    )
                    continue
                low = " ".join(_tokens(text))
                if low in seen:
                    continue
                seen.add(low)
                out.append(
                    Statement(
                        sid=f"st-{len(out)}",
                        url=page.url,
                        website=page.website,
                        page=page.title or page.h1 or page.url,
                        page_type=page.page_type,
                        published=page.published,
                        text=text,
                        negated=bool(_NEGATION.search(text)),
                        hedged=bool(_HEDGE.search(text)),
                        attributed=bool(_ATTRIBUTED.search(text)),
                        years=frozenset(int(y) for y in _YEAR.findall(text)),
                        as_of=_as_of(text),
                        codes=codes_of(text),
                        geography=", ".join(
                            sorted(
                                {_GEOGRAPHY[m.group(1).lower()] for m in _GEO_RE.finditer(text)}
                                | {m.group(1).title() for m in _PLACE.finditer(text)}
                            )
                        ),
                        audience=", ".join(
                            sorted({m.group(0).lower() for m in _AUDIENCE.finditer(text.lower())})
                        ),
                        tokens=_tokens(text),
                        series=page.series_id or "",
                        standing=family.kind if family else "",
                        standing_family=family.family_id if family else -1,
                    )
                )
                if len(out) >= config.max_statements:
                    result.notes.append(
                        f"stopped at {config.max_statements:,} statements (CP_STATEMENT_MAX)"
                    )
                    return out
    return out


def _vectors(
    statements: Sequence[Statement], embedder: Embedder, cache: VectorCache, batch: int
) -> np.ndarray[Any, Any]:
    keys = [hashlib.sha1(s.text.encode()).hexdigest() for s in statements]  # noqa: S324
    found = cache.get(embedder.model, keys)
    missing = [i for i, k in enumerate(keys) if k not in found]
    for start in range(0, len(missing), batch):
        chunk = missing[start : start + batch]
        vectors = embedder.embed([statements[i].text for i in chunk])
        if vectors is None:
            msg = "the embedding model did not answer"
            raise RuntimeError(msg)
        fresh = {keys[i]: v for i, v in zip(chunk, vectors, strict=True)}
        cache.put(embedder.model, fresh)
        found.update(cache.get(embedder.model, fresh))
    matrix = np.array([found[k] for k in keys], dtype=np.float32)
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    return matrix / np.where(norms == 0, 1, norms)


def _neighbours(
    statements: Sequence[Statement], matrix: np.ndarray[Any, Any], config: AuditConfig
) -> list[tuple[int, int, float]]:
    """Pairs of statements on different pages above the similarity floor (block products)."""
    pairs: dict[tuple[int, int], float] = {}
    urls = [s.url for s in statements]
    block = 512
    for start in range(0, len(statements), block):
        sims = matrix[start : start + block] @ matrix.T
        for row, line in enumerate(sims):
            i = start + row
            order = np.argsort(-line)[: config.neighbours * 4 + 1]
            taken = 0
            for j in order:
                j = int(j)
                score = float(line[j])
                if score < config.min_similarity or taken >= config.neighbours:
                    break
                if j == i or urls[j] == urls[i]:
                    continue
                key = (min(i, j), max(i, j))
                pairs[key] = max(pairs.get(key, 0.0), score)
                taken += 1
    ordered = sorted(((a, b, s) for (a, b), s in pairs.items()), key=lambda t: -t[2])
    return ordered[: config.max_pairs]


def _letters(text: str) -> str:
    """Letters and digits only: curly quotes, hyphen spacing and punctuation never count."""
    return re.sub(r"[^0-9a-z]", "", text.replace("\u2019", "'").lower())


_NEGATING = ("in", "un", "non", "dis", "im", "ir", "il")


def _distance(x: str, y: str) -> int:
    """Edit distance (small words only)."""
    prev = list(range(len(y) + 1))
    for i, cx in enumerate(x, 1):
        cur = [i]
        for j, cy in enumerate(y, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (cx != cy)))
        prev = cur
    return prev[-1]


def _strong(words: Sequence[str], original: str) -> bool:
    """A swapped word that carries a fact: a number, or a name written with a capital."""
    for w in words:
        if any(c.isdigit() for c in w):
            return True
        if re.search(rf"\b{re.escape(w)}", original, re.IGNORECASE):
            m = re.search(rf"\b{re.escape(w)}", original, re.IGNORECASE)
            if m and original[m.start()].isupper() and m.start() > 0:
                return True
    return False


def _content(tokens: Iterable[str]) -> list[str]:
    return [t for t in tokens if t not in _STOP]


def signals_of(a: Statement, b: Statement) -> tuple[list[str], str]:
    """Rule signals of disagreement, and a breaking point that rules the pair out ("" if none)."""
    ta, tb = _content(a.tokens), _content(b.tokens)
    if ta == tb or _letters(a.text) == _letters(b.text):
        return [], "the same statement in other words (agreement)"
    signals: list[str] = []
    fa, fb = facts_in_sentence(a.text), facts_in_sentence(b.text)
    for kind in sorted(set(fa) & set(fb)):
        va, vb = fa[kind], fb[kind]
        if va.key == vb.key:
            continue
        na, nb = _numbers(va.text), _numbers(vb.text)
        bounded_a, bounded_b = bool(_BOUND.search(a.text)), bool(_BOUND.search(b.text))
        if (
            na
            and nb
            and (
                (bounded_a and min(nb) <= max(na) and not bounded_b)
                or (bounded_b and min(na) <= max(nb) and not bounded_a)
            )
        ):
            return [], "a range and a figure inside it (compatible)"
        if kind in ("phone", "email"):
            signals.append(f"different contact details: {va.text} vs {vb.text}")
        else:
            signals.append(f"different figures: {va.text} vs {vb.text}")
    if a.negated != b.negated:
        signals.append("one says not, the other does not")
    words_a, words_b = set(a.tokens), set(b.tokens)
    joined_a, joined_b = " ".join(a.tokens), " ".join(b.tokens)
    for x, y in _OPPOSITES:
        if (
            (x in words_a or x in joined_a)
            and (y in words_b or y in joined_b)
            and y not in joined_a
        ):
            signals.append(f"opposite words: {x} / {y}")
        elif (
            (y in words_a or y in joined_a)
            and (x in words_b or x in joined_b)
            and y not in joined_b
        ):
            signals.append(f"opposite words: {y} / {x}")
    raw_a, raw_b = list(a.tokens), list(b.tokens)
    match = difflib.SequenceMatcher(a=raw_a, b=raw_b, autojunk=False)
    if match.ratio() >= 0.6:
        changed = [op for op in match.get_opcodes() if op[0] != "equal"]
        if len(changed) == 1 and changed[0][0] == "replace":
            _tag, i1, i2, j1, j2 = changed[0]
            old = _content(raw_a[i1:i2])
            new = _content(raw_b[j1:j2])
            x, y = " ".join(old), " ".join(new)
            short, long_ = sorted((x, y), key=len)
            if old and new and any(long_ == p + short for p in _NEGATING):
                signals.append(f"opposite words: {x} / {y}")
                return signals, ""
            if signals:
                return signals, ""  # a figure, contact detail, negation or opposite already says it
            digits = any(c.isdigit() for c in x + y)
            if len(old) == len(new) == 1 and not digits and _distance(x, y) <= 2:
                return [], "the same word spelled or inflected differently"
            verb_a, verb_b = _verb_at(raw_a), _verb_at(raw_b)
            # the swap sits before the main verb: two different things, not two answers
            if verb_a >= 0 and verb_b >= 0 and i2 <= verb_a and j2 <= verb_b:
                return [], "different subject (the sentences are about different things)"
            if _own(old, a) and _own(new, b):
                return [], "names each page's own subject (a page-specific detail)"
            if 0 < len(old) <= 4 and 0 < len(new) <= 4:
                if _strong(old, a.text) or _strong(new, b.text):
                    signals.append(f"different answer in the same sentence: {x} / {y}")
                else:
                    signals.append(f"different wording in the same sentence: {x} / {y}")
    return signals, ""


def _own(words: Sequence[str], statement: Statement) -> bool:
    """True when the words name the statement's own page (in its address or title)."""
    where = f"{statement.url} {statement.page}".lower()
    return bool(words) and all(w in where for w in words if len(w) > 2)


_VERBS = frozenset(
    [
        "is",
        "are",
        "was",
        "were",
        "will",
        "would",
        "can",
        "could",
        "may",
        "might",
        "must",
        "shall",
        "should",
        "has",
        "have",
        "had",
        "does",
        "do",
        "did",
        "pays",
        "pay",
        "paid",
        "offers",
        "offer",
        "provides",
        "provide",
        "covers",
        "cover",
        "includes",
        "include",
        "ends",
        "end",
        "requires",
        "require",
        "gives",
        "give",
        "lets",
        "let",
        "helps",
        "help",
        "takes",
        "take",
        "makes",
        "make",
        "means",
        "mean",
        "found",
        "finds",
        "shows",
        "show",
        "says",
        "say",
        "gets",
        "get",
        "becomes",
        "become",
        "remains",
        "remain",
    ]
)


def _verb_at(tokens: Sequence[str]) -> int:
    """Index of the first main-verb-like word (the subject ends there); -1 when none is known."""
    return next((i for i, t in enumerate(tokens) if t in _VERBS and i > 0), -1)


_POSTAL = frozenset(
    [
        "AL",
        "AK",
        "AZ",
        "AR",
        "CA",
        "CO",
        "CT",
        "DE",
        "FL",
        "GA",
        "HI",
        "ID",
        "IL",
        "IN",
        "IA",
        "KS",
        "KY",
        "LA",
        "ME",
        "MD",
        "MA",
        "MI",
        "MN",
        "MS",
        "MO",
        "MT",
        "NE",
        "NV",
        "NH",
        "NJ",
        "NM",
        "NY",
        "NC",
        "ND",
        "OH",
        "OK",
        "OR",
        "PA",
        "RI",
        "SC",
        "SD",
        "TN",
        "TX",
        "UT",
        "VT",
        "VA",
        "WA",
        "WV",
        "WI",
        "WY",
        "DC",
        "PR",
    ]
)


def _codes(statement: Statement) -> frozenset[str]:
    """Product or fund codes, without US state postal abbreviations ("BOSTON, MA")."""
    return frozenset(c for c in statement.codes if c not in _POSTAL)


def _context_break(a: Statement, b: Statement, config: AuditConfig) -> tuple[Verdict | None, str]:
    """Date or condition reasons that make a disagreement not a contradiction (dates first)."""
    if a.years and b.years and not (a.years & b.years):
        return "superseded", "the sentences name different years"
    if a.as_of and b.as_of and a.as_of != b.as_of:
        return "superseded", "different 'as of' dates"
    if a.published and b.published:
        gap = abs(
            (date.fromisoformat(a.published[:10]) - date.fromisoformat(b.published[:10])).days
        )
        if gap > config.date_gap_days:
            return "superseded", f"pages published {gap} days apart"
    if is_time_bound_url(a.url) and is_time_bound_url(b.url):
        return "superseded", "both are news or press pages (figures of their time)"
    if a.website and b.website and a.website != b.website:
        return "condition", f"different websites of the client ({a.website} / {b.website})"
    codes_a, codes_b = _codes(a), _codes(b)
    if codes_a and codes_b and codes_a != codes_b:
        return "condition", "different product or fund codes: " + ", ".join(
            sorted(codes_a ^ codes_b)
        )
    if a.geography and b.geography and a.geography != b.geography:
        return "condition", f"different places ({a.geography} / {b.geography})"
    if a.audience and b.audience and a.audience != b.audience:
        return "condition", f"different audiences ({a.audience} / {b.audience})"
    if a.dated != b.dated:
        return "outdated_live", "an undated page disagrees with a dated one"
    return None, ""


def _topics(pairs: list[AuditPair]) -> None:
    parent: dict[str, str] = {}

    def find(x: str) -> str:
        while parent.setdefault(x, x) != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for p in pairs:
        if p.verdict in ("contradiction", "probable"):
            parent[find(p.a.sid)] = find(p.b.sid)
    labels: dict[str, str] = {}
    members: dict[str, list[AuditPair]] = defaultdict(list)
    for p in pairs:
        members[find(p.a.sid)].append(p)
    for root, group in members.items():
        words = Counter(
            t
            for p in group
            for t in set(_content(p.a.tokens)) & set(_content(p.b.tokens))
            if len(t) > 3
        )
        labels[root] = " ".join(w for w, _n in words.most_common(5)) or group[0].a.text[:60]
    for p in pairs:
        p.topic = labels[find(p.a.sid)]


def audit_statements(
    records: Iterable[UrlRecord],
    websites: Mapping[str, str],
    stamps: Mapping[str, PageStamp],
    embedder: Embedder,
    cache: VectorCache,
    *,
    judge: Judge | None = None,
    judge_name: str = "",
    config: AuditConfig | None = None,
    standing: StandingText | None = None,
) -> AuditResult:
    """Run the audit over the client's records (one entry per page, latest scrape).

    Standing text is kept (only exact site-wide repeats are dropped), labelled from
    `standing`, so two versions of one disclaimer that disagree are still found.
    """
    cfg = config or AuditConfig()
    result = AuditResult(model=embedder.model, judge=judge_name or "none")
    semantic = SemanticConfig()
    pages = _pages_from(records, websites, stamps, semantic)
    _remove_furniture(pages, semantic)
    _assign_series(pages, semantic)
    result.pages = len(pages)
    statements = _statements(pages, cfg, result, standing)
    result.statements = len(statements)
    if len(statements) < 2:
        result.notes.append("fewer than two statements: nothing to compare")
        return result
    matrix = _vectors(statements, embedder, cache, cfg.embed_batch)
    candidates = _neighbours(statements, matrix, cfg)
    staged: list[tuple[Statement, Statement, float, list[str], Verdict | None, str]] = []
    for i, j, sim in candidates:
        a, b = statements[i], statements[j]
        signals, ruled_out = signals_of(a, b)
        if ruled_out:
            _set_aside(result, ruled_out, f"{a.text} || {b.text}")
            continue
        verdict, why = _context_break(a, b, cfg)
        if verdict is not None and not signals:
            continue  # dated or conditional and no rule difference: nothing to report
        staged.append((a, b, sim, signals, verdict, why))
    scores: list[NliScores | None] = [None] * len(staged)
    # the model reads only pairs that can still become contradictions: no date or condition
    # reason, and a rule signal or very close meaning; most similar first, up to max_judged
    wanted = sorted(
        (
            k
            for k, (_a, _b, sim, signals, verdict, _w) in enumerate(staged)
            if verdict is None and (signals or sim >= cfg.model_only_similarity)
        ),
        key=lambda k: (not staged[k][3], -staged[k][2]),
    )
    if judge is not None and wanted:
        if len(wanted) > cfg.max_judged:
            result.notes.append(
                f"the model read the {cfg.max_judged:,} strongest of {len(wanted):,} pairs "
                "(CP_STATEMENT_MAX_JUDGED); the rest were judged by rules only"
            )
            wanted = wanted[: cfg.max_judged]
        found = judge([(staged[k][0].text, staged[k][1].text) for k in wanted])
        for k, judged in zip(wanted, found, strict=True):
            scores[k] = judged
        result.breaking_points["pairs read by the contradiction model"] = len(wanted)
    elif judge is None:
        result.notes.append(
            "no contradiction model ran: only rule signals were used, and their pairs are "
            "listed as probable"
        )
    for (a, b, sim, signals, verdict, why), score in zip(staged, scores, strict=True):
        contra = score.contradiction if score else None
        entail = score.entailment if score else None
        if score is not None and signals and entail is not None and entail >= cfg.agree_entailment:
            _set_aside(
                result,
                "rules saw a difference the model reads as agreement",
                f"{a.text} || {b.text}",
            )
            continue
        disagree = bool(signals) or (contra is not None and contra >= cfg.model_threshold)
        if not disagree:
            continue
        weak = bool(signals) and all(
            x.startswith(("different wording", "different contact details")) for x in signals
        )
        if verdict == "outdated_live" and weak:
            # an ordinary word or a contact detail alone does not show an outdated page
            verdict, why = (
                "probable",
                (
                    f"{why}; only a different ordinary word or contact detail, so check before acting"
                ),
            )
        if verdict is None:
            if signals and (contra is None or contra >= 0.5):
                verdict = "contradiction" if contra is not None and not weak else "probable"
                if weak:
                    why = (
                        "only a different ordinary word or contact detail: often two "
                        "departments or a synonym, so check before acting"
                    )
                if judge is not None and contra is None:
                    why = "rule signal (beyond the model's pair limit)"
                why = why or "rule signal" + (
                    " confirmed by the model" if contra is not None else ""
                )
            elif contra is not None and contra >= cfg.model_threshold:
                verdict, why = "probable", "the model alone reads a contradiction"
            else:
                _set_aside(
                    result, "weak signal the model does not confirm", f"{a.text} || {b.text}"
                )
                continue
        if a.attributed or b.attributed:
            why += "; attributed to a person (a quote)"
        if a.hedged or b.hedged:
            why += "; hedged wording (typically, may, up to)"
        severity = severity_of("statement", [a.text, b.text])
        if (a.attributed or a.hedged or b.attributed or b.hedged) and severity == "High":
            severity = "Medium"
        result.pairs.append(
            AuditPair(a, b, round(sim, 3), signals, verdict, why, contra, entail, severity)
        )
        result.breaking_points[f"kept: {AUDIT_SHEETS[verdict]}"] += 1
    _topics(result.pairs)
    return result


AUDIT_COLUMNS = [
    "Topic",
    "Statement A",
    "Page A",
    "URL A",
    "Statement B",
    "Page B",
    "URL B",
    "Rule signals",
    "Model: contradiction",
    "Model: agreement",
    "Meaning similarity",
    "Severity",
    "Recommended action",
    VERDICT_COLUMN,
    REASON_COLUMN,
]
_ACTIONS: dict[Verdict, str] = {
    "contradiction": "Decide the one correct statement, write it in Approved answer and correct the other page(s).",
    "probable": "Read both pages: if they really disagree, decide the correct statement; otherwise mark as fine.",
    "outdated_live": "Check which page is current, then correct the other and date both.",
    "superseded": "No change needed unless the older statement is still presented as current.",
    "condition": "Check the condition is visible on each page so readers do not take one for the other.",
}
_HOW_TO_READ: list[tuple[str, str]] = [
    (
        "What this audit is",
        "Statements (sentences, with or without numbers) on two or more pages of the client's websites that say different things about the same subject.",
    ),
    (
        "Contradictions",
        "A rule found a difference (different figures, not / no, opposite words, or a different answer in the same sentence) and the contradiction model agrees. Fix these first.",
    ),
    (
        "Probable (check)",
        "Only the model, or only a rule, sees a contradiction (or no model ran). Read both pages before acting.",
    ),
    (
        "Outdated but still live",
        "A page without a date says something a dated page has since changed: the undated page probably needs updating. A real authenticity problem.",
    ),
    (
        "Superseded by date",
        "Both statements are dated (different years, 'as of' dates, publishing dates, or news pages): figures of their time, not contradictions.",
    ),
    (
        "Differs by condition",
        "The statements are for different places, audiences, products or fund codes, or different websites of the client. Often intended.",
    ),
    (
        "Breaking points",
        "Every rule that kept a pair out of the contradictions, with how often it applied and an example, so nothing is hidden.",
    ),
    (
        "Meaning similarity",
        "How close the two statements are in meaning (0 to 1), from the knowledge base's embedding model. It finds statements about the same thing; it does not decide whether they agree.",
    ),
    (
        "Model: contradiction / agreement",
        "The local contradiction model's probabilities (0 to 1), read both ways round. English only; the model does not understand dates, which is why dates are checked first.",
    ),
    (
        "Hedged / attributed",
        "Wording like 'typically' or 'may', or a quote attributed to a person, softens a statement: kept, marked in Why, and never rated High.",
    ),
    ("Approved answer", "Left empty for the team to write the one correct statement."),
]


def review_of(p: AuditPair) -> tuple[str, str]:
    """The first review of a pair: (verdict, reason)."""
    same_family = p.a.standing_family >= 0 and p.a.standing_family == p.b.standing_family
    found = statement_verdict(
        verdict=p.verdict,
        text_a=p.a.text,
        text_b=p.b.text,
        signals=p.signals,
        why=p.reason,
        same_series=bool(p.a.series) and p.a.series == p.b.series,
        both_news=is_time_bound_url(p.a.url) and is_time_bound_url(p.b.url),
        standing_a=p.a.standing if same_family else None,
        standing_b=p.b.standing if same_family else None,
    )
    return found.value, found.reason


def _row(p: AuditPair) -> dict[str, Cell]:
    verdict, reason = review_of(p)
    return {
        "Topic": p.topic,
        "Statement A": p.a.text,
        "Page A": p.a.page,
        "URL A": p.a.url,
        "Statement B": p.b.text,
        "Page B": p.b.page,
        "URL B": p.b.url,
        "Why": p.reason,
        "Rule signals": "; ".join(p.signals),
        "Model: contradiction": round(p.contradiction, 2) if p.contradiction is not None else "",
        "Model: agreement": round(p.entailment, 2) if p.entailment is not None else "",
        "Meaning similarity": p.similarity,
        "Severity": p.severity,
        "Recommended action": _ACTIONS[p.verdict],
        VERDICT_COLUMN: verdict,
        REASON_COLUMN: reason,
    }


def audit_tables(result: AuditResult) -> list[Table]:
    """The workbook's sheets, contradictions first."""
    wrap = frozenset(
        {"Statement A", "Statement B", "Rule signals", "Recommended action", REASON_COLUMN}
    )
    widths = {
        "Statement A": 60,
        "Statement B": 60,
        "URL A": 45,
        "URL B": 45,
        VERDICT_COLUMN: 22,
        REASON_COLUMN: 70,
    }
    order = {WORTH: 0, REVIEW: 1, LOW: 2, FALSE: 3}
    tables = []
    for v in AUDIT_SHEETS:
        rows = [_row(p) for p in result.on(v)]
        rows.sort(key=lambda r: order.get(str(r[VERDICT_COLUMN]), 4))  # stable: severity kept
        tables.append(Table(AUDIT_SHEETS[v], AUDIT_COLUMNS, rows, wrap, widths))
    tables.append(
        Table(
            "Breaking points",
            ["Rule", "Pairs or sentences", "Example"],
            [
                {"Rule": rule, "Pairs or sentences": n, "Example": result.examples.get(rule, "")}
                for rule, n in result.breaking_points.most_common()
            ],
            frozenset({"Example"}),
            {"Rule": 50, "Example": 100},
        )
    )
    summary: list[dict[str, Cell]] = [
        {"Item": "Pages read", "Value": result.pages},
        {"Item": "Statements compared", "Value": result.statements},
        {"Item": "Embedding model (pairs by meaning)", "Value": result.model},
        {"Item": "Contradiction model", "Value": result.judge},
    ]
    summary += [{"Item": "Note", "Value": n} for n in result.notes]
    summary += [{"Item": k, "Value": v} for k, v in _HOW_TO_READ]
    tables.append(
        Table(
            "How to read",
            ["Item", "Value"],
            summary,
            frozenset({"Value"}),
            {"Item": 34, "Value": 110},
        )
    )
    return tables


STATEMENT_COLUMN_NOTES: dict[str, str] = {
    "Topic": "The subject both statements are about (words they share).",
    "Statement A": "The sentence on page A.",
    "Page A": "Title of page A.",
    "URL A": "Address of page A.",
    "Statement B": "The sentence on page B that says something different about the same subject.",
    "Page B": "Title of page B.",
    "URL B": "Address of page B.",
    "Rule signals": "What the rules saw: different figures, not / no, opposite words, a different answer in the same sentence.",
    "Model: contradiction": "The local contradiction model's probability that the two disagree (0 to 1, English only).",
    "Model: agreement": "The model's probability that the two say the same thing (0 to 1).",
    "Meaning similarity": "How close the two statements are in meaning (0 to 1): about the same thing, not whether they agree.",
    "Severity": "High for customer commitments, Medium for product and contact details, Low for marketing.",
    "Recommended action": "What to do with a pair on this sheet.",
    VERDICT_COLUMN: "First review: Worth working, Needs analyst review (yellow), Low priority or False positive. Pick another from the drop-down to change it.",
    REASON_COLUMN: "Why the row got its first review, in plain words.",
}

_SHEET_TEXT: dict[Verdict, tuple[str, str, str]] = {
    "contradiction": (
        "A rule found a difference and the contradiction model agrees. Fix these first.",
        "A pair of statements where a rule and the model both see a conflict",
        "Rule found a difference and the model agrees.",
    ),
    "probable": (
        "Only the rule or only the model sees a conflict. Read both pages before acting.",
        "A pair where only the rule or only the model sees a conflict",
        "Kept for a human read, since one of the two checks did not confirm.",
    ),
    "outdated_live": (
        "An undated page says something a dated page has since changed: the undated page probably needs updating.",
        "An undated page repeating what a dated page has since changed",
        "Undated page against a dated page that disagrees.",
    ),
    "superseded": (
        "Both statements are dated (different years, 'as of' dates, news pages): figures of their time.",
        "Two dated statements (figures of their time)",
        "Listed so nothing is hidden; almost all are fund notices and news releases.",
    ),
    "condition": (
        "Statements for different products, audiences, places, fund codes or websites. Often intended.",
        "Statements meant for different audiences or products",
        "A condition differs between the two statements.",
    ),
}


def statement_guide(
    tables: Sequence[Table], result: AuditResult, project: str = "the client"
) -> Any:
    """What the statement workbook's Summary and Logic used sheets say."""
    from src.modules.content_processor.analysis.review import STATEMENT_RULES
    from src.modules.content_processor.export.review_book import BookGuide, SheetGuide

    names = {t.name for t in tables}
    sheets = [
        SheetGuide(
            AUDIT_SHEETS[v],
            what,
            row_means,
            STATEMENT_COLUMN_NOTES,
            logic,
        )
        for v, (what, row_means, logic) in _SHEET_TEXT.items()
        if AUDIT_SHEETS[v] in names
    ]
    method = [
        (
            "1. Read the pages",
            f"Sentences are pulled from {result.pages:,} pages ({result.statements:,} statements). Fragments under 6 words, questions, calls to action and run-ons over 70 words are left out. Disclaimers and other standing text are kept and labelled, so two versions of one disclaimer that disagree are still found.",
        ),
        (
            "2. Pair by meaning",
            f"A language model ({result.model}) finds statements about the same thing on different pages (Meaning similarity, 0 to 1). It does not decide whether they agree.",
        ),
        (
            "3. Dates and conditions first",
            "Dates are checked first, because the contradiction model does not understand dates; then places, audiences, products, fund codes and websites.",
        ),
        (
            "4. Rules look for a difference",
            "Different figures, not / no, opposite words, or a different answer in the same sentence.",
        ),
        (
            "5. Contradiction model",
            f"A second model ({result.judge}) reads the pairs that can still be contradictions, both ways round (English only).",
        ),
        (
            "6. Sort into sheets",
            "Rule and model agree: Contradictions. Only one sees it: Probable. Undated vs dated page: Outdated but still live. Both dated: Superseded by date. Different product, audience or place: Differs by condition.",
        ),
        ("7. First review", "Every row gets a verdict and a reason by the rules in Part 3."),
    ]
    breaking = [(f"Set aside: {rule}", n) for rule, n in result.breaking_points.most_common(12)]
    return BookGuide(
        title=f"{project} website: contradicting statements check, in plain English",
        does=(
            f"We read {result.pages:,} pages and pulled out {result.statements:,} sentences. "
            "We compared sentences that talk about the same subject and listed the pairs that "
            "say different things on different pages (a different figure, 'not' vs 'no', "
            "opposite words, or a different answer in the same sentence)."
        ),
        point=(
            "A difference is not always a conflict. Most pairs are explained by dates "
            "(monthly fund notices, news releases), small wording changes, or different "
            "phone lines and products: these are grey (false positive). Green rows are real "
            "conflicts; yellow rows need an analyst to read both pages. When two versions of "
            "the same disclaimer or issuer statement give a different detail, that is a real "
            "conflict too."
        ),
        recommend=(
            "For each green row, choose the one correct statement, update the other page to "
            "match, and re-run the check. For address, ZIP code and web address items, the "
            "older or undated page is usually the one to update."
        ),
        sheets=sheets,
        method=method,
        rules=STATEMENT_RULES,
        facts=[
            ("Pages read", result.pages),
            ("Statements compared", result.statements),
            ("Embedding model", result.model),
            ("Contradiction model", result.judge),
            *(("Note", n) for n in result.notes),
            *breaking,
        ],
    )
