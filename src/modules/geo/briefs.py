"""Step 5 (RFC 0008): a brief per top action, written from evidence only.

A brief is the context pack ($0): what to do and why, the prompts and platforms it serves,
the client's page and its current passage, the client's other passages to draw on, what
the winning pages do (theirs: compared, never copied), the rules of the setup (names,
approved claims, claims never to make, tone, compliance profile) and the shape the
content must take. With Claude switched on for the project, the same brief is the input
of the `geo-answer-draft` analyst card, whose answer is citation-checked and then run
through the compliance check here.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from pydantic import Field

from src.core.schemas import StrictModel
from src.modules.geo.analysis import STATE_WORDS, Analysis
from src.modules.geo.compliance import PROFILE_NOTES
from src.modules.geo.diagnose import Action
from src.modules.geo.match import PromptMatch
from src.modules.geo.sources import CitedPassage, compare

__all__ = ["BriefIndex", "brief_text", "write_briefs"]

_SHAPE: dict[str, list[str]] = {
    "create": [
        "One page (or one section of the pillar page of this topic) answering these prompts; check "
        "the similar-content and cannibalisation reports first so it competes with no "
        "existing page.",
        "The direct answer in the first two sentences, then the detail: engines take "
        "most citations "
        "from the first third of a page.",
        "One question-shaped heading per prompt, worded the way people ask it.",
        "Name the brand and the product in the answer itself, with the proof that sets it apart.",
        "Every figure with its source on the client's site; date the page and say when "
        "it was checked.",
        "Link to it from the topic's pillar page and two or three related pages; link out to the "
        "product page.",
    ],
    "update": [
        "Rewrite the passage the engines would cite (shown below) rather than the whole page.",
        "Move the direct answer to the top of the page or the section, under a "
        "question-shaped heading.",
        "Name the brand and the product in that passage, with its distinguishing facts and proof "
        "(the engines use this page but do not name the client).",
        "Add the figures the winning pages give, from the client's own pages, each with "
        "its source; "
        "date the passage.",
    ],
    "ranking": [
        "First make the page rank for the prompts' searches: the title and the H1 on "
        "the main search, "
        "internal links from the strongest pages of the topic, and the pages competing "
        "for the same "
        "searches merged or differentiated (cannibalisation plan).",
        "Then the content: the direct answer near the top under a question-shaped heading.",
    ],
    "fix": [
        "Make the address the engines cite work again (redirect it to the right page, or restore "
        "the page), then check every internal link to it.",
    ],
    "offsite": [
        "The engines answer this topic from third-party sources (below). Get the client on them "
        "honestly: data or expert comment for publishers, a listing or correction on comparison "
        "sites, the client's own answers on forums with its affiliation shown.",
        "No paid or undisclosed posts or reviews.",
    ],
    "defend": [
        "Keep the page fresh: check the figures and dates every quarter.",
        "Keep it the only page on its topic: no new page that competes with it, no contradiction "
        "with other pages (the contradiction and statement reports).",
    ],
}


class BriefIndex(StrictModel):
    """One brief written (drafts are checked for compliance, briefs quote others' pages)."""

    action_id: str
    file: str
    words: int
    draft_run: str = Field(default="", description="The analyst run drafting it, when started")


def brief_text(
    action: Action,
    analysis: Analysis,
    matches: Mapping[str, PromptMatch],
    passages: Sequence[CitedPassage],
    page_text: Callable[[str], str] | None = None,
) -> str:
    """The brief of one action, in Markdown."""
    s = analysis.setup
    rows = [r for r in analysis.rows if r.prompt in set(action.prompts)]
    lines = [
        f"# {action.action_id}: {action.title}",
        "",
        f"**Type:** {action.type} · **Priority:** {action.priority:g} of 100 · **Topic:** "
        f"{action.topic or '-'}",
        f"**Platforms:** {', '.join(action.platforms)} · **Prompt x platform rows:** {action.rows}",
        "",
        "## Why",
        *[f"- {c}" for c in action.causes],
        *[f"- {d}" for d in action.details],
        "",
        "## The prompts",
        "| Prompt | Platform | State | Cited | Named | Competitors in the answer |",
        "|---|---|---|---|---|---|",
    ]
    for r in rows[:40]:
        comp = ", ".join(dict.fromkeys([*r.competitors_cited, *r.competitors_mentioned])) or "-"
        lines.append(
            f"| {r.prompt} | {r.platform} | {STATE_WORDS[r.state]} | {r.cited_runs}/{r.runs} "
            f"| {r.mentioned_runs}/{r.runs} | {comp} |"
        )
    first = matches.get(action.prompts[0]) if action.prompts else None
    target = action.target_url or (first.best.url if first and first.best else "")
    lines += ["", "## The client's page"]
    if target:
        facts = first.facts if first and first.best and first.best.url == target else None
        lines.append(f"- Page: {target}")
        if facts is not None:
            lines.append(
                f"- Title: {facts.title or '-'}; buying stage: {facts.funnel_stage or '-'}; "
                "best position: "
                f"{facts.best_position if facts.best_position is not None else '-'}; "
                "links from page text: "
                f"{facts.inbound_links if facts.inbound_links is not None else '-'}; "
                f"words: {facts.words or '-'}"
            )
        if first and first.best and first.best.url == target:
            lines += ["", "Passage the engines would use today:", "", f"> {first.best.passage}"]
        if page_text is not None and action.type in ("update", "ranking"):
            text = page_text(target)
            if text:
                lines += [
                    "",
                    "<details><summary>The page's current text (from the scrape)</summary>",
                    "",
                    text[:6000],
                    "",
                    "</details>",
                ]
    else:
        lines.append("- No client page answers these prompts yet: this is new content.")
    others = [m for m in (matches.get(p) for p in action.prompts) if m is not None and m.others]
    if others:
        lines += [
            "",
            "## The client's other passages to draw on (cite them; do not contradict them)",
        ]
        for m in others[:6]:
            for o in m.others:
                lines.append(f"- {o.url}: {o.passage[:300]}")
    queries = [
        q for m in (matches.get(p) for p in action.prompts) if m is not None for q in m.queries
    ]
    if queries:
        lines += [
            "",
            "## The searches behind these prompts",
            "| Search | Source | Demand | Client position | Ranking page |",
            "|---|---|---|---|---|",
        ]
        for q in sorted(queries, key=lambda q: -q.demand)[:12]:
            lines.append(
                f"| {q.query} | {q.source} | {q.demand} | "
                f"{q.position if q.position is not None else '-'} "
                f"| {q.url or '-'} |"
            )
    winners = [p for p in passages if p.action_id == action.action_id]
    if winners:
        lines += ["", "## What the winning pages do (theirs: compare, never copy)"]
        for w in winners:
            if w.error:
                lines.append(f"- {w.url} ({w.kind}): could not be read ({w.error})")
                continue
            lines.append(
                f"- {w.url} ({w.kind}): {w.title}. Answer at {int(100 * (w.position_share or 0))}% "
                "of the page, "
                f"{w.figures} figure(s), {w.question_headings} question heading(s)"
                + (f", names {', '.join(w.names[:5])}" if w.names else "")
                + f". Passage: “{w.passage[:400]}”"
            )
        gaps = compare(first, winners)
        if gaps:
            lines += ["", "Compared with the client's passage:", *[f"- {g}" for g in gaps]]
    by_kind: defaultdict[str, set[str]] = defaultdict(set)
    if action.type == "offsite":
        for r in rows:
            for d in r.top_sources:
                by_kind[d].add(r.platform)
        lines += [
            "",
            "## Sources the engines use for this topic",
            *[f"- {d} ({', '.join(sorted(p))})" for d, p in by_kind.items()],
        ]
    lines += ["", "## The rules"]
    lines.append(
        f"- Name the client as: {', '.join(s.brand_names)}"
        + (f"; products: {', '.join(s.product_names)}" if s.product_names else "")
    )
    if s.approved_claims:
        lines += ["- Approved claims (use these words):", *[f"  - {c}" for c in s.approved_claims]]
    if s.never_claims:
        lines += ["- Never claim:", *[f"  - {c}" for c in s.never_claims]]
    if s.guidelines:
        lines += ["- Brand and tone:", "", s.guidelines[:3000], ""]
    for note in PROFILE_NOTES.get(s.compliance, []):
        lines.append(f"- Compliance: {note}")
    lines.append(
        "- No superlatives or comparisons with competitors unless substantiated; every figure with "
        "its source on the client's site."
    )
    if s.reviewer_name:
        lines.append(
            f"- Reviewer before publishing: {s.reviewer_name}"
            + (f" ({s.reviewer_email})" if s.reviewer_email else "")
        )
    if s.protected_paths:
        lines.append(f"- Pages never to change: {', '.join(s.protected_paths)}")
    if s.new_page_folders and action.type == "create":
        lines.append(f"- New pages go under: {', '.join(s.new_page_folders)}")
    if s.draft_languages:
        lines.append(f"- Languages: {', '.join(s.draft_languages)}")
    lines += ["", "## The shape", *[f"- {x}" for x in _SHAPE[action.type]]]
    return "\n".join(lines) + "\n"


def write_briefs(
    folder: Path,
    actions: Sequence[Action],
    analysis: Analysis,
    matches: Mapping[str, PromptMatch],
    passages: Sequence[CitedPassage],
    *,
    limit: int,
    page_text: Callable[[str], str] | None = None,
) -> list[BriefIndex]:
    """The briefs of the top `limit` actions, as `briefs/<action id>.md`."""
    out: list[BriefIndex] = []
    if limit <= 0:
        return out
    target = folder / "briefs"
    target.mkdir(parents=True, exist_ok=True)
    for action in actions[:limit]:
        text = brief_text(action, analysis, matches, passages, page_text)
        path = target / f"{action.action_id}.md"
        path.write_text(text, encoding="utf-8")
        out.append(
            BriefIndex(
                action_id=action.action_id, file=f"briefs/{path.name}", words=len(text.split())
            )
        )
    return out
