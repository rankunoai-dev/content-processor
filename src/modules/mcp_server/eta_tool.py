"""`get_eta`: how long the tools Claude plans to call should take, before it calls them.

Claude Desktop's instructions ask it to start every reply that needs tools with one line
giving the ETA ("ETA: about 30 seconds (4 lookups)"). This tool gives that line from the
app's estimates book (`src.core.eta`): every tool call through the bridge is timed as kind
`tool:<name>`, an action card as the sum of the tools it uses, and any job kind of the app
(`theme_map`, `gaps` ...) directly. Writing the answer itself adds `claude:compose`.

Read-only: it reads the book and never runs a tool.
"""

from __future__ import annotations

from typing import Any, Final

from pydantic import Field, ValidationError

from src.core.eta import Eta, EtaBook, eta_label, unit_of
from src.core.schemas import StrictModel

__all__ = ["COMPOSE_KIND", "EtaArgs", "get_eta", "tool_kind"]

COMPOSE_KIND: Final = "claude:compose"
MAX_TOOLS: Final = 50


class EtaArgs(StrictModel):
    """What to estimate: planned tool calls, an action card, or one job kind."""

    tools: list[str] = Field(
        default_factory=list,
        max_length=MAX_TOOLS,
        description="The tools you plan to call, once per planned call",
    )
    card_id: str | None = Field(
        default=None, max_length=80, description="An action card's id, to estimate all its tools"
    )
    kind: str | None = Field(
        default=None, max_length=120, description="A job kind of the app, such as theme_map"
    )
    units: float = Field(default=1, ge=0, le=1_000_000, description="Units for `kind`")


def tool_kind(tool: str) -> str:
    """The estimates book's kind of one tool call."""
    return f"tool:{tool}"


def _step(name: str, eta: Eta) -> dict[str, Any]:
    return {"step": name, "seconds": round(eta.seconds), "label": eta.label, "basis": eta.basis}


def _card_tools(card_id: str) -> list[str]:
    from src.modules.analyst.library import card

    found = card(card_id)  # KeyError with the known ids
    return [
        *(s.tool for s in found.prefetch),
        *found.required_tools,
        *found.optional_tools,
    ]


def get_eta(
    book: EtaBook, arguments: dict[str, Any], known: set[str]
) -> tuple[dict[str, Any], bool]:
    """(answer, is_error) of the `get_eta` tool; `known` is every tool name of the catalog."""
    try:
        args = EtaArgs.model_validate(arguments)
    except ValidationError as exc:
        return {"error": f"invalid input: {exc.errors()[0].get('msg', 'not understood')}"}, True
    steps: list[dict[str, Any]] = []
    total = 0.0
    lookups = 0
    if args.kind:
        eta = book.estimate(args.kind, args.units)
        steps.append({**_step(args.kind, eta), "units": args.units, "unit": unit_of(args.kind)})
        total += eta.seconds
    planned = list(args.tools)
    unknown = sorted({t for t in planned if t not in known})
    if unknown:
        return {"error": f"unknown tool(s): {', '.join(unknown)}"}, True
    if args.card_id:
        try:
            planned += [t for t in _card_tools(args.card_id) if t in known]
        except KeyError as exc:
            return {"error": str(exc.args[0]) if exc.args else "unknown card"}, True
    for tool in planned:
        eta = book.estimate(tool_kind(tool))
        steps.append(_step(tool, eta))
        total += eta.seconds
        lookups += 1
    if not steps:
        return {"error": "give the tools you plan to call, a card_id or a kind"}, True
    if lookups:
        compose = book.estimate(COMPOSE_KIND)
        steps.append(_step("writing the answer", compose))
        total += compose.seconds
    label = eta_label(total)
    detail = f" ({lookups} lookup{'s' if lookups != 1 else ''})" if lookups else ""
    return {
        "seconds": round(total),
        "label": label,
        "line": f"ETA: {label}{detail}",
        "steps": steps,
        "basis": "measured"
        if all(s["basis"] == "measured" for s in steps)
        else "default"
        if all(s["basis"] == "default" for s in steps)
        else "mixed",
    }, False
