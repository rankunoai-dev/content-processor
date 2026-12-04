"""Why the first pages are worth making: the buyer, the value and what the page must cover."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Final

from src.modules.topical_map.claude import ClaudeError, JsonClaude
from src.modules.topical_map.models import PlannedPage, TopicalMap
from src.modules.topical_map.organise import DATA_RULE

__all__ = ["explain_pages"]

BATCH: Final = 20
_SCHEMA: Final[dict[str, Any]] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["pages"],
    "properties": {
        "pages": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["n", "h1", "buyer", "value", "focus"],
                "properties": {
                    "n": {"type": "integer"},
                    "h1": {"type": "string"},
                    "buyer": {"type": "string"},
                    "value": {"type": "string"},
                    "focus": {"type": "array", "items": {"type": "string"}},
                },
            },
        }
    },
}


def explain_pages(
    pages: Sequence[PlannedPage],
    business: str,
    claude: JsonClaude | None,
    model: str,
    last: TopicalMap | None,
    notes: list[str],
) -> None:
    """Fill heading, buyer, value and content focus of the "Do first" pages."""
    known = {(p.theme, p.name): p for p in last.pages if p.buyer} if last is not None else {}
    todo: list[PlannedPage] = []
    for p in pages:
        old = known.get((p.theme, p.name))
        if old is not None:
            p.h1, p.buyer, p.value, p.focus = old.h1, old.buyer, old.value, old.focus
        elif p.phase == "Do first":
            todo.append(p)
    if claude is None:
        return
    for start in range(0, len(todo), BATCH):
        batch = todo[start : start + BATCH]
        rows = "\n".join(
            f"{i}. {p.name} ({p.page_type}, {p.theme}). Searches: "
            + ", ".join([p.primary_keyword, *p.also_targets[:8]])
            for i, p in enumerate(batch)
        )
        try:
            data = claude.ask(
                model,
                f"You brief writers of website pages. {DATA_RULE}\n\n"
                f"<business>\n{business}\n</business>",
                f"<pages>\n{rows}\n</pages>\n\nFor every page (n) give: h1, the page's heading, "
                "with the main search in it; buyer, the job title and what they are trying to "
                "decide (under 15 words); value, why this visitor matters to the company (under "
                "20 words); focus, 2 to 4 things the page must do, each starting with a verb and "
                "under 14 words. Use only facts given here: no statistics or customer names.",
                _SCHEMA,
                effort="low",
                max_tokens=8000,
            )
        except ClaudeError as exc:
            notes.append(f"The reasons for {len(batch)} first pages were not written: {exc}")
            return
        for item in data["pages"]:
            if 0 <= int(item["n"]) < len(batch):
                p = batch[int(item["n"])]
                p.h1 = str(item["h1"])[:160] or p.name
                p.buyer, p.value = str(item["buyer"])[:200], str(item["value"])[:240]
                p.focus = [str(f)[:160] for f in item["focus"][:4]]
