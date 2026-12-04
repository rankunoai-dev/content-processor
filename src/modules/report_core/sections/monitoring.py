"""Monitoring: what changed on each website since the last check."""

from __future__ import annotations

from typing import Final

from src.modules.report_core.rules import Column, Section, Sheet, Source

_S: Final[tuple[Source, ...]] = ("scrape",)
_R: Final[tuple[Source, ...]] = ("semrush",)
_A: Final[tuple[Source, ...]] = ("ahrefs",)
_PILLAR = Column("Yes when it is a theme's main page.", source=_S)
_WORDS = Column("Words added (or removed, below 0).", source=_S)
_HEADINGS = Column("New headings.", source=_S)
_TERMS = Column("New words in the headings.", source=_S)
_DRIFT = Column("Share of sections or pages that changed; 1 is all.", source=_S)
_SCHEMA = Column("New structured data.", source=_S)
_CTA = Column("New calls to action.", source=_S)
_FIRST = "Nothing changed, or there is only one scrape to read."

SECTION: Final = Section(
    "Monitoring: what changed since the last check",
    {
        "Alerts": Sheet(
            "What needs attention, most serious first.",
            "Start here after each check.",
            ("scrape", "semrush", "ahrefs", "ga4"),
            {
                "Severity": Column("High, medium, low or info.", "Set by the kind of change."),
                "Alert": Column("What happened."),
                "Detail": Column("The facts behind it."),
                "Pages": Column("Up to 10 of the pages.", source=_S),
            },
            empty="Nothing needs attention.",
        ),
        "Websites": Sheet(
            "How much each website changed.",
            "Shows which competitor is active.",
            _S,
            {
                "Compared": Column("The two scrapes compared."),
                "New pages": Column("Pages added.", source=_S),
                "Removed pages": Column("Pages gone.", source=_S),
                "Changed pages": Column("Pages edited.", source=_S),
                "Unchanged pages": Column("Pages not edited.", source=_S),
                "Template changes": Column("Menu, footer or shared lines changed.", source=_S),
                "Drift": _DRIFT,
                "Meaning model": Column("The model that compared meanings. Empty: none was used."),
            },
        ),
        "Changed pages": Sheet(
            "Every edited page and what changed.",
            "Check client pages for unwanted edits, and competitor pages for ideas.",
            _S,
            {
                "Pillar": _PILLAR,
                "Drift": _DRIFT,
                "Meaning (old vs new)": Column(
                    "How alike the two versions are, 0 to 1.",
                    "Below 0.85 the page covers a different topic now.",
                    _S,
                ),
                "Sections added": Column("New sections.", source=_S),
                "Sections removed": Column("Sections gone.", source=_S),
                "Words before": Column("Words in the older scrape.", source=_S),
                "Words after": Column("Words in the newer scrape.", source=_S),
                "Words added": _WORDS,
                "Headings added": _HEADINGS,
                "Headings removed": Column("Headings gone.", source=_S),
                "New heading terms": _TERMS,
                "Dropped heading terms": Column("Words gone from the headings.", source=_S),
                "Blocks added": Column("New tables, FAQs, forms or prices.", source=_S),
                "Blocks removed": Column("Tables, FAQs, forms or prices gone.", source=_S),
                "Head changes": Column("Title, description or H1 before and after.", source=_S),
                "Prices": Column("Amounts before and after.", source=_S),
                "SEO regressions": Column("Changes that can cost rankings.", source=_S),
                "Schema added": _SCHEMA,
                "Calls to action added": _CTA,
                "Added text (start)": Column("The start of the new text.", source=_S),
            },
            empty=_FIRST,
        ),
        "New and removed pages": Sheet(
            "Pages added to or gone from each website.",
            "Redirect client pages that went; study what competitors add.",
            _S,
            {"Change": Column("New or removed.", "Compares the last two scrapes.", _S)},
            empty=_FIRST,
        ),
        "Theme drift": Sheet(
            "Subjects that gained or lost pages.",
            "Shows a competitor building a subject early.",
            _S,
            {
                "Status": Column("How the subject changed.", source=_S),
                "Ownership before": Column("Who led it before.", source=_S),
                "Ownership after": Column("Who leads it now.", source=_S),
                "New pages": Column("Pages added per website.", source=_S),
                "Removed pages": Column("Pages gone per website.", source=_S),
                "Pages before": Column("Pages per website before.", source=_S),
                "Pages after": Column("Pages per website now.", source=_S),
            },
            empty="No theme changed.",
        ),
        "Competitor moves": Sheet(
            "Competitor pages that changed enough to matter.",
            "Biggest growth first: decide whether to answer it.",
            _S,
            {
                "Competitor": Column("The competitor.", source=("person",)),
                "What they did": Column(
                    "The change.",
                    "500 or more new words, a new title or H1, new heading words, new blocks or a "
                    "price.",
                    _S,
                ),
                "Words added": _WORDS,
                "New heading terms": _TERMS,
                "Headings added": _HEADINGS,
            },
            empty="No competitor page changed enough, or no competitor has two scrapes.",
        ),
        "Price changes": Sheet(
            "Prices, rates and fees that changed.",
            "Keeps the client's comparisons correct.",
            _S,
            {
                "Before": Column("The old amount.", source=_S),
                "After": Column("The new amount.", source=_S),
                "Context": Column("The text around it.", source=_S),
            },
            empty="No amount changed.",
        ),
        "Template changes": Sheet(
            "Lines that changed on many pages at once.",
            "One change to a menu or footer affects the whole site.",
            _S,
            {
                "Line": Column("The text.", source=_S),
                "Added on pages": Column("Pages that gained it.", source=_S),
                "Removed on pages": Column("Pages that lost it.", source=_S),
            },
            empty="No shared line changed.",
        ),
        "SEO changes": Sheet(
            "Changes to what search engines read.",
            "Fix a new noindex or a moved canonical at once.",
            _S,
            {
                "Pillar": _PILLAR,
                "Noindex": Column("Noindex added or removed.", source=_S),
                "Canonical moved": Column("The canonical names another page now.", source=_S),
                "Schema removed": Column("Structured data gone.", source=_S),
                "Schema broken": Column("Structured data that cannot be read now.", source=_S),
                "Schema added": _SCHEMA,
                "Images without alt*": Column("Images with no alt text, then and now.", source=_S),
                "Calls to action added": _CTA,
                "Calls to action removed": Column("Calls to action gone.", source=_S),
            },
            empty="No page's search-engine facts changed.",
        ),
        "Rankings": Sheet(
            "Places the client lost and competitors won.",
            "Work on the losses with the most searches first.",
            _R,
            {
                "Keyword": Column("The search.", source=_R),
                "Before": Column("Place in the earlier pull.", source=_R),
                "After": Column("Place now; 'out' is not in the list.", source=_R),
                "Uncertain": Column("The list was cut, so it may still rank.", source=_R),
                "Intent": Column("What the searcher wants."),
                "Client position": Column("The client's place.", source=_R),
                "URL before": Column("The page that ranked.", source=_R),
                "URL after": Column("The page that ranks now.", source=_R),
                "Page change seen in the same weeks": Column(
                    "An edit at the same time. A lead, not proof.", source=_S
                ),
            },
            empty="No place changed enough, or there are not two Semrush pulls to compare.",
        ),
        "Links": Sheet(
            "Link strength and linking websites, before and after.",
            "Try to win back the strongest lost links.",
            _A,
            {
                "DR before": Column("Domain Rating before.", source=_A),
                "DR after": Column("Domain Rating now.", source=_A),
                "Referring domains before": Column("Linking websites before.", source=_A),
                "Referring domains after": Column("Linking websites now.", source=_A),
                "Lost": Column("Linking websites lost.", source=_A),
                "Strongest lost": Column("The strongest of them.", source=_A),
                "Lost domains": Column("Up to 60 of them.", source=_A),
            },
            empty="There are not two Ahrefs pulls to compare.",
        ),
        "Data compared": Sheet(
            "Which data this check compared.",
            "Read it when a sheet is empty.",
            ("engine",),
            {
                "Source": Column("The kind of data."),
                "Compared": Column("The two sets compared."),
            },
        ),
    },
)
