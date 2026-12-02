# ruff: noqa: E501 - sheet notes are plain sentences for the client
"""The duplication workbook's plain-English Summary, Logic used and column notes."""

from __future__ import annotations

from src.modules.content_processor.analysis.review import (
    DUPLICATION_RULES,
    REASON_COLUMN,
    VERDICT_COLUMN,
)
from src.modules.content_processor.analysis.standing_text import StandingText
from src.modules.content_processor.export.review_book import BookGuide, SheetGuide

__all__ = ["DUP_COLUMN_NOTES", "duplication_guide"]


DUP_COLUMN_NOTES: dict[str, str] = {
    "pair_kind": "'content' for ordinary pages; 'press releases (shared template)' when both are news or press pages.",
    "inside": "Which page is contained in the other, and how much of it.",
    "url_a": "First page of the pair.",
    "url_b": "Second page of the pair.",
    "containment_a_in_b_pct": "Share of page A's five-word phrases also found on page B (0-100).",
    "containment_b_in_a_pct": "Share of page B's five-word phrases also found on page A (0-100).",
    "jaccard_pct": "Overall overlap (0-100): shared five-word phrases over all phrases of both pages, standing text left out.",
    "shared_shingles": "How many five-word phrases the two pages share.",
    "shared_spans": "A sample of the shared text.",
    "website_a": "Website of page A.",
    "website_b": "Website of page B.",
    "group_id": "The group: pages linked by 80%+ pairs.",
    "group_size": "Pages in the group.",
    "url": "A page of the group.",
    "overlap_to_group_pct": "Share of this page's text found on the other pages of the group (0-100).",
    "shared_block_count": "Paragraphs this page shares with the rest of the group.",
    VERDICT_COLUMN: "First review: Worth working, Needs analyst review (yellow), Low priority or False positive. Pick another from the drop-down to change it.",
    REASON_COLUMN: "Why the row got its first review, in plain words.",
}


def duplication_guide(
    project: str, pages: int, finished: str, standing: StandingText | None, added: int
) -> BookGuide:
    """What the duplication workbook's Summary and Logic used sheets say."""
    families = len(standing.families) if standing is not None else 0
    boiler = (
        sum(1 for f in standing.families if standing.is_boilerplate(f.text))
        if standing is not None
        else 0
    )
    return BookGuide(
        title=f"{project} website: duplicate content check, in plain English",
        does=(
            f"We compared the text of {pages:,} pages ({finished}) page by page, as runs of "
            "five words. Disclaimers, issuer statements, the 'About us' paragraph of press "
            "releases, sign-up text and other sections meant to repeat were left out first "
            f"({boiler} such sections recognised), so no pair is formed because of them."
        ),
        point=(
            "Most pairs are expected repeats: monthly fund notices, one help page per form, "
            "PDF or image files. These are grey (false positive). Green rows are worth "
            "working; yellow rows need an analyst."
            + (
                f" {added} pairs found by the similarity check with the same wording were "
                "added to the 80%+ sheet."
                if added
                else ""
            )
        ),
        recommend=(
            "Start with the green rows on Duplicate pages (80%+): keep one page and 301 the "
            "other, or give each its own content. Then read the yellow rows on the other sheets."
        ),
        sheets=[
            SheetGuide(
                "Duplicate pages (80%+)",
                "Pairs of pages with 80% or more of the same wording. The strongest matches: start here.",
                "A pair of pages with 80% or more of the same wording",
                DUP_COLUMN_NOTES,
                "Five-word phrases, standing text left out; plus same-wording pairs from the similarity check.",
            ),
            SheetGuide(
                "Duplicate groups (80%+)",
                "The same pages, linked into groups so you see the whole set at once.",
                "A page of a group of pages that repeat each other",
                DUP_COLUMN_NOTES,
                "Pages linked by 80%+ pairs; not every page matches every other at 80%.",
            ),
            SheetGuide(
                "Partial overlap (50-80%)",
                "Pairs with 50% to 80% of the same wording: a section or a large part reused. Lower priority.",
                "A pair of pages with 50% to 80% of the same wording",
                DUP_COLUMN_NOTES,
                "Pairs already on the 80%+ sheet are not repeated.",
            ),
            SheetGuide(
                "Contained pages (80%+ inside)",
                "A shorter page whose text mostly sits inside a longer page.",
                "A shorter page whose text mostly sits inside a longer page",
                DUP_COLUMN_NOTES,
                "Containment 80% or more, under 50% overlap overall.",
            ),
        ],
        method=[
            (
                "1. Read the pages",
                f"The text of {pages:,} pages: main content, menus and footers left out.",
            ),
            (
                "2. Standing text left out",
                f"{families} repeated sections recognised; the {boiler} that read as disclaimers, issuer statements, about-us, sign-up or related links are left out of every page (every version, not only exact copies). A page left with under 30 words keeps all its text.",
            ),
            (
                "3. Compare",
                "Each page's text as runs of five words; every candidate pair verified on the real text.",
            ),
            (
                "4. Bands",
                "80% or more: duplicate pages and groups. 50% to 80%: partial overlap. 80% of a shorter page inside a longer one: contained.",
            ),
            (
                "5. Cross-check",
                "Pairs the similarity check found with the same wording are added if missing.",
            ),
            ("6. First review", "Every row gets a verdict and a reason by the rules in Part 3."),
        ],
        rules=DUPLICATION_RULES,
        facts=[("Pages compared", pages), ("Scrape", finished)],
    )
