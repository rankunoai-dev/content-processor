"""Backlinks: authority, linking websites and who to ask for links."""

from __future__ import annotations

from typing import Final

from src.modules.report_core.rules import Column, Section, Sheet, Source

_A: Final[tuple[Source, ...]] = ("ahrefs",)
_DR = Column("Link strength of the domain, 0 to 100.", "Ahrefs' Domain Rating.", _A)
_DOMAIN = Column("The website that links.", source=_A)

SECTION: Final = Section(
    "Backlinks: who links to the client and to its competitors",
    {
        "Websites": Sheet(
            "The link strength of each website.",
            "Shows whether links, not content, hold the client back.",
            _A,
            {
                "Domain": Column("The website's domain.", source=("person",)),
                "Source": Column("Pulled from the Ahrefs API, or imported from an export."),
                "Domain Rating": _DR,
                "Ahrefs rank": Column("Place among all websites by links; 1 is best.", source=_A),
                "Live backlinks": Column("Links that exist now.", source=_A),
                "Live referring domains": Column("Websites that link now.", source=_A),
                "Referring domains in this snapshot": Column(
                    "Linking websites listed in this report.", source=_A
                ),
                "Asked for": Column("The most the pull asked for. Weaker ones may be missing."),
                "New since last": Column("Linking websites gained since the last pull.", source=_A),
                "Lost since last": Column("Linking websites lost since the last pull.", source=_A),
                "Top pages": Column("Most-linked pages listed in this report.", source=_A),
            },
        ),
        "Referring domains": Sheet(
            "The websites that link to each site.",
            "See who links to competitors and what kind of site they are.",
            _A,
            {
                "Referring domain": _DOMAIN,
                "Domain Rating": _DR,
                "Links to target": Column("Links from that website.", source=_A),
                "Dofollow links": Column("Links that pass strength.", source=_A),
                "First seen": Column("When Ahrefs first saw the link.", source=_A),
                "Last seen": Column("When Ahrefs last saw it.", source=_A),
                "Spam": Column("Marked as spam by Ahrefs.", source=_A),
            },
            empty="No referring domains were pulled or imported.",
        ),
        "Top pages": Sheet(
            "The most-linked pages of each website.",
            "Copy what earns links, and link from the client's strong pages to its key pages.",
            _A,
            {
                "Page": Column("The linked page.", source=_A),
                "Title": Column("The page's title.", source=_A),
                "Referring domains": Column("Websites that link to it.", source=_A),
                "Links": Column("Links to it.", source=_A),
                "URL Rating": Column("The page's link strength, 0 to 100.", source=_A),
                "HTTP code": Column(
                    "The page's answer. 404 means the links are wasted: redirect it.", source=_A
                ),
            },
            empty="No top pages were pulled or imported.",
        ),
        "Link intersect": Sheet(
            "Websites that link to competitors and not to the client.",
            "The best outreach list: they already link to this kind of site.",
            _A,
            {
                "Referring domain": _DOMAIN,
                "Domain Rating": _DR,
                "Links to competitors": Column("How many competitors it links to.", source=_A),
                "Competitors": Column("Which ones.", source=_A),
                "Links": Column("Links to them in all.", source=_A),
            },
            empty="No website links to the competitors only, or no competitor has backlink data.",
        ),
        "Authority gap": Sheet(
            "How much stronger each competitor is.",
            "Sets how much link building a subject needs.",
            _A,
            {
                "Competitor": Column("The competitor.", source=("person",)),
                "Compared by": Column("Domain Rating, or referring domains when it is unknown."),
                "Client": Column("The client's figure.", source=_A),
                "Competitor value": Column("The competitor's figure.", source=_A),
                "Gap": Column("Competitor minus client. Above 0: the competitor is stronger."),
            },
            empty="No competitor has backlink data to compare with.",
        ),
    },
)
