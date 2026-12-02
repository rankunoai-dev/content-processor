"""Read every tracker row with the setup: the client's state, steadiness, competitors, sources.

The tracker's own flags are kept, but what the module can read itself comes first: the
client is *cited* when a run cites an owned domain, *mentioned* when a run's answer names
the client (or one of its products), and competitors the same way from the setup's names
and domains. Where the tracker said otherwise, the row says so (`disagreements`).
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Final

from src.modules.geo.classify import domain_matches, kind_of, names_found
from src.modules.geo.models import (
    Competitor,
    GeoSetup,
    PromptState,
    RowAnalysis,
    SourceKind,
    TrackerImport,
    TrackerRow,
)

__all__ = [
    "OPEN_SLOT_OVERLAP",
    "Analysis",
    "Suggestion",
    "analyse",
    "analyse_row",
    "first_step",
    "suggest_competitors",
]

OPEN_SLOT_OVERLAP: Final = 30.0
STATE_WORDS: Final[dict[PromptState, str]] = {
    "cited_and_mentioned": "Cited and mentioned",
    "cited_not_mentioned": "Cited, not mentioned",
    "mentioned_not_cited": "Mentioned, not cited",
    "neither": "Neither cited nor mentioned",
}
_OWNED_BY_OTHERS: Final = frozenset({"competitor", "aggregator", "publisher", "regulator"})


def _state(cited: int, mentioned: int) -> PromptState:
    if cited and mentioned:
        return "cited_and_mentioned"
    if cited:
        return "cited_not_mentioned"
    if mentioned:
        return "mentioned_not_cited"
    return "neither"


def first_step(state: PromptState, kinds: Counter[str], competitors: bool, steady: bool) -> str:
    """The first thing to look at, from the state and who wins the answer (step 1 only).

    Later steps replace it with the diagnosis against the client's pages and rankings.
    """
    top = next((k for k, _ in kinds.most_common() if k not in ("search_engine", "own")), "")
    winner = {
        "competitor": "competitors' own pages",
        "aggregator": "comparison and aggregator sites",
        "publisher": "publishers and media",
        "regulator": "the regulator and government pages",
        "community": "forums and video",
        "reference": "reference sites",
        "other": "other websites",
    }.get(top, "other websites")
    if state == "neither":
        return (
            f"Not in the answer. It is won by {winner}. Find the client page that answers this "
            "prompt (or plan one), and check it ranks for the prompt's searches"
            + ("; competitors are present, so this comes first." if competitors else ".")
        )
    if state == "mentioned_not_cited":
        return (
            f"Named but not linked; the links go to {winner}. Give the engines an owned page to "
            "cite: check the best client page answers this directly and near the top."
        )
    if state == "cited_not_mentioned":
        return (
            "Linked but not named. Put the brand, the product and its proof into the passage the "
            "engine cites; build third-party mentions for this topic."
        )
    return "Cited and named: defend. Keep the cited page fresh and the only page on this topic" + (
        "." if steady else "; it is not steady across runs, so watch it."
    )


def analyse_row(row: TrackerRow, setup: GeoSetup) -> RowAnalysis:
    """One row with the setup: what is cited and named in each run."""
    brand = [*setup.brand_names, *setup.product_names]
    runs = max(row.runs, len(row.citations), len(row.answers), 1)
    cited_runs = sum(
        1
        for cites in row.citations
        if any(domain_matches(c.domain, setup.owned_domains) for c in cites)
    )
    mentioned_runs = sum(1 for a in row.answers if names_found(a, brand))
    disagreements: list[str] = []
    if not row.citations and row.client_cited_runs is not None:
        cited_runs = row.client_cited_runs
    elif row.client_cited_runs is not None and row.client_cited_runs != cited_runs:
        disagreements.append(
            f"tracker says cited in {row.client_cited_runs} of {row.runs} runs; "
            f"the citations show {cited_runs}"
        )
    if not row.answers and row.client_mentioned_runs is not None:
        mentioned_runs = row.client_mentioned_runs
    elif row.client_mentioned_runs is not None and row.client_mentioned_runs != mentioned_runs:
        disagreements.append(
            f"tracker says mentioned in {row.client_mentioned_runs} of {row.runs} runs; "
            f"the answers name the client in {mentioned_runs}"
        )
    comp_cited: list[str] = []
    comp_named: list[str] = []
    for comp in setup.competitors:
        if comp.kind != "competitor":
            continue
        if comp.domains and any(
            domain_matches(c.domain, comp.domains) for cites in row.citations for c in cites
        ):
            comp_cited.append(comp.name)
        if any(names_found(a, comp.names()) for a in row.answers):
            comp_named.append(comp.name)
    if (
        row.competitor_cited_runs == 0
        and row.competitor_mentioned_runs == 0
        and (comp_cited or comp_named)
    ):
        disagreements.append(
            "tracker shows no competitor; the answers name or cite "
            + ", ".join(dict.fromkeys([*comp_cited, *comp_named]))
        )
    kinds: Counter[str] = Counter()
    domains: Counter[str] = Counter()
    client_urls: list[str] = []
    for cites in row.citations:
        for c in cites:
            kind = kind_of(c.domain, setup)
            kinds[kind] += 1
            if kind != "search_engine":
                domains[c.domain] += 1
            if kind == "own" and c.url not in client_urls:
                client_urls.append(c.url)
    state = _state(cited_runs, mentioned_runs)
    steady = cited_runs in (0, runs) and mentioned_runs in (0, runs)
    present = bool(comp_cited or comp_named)
    return RowAnalysis(
        row_id=row.row_id,
        topic=row.topic,
        prompt=row.prompt,
        platform=row.platform,
        runs=runs,
        cited_runs=cited_runs,
        mentioned_runs=mentioned_runs,
        state=state,
        steady=steady,
        competitors_cited=comp_cited,
        competitors_mentioned=comp_named,
        overlap_pct=row.overlap_pct,
        open_slot=row.overlap_pct is not None and row.overlap_pct < OPEN_SLOT_OVERLAP,
        client_urls=client_urls,
        source_kinds=dict(kinds),
        top_sources=[d for d, _ in domains.most_common(5)],
        disagreements=disagreements,
        first_step=first_step(state, kinds, present, steady),
    )


@dataclass(frozen=True)
class Suggestion:
    """A cited domain worth labelling: a competitor, an aggregator, a publisher ..."""

    domain: str
    citations: int
    rows: int
    platforms: tuple[str, ...]
    topics: tuple[str, ...]
    kind: SourceKind
    in_setup: bool


def suggest_competitors(
    imported: TrackerImport, setup: GeoSetup, limit: int = 25
) -> list[Suggestion]:
    """The domains cited most often that are not the client's, with a first guess of their kind."""
    cites: Counter[str] = Counter()
    rows: defaultdict[str, set[str]] = defaultdict(set)
    platforms: defaultdict[str, set[str]] = defaultdict(set)
    topics: defaultdict[str, set[str]] = defaultdict(set)
    for r in imported.rows:
        for run in r.citations:
            for c in run:
                if not c.domain:
                    continue
                cites[c.domain] += 1
                rows[c.domain].add(r.row_id)
                platforms[c.domain].add(r.platform)
                if r.topic:
                    topics[c.domain].add(r.topic)
    labelled = {d for comp in setup.competitors for d in comp.domains}
    out: list[Suggestion] = []
    for domain, n in cites.most_common():
        kind = kind_of(domain, setup)
        if kind in ("own", "search_engine"):
            continue
        out.append(
            Suggestion(
                domain=domain,
                citations=n,
                rows=len(rows[domain]),
                platforms=tuple(sorted(platforms[domain])),
                topics=tuple(sorted(topics[domain])),
                kind=kind,
                in_setup=domain_matches(domain, labelled),
            )
        )
        if len(out) >= limit:
            break
    return out


@dataclass
class Analysis:
    """Every row read with the setup, and the figures built from them."""

    imported: TrackerImport
    setup: GeoSetup
    rows: list[RowAnalysis]
    suggestions: list[Suggestion] = field(default_factory=list)

    def counts(self, rows: Sequence[RowAnalysis] | None = None) -> dict[PromptState, int]:
        """Rows per state."""
        c = Counter(r.state for r in (self.rows if rows is None else rows))
        return {s: c.get(s, 0) for s in STATE_WORDS}

    def rates(self, rows: Sequence[RowAnalysis]) -> dict[str, float]:
        """Citation and mention rates over every run, and the client's share of voice."""
        runs = sum(r.runs for r in rows) or 1
        cited = sum(r.cited_runs for r in rows)
        named = sum(r.mentioned_runs for r in rows)
        comp_named_rows = sum(1 for r in rows if r.competitors_mentioned)
        client_named_rows = sum(1 for r in rows if r.mentioned_runs)
        voice_total = comp_named_rows + client_named_rows
        return {
            "citation_rate": round(100 * cited / runs, 1),
            "mention_rate": round(100 * named / runs, 1),
            "share_of_voice": round(100 * client_named_rows / voice_total, 1)
            if voice_total
            else 0.0,
        }

    def by(self, key: str) -> dict[str, list[RowAnalysis]]:
        """Rows grouped by `platform` or `topic`, in first-seen order."""
        out: dict[str, list[RowAnalysis]] = {}
        for r in self.rows:
            out.setdefault(getattr(r, key) or "(none)", []).append(r)
        return out

    def competitor_table(self) -> list[tuple[Competitor, int, int]]:
        """Each competitor with the rows citing it and the rows naming it."""
        out = []
        for comp in self.setup.competitors:
            if comp.kind != "competitor":
                continue
            cited = sum(1 for r in self.rows if comp.name in r.competitors_cited)
            named = sum(1 for r in self.rows if comp.name in r.competitors_mentioned)
            out.append((comp, cited, named))
        return out


def analyse(imported: TrackerImport, setup: GeoSetup) -> Analysis:
    """Every row of the import read with the setup; only the setup's platforms count."""
    wanted = set(setup.platforms)
    rows = [analyse_row(r, setup) for r in imported.rows if r.platform in wanted]
    return Analysis(
        imported=imported,
        setup=setup,
        rows=rows,
        suggestions=suggest_competitors(imported, setup),
    )
