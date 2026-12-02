"""Step 3 (RFC 0008 sections 5 and 8): the cause of every gap, and a priority-ordered plan.

Each prompt x platform row goes down its state's cause tree in order; the first cause
found decides the action, the others are kept with it. Actions are merged across
prompts and platforms (one update per page, one new-content action per topic, one
off-site action per topic), and scored:

    priority = demand x value x severity x steadiness x winnability / effort

Every factor is kept, so the order can be checked. Prompts in the holdout (a share of the
prompts chosen by a stable hash) get no action: they are the comparison for measuring.
"""

from __future__ import annotations

import hashlib
import math
from collections import defaultdict
from collections.abc import Mapping, Sequence
from typing import Final, Literal

from pydantic import Field

from src.core.schemas import StrictModel
from src.modules.geo.analysis import Analysis
from src.modules.geo.match import PromptMatch
from src.modules.geo.models import RowAnalysis

__all__ = [
    "Action",
    "ActionType",
    "RowDiagnosis",
    "diagnose",
    "in_holdout",
]

ActionType = Literal["fix", "ranking", "update", "create", "offsite", "defend"]
EFFORT: Final[dict[str, float]] = {
    "fix": 1.0, "ranking": 2.0, "update": 2.0, "create": 3.0, "offsite": 3.5, "defend": 1.5,
}  # fmt: skip
SEVERITY: Final[dict[str, float]] = {
    "neither": 1.0,
    "mentioned_not_cited": 0.9,
    "cited_not_mentioned": 0.7,
    "cited_and_mentioned": 0.4,
}
STAGE_VALUE: Final[dict[str, float]] = {"decide": 1.5, "compare": 1.2, "learn": 1.0}
THIRD_PARTY: Final = frozenset({"regulator", "aggregator", "publisher", "community", "reference"})
THIN_WORDS: Final = 300
TOP_POSITION: Final = 10


class RowDiagnosis(StrictModel):
    """One row's cause and the action it feeds."""

    row_id: str
    cause: str
    cause_words: str
    action_type: ActionType
    action_key: str
    also: list[str] = Field(default_factory=list, description="Other causes found")
    held_back: bool = False
    score: float = 0.0
    factors: dict[str, float] = Field(default_factory=dict)


class Action(StrictModel):
    """One thing to do, covering every prompt and platform it serves."""

    action_id: str
    type: ActionType
    title: str
    target_url: str = ""
    topic: str = ""
    prompts: list[str] = Field(default_factory=list)
    platforms: list[str] = Field(default_factory=list)
    rows: int = 0
    causes: list[str] = Field(default_factory=list)
    details: list[str] = Field(default_factory=list)
    competitor_urls: list[str] = Field(default_factory=list)
    score: float = 0.0
    priority: float = Field(default=0.0, description="0-100, relative to the top action")
    factors: dict[str, float] = Field(default_factory=dict)


def in_holdout(prompt: str, share: float) -> bool:
    """A stable choice of prompts to leave without action (the comparison group)."""
    if share <= 0:
        return False
    digest = int(hashlib.sha256(prompt.strip().casefold().encode()).hexdigest()[:8], 16)
    return digest / 0xFFFFFFFF < share


def _third_party_wins(row: RowAnalysis) -> bool:
    kinds = row.source_kinds
    third = sum(n for k, n in kinds.items() if k in THIRD_PARTY)
    owned = sum(n for k, n in kinds.items() if k in ("competitor", "own"))
    return third > owned and third > 0


def _not_ranking(m: PromptMatch) -> bool | None:
    """True / False from the search data; None when the project has none for this prompt."""
    if m.best_position is not None:
        return m.best_position > TOP_POSITION
    facts = m.facts
    if facts is not None and facts.best_position is not None:
        return facts.best_position > TOP_POSITION
    if m.queries:
        return True  # searches found, the client ranks for none of them
    return None


def _extractability(m: PromptMatch) -> list[str]:
    problems: list[str] = []
    f = m.facts
    if m.best and m.best.early is False:
        problems.append("the answer sits below the first third of the page")
    if f is not None:
        if f.noindex or not f.indexable:
            problems.append("the page is hidden from search (noindex)")
        if f.canonical_elsewhere:
            problems.append(f"the page names another page as canonical ({f.canonical_elsewhere})")
        if f.words is not None and f.words < THIN_WORDS:
            problems.append(f"the page is thin ({f.words} words)")
        problems += [f"page check: {flag}" for flag in f.flags[:3]]
    if m.best and not any(h.rstrip().endswith("?") for h in m.best.headings):
        problems.append("no question-shaped heading above the answer")
    return problems


def _cause(
    row: RowAnalysis, m: PromptMatch | None, broken: frozenset[str]
) -> tuple[str, str, ActionType, list[str]]:
    """(code, words, action, other causes) for one row."""
    also: list[str] = []
    bad = [u for u in row.client_urls if u in broken]
    if bad:
        return (
            "broken_cited",
            f"the engine cites a client address that fails ({bad[0]})",
            "fix",
            also,
        )
    if row.state == "cited_and_mentioned":
        if not row.steady:
            return "unsteady", "cited and named, but not in every run", "defend", also
        return "defend", "cited and named in every run", "defend", also
    if row.state == "cited_not_mentioned":
        if _third_party_wins(row):
            also.append("third-party sources carry the answer: build mentions there")
        return (
            "generic_passage",
            "the client's page is used as evidence but the brand is not named: the cited passage "
            "does not name the product or its proof",
            "update",
            also,
        )
    third = _third_party_wins(row)
    if m is None or not m.answered:
        if third:
            also.append("third-party sources win this answer")
        words = "no client page answers this prompt"
        if row.state == "mentioned_not_cited":
            words += " (the engine knows the brand but has no owned page to link)"
        return "no_page", words, "create", also
    extract = _extractability(m)
    ranking = _not_ranking(m)
    if ranking is None:
        also.append(
            "ranking unknown: no search data for this prompt (add Semrush or Search Console)"
        )
    if ranking:
        also += extract
        pos = f"#{m.best_position:g}" if m.best_position is not None else "no position found"
        return (
            "not_ranking",
            f"a client page answers it but does not rank for its searches ({pos})",
            "ranking",
            also,
        )
    if extract:
        return (
            "not_extractable",
            "a client page answers and ranks, but " + extract[0],
            "update",
            [*also, *extract[1:]],
        )
    if third:
        return (
            "third_party",
            "the answer is carried by third-party sources (comparison sites, regulator, "
            "publishers, forums)",
            "offsite",
            also,
        )
    return (
        "loses_to_competitors",
        "a client page answers, ranks and is extractable, but the engine prefers other "
        "pages: compare "
        "it with the pages it cites",
        "update",
        also,
    )


def _action_key(action: ActionType, row: RowAnalysis, m: PromptMatch | None) -> str:
    if action in ("update", "ranking", "defend") and m and m.best:
        return f"{action}|{m.best.url}"
    if action == "fix" and row.client_urls:
        return f"fix|{row.client_urls[0]}"
    return f"{action}|{row.topic or row.prompt}"


def diagnose(
    analysis: Analysis,
    matches: Mapping[str, PromptMatch],
    *,
    broken: frozenset[str] = frozenset(),
    holdout_share: float | None = None,
) -> tuple[list[RowDiagnosis], list[Action]]:
    """Every row's cause and the merged, scored actions (highest priority first)."""
    share = analysis.setup.holdout_share if holdout_share is None else holdout_share
    focus = {t.casefold() for t in analysis.setup.focus_topics}
    stages = set(analysis.setup.stages)
    rows: list[RowDiagnosis] = []
    grouped: dict[str, list[tuple[RowAnalysis, RowDiagnosis, PromptMatch | None]]] = defaultdict(
        list
    )
    for r in analysis.rows:
        m = matches.get(r.prompt)
        code, words, action, also = _cause(r, m, broken)
        key = _action_key(action, r, m)
        held = in_holdout(r.prompt, share) and action != "fix"
        demand = (m.demand if m else 0) or 0
        stage = (m.facts.funnel_stage if m and m.facts else "") or ""
        value = STAGE_VALUE.get(stage, 1.0) * (1.2 if stage and stage in stages else 1.0)
        if m and m.facts and (m.facts.ga_conversions or 0) > 0:
            value *= 1.3
        if r.topic and r.topic.casefold() in focus:
            value *= 1.3
        severity = SEVERITY[r.state] + (
            0.3 if r.competitors_cited or r.competitors_mentioned else 0.0
        )
        steady = 1.0 if r.steady or r.state == "cited_and_mentioned" else 0.6
        win = (100.0 - r.overlap_pct) / 100.0 if r.overlap_pct is not None else 0.5
        if r.source_kinds.get("regulator", 0) > sum(r.source_kinds.values()) / 2:
            win *= 0.7
        factors = {
            "demand": round(math.log10(demand + 10), 2),
            "value": round(value, 2),
            "severity": round(severity, 2),
            "steadiness": steady,
            "winnability": round(max(win, 0.1), 2),
            "effort": EFFORT[action],
        }
        score = (
            factors["demand"] * factors["value"] * factors["severity"] * factors["steadiness"]
            * factors["winnability"] / factors["effort"]
        )  # fmt: skip
        d = RowDiagnosis(
            row_id=r.row_id, cause=code, cause_words=words, action_type=action, action_key=key,
            also=also, held_back=held, score=round(score, 4), factors=factors,
        )  # fmt: skip
        rows.append(d)
        if not held:
            grouped[key].append((r, d, m))
    actions = [_merge(key, members) for key, members in grouped.items()]
    top = max((a.score for a in actions), default=0.0)
    for a in actions:
        a.priority = round(100 * a.score / top, 1) if top else 0.0
    actions.sort(key=lambda a: (-a.score, a.title))
    for i, a in enumerate(actions, start=1):
        a.action_id = f"A{i:03d}"
    return rows, actions


_TITLES: Final[dict[str, str]] = {
    "fix": "Fix the failing address the engines cite: {target}",
    "ranking": "Get {target} ranking for the prompts' searches",
    "update": "Rewrite {target} so the engines cite it and name the brand",
    "create": "Create content answering {n} prompt(s) on {topic}",
    "offsite": "Earn mentions on the third-party sources that answer {topic}",
    "defend": "Defend {target}: keep it fresh and the only page on its topic",
}


def _merge(
    key: str, members: Sequence[tuple[RowAnalysis, RowDiagnosis, PromptMatch | None]]
) -> Action:
    action_type: ActionType = members[0][1].action_type
    target = key.split("|", 1)[1] if action_type in ("update", "ranking", "defend", "fix") else ""
    topic = members[0][0].topic
    prompts = list(dict.fromkeys(r.prompt for r, _, _ in members))
    platforms = sorted({r.platform for r, _, _ in members})
    causes = list(dict.fromkeys(d.cause_words for _, d, _ in members))
    details: list[str] = []
    for _, d, _ in members:
        details += [x for x in d.also if x not in details]
    if "Copilot" in platforms and action_type in ("update", "create", "ranking"):
        details.append(
            "Copilot answers from Bing: check the page is in Bing's index (Bing Webmaster Tools) "
            "and that bingbot may crawl it"
        )
    if action_type == "create":
        details.append(
            "Check first that no existing page competes for these prompts (similar content "
            "and cannibalisation reports)"
        )
    score = sum(d.score for _, d, _ in members)
    factors: dict[str, float] = {}
    for name in ("demand", "value", "severity", "steadiness", "winnability", "effort"):
        factors[name] = round(sum(d.factors[name] for _, d, _ in members) / len(members), 2)
    title = _TITLES[action_type].format(
        target=target or topic, n=len(prompts), topic=topic or "this topic"
    )
    return Action(
        action_id="", type=action_type, title=title, target_url=target, topic=topic,
        prompts=prompts,
        platforms=platforms, rows=len(members), causes=causes, details=details,
        score=round(score, 4), factors=factors,
    )  # fmt: skip
