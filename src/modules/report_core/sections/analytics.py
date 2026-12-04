"""GA4 analytics: what visitors do after they land."""

from __future__ import annotations

from typing import Final

from src.modules.report_core.rules import Column, Section, Sheet, Source

_G: Final[tuple[Source, ...]] = ("ga4",)
_URL = Column("The page visits started on.", source=_G)
_SESSIONS = Column("Visits.", source=_G)
_ORGANIC = Column("Visits from unpaid search.", source=_G)
_EVENTS = Column("Conversions (GA4 key events).", source=_G)
_RATE = Column("Key events divided by sessions.", source=_G)
_REVENUE = Column("Revenue GA4 recorded.", source=_G)
_ENGAGED = Column("Share of engaged visits.", "Stayed 10 seconds, saw 2 pages, or converted.", _G)
_ROLLUP: Final[dict[str, Column]] = {
    "Pages": Column("Pages in the group with visits.", source=("ga4", "scrape")),
    "Sessions": _SESSIONS,
    "Organic sessions": _ORGANIC,
    "Key events": _EVENTS,
    "Conversion rate": _RATE,
    "Revenue": _REVENUE,
    "Searches a month": Column("Monthly searches behind the group.", source=("semrush",)),
}

SECTION: Final = Section(
    "Analytics: what visitors do after they land",
    {
        "Landing pages": Sheet(
            "Every page visits started on, with the results.",
            "Protect pages that convert, whatever their rankings.",
            _G,
            {
                "Landing page": _URL,
                "Sessions": _SESSIONS,
                "Organic sessions": _ORGANIC,
                "Engaged sessions": Column("Visits that engaged.", source=_G),
                "Engagement rate": _ENGAGED,
                "Avg engagement (s)": Column("Seconds per visit.", source=_G),
                "Key events": _EVENTS,
                "Conversion rate": _RATE,
                "Revenue": _REVENUE,
                "AI sessions": Column("Visits sent by AI assistants.", source=_G),
            },
        ),
        "By theme": Sheet(
            "Visits and conversions per subject.",
            "Tells subjects that bring leads from subjects that only bring visits.",
            ("ga4", "scrape"),
            _ROLLUP,
            empty="Build the theme map first.",
        ),
        "By funnel stage": Sheet(
            "Visits and conversions per buying stage.",
            "Shows at which stage visitors drop out.",
            ("ga4", "scrape"),
            {"Funnel stage": Column("Learn, compare, decide, onboard or support."), **_ROLLUP},
            empty="Build the theme map first.",
        ),
        "Leaky pages": Sheet(
            "Pages with search visits that do not engage or convert.",
            "Fix these before writing new pages.",
            ("ga4", "gsc"),
            {
                "URL": _URL,
                "Organic sessions": _ORGANIC,
                "GSC clicks": Column("Real clicks from Google.", source=("gsc",)),
                "Engagement rate": _ENGAGED,
                "Key events": _EVENTS,
                "Why": Column("What marks the page as leaky.", "From 100 search visits up."),
            },
            empty="No page with 100 or more search visits fails to engage or convert.",
        ),
        "Decays": Sheet(
            "Pages losing visits or conversions.",
            "Catch a loss before it shows in rankings.",
            _G,
            {
                "URL": _URL,
                "Metric": Column("What fell."),
                "Before": Column("The period before.", source=_G),
                "After": Column("The latest period.", source=_G),
                "Change": Column("The change; -0.3 is 30% down.", "Listed from 30% down."),
            },
            empty="No page fell 30% or more, or there is no earlier period to compare with.",
        ),
        "CTAs without conversions": Sheet(
            "Pages with a form or call to action, visits and no conversions.",
            "Test the form first: it may be broken or not tracked.",
            ("ga4", "scrape"),
            {
                "URL": _URL,
                "Sessions": _SESSIONS,
                "Forms": Column("Forms on the page.", source=("scrape",)),
                "Calls to action": Column("The calls to action.", source=("scrape",)),
            },
            empty="No page with 100 or more visits and a call to action is without conversions.",
        ),
        "AI referrals": Sheet(
            "Pages that AI assistants send visitors to.",
            "Shows which pages AI answers already use.",
            _G,
            {
                "URL": _URL,
                "Sessions": _SESSIONS,
                "Sources": Column("Which assistants.", source=_G),
            },
            empty="No visits came from AI assistants, or the GA4 data has no source column.",
        ),
        "After edits": Sheet(
            "Visits before and after a page was changed.",
            "Shows whether an edit helped.",
            ("ga4", "scrape"),
            {
                "URL": _URL,
                "Change": Column("What changed.", source=("scrape",)),
                "Sessions before": Column("Visits in the period before.", source=_G),
                "Sessions after": Column("Visits in the latest period.", source=_G),
                "Key events before": Column("Conversions before.", source=_G),
                "Key events after": Column("Conversions after.", source=_G),
            },
            empty="No changed page has visits in two periods.",
        ),
    },
)
