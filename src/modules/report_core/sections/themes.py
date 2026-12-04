"""The theme map: subjects, main pages, topics and buying stages."""

from __future__ import annotations

from typing import Final

from src.modules.report_core.rules import Column, Section, Sheet

_OWNERSHIP = Column(
    "Who leads the subject.",
    "By page count. Client owned: 1.5 times any competitor. Competitor led: the reverse. "
    "Contested: in between. Client gap: only competitors cover it. Client only: no scraped "
    "competitor covers it.",
    ("scrape",),
)
_TERMS = Column("The words that set the group apart.", source=("scrape",))

SECTION: Final = Section(
    "Themes: the subjects each website covers",
    {
        "Themes": Sheet(
            "Every subject found on the websites, with its main page.",
            "Shows where to build depth and which subjects lack a strong main page.",
            ("scrape",),
            {
                "Theme id": Column("The theme's reference. It stays the same between builds."),
                "Pages": Column("Pages about the subject, on all websites.", source=("scrape",)),
                "Ownership": _OWNERSHIP,
                "Why": Column("The page counts behind the ownership.", source=("scrape",)),
                "Terms": _TERMS,
                "Topics": Column("Narrower groups inside the theme."),
                "Offerings": Column(
                    "Products or services the theme belongs to.", source=("scrape",)
                ),
                "Funnel": Column("Pages per buying stage.", source=("scrape",)),
                "Pillar: *": Column(
                    "The website's main page for the theme.",
                    "Scored on how central it is, how near the homepage, whether it is an "
                    "offering page, and its length. Check it: a list page can win.",
                    ("scrape",),
                ),
            },
        ),
        "Ownership matrix": Sheet(
            "Pages per subject on each website, side by side.",
            "Find subjects competitors cover and the client does not.",
            ("scrape",),
            {
                "Theme": Column("The subject.", source=("scrape",)),
                "Ownership": _OWNERSHIP,
                "*": Column(
                    "The website's pages about the theme.",
                    "'Inferred from sitemap' columns count addresses that were not scraped.",
                    ("scrape",),
                ),
            },
        ),
        "Topics": Sheet(
            "The narrower groups inside each theme.",
            "Use them as a list of supporting articles for a main page.",
            ("scrape",),
            {
                "Topic": Column("The narrower group.", source=("scrape",)),
                "Topic id": Column("The topic's reference."),
                "Pages": Column("Pages in the topic.", source=("scrape",)),
                "Websites": Column("Pages per website.", source=("scrape",)),
                "Terms": _TERMS,
            },
            empty="No theme is large enough to split into topics.",
        ),
        "Pages": Sheet(
            "Where each page was placed.",
            "Check a page's subject and buying stage, or filter a theme's pages.",
            ("scrape",),
            {
                "Topic": Column("The narrower group it is in.", source=("scrape",)),
                "Role": Column("Pillar (main page) or spoke (supporting page)."),
                "Similarity": Column(
                    "How well the page fits its theme, 0 to 1.", source=("scrape",)
                ),
                "Funnel stage": Column(
                    "Learn, compare, decide, onboard or support.",
                    "From the page's type, address, title and calls to action.",
                    ("scrape",),
                ),
                "Why this stage": Column("What decided the stage.", source=("scrape",)),
                "Page type": Column(
                    "The kind of page, when the scrape could tell.", source=("scrape",)
                ),
                "Words": Column("Words on the page.", source=("scrape",)),
            },
        ),
    },
)
