"""Every report's definitions. A new report adds a file here and a line in `SECTIONS`."""

from __future__ import annotations

from typing import Final

from src.modules.report_core.rules import Section
from src.modules.report_core.sections import (
    analytics,
    backlinks,
    gaps,
    monitoring,
    pages,
    research,
    themes,
)
from src.modules.report_core.sections.common import COMMON

__all__ = ["COMMON", "SECTIONS"]

SECTIONS: Final[dict[str, Section]] = {
    "pages": pages.SECTION,
    "research": research.SECTION,
    "themes": themes.SECTION,
    "gaps": gaps.SECTION,
    "backlinks": backlinks.SECTION,
    "analytics": analytics.SECTION,
    "monitoring": monitoring.SECTION,
}
"""By report key (the same key as the Reports tab)."""
