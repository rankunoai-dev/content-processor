"""Gaps: what the client is missing, most important first."""

from __future__ import annotations

from typing import Final

from src.modules.report_core.rules import Column, Section, Sheet

_FINDING = Column("The gap in one line.")

SECTION: Final = Section(
    "Gaps: what the client is missing",
    {
        "Findings": Sheet(
            "Every gap found, most important first.",
            "A ready list of work. Accept, dismiss or finish each one in the Gaps tab.",
            ("scrape", "semrush", "gsc", "ahrefs", "ga4"),
            {
                "Priority": Column(
                    "0 to 100; higher is more important.",
                    "A base for the kind of gap, plus how much competitors cover and how many "
                    "people search.",
                ),
                "Severity": Column("High, medium or low."),
                "Kind": Column("The kind of gap. See How to read for the list."),
                "Finding": _FINDING,
                "Competitors": Column("Who is ahead.", source=("scrape", "semrush")),
                "Searches/month": Column("Monthly searches behind it.", source=("semrush",)),
                "Detail": Column("The facts behind the gap."),
                "Recommended action": Column("What to do."),
                "Based on": Column("The data the gap rests on."),
                "Status": Column("Open, accepted, done or dismissed.", source=("person",)),
                "Note": Column("A note from your team.", source=("person",)),
            },
            empty="No gap was found in the data the project has.",
        ),
        "Evidence": Sheet(
            "The pages and figures behind each gap.",
            "Check a gap here before presenting it.",
            ("scrape", "semrush", "gsc", "ahrefs", "ga4"),
            {
                "Finding": _FINDING,
                "Evidence": Column("The fact."),
                "URL": Column("The page that shows it.", source=("scrape", "semrush")),
            },
            empty="There are no findings, so there is no evidence to list.",
        ),
        "Resolved": Sheet(
            "Gaps in the last report that are gone now.",
            "Shows progress since the last build.",
            ("engine",),
            {"Finding no longer detected": Column("The gap that is gone.")},
            empty="No earlier gap has gone, or this is the first report.",
        ),
    },
)
