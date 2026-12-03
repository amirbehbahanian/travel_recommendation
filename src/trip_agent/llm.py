"""The only module that talks to the Anthropic API.

Every failure is mapped to LLMError(kind, message) so the agent can turn it into a
typed `error` response instead of crashing.
"""

from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any, TypeVar

import anthropic
from pydantic import BaseModel

from trip_agent.config import get_settings

T = TypeVar("T", bound=BaseModel)

MAX_TOKENS = 16000
FALLBACK_BETA = "server-side-fallback-2026-07-01"
# Models that accept server-side refusal fallbacks (fallbacks="default").
MODELS_WITH_FALLBACK = {"claude-opus-5-5", "claude-opus-5", "claude-sonnet-5-5", "claude-fable-5-2", "claude-fable-5-1"}
WEB_SEARCH_TOOL = {"type": "web_search_20260209", "name": "web_search"}


class LLMError(Exception):
    def __init__(self, kind: str, message: str):
        super().__init__(message)
        self.kind = kind
        self.message = message


@dataclass
class SearchHit:
    query: str
    title: str
    url: str


@dataclass
class WebSearchResult:
    summary: str
    hits: list[SearchHit] = field(default_factory=list)


@lru_cache
def _client(api_key: str) -> anthropic.Anthropic:
    return anthropic.Anthropic(api_key=api_key)


def _common_params(model: str | None = None) -> dict[str, Any]:
    s = get_settings()
    if not s.api_key:
        raise LLMError("missing_api_key", "ANTHROPIC_API_KEY is not set. Copy .env.example to .env and add your key.")
    model = model or s.model
    params: dict[str, Any] = {"model": model, "max_tokens": MAX_TOKENS, "output_config": {"effort": s.effort}}
    if model in MODELS_WITH_FALLBACK:
        params |= {"betas": [FALLBACK_BETA], "fallbacks": "default"}
    return params


def _call(fn, **kwargs):
    """Run an SDK call and translate SDK exceptions into LLMError."""
    try:
        response = fn(**kwargs)
    except anthropic.AuthenticationError:
        raise LLMError("auth", "The Anthropic API key was rejected. Check ANTHROPIC_API_KEY.") from None
    except anthropic.PermissionDeniedError as e:
        raise LLMError("permission", f"The API key lacks access: {e.message}") from None
    except anthropic.NotFoundError as e:
        raise LLMError("model_not_found", f"Model or endpoint not found (check CLAUDE_MODEL): {e.message}") from None
    except anthropic.RateLimitError:
        raise LLMError("rate_limited", "Rate limited by the Anthropic API. Try again shortly.") from None
    except anthropic.BadRequestError as e:
        if "credit balance" in str(e.message).lower():
            raise LLMError("billing", "The Anthropic account is out of credits. Add credits under Plans & Billing.") from None
        raise LLMError("bad_request", f"The API rejected the request: {e.message}") from None
    except anthropic.APIStatusError as e:
        raise LLMError("api_error", f"Anthropic API error {e.status_code}: {e.message}") from None
    except anthropic.APIConnectionError:
        raise LLMError("network", "Could not reach the Anthropic API. Check your connection.") from None
    if response.stop_reason == "refusal":
        raise LLMError("refusal", "The model declined this request.")
    if response.stop_reason == "max_tokens":
        raise LLMError("truncated", "The model ran out of output tokens.")
    return response


def parse_structured(system: str, user: str, schema: type[T], model: str | None = None) -> T:
    """One LLM call whose reply is validated against a Pydantic schema. `model` overrides CLAUDE_MODEL."""
    params = _common_params(model)
    client = _client(get_settings().api_key)
    response = _call(
        client.beta.messages.parse,
        system=system,
        messages=[{"role": "user", "content": user}],
        output_format=schema,
        **params,
    )
    if response.parsed_output is None:
        raise LLMError("bad_output", "The model reply did not match the expected schema.")
    return response.parsed_output


def run_web_search(system: str, user: str, max_uses: int = 5, hits_per_query: int = 5) -> WebSearchResult:
    """Let Claude run up to `max_uses` web searches, then summarize. Returns the summary and top hits per query."""
    params = _common_params()
    client = _client(get_settings().api_key)
    messages: list[dict[str, Any]] = [{"role": "user", "content": user}]
    tools = [{**WEB_SEARCH_TOOL, "max_uses": max_uses}]
    content: list[Any] = []
    for _ in range(4):  # a long server-tool turn can pause; resume it a few times at most
        response = _call(client.beta.messages.create, system=system, messages=messages, tools=tools, **params)
        content.extend(response.content)
        if response.stop_reason != "pause_turn":
            break
        messages.append({"role": "assistant", "content": response.content})

    queries = {b.id: b.input.get("query", "") for b in content if b.type == "server_tool_use"}
    hits: list[SearchHit] = []
    for block in content:
        if block.type != "web_search_tool_result" or not isinstance(block.content, list):
            continue  # an error result is an object, not a list
        query = queries.get(block.tool_use_id, "")
        for item in block.content[:hits_per_query]:
            hits.append(SearchHit(query=query, title=item.title, url=item.url))
    summary = "\n".join(b.text for b in content if b.type == "text").strip()
    return WebSearchResult(summary=summary, hits=hits)
