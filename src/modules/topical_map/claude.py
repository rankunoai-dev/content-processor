"""One-shot Claude calls that answer in a fixed JSON shape, inside the app's Claude caps.

Same switches, caps, spend log and provider (Anthropic or OpenRouter) as the action cards.
Every call is refused before it is sent when its worst case would cross a cap.
"""

from __future__ import annotations

import json
import threading
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any, Final

from src.modules.analyst.policy import Budget, SpendEntry, SpendLog, cost_of

__all__ = ["ClaudeError", "JsonClaude"]

_CHARS_PER_TOKEN: Final = 3.0
CARD: Final = "topical-map"
MIN_ANSWER: Final = 4000
"""Tokens an answer needs at least: a smaller allowance would cut it short."""


class ClaudeError(RuntimeError):
    """Claude is off, over a cap, failed, declined or answered in the wrong shape."""


class JsonClaude:
    """Structured answers from one or more Claude models under one run's budget."""

    def __init__(
        self,
        budget: Budget,
        spend: SpendLog,
        run_id: str,
        *,
        settings: Any = None,
        client_for: Callable[[Any], Any] | None = None,
    ) -> None:
        """Bind to a budget; `client_for` replaces the SDK client in tests."""
        self.budget = budget
        self.spend = spend
        self.run_id = run_id
        self.settings = settings
        self._client_for = client_for
        self._client: Any = None
        self._lock = threading.Condition()
        self._held = 0.0
        self.calls = 0

    def _reserve(self, model: str, characters: int, wanted: int) -> tuple[int, float]:
        """(output limit, dollars held) so calls running side by side cannot cross a cap."""
        from src.modules.analyst.policy import price_for

        tokens = int(characters / _CHARS_PER_TOKEN) + 500
        price = price_for(model)
        worst_in = tokens * max(price.input, price.cache_write) / 1_000_000
        with self._lock:
            while True:
                refusal = self.budget.refusal()
                if refusal:
                    raise ClaudeError(refusal)
                room = self.budget.left - self._held - worst_in
                limit = min(wanted, int(room * 1_000_000 / price.output)) if room > 0 else 0
                if limit >= min(wanted, MIN_ANSWER) or self._held < 1e-9:
                    break
                self._lock.wait()  # a running call gives back most of what it holds
            if limit < min(wanted, MIN_ANSWER):
                raise ClaudeError(
                    f"the Claude budget left (${self.budget.left:.2f}) cannot pay for this step"
                )
            held = worst_in + limit * price.output / 1_000_000
            self._held += held
        return limit, held

    def ask(
        self,
        model: str,
        system: str,
        prompt: str,
        schema: dict[str, Any],
        *,
        effort: str = "low",
        max_tokens: int = 16_000,
    ) -> dict[str, Any]:
        """One question, answered as JSON in `schema`'s shape; raises `ClaudeError`."""
        import anthropic

        from src.modules.analyst.provider import claude_route, make_client

        route = claude_route(model, fallbacks=True, settings=self.settings)
        limit, held = self._reserve(route.model, len(system) + len(prompt), max_tokens)
        try:
            with self._lock:
                if self._client is None:
                    self._client = (
                        self._client_for(route)
                        if self._client_for
                        else make_client(route, self.settings)
                    )
            params: dict[str, Any] = {
                "model": route.model,
                "max_tokens": limit,
                "system": system,
                "messages": [{"role": "user", "content": prompt}],
                "thinking": {"type": "adaptive"},
                "output_config": {
                    "effort": effort,
                    "format": {"type": "json_schema", "schema": schema},
                },
            }
            # Haiku has no server-side refusal fallback; OpenRouter refuses the parameter
            if route.fallbacks and "haiku" not in route.model:
                params["betas"] = ["server-side-fallback-2026-07-01"]
                params["fallbacks"] = "default"
            try:
                with self._client.beta.messages.stream(**params) as stream:
                    response = stream.get_final_message()
            except anthropic.RateLimitError as exc:
                raise ClaudeError("Claude's rate limit was reached") from exc
            except anthropic.APIStatusError as exc:
                raise ClaudeError(
                    f"Claude API error {exc.status_code}: {exc.message[:200]}"
                ) from exc
            except anthropic.APIConnectionError as exc:
                raise ClaudeError("could not reach Claude (network)") from exc
            self._charge(response, route.model)
        finally:
            with self._lock:
                self._held = max(0.0, self._held - held)
                self._lock.notify_all()
        if response.stop_reason == "refusal":
            raise ClaudeError("Claude declined this request")
        if response.stop_reason == "max_tokens":
            raise ClaudeError("Claude's answer was cut short")
        text = "".join(b.text for b in response.content if getattr(b, "type", "") == "text")
        try:
            data = json.loads(text[text.index("{") : text.rindex("}") + 1])
        except ValueError as exc:
            raise ClaudeError("Claude's answer was not in the expected shape") from exc
        if not isinstance(data, dict):  # pragma: no cover - the slice starts at "{"
            raise ClaudeError("Claude's answer was not in the expected shape")
        return data

    def _charge(self, response: Any, model: str) -> None:
        usage = response.usage
        cost = cost_of(
            str(response.model or model),
            input_tokens=int(usage.input_tokens or 0),
            output_tokens=int(usage.output_tokens or 0),
            cache_read_input_tokens=int(getattr(usage, "cache_read_input_tokens", 0) or 0),
            cache_creation_input_tokens=int(getattr(usage, "cache_creation_input_tokens", 0) or 0),
        )
        with self._lock:
            self.budget.add(cost.usd)
            self.calls += 1
            self.spend.charge(
                SpendEntry(
                    at=datetime.now(UTC),
                    run_id=self.run_id,
                    card_id=CARD,
                    model=cost.model,
                    usd=cost.usd,
                    input_tokens=cost.input_tokens,
                    output_tokens=cost.output_tokens,
                    cache_read_input_tokens=cost.cache_read_input_tokens,
                    cache_creation_input_tokens=cost.cache_creation_input_tokens,
                )
            )
