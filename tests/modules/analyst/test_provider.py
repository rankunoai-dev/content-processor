"""Claude through Anthropic or OpenRouter: model names, the route chosen, prices kept."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from pydantic import SecretStr

from src.modules.analyst.policy import PRICES, price_for
from src.modules.analyst.provider import (
    anthropic_model_name,
    claude_route,
    make_client,
    openrouter_model_name,
)


def _settings(**values: object) -> SimpleNamespace:
    base: dict[str, object] = {
        "cp_claude_provider": "auto",
        "anthropic_api_key": None,
        "openrouter_api_key": None,
        "cp_openrouter_base_url": "https://openrouter.ai/api",
    }
    base.update(values)
    return SimpleNamespace(**base)


def test_model_names_map_both_ways() -> None:
    assert openrouter_model_name("claude-opus-5-5") == "anthropic/claude-opus-5.5"
    assert openrouter_model_name("claude-opus-5") == "anthropic/claude-opus-5"
    assert openrouter_model_name("anthropic/claude-sonnet-5.5") == "anthropic/claude-sonnet-5.5"
    assert anthropic_model_name("anthropic/claude-opus-5.5") == "claude-opus-5-5"
    assert anthropic_model_name("claude-haiku-5-5") == "claude-haiku-5-5"


def test_openrouter_names_keep_the_anthropic_price() -> None:
    assert price_for("anthropic/claude-opus-5.5") == PRICES["claude-opus-5-5"]
    assert price_for("anthropic/claude-sonnet-5.5") == PRICES["claude-sonnet-5-5"]


def test_auto_uses_openrouter_only_without_an_anthropic_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    route = claude_route("claude-opus-5-5", True, _settings(openrouter_api_key=SecretStr("or")))
    assert (route.provider, route.model, route.fallbacks) == (
        "openrouter",
        "anthropic/claude-opus-5.5",
        False,
    )
    both = _settings(openrouter_api_key=SecretStr("or"), anthropic_api_key=SecretStr("an"))
    route = claude_route("claude-opus-5-5", True, both)
    assert (route.provider, route.model, route.fallbacks) == ("anthropic", "claude-opus-5-5", True)
    both.cp_claude_provider = "openrouter"
    assert claude_route("claude-opus-5-5", True, both).provider == "openrouter"
    assert claude_route("claude-opus-5-5", True, _settings()).provider == "anthropic"


def test_openrouter_client_sends_the_key_as_a_bearer_token() -> None:
    settings = _settings(openrouter_api_key=SecretStr("sk-or-test"))
    route = claude_route("claude-opus-5-5", True, settings)
    client = make_client(route, settings)
    assert str(client.base_url).startswith("https://openrouter.ai/api")
    assert client.auth_token == "sk-or-test"
    assert client.api_key is None
    with pytest.raises(ValueError, match="OPENROUTER_API_KEY"):
        make_client(route, _settings())
