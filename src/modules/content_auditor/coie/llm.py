"""One place for the model call every module's judgment pass makes.

`judge()` sends a system prompt (the loader-rendered preamble + active rules), a user brief
and a Pydantic schema; it returns the parsed object or None, with every failure mode
written as one line in `result.skipped` so a module degrades to rule-based-only.

Two providers, chosen by environment (a `.env` at the repo root is loaded automatically):

  COIE_LLM_PROVIDER = openrouter | anthropic   (default: openrouter if OPENROUTER_API_KEY is set)
  COIE_LLM_MODEL    = model id for that provider
                      openrouter default: anthropic/claude-sonnet-5.5
                      anthropic  default: claude-opus-5-5
  COIE_LLM_MODEL_M5 = per-module override (any module code)
  OPENROUTER_API_KEY / ANTHROPIC_API_KEY

OpenRouter speaks the OpenAI chat-completions format: structured output is requested with
`response_format: json_schema` and the reply is validated with the Pydantic model; an invalid
reply is sent back once with the validation error. Anthropic direct uses `messages.parse`.
Every call appends a usage record to `USAGE` (tokens, latency, outcome) for the job log.
"""
from __future__ import annotations

import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, TypeVar

from pydantic import BaseModel, Field, ValidationError

from .models import ModuleResult

from .paths import APP_DIR
ROOT = APP_DIR
# platform: no .env is read here; settings come from the platform's environment

OPENROUTER_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = {"anthropic": "claude-opus-5-5", "openrouter": "anthropic/claude-sonnet-5.5"}
T = TypeVar("T", bound=BaseModel)
USAGE: list[dict] = []          # one record per call; the API drains this into the job's log


class RuleVerdict(BaseModel):
    rule_id: str
    passed: bool
    reasoning: str = Field(description="One or two plain sentences a content editor can act on.")
    evidence: Optional[str] = Field(default=None, description="Exact quote from the page the verdict rests on.")


@dataclass
class LLMConfig:
    provider: str
    model: str
    key_present: bool
    per_module: dict[str, str]

    def model_for(self, module: Optional[str]) -> str:
        return self.per_module.get(module or "", self.model)


def enabled() -> bool:
    """The master switch. In the platform it is always off: no model is called and every
    rule-based check still runs (client data may not go to a model until the data policy
    allows it). The original read a database setting and COIE_LLM_ENABLED."""
    return False


def set_enabled(value: bool) -> None:
    from . import db
    db.set_setting("llm_enabled", bool(value))


def config() -> LLMConfig:
    provider = (os.getenv("COIE_LLM_PROVIDER") or ("openrouter" if os.getenv("OPENROUTER_API_KEY") else "anthropic")).lower()
    if provider not in DEFAULT_MODEL:
        provider = "anthropic"
    model = os.getenv("COIE_LLM_MODEL") or DEFAULT_MODEL[provider]
    if provider == "openrouter":
        key = bool(os.getenv("OPENROUTER_API_KEY"))
    else:
        key = bool(os.getenv("ANTHROPIC_API_KEY") or os.getenv("ANTHROPIC_AUTH_TOKEN"))
    per_module = {k.removeprefix("COIE_LLM_MODEL_"): v for k, v in os.environ.items() if k.startswith("COIE_LLM_MODEL_") and v}
    return LLMConfig(provider=provider, model=model, key_present=key, per_module=per_module)


# ---------------------------------------------------------------- OpenRouter (OpenAI-compatible)

def _openrouter(system_prompt: str, user_content: str, output_format: type[T], model: str, max_tokens: int) -> tuple[Optional[T], dict, Optional[str]]:
    try:
        from openai import APIConnectionError, APIStatusError, AuthenticationError, OpenAI, RateLimitError
    except ImportError:
        return None, {}, "openai SDK not installed (pip install openai)"
    key = os.getenv("OPENROUTER_API_KEY")
    if not key:
        return None, {}, "no OpenRouter key (set OPENROUTER_API_KEY in .env)"
    client = OpenAI(base_url=os.getenv("OPENROUTER_BASE_URL", OPENROUTER_URL), api_key=key,
                    default_headers={"HTTP-Referer": "https://rankuno.com/coie", "X-Title": "COIE content auditor"},
                    timeout=float(os.getenv("COIE_LLM_TIMEOUT", "180")), max_retries=2)
    schema = output_format.model_json_schema()
    messages: list[dict] = [
        # cache_control is honoured for Anthropic models behind OpenRouter and ignored elsewhere
        {"role": "system", "content": [{"type": "text", "text": system_prompt, "cache_control": {"type": "ephemeral"}}]},
        {"role": "user", "content": user_content},
    ]
    usage: dict = {}
    last_err = None
    for attempt in range(2):
        try:
            resp = client.chat.completions.create(
                model=model, messages=messages, max_tokens=max_tokens, temperature=0.2,
                response_format={"type": "json_schema", "json_schema": {"name": output_format.__name__, "schema": schema}},
            )
        except AuthenticationError:
            return None, usage, "OpenRouter rejected the key (401)"
        except RateLimitError:
            return None, usage, "OpenRouter rate limit (429); try again shortly"
        except APIStatusError as e:
            return None, usage, f"OpenRouter error {e.status_code}: {getattr(e, 'message', e)}"
        except APIConnectionError:
            return None, usage, "could not reach OpenRouter"
        if resp.usage:
            usage = {"input_tokens": (usage.get("input_tokens", 0) + (resp.usage.prompt_tokens or 0)),
                     "output_tokens": (usage.get("output_tokens", 0) + (resp.usage.completion_tokens or 0))}
        choice = resp.choices[0] if resp.choices else None
        if choice is None:
            return None, usage, "empty response from OpenRouter"
        if choice.finish_reason == "length":
            return None, usage, "output truncated at max_tokens"
        if choice.finish_reason == "content_filter":
            return None, usage, "model declined the request"
        content = choice.message.content or ""
        try:
            return output_format.model_validate_json(content), usage, None
        except (ValidationError, ValueError) as e:
            last_err = str(e)[:400]
            messages += [{"role": "assistant", "content": content},
                         {"role": "user", "content": f"That reply was not valid for the schema: {last_err}\nReply again with JSON only, matching the schema exactly."}]
    return None, usage, f"model reply did not match the schema after a retry: {last_err}"


# ---------------------------------------------------------------- Anthropic direct

def _anthropic(system_prompt: str, user_content: str, output_format: type[T], model: str, max_tokens: int, effort: str) -> tuple[Optional[T], dict, Optional[str]]:
    try:
        import anthropic
    except ImportError:
        return None, {}, "anthropic SDK not installed"
    try:
        client = anthropic.Anthropic()
        response = client.messages.parse(
            model=model, max_tokens=max_tokens, output_config={"effort": effort},
            system=[{"type": "text", "text": system_prompt, "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": user_content}], output_format=output_format)
    except anthropic.AuthenticationError:
        return None, {}, "no valid Anthropic credentials (set ANTHROPIC_API_KEY or run `ant auth login`)"
    except anthropic.RateLimitError as e:
        return None, {}, f"rate limited (retry-after {e.response.headers.get('retry-after', '?')}s)"
    except anthropic.APIStatusError as e:
        return None, {}, f"API error {e.status_code}: {e.message}"
    except anthropic.APIConnectionError:
        return None, {}, "could not reach the API"
    except anthropic.AnthropicError as e:
        return None, {}, str(e)
    except TypeError as e:          # anthropic 1.x raises a bare TypeError when no credential resolves
        if "authentication" not in str(e).lower():
            raise
        return None, {}, "no Anthropic credentials found (set ANTHROPIC_API_KEY or run `ant auth login`)"
    usage = {"input_tokens": response.usage.input_tokens, "output_tokens": response.usage.output_tokens,
             "cached_tokens": getattr(response.usage, "cache_read_input_tokens", 0) or 0}
    if response.stop_reason == "refusal":
        detail = response.stop_details.explanation if response.stop_details else ""
        return None, usage, f"model declined the request. {detail}".strip()
    if response.stop_reason == "max_tokens":
        return None, usage, "output truncated at max_tokens"
    return response.parsed_output, usage, None


# ---------------------------------------------------------------- entry point

def judge(system_prompt: str, user_content: str, output_format: type[T], result: ModuleResult,
          module: Optional[str] = None, effort: str = "high", max_tokens: int = 16000) -> Optional[T]:
    mod = module or result.module
    if not enabled():
        result.skipped.append("llm_judgment: AI rewriting is switched off — rule-based checks only (turn it on from the dashboard header or COIE_LLM_ENABLED=1)")
        return None
    cfg = config()
    model = cfg.model_for(mod)
    t0 = time.time()
    if cfg.provider == "openrouter":
        parsed, usage, err = _openrouter(system_prompt, user_content, output_format, model, max_tokens)
    else:
        parsed, usage, err = _anthropic(system_prompt, user_content, output_format, model, max_tokens, effort)
    USAGE.append({"module": mod, "provider": cfg.provider, "model": model, "ok": err is None, "error": err,
                  "latency_ms": int((time.time() - t0) * 1000), **usage})
    if err:
        result.skipped.append(f"llm_judgment: {err}")
        return None
    result.llm_ran = True
    return parsed


def drain_usage() -> list[dict]:
    """Return and clear the call log (the API attaches it to the job that caused the calls)."""
    out, USAGE[:] = list(USAGE), []
    return out
