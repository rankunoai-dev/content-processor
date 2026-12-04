"""Columns that mean the same on every sheet."""

from __future__ import annotations

from typing import Final

from src.modules.report_core.rules import Column

COMMON: Final[dict[str, Column]] = {
    "URL": Column("The page's address.", source=("scrape",)),
    "Page URLs": Column(
        "The addresses of the pages the row counts.",
        "A long list shows the first 25 and names the sheet that has every address.",
        ("scrape",),
    ),
    "Title": Column("The page's title tag.", source=("scrape",)),
    "Website": Column("The website the row is about.", source=("person",)),
    "Role": Column("Client or competitor, as set in the project.", source=("person",)),
    "Note": Column("Anything to know about this row, such as a list that was cut short."),
    "Theme": Column(
        "The subject the page or search belongs to.",
        "From the theme map: pages about the same subject are grouped by the words in their "
        "titles, headings, descriptions and opening text.",
        ("scrape",),
    ),
    "Volume": Column(
        "Average searches a month.",
        "Semrush's figure for the country database of the pull. Added up when the row covers "
        "several searches.",
        ("semrush",),
    ),
    "CPC": Column("What advertisers pay per click, in US dollars.", source=("semrush",)),
}
