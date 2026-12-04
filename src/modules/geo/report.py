"""The GEO workbook of one tracker import (step 1 of RFC 0008)."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import Final

from src.modules.content_processor.export.tabular import Cell, StreamTable, Table
from src.modules.geo.analysis import STATE_WORDS, Analysis
from src.modules.geo.classify import kind_of
from src.modules.report_core import explain
from src.modules.report_core.rules import Section, Sheet

__all__ = ["KIND_WORDS", "geo_tables"]

KIND_WORDS: dict[str, str] = {
    "own": "client (owned)",
    "competitor": "competitor",
    "aggregator": "comparison / aggregator",
    "regulator": "regulator / government",
    "publisher": "publisher / media",
    "community": "forum / video / social",
    "reference": "reference",
    "search_engine": "search engine",
    "other": "not labelled",
}
_NOTES: tuple[tuple[str, str], ...] = (
    (
        "What this is",
        "Every prompt of the tracker report on every AI platform, read against the client's "
        "setup: is the client cited (an owned page is linked as a source), is it mentioned "
        "(the answer names the client or one of its products), in how many of the runs, and "
        "who else is cited or named.",
    ),
    (
        "State",
        "Cited and mentioned (defend), Cited, not mentioned (the page is used but the brand is "
        "not named), Mentioned, not cited (the brand is known but someone else is linked), "
        "Neither (not in the answer at all).",
    ),
    (
        "Steady",
        "yes: the client's presence or absence is the same in every run. no: it changes between "
        "runs, so the result is not settled yet.",
    ),
    (
        "Open slot",
        "Under 30% of the cited sources repeat between runs: the engine has no settled source "
        "for this prompt, which makes it easier to win.",
    ),
    (
        "Read by the module",
        "Cited and mentioned are read from the citations and the answers themselves, with the "
        "names and domains of the setup (competitors too). Where the tracker's own Yes/No "
        "flags differ, the Disagreement column says so.",
    ),
    (
        "First step",
        "A first pointer from the state and the kind of source that wins the answer. The next "
        "steps of the module match each prompt to the client's pages and rankings and replace "
        "it with a full action.",
    ),
    (
        "Source kinds",
        "From the setup first (owned domains, competitors and the sources the team labelled), "
        "then well-known domains (regulators and government, aggregators, publishers, forums "
        "and video, reference). 'not labelled' domains can be labelled on the Suggested "
        "competitors sheet and in the setup form.",
    ),
)


@dataclass
class _DomainStats:
    citations: int = 0
    rows: set[str] = field(default_factory=set)
    platforms: set[str] = field(default_factory=set)
    topics: set[str] = field(default_factory=set)
    client_named: int = 0
    client_absent: int = 0
    urls: Counter[str] = field(default_factory=Counter)


def _pct(part: int, whole: int) -> float:
    return round(100 * part / whole, 1) if whole else 0.0


_SECTION: Final = Section(
    "Visibility in AI answers",
    {
        "Summary": Sheet(
            "How often AI assistants name or cite the client.",
            "Check: the share of answers without the client. It is the figure to improve.",
            ("tracker",),
        ),
        "By platform": Sheet(
            "The same figures per AI assistant.",
            "Check: the assistant with the weakest result. Each one reads other sources.",
            ("tracker",),
        ),
        "By topic": Sheet(
            "The same figures per subject.",
            "Check: subjects where competitors are named and the client is not. They need "
            "content first.",
            ("tracker",),
        ),
        "Prompt diagnosis": Sheet(
            "Every question asked, with what happened.",
            "Check: questions close to a purchase where the client is absent. These are "
            "lost buyers.",
            ("tracker",),
        ),
        "Cited sources": Sheet(
            "Websites the assistants quote.",
            "Check: sources that name competitors only. A mention there can change the answers.",
            ("tracker",),
        ),
        "Competitors": Sheet(
            "How often each competitor is cited or named.",
            "Check: the leader in each subject. Its pages show what works.",
            ("tracker",),
        ),
        "Action plan": Sheet(
            "The work, in order of value.",
            "Check: the first ten actions and their target pages. This is the list of work.",
            ("tracker", "scrape", "engine"),
        ),
        "Cause per row": Sheet(
            "Why the client is missing from each answer.",
            "Check: the most common cause. One fix often repairs many answers.",
            ("tracker", "scrape", "engine"),
        ),
        "Winning pages": Sheet(
            "Passages the assistants quoted from others.",
            "Check: their length, figures and position on the page. They show the form an "
            "answer needs. Never copy them.",
            ("tracker", "scrape"),
        ),
        "Briefs": Sheet(
            "The briefs written for writers.",
            "Check: that each one is assigned. A brief nobody writes changes nothing.",
            ("engine",),
        ),
        "Off-site": Sheet(
            "Other websites worth being named on.",
            "Check: those cited most often. Assistants trust third parties.",
            ("tracker",),
        ),
        "AI crawlers (robots.txt)": Sheet(
            "Whether assistants may read the website.",
            "Check: any crawler marked no. A blocked crawler cannot quote the client.",
            ("scrape",),
        ),
        "Cited client addresses": Sheet(
            "Client pages the assistants quote.",
            "Check: broken or redirected addresses. Readers reach an error page.",
            ("tracker", "scrape"),
        ),
        "Copilot readiness": Sheet(
            "Technical checks for Microsoft Copilot.",
            "Check: pages with problems. Copilot reads Bing's copy of the page.",
            ("scrape",),
        ),
        "Measurement plan": Sheet(
            "The questions to ask again later.",
            "Check: that the list stays the same between reports. Otherwise the results "
            "cannot be compared.",
            ("tracker", "engine"),
        ),
    },
)


def geo_book(tables: list[Table]) -> list[Table | StreamTable]:
    """The workbook's sheets with their explanations."""
    return explain(_SECTION, tables)


def geo_tables(analysis: Analysis) -> list[Table]:
    """Summary, By platform, By topic, Prompt diagnosis, Cited sources, Suggested competitors."""
    a = analysis
    imp = a.imported
    counts = a.counts()
    rates = a.rates(a.rows)
    total = len(a.rows)
    skipped = sorted({r.platform for r in imp.rows} - set(a.setup.platforms))
    summary_rows: list[dict[str, Cell]] = [
        {"Item": "Tracker file", "Value": imp.file_name},
        {"Item": "Imported", "Value": f"{imp.created_at:%d %b %Y %H:%M} UTC"},
        {"Item": "Layout", "Value": imp.layout},
        {"Item": "Prompts", "Value": len({r.prompt for r in a.rows})},
        {"Item": "Prompt x platform rows", "Value": total},
        {"Item": "Platforms", "Value": ", ".join(a.by("platform"))},
        {
            "Item": "Citation rate (runs citing an owned page)",
            "Value": f"{rates['citation_rate']}%",
        },
        {"Item": "Mention rate (runs naming the client)", "Value": f"{rates['mention_rate']}%"},
        {
            "Item": "Share of voice (rows naming the client / naming client or a competitor)",
            "Value": f"{rates['share_of_voice']}%",
        },
    ]
    for state, words in STATE_WORDS.items():
        summary_rows.append(
            {"Item": words, "Value": f"{counts[state]} ({_pct(counts[state], total)}%)"}
        )
    summary_rows += [
        {"Item": "Not steady across runs", "Value": sum(1 for r in a.rows if not r.steady)},
        {
            "Item": "Open slots (under 30% of sources repeat)",
            "Value": sum(1 for r in a.rows if r.open_slot),
        },
        {
            "Item": "Rows where a competitor is cited or named",
            "Value": sum(1 for r in a.rows if r.competitors_cited or r.competitors_mentioned),
        },
        {"Item": "Owned pages cited", "Value": len({u for r in a.rows for u in r.client_urls})},
        {
            "Item": "Rows where the tracker's flags differ from the answers",
            "Value": sum(1 for r in a.rows if r.disagreements),
        },
    ]
    if skipped:
        summary_rows.append(
            {"Item": "Platforms left out (not ticked in the setup)", "Value": ", ".join(skipped)}
        )
    summary_rows += [{"Item": "Note", "Value": w} for w in imp.warnings]
    summary = Table(
        name="Summary",
        columns=["Item", "Value"],
        rows=summary_rows,
        widths={"Item": 60, "Value": 60},
    )

    def group_table(name: str, key: str, label: str) -> Table:
        rows: list[dict[str, Cell]] = []
        for value, members in a.by(key).items():
            c = a.counts(members)
            r = a.rates(members)
            rows.append(
                {
                    label: value,
                    "Rows": len(members),
                    "Citation rate %": r["citation_rate"],
                    "Mention rate %": r["mention_rate"],
                    "Share of voice %": r["share_of_voice"],
                    **{STATE_WORDS[s]: c[s] for s in STATE_WORDS},
                    "Open slots": sum(1 for m in members if m.open_slot),
                    "Competitor present": sum(
                        1 for m in members if m.competitors_cited or m.competitors_mentioned
                    ),
                }
            )
        return Table(
            name=name, columns=list(rows[0]) if rows else [label], rows=rows, widths={label: 30}
        )

    diagnosis_rows: list[dict[str, Cell]] = []
    order = {
        s: i
        for i, s in enumerate(
            ["neither", "mentioned_not_cited", "cited_not_mentioned", "cited_and_mentioned"]
        )
    }
    for r in sorted(
        a.rows,
        key=lambda r: (
            order[r.state],
            not (r.competitors_cited or r.competitors_mentioned),
            not r.open_slot,
            r.topic,
            r.prompt,
            r.platform,
        ),
    ):
        diagnosis_rows.append(
            {
                "Topic": r.topic,
                "Prompt": r.prompt,
                "Platform": r.platform,
                "State": STATE_WORDS[r.state],
                "Cited": f"{r.cited_runs} of {r.runs}",
                "Mentioned": f"{r.mentioned_runs} of {r.runs}",
                "Steady": "yes" if r.steady else "no",
                "Competitors cited": ", ".join(r.competitors_cited),
                "Competitors named": ", ".join(r.competitors_mentioned),
                "Citation overlap %": r.overlap_pct if r.overlap_pct is not None else "",
                "Open slot": "yes" if r.open_slot else "no",
                "Owned pages cited": "\n".join(r.client_urls),
                "Top sources": ", ".join(
                    f"{d} ({KIND_WORDS[kind_of(d, a.setup)]})" for d in r.top_sources
                ),
                "First step": r.first_step,
                "Disagreement with the tracker": "; ".join(r.disagreements),
                "Row ID": r.row_id,
            }
        )
    diagnosis = Table(
        name="Prompt diagnosis",
        columns=list(diagnosis_rows[0]) if diagnosis_rows else ["Prompt"],
        rows=diagnosis_rows,
        wrap_columns=frozenset({"Prompt", "Top sources", "First step", "Owned pages cited"}),
        widths={
            "Topic": 20,
            "Prompt": 50,
            "Platform": 18,
            "State": 26,
            "Top sources": 50,
            "First step": 70,
            "Owned pages cited": 50,
        },
    )

    per_domain: dict[str, _DomainStats] = {}
    state_of = {r.row_id: r for r in a.rows}
    for row in imp.rows:
        ra = state_of.get(row.row_id)
        if ra is None:
            continue
        for run in row.citations:
            for c in run:
                d = per_domain.setdefault(c.domain, _DomainStats())
                d.citations += 1
                d.urls[c.url] += 1
                if row.platform:
                    d.platforms.add(row.platform)
                if row.topic:
                    d.topics.add(row.topic)
                if row.row_id not in d.rows:
                    d.rows.add(row.row_id)
                    d.client_named += 1 if ra.mentioned_runs else 0
                    d.client_absent += 1 if ra.state == "neither" else 0
    source_rows: list[dict[str, Cell]] = []
    for domain, d in sorted(per_domain.items(), key=lambda kv: -kv[1].citations):
        source_rows.append(
            {
                "Domain": domain,
                "Kind": KIND_WORDS[kind_of(domain, a.setup)],
                "Citations": d.citations,
                "Rows citing it": len(d.rows),
                "Rows where the client is not in the answer": d.client_absent,
                "Rows where the client is named": d.client_named,
                "Platforms": ", ".join(sorted(d.platforms)),
                "Topics": ", ".join(sorted(d.topics)),
                "Most cited pages": "\n".join(u for u, _ in d.urls.most_common(5)),
            }
        )
    sources = Table(
        name="Cited sources",
        columns=list(source_rows[0]) if source_rows else ["Domain"],
        rows=source_rows,
        wrap_columns=frozenset({"Most cited pages", "Topics"}),
        widths={"Domain": 30, "Kind": 24, "Topics": 40, "Most cited pages": 80},
    )

    suggestion_rows: list[dict[str, Cell]] = [
        {
            "Domain": s.domain,
            "First guess": KIND_WORDS[s.kind],
            "Already in the setup": "yes" if s.in_setup else "no",
            "Citations": s.citations,
            "Rows": s.rows,
            "Platforms": ", ".join(s.platforms),
            "Topics": ", ".join(s.topics),
        }
        for s in a.suggestions
    ]
    suggestions = Table(
        name="Suggested competitors",
        columns=list(suggestion_rows[0]) if suggestion_rows else ["Domain"],
        rows=suggestion_rows,
        widths={"Domain": 30, "First guess": 24, "Topics": 50},
    )

    competitors_rows: list[dict[str, Cell]] = [
        {
            "Competitor": comp.name,
            "Domains": ", ".join(comp.domains),
            "Names counted": ", ".join(comp.names()),
            "Rows citing it": cited,
            "Rows naming it": named,
            "Rows where the client is not in the answer but it is": sum(
                1
                for r in a.rows
                if r.state == "neither"
                and (comp.name in r.competitors_cited or comp.name in r.competitors_mentioned)
            ),
        }
        for comp, cited, named in a.competitor_table()
    ]
    competitors = Table(
        name="Competitors",
        columns=list(competitors_rows[0]) if competitors_rows else ["Competitor"],
        rows=competitors_rows,
        widths={"Competitor": 24, "Domains": 40, "Names counted": 40},
    )

    s = a.setup
    setup_rows: list[dict[str, Cell]] = [
        {"Field": "Brand names", "Value": ", ".join(s.brand_names)},
        {"Field": "Product names", "Value": ", ".join(s.product_names)},
        {"Field": "Owned domains", "Value": ", ".join(s.owned_domains)},
        {"Field": "Market", "Value": s.market},
        {"Field": "Languages", "Value": ", ".join(s.languages)},
        {"Field": "Compliance profile", "Value": s.compliance},
        {"Field": "Platforms analysed", "Value": ", ".join(s.platforms)},
        {"Field": "Competitors", "Value": "; ".join(f"{c.name} ({c.kind})" for c in s.competitors)},
        {"Field": "Focus topics", "Value": ", ".join(s.focus_topics)},
        {"Field": "Saved setup", "Value": "yes" if s.saved else "no (prefilled from the project)"},
    ]
    setup = Table(
        name="Setup used",
        columns=["Field", "Value"],
        rows=setup_rows,
        widths={"Field": 24, "Value": 100},
    )
    notes = Table(
        name="How to read",
        columns=["Item", "Meaning"],
        rows=[{"Item": k, "Meaning": v} for k, v in _NOTES],
        wrap_columns=frozenset({"Meaning"}),
        widths={"Item": 24, "Meaning": 110},
    )
    return [
        summary,
        group_table("By platform", "platform", "Platform"),
        group_table("By topic", "topic", "Topic"),
        diagnosis,
        sources,
        competitors,
        suggestions,
        setup,
        notes,
    ]
