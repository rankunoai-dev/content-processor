"""Search data: keywords, demand, movers and search results."""

from __future__ import annotations

from typing import Final

from src.modules.report_core.rules import Column, Section, Sheet

_VISITS = "Monthly searches times the usual click rate of the position. Not a measurement."
_KEYWORD = Column("The search.", source=("semrush",))

SECTION: Final = Section(
    "Search data: who ranks for what, and how many people search",
    {
        "Websites": Sheet(
            "The search visibility of the client and each competitor.",
            "Shows how big the gap is and who is worth studying.",
            ("semrush",),
            {
                "Domain": Column("The website's domain.", source=("person",)),
                "Source": Column("Pulled from the Semrush API, or imported from an export."),
                "Organic keywords": Column(
                    "Searches the whole site ranks for, by Semrush's count.", source=("semrush",)
                ),
                "Organic traffic": Column(
                    "Semrush's estimate of visits a month.", source=("semrush",)
                ),
                "Traffic value (USD)": Column(
                    "What those visits would cost as ads, by Semrush.", source=("semrush",)
                ),
                "Keywords in this snapshot": Column(
                    "Searches pulled into this report.",
                    "Limited by the unit budget, so usually far fewer than Organic keywords.",
                    ("semrush",),
                ),
                "Top 10": Column("Of those, the ones on Google's first page.", source=("semrush",)),
            },
        ),
        "Keywords": Sheet(
            "Every search each website ranks for in this pull.",
            "Filter the client at places 4 to 20 with high volume: the quickest gains.",
            ("semrush",),
            {
                "Keyword": _KEYWORD,
                "Position": Column("Place in Google.", source=("semrush",)),
                "Previous": Column("Place at Semrush's check before.", source=("semrush",)),
                "Estimated visits": Column("Expected visits a month.", _VISITS, ("semrush",)),
                "URL": Column("The page that ranks.", source=("semrush",)),
                "Intent": Column(
                    "What the searcher wants: learn, compare, buy or find a site.",
                    "Set by rules from the words of the search.",
                ),
                "Query traits": Column(
                    "What a good answer must be: a quick fact, local, current or "
                    "breaking, and YMYL (money, health or legal: trust matters most).",
                    "Set by rules from the words of the search, the cues Google's raters use.",
                ),
                "Other pages ranking": Column(
                    "Other pages of the site for the same search.",
                    "More than one can mean the pages compete.",
                    ("semrush",),
                ),
            },
        ),
        "Theme demand": Sheet(
            "Monthly searches per subject, and who ranks for them.",
            "Pick subjects with high demand where the client has few first-page places.",
            ("semrush", "scrape"),
            {
                "Keywords": Column("Searches placed in the theme.", source=("semrush",)),
                "Weighted by intent": Column(
                    "Volume adjusted for how close the searcher is to buying.",
                    "Buying searches count 1.2, comparing 1, learning 0.5, finding a site 0.4.",
                ),
                "Commercial volume": Column("Searches by people comparing.", source=("semrush",)),
                "Transactional volume": Column("Searches by people buying.", source=("semrush",)),
                "Informational volume": Column("Searches by people learning.", source=("semrush",)),
                "Navigational volume": Column(
                    "Searches for a certain website.", source=("semrush",)
                ),
                "Top 10: *": Column(
                    "The website's first-page places in this theme.", source=("semrush",)
                ),
                "Visits: *": Column(
                    "The website's expected visits a month in this theme.", _VISITS, ("semrush",)
                ),
            },
            empty="Build the theme map first; searches are then grouped by theme.",
        ),
        "Movers": Sheet(
            "Places won or lost since the last pull.",
            "An early fix is cheaper than winning a place back.",
            ("semrush",),
            {
                "Keyword": _KEYWORD,
                "Before": Column("Place in the last pull.", source=("semrush",)),
                "After": Column("Place now. Empty: not in the new list.", source=("semrush",)),
                "URL": Column("The page that ranks.", source=("semrush",)),
            },
            empty="Nothing moved 3 or more places, or there is no earlier pull to compare with.",
        ),
        "Search results": Sheet(
            "The pages Google shows for chosen searches.",
            "Shows which kind of page wins. A different kind rarely ranks.",
            ("semrush",),
            {
                "Keyword": _KEYWORD,
                "Rank": Column("Place in Google.", source=("semrush",)),
                "Domain": Column("The website at that place.", source=("semrush",)),
                "URL": Column("The page at that place.", source=("semrush",)),
            },
            empty="No search results were pulled. Name searches to check when pulling from "
            "Semrush.",
        ),
    },
)
