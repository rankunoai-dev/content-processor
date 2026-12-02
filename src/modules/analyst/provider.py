"""Where the analyst's Claude calls go: Anthropic directly, or Claude models through OpenRouter.

`CP_CLAUDE_PROVIDER` chooses: `anthropic`, `openrouter`, or `auto` (the default). `auto` uses
Anthropic when `ANTHROPIC_API_KEY` is set (or no OpenRouter key is), otherwise OpenRouter.

OpenRouter accepts Anthropic's Messages format at `CP_OPENROUTER_BASE_URL`, with the key sent
as a bearer token. Its model names are `anthropic/claude-opus-5.5` where Anthropic's are
`claude-opus-5-5`; the price table maps them back, so caps and the spend log are unchanged.
It refuses the server-side refusal-fallback beta, so that is left off there.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Any

__all__ = ["ClaudeRoute", "anthropic_model_name", "claude_route", "openrouter_model_name"]

_VERSION = re.compile(r"-(\d+)-(\d+)$")


def openrouter_model_name(model: str) -> str:
    """`claude-opus-5-5` -> `anthropic/claude-opus-5.5` (an OpenRouter name is kept)."""
    if "/" in model:
        return model
    return "anthropic/" + _VERSION.sub(r"-\1.\2", model)


def anthropic_model_name(model: str) -> str:
    """`anthropic/claude-opus-5.5` -> `claude-opus-5-5` (an Anthropic name is kept)."""
    name = model.split("/", 1)[1] if model.startswith("anthropic/") else model
    return re.sub(r"-(\d+)\.(\d+)$", r"-\1-\2", name)


@dataclass(frozen=True)
class ClaudeRoute:
    """The provider chosen, the model name it expects and whether fallbacks may be asked for."""

    provider: str
    model: str
    fallbacks: bool
    base_url: str | None = None


def _secret(value: Any) -> str | None:
    if value is None:
        return None
    raw = value.get_secret_value() if hasattr(value, "get_secret_value") else str(value)
    return raw or None


def claude_route(model: str, fallbacks: bool, settings: Any = None) -> ClaudeRoute:
    """Decide the provider from the settings (never reads or returns a key's value here)."""
    if settings is None:
        from src.core.config import get_settings

        settings = get_settings()
    choice = str(getattr(settings, "cp_claude_provider", "auto") or "auto").lower()
    has_anthropic = bool(
        _secret(getattr(settings, "anthropic_api_key", None)) or os.getenv("ANTHROPIC_API_KEY")
    )
    has_openrouter = bool(_secret(getattr(settings, "openrouter_api_key", None)))
    if choice == "openrouter" or (choice == "auto" and has_openrouter and not has_anthropic):
        return ClaudeRoute(
            provider="openrouter",
            model=openrouter_model_name(model),
            fallbacks=False,
            base_url=str(getattr(settings, "cp_openrouter_base_url", "https://openrouter.ai/api")),
        )
    return ClaudeRoute(provider="anthropic", model=anthropic_model_name(model), fallbacks=fallbacks)


def make_client(route: ClaudeRoute, settings: Any = None) -> Any:
    """An Anthropic SDK client for the route."""
    import anthropic

    if route.provider != "openrouter":
        key = _secret(getattr(settings, "anthropic_api_key", None)) if settings else None
        if key:
            return anthropic.Anthropic(api_key=key, max_retries=4)
        return anthropic.Anthropic(max_retries=4)
    if settings is None:
        from src.core.config import get_settings

        settings = get_settings()
    key = _secret(getattr(settings, "openrouter_api_key", None))
    if not key:
        raise ValueError("OpenRouter is chosen but OPENROUTER_API_KEY is not set")
    return anthropic.Anthropic(base_url=route.base_url, auth_token=key, api_key=None, max_retries=4)
