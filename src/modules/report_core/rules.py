"""The vocabulary of report definitions: sources, columns and sheets."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Final, Literal

__all__ = ["SOURCES", "Column", "Section", "Sheet", "Source"]

Source = Literal["scrape", "semrush", "gsc", "ga4", "ahrefs", "tracker", "engine", "person"]

SOURCES: Final[dict[str, str]] = {
    "scrape": "Website scrape (the pages this tool captured)",
    "semrush": "Semrush (API pull or imported export)",
    "gsc": "Google Search Console",
    "ga4": "Google Analytics 4",
    "ahrefs": "Ahrefs (API pull or imported export)",
    "tracker": "AI prompt tracker (imported report or our own capture)",
    "engine": "Worked out by this tool",
    "person": "Entered by a person",
}


@dataclass(frozen=True)
class Column:
    """One column: what it means, how its value is worked out and where it comes from."""

    meaning: str
    how: str = ""
    source: tuple[Source, ...] = ("engine",)


@dataclass(frozen=True)
class Sheet:
    """One sheet: what it is about, what it is for in SEO work and what it needs."""

    about: str
    use: str
    source: tuple[Source, ...]
    columns: Mapping[str, Column] = field(default_factory=dict)
    """By column name; a name ending in `*` matches every column that starts with it."""
    needs: tuple[Source, ...] = ()
    """Without these sources the sheet cannot have rows."""
    empty: str = "Nothing was found for this sheet."
    """Shown when the sheet has no rows although its sources are there."""


@dataclass(frozen=True)
class Section:
    """One report (workbook): its name and its sheets."""

    title: str
    sheets: Mapping[str, Sheet]
