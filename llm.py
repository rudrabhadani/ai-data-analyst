"""Thin wrapper around the Claude API that returns schema-validated JSON."""
import json
import os

import anthropic

MODEL = os.environ.get("CLAUDE_MODEL", "claude-opus-5-5")


class LLMError(Exception):
    pass


def available() -> bool:
    """True when an API key is configured; otherwise the app runs in demo mode."""
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


def ask_json(system: str, content, schema: dict, effort: str = "low", max_tokens: int = 4000) -> dict:
    client = anthropic.Anthropic()
    try:
        r = client.beta.messages.create(
            model=MODEL,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": content}],
            output_config={"effort": effort, "format": {"type": "json_schema", "schema": schema}},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
    except anthropic.AuthenticationError as e:
        raise LLMError("Invalid ANTHROPIC_API_KEY") from e
    except anthropic.RateLimitError as e:
        raise LLMError("Rate limited - try again in a minute") from e
    except anthropic.APIStatusError as e:
        raise LLMError(f"API error {e.status_code}: {e.message}") from e
    except anthropic.APIConnectionError as e:
        raise LLMError("Network error - check your connection") from e
    if r.stop_reason == "refusal":
        raise LLMError("The model declined this request")
    if r.stop_reason == "max_tokens":
        raise LLMError("Response was cut off (max_tokens)")
    text = next(b.text for b in r.content if b.type == "text")
    return json.loads(text)
