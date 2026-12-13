"""
Claude API calls for Saving: the statement second read (API mode), quick entry by photo / voice and the monthly
summary assistant (saving_reports). One client setup; server-side refusal fallback; usage + a cost estimate per call.
Off while ANTHROPIC_API_KEY is empty.
"""

import copy
import json

from django.conf import settings

FALLBACK_BETA = "server-side-fallback-2026-07-01"
PRICES = {"claude-sonnet-5-5": (2.0, 10.0), "claude-opus-5-5": (4.0, 20.0), "claude-haiku-5-5": (0.1, 0.5)}


class AIError(Exception):
    """The call returned nothing usable (refusal, truncated output, bad JSON)."""


class AIRefused(AIError):
    pass


def enabled() -> bool:
    return bool(settings.ANTHROPIC_API_KEY)


def strict(schema: dict) -> dict:
    """Structured outputs need `additionalProperties: false` on every object."""
    schema = copy.deepcopy(schema)

    def walk(node):
        if isinstance(node, dict):
            if node.get("type") == "object":
                node.setdefault("additionalProperties", False)
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(schema)
    return schema


def cost_usd(model: str, input_tokens: int, output_tokens: int, cache_read: int = 0, cache_write: int = 0):
    base = next((p for name, p in PRICES.items() if model.startswith(name)), None)
    if base is None:
        return None
    price_in, price_out = base
    total = (input_tokens * price_in + cache_write * price_in * 1.25 + cache_read * price_in * 0.1
             + output_tokens * price_out) / 1_000_000
    return round(total, 6)


def call(*, system: str, messages: list[dict], model: str, effort: str, max_tokens: int = 4000,
         schema: dict | None = None, timeout: float = 120.0):
    """
    One Messages API request. Returns (text, usage) or, with `schema`, (parsed JSON, usage).
    Raises AIRefused on a policy decline, AIError on a truncated / unparsable answer, anthropic errors as they come.
    """
    import anthropic  # imported here: the web app must start even before the package is installed

    client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY, timeout=timeout, max_retries=2)
    output_config = {"effort": effort}
    if schema is not None:
        output_config["format"] = {"type": "json_schema", "schema": strict(schema)}
    response = client.beta.messages.create(
        model=model,
        max_tokens=max_tokens,
        system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
        messages=messages,
        output_config=output_config,
        betas=[FALLBACK_BETA],
        fallbacks="default",  # a policy decline is retried on the server's default fallback model
    )
    u = response.usage
    usage = {
        "model": response.model, "input_tokens": u.input_tokens or 0, "output_tokens": u.output_tokens or 0,
        "cost_usd": cost_usd(response.model, u.input_tokens or 0, u.output_tokens or 0,
                             getattr(u, "cache_read_input_tokens", 0) or 0,
                             getattr(u, "cache_creation_input_tokens", 0) or 0),
    }
    if response.stop_reason == "refusal":
        raise AIRefused("refusal")
    text = "".join(block.text for block in response.content if block.type == "text")
    if schema is None:
        return text, usage
    if response.stop_reason == "max_tokens":
        raise AIError("Cevap yarıda kesildi")
    try:
        return json.loads(text), usage
    except ValueError as exc:
        raise AIError("Cevap okunamadı") from exc
