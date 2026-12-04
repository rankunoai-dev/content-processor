"""The page report: cannibalisation plan, page health, links and click-through rate."""

from __future__ import annotations

from typing import Final

from src.modules.report_core.rules import Column, Section, Sheet

_GROUP = Column("Number of the competing pair. The same number links this sheet to the others.")
_WHY = Column("The reason in plain words.")
_WEIGHT = Column(
    "How much the search or page matters.",
    "With Search Console query and page data: impressions. Otherwise an estimate: monthly searches "
    "times the usual click rate of the position (28% for place 1, 10% for place 3, 1.8% for "
    "place 10).",
    ("gsc", "semrush"),
)
_POSITION = Column(
    "Place in Google.",
    "Semrush's position, or Search Console's average position when that data is imported.",
    ("semrush", "gsc"),
)
_OWNER = Column(
    "The page that should rank for the search.",
    "The search is matched to a theme by its words; the owner is the client's main page of that "
    "theme. Tag pages, category lists and files are never chosen. Check it before acting.",
    ("scrape", "engine"),
)
_FLAGS = Column(
    "Problems found on the page.",
    "Title, description, H1, heading order, noindex, canonical, or under 300 words.",
    ("scrape",),
)
_PAGERANK = Column(
    "The page's strength from internal links, 0 to 100.",
    "Calculated from links in page text only, not menus or footers. 100 is the strongest page.",
    ("scrape",),
)
_TOP = Column(
    "The search expected to bring the page the most visits.",
    "Monthly searches times the usual click rate of the position.",
    ("semrush",),
)
_BEST = Column("The page's best place in Google for any search.", source=("semrush",))

SECTION: Final = Section(
    "Page report: which page should rank for what, and what to fix",
    {
        "Plan summary": Sheet(
            "The size of the cannibalisation plan in a few numbers.",
            "Shows how much work the other sheets hold, and which data the plan rests on.",
            ("engine",),
            {
                "Item": Column("What is counted."),
                "Value": Column("The count or setting."),
            },
            empty="There is no plan yet.",
        ),
        "Consolidation": Sheet(
            "Pairs of pages where one takes searches that belong to the other.",
            "Each row names the page that should rank and the fix. Check that page first: it is "
            "the theme's main page, and the theme map can choose a poor one.",
            ("semrush", "gsc", "scrape"),
            {
                "Group": _GROUP,
                "Priority": Column(
                    "High, Medium or Low.",
                    "High: 25% or more of the page's weight, or 500 and over. Medium: 10% or more.",
                ),
                "Pattern": Column(
                    "The kind of fix.",
                    "One of eight, from the page types, where they sit in the site, and how much "
                    "text they share.",
                ),
                "Page that ranks": Column("The page Google shows now.", source=("semrush", "gsc")),
                "Page that should rank": _OWNER,
                "Topic": Column("The theme the searches belong to.", source=("scrape",)),
                "Weight": _WEIGHT,
                "Searches": Column("The searches involved.", source=("semrush", "gsc")),
                "Shared paragraphs": Column(
                    "Paragraphs both pages have.",
                    "Counted only from 4 paragraphs and half of the smaller page; text used on 5 "
                    "or more pages is left out.",
                    ("scrape",),
                ),
                "Fix": Column("What to do on the page."),
            },
            empty="No page takes enough searches from another page to need a fix.",
        ),
        "Link changes": Sheet(
            "Internal links to add, or to point to another page.",
            "Links tell Google which page matters for a subject. These are edits to page text.",
            ("scrape", "engine"),
            {
                "Group": _GROUP,
                "Change": Column("Add a link, point it elsewhere or change its text."),
                "On page": Column("The page to edit.", source=("scrape",)),
                "Link now points to": Column("Where the link goes today.", source=("scrape",)),
                "Should point to": Column("Where it should go.", "The pair's owner page."),
                "Anchor now": Column("The link's text today.", source=("scrape",)),
                "Suggested anchor": Column("Better link text.", "From the target page's searches."),
                "Why": _WHY,
            },
            empty="No link changes are needed for the pairs in this plan.",
        ),
        "Technical": Sheet(
            "Redirects, noindex tags and sitemap removals the plan needs.",
            "A ready list for the developer. Check each page for leads or sales first.",
            ("engine",),
            {
                "Group": _GROUP,
                "Change": Column("The technical change."),
                "URL": Column("The page to change.", source=("scrape",)),
                "Target": Column("Where a redirect should go."),
                "Why": _WHY,
            },
            empty="No redirect, noindex or sitemap change is needed.",
        ),
        "Page alignment": Sheet(
            "For each ranking page, how much of its search traffic belongs on it.",
            "A low share means the page ranks for other pages' subjects. Start with high weight.",
            ("semrush", "gsc", "scrape"),
            {
                "Page": Column("The ranking page.", source=("semrush", "gsc")),
                "Page type": Column(
                    "Business, article or utility.",
                    "From the page's type in the scrape, or else from its address.",
                    ("scrape",),
                ),
                "Weight": _WEIGHT,
                "Aligned": Column(
                    "The part of the weight from searches that belong on this page.",
                    "0 means every matched search was assigned to another page.",
                ),
                "Aligned share": Column("Aligned divided by weight; 1 is 100%."),
                "Status": Column(
                    "The verdict for the page.",
                    "Strong: 95% or more. Within tolerance: 90% or more. Needs work: under 90%. "
                    "Too little data: weight under 50.",
                ),
                "Searches that belong elsewhere": Column(
                    "The pages those searches were assigned to, with their weight.", _OWNER.how
                ),
            },
            needs=("semrush",),
            empty="No ranking search could be matched to a theme.",
        ),
        "Search detail": Sheet(
            "Every search behind the plan: where it lands and where it should land.",
            "Use it to check a recommendation before changing a page.",
            ("semrush", "gsc", "scrape"),
            {
                "Search": Column("What people type in Google.", source=("semrush", "gsc")),
                "Lands on": Column("The page Google shows.", source=("semrush", "gsc")),
                "Weight": _WEIGHT,
                "Clicks": Column("Real clicks from Google.", source=("gsc",)),
                "Position": _POSITION,
                "Funnel": Column(
                    "TOFU (learning), MOFU (comparing) or BOFU (ready to buy).",
                    "From the words of the search. A short general term counts as MOFU.",
                ),
                "Topic": Column(
                    "The theme the search matches.",
                    "At least half of its words must be in the theme's words. Empty: no theme "
                    "matched.",
                    ("scrape",),
                ),
                "Should land on": _OWNER,
                "Status": Column(
                    "Aligned, also aligned, misaligned, unplaced or no page.",
                    "Unplaced: no theme matched. No page: the theme has no page that can own it.",
                ),
                "Why": _WHY,
            },
            needs=("semrush",),
            empty="No search in Google's top 20 was found.",
        ),
        "Pages": Sheet(
            "Every scraped page and every ranking page, with searches, links and problems.",
            "The full list to filter and sort when choosing which pages to work on.",
            ("scrape", "semrush", "gsc"),
            {
                "Keywords": Column(
                    "How many searches the page ranks for.",
                    "Only those in the Semrush list, which can be cut short (see Notes).",
                    ("semrush",),
                ),
                "Estimated visits": Column(
                    "Expected visits a month from Google. Not a measurement.",
                    "Monthly searches times the usual click rate of the position.",
                    ("semrush",),
                ),
                "Average position": Column("Average place over its searches.", source=("semrush",)),
                "Best position": _BEST,
                "Top keyword": _TOP,
                "Commercial volume": Column(
                    "Monthly searches by people comparing or buying.",
                    "Semrush volume of the searches whose words show buying intent.",
                    ("semrush",),
                ),
                "Links from page text": Column(
                    "Scraped pages that link to it in their text.", source=("scrape",)
                ),
                "Links from menus only": Column(
                    "Scraped pages that link to it only from menus, header or footer.",
                    source=("scrape",),
                ),
                "PageRank": _PAGERANK,
                "Words": Column("Words in the page's main text.", source=("scrape",)),
                "Flags": _FLAGS,
                "GSC clicks": Column("Real clicks from Google.", source=("gsc",)),
                "GSC impressions": Column("Times Google showed the page.", source=("gsc",)),
                "GSC CTR": Column("Clicks divided by impressions.", source=("gsc",)),
                "GSC position": Column("Average place in Google.", source=("gsc",)),
            },
        ),
        "Cannibalisation": Sheet(
            "Searches for which two or more pages of the site compete.",
            "Competing pages hold each other back. Choose one page per search.",
            ("semrush", "gsc"),
            {
                "Keyword": Column("The search.", source=("semrush", "gsc")),
                "Intent": Column("What the searcher wants.", "From the words of the search."),
                "Pages": Column("The competing pages.", source=("semrush", "gsc")),
                "Positions": Column("Their places in Google.", source=("semrush",)),
                "Found by": Column(
                    "How it was found.",
                    "Several ranking pages, a ranking page that changed since the last pull, or "
                    "pages sharing a search's impressions.",
                ),
            },
            empty="No search has two or more competing pages in the data.",
        ),
        "Stuck pages": Sheet(
            "Pages at places 4 to 20 that also have problems on the page.",
            "The cheapest gains: fix the page that nearly ranks.",
            ("semrush", "scrape"),
            {"Best position": _BEST, "Top keyword": _TOP, "Flags": _FLAGS},
            needs=("semrush",),
            empty="No page at places 4 to 20 has an on-page problem.",
        ),
        "Link suggestions": Sheet(
            "Links to add from strong pages to pages that nearly rank.",
            "Passes strength to pages at places 4 to 20 without new content.",
            ("scrape", "semrush"),
            {
                "Link from": Column("The stronger page to edit.", source=("scrape",)),
                "Its PageRank": _PAGERANK,
                "Link to": Column("The page that nearly ranks.", source=("semrush",)),
                "Anchor text": Column("Text for the link.", "The target's search.", ("semrush",)),
                "Position": Column("The target's place in Google.", source=("semrush",)),
                "Why": _WHY,
            },
            needs=("semrush",),
            empty="No stronger page of the same theme is missing a link.",
        ),
        "CTR opportunities": Sheet(
            "Pages and searches on Google's first page that get fewer clicks than usual.",
            "A better title and description can win clicks without a higher place.",
            ("gsc",),
            {
                "Page or query": Column("The page or the search.", source=("gsc",)),
                "Kind": Column("Page or query.", source=("gsc",)),
                "Impressions": Column("Times Google showed it.", source=("gsc",)),
                "Clicks": Column("Real clicks.", source=("gsc",)),
                "CTR": Column("Clicks divided by impressions.", source=("gsc",)),
                "Usual CTR": Column(
                    "The click rate this place usually gets.",
                    "A common industry curve: 28% for place 1, 10% for place 3, 1.8% for place 10.",
                ),
                "Position": Column("Average place in Google.", source=("gsc",)),
                "Extra clicks": Column(
                    "Clicks it could gain.", "Impressions times (usual CTR minus real CTR)."
                ),
            },
            needs=("gsc",),
            empty="No first-page result with 200 or more impressions has a click rate under 60% of "
            "the usual one.",
        ),
        "Link and traffic lists": Sheet(
            "Pages with no or one link from page text, and pages that rank for nothing.",
            "Link to the useful ones; review the rest for merging or removal.",
            ("scrape", "semrush"),
            {
                "List": Column(
                    "Which list the page is on.",
                    "Links count only between scraped pages. 'Ranks for nothing' depends on the "
                    "Semrush list, which can be cut short: check before removing a page.",
                )
            },
        ),
    },
)
