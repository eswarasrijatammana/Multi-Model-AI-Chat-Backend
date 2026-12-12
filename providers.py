"""Providers and the provider selector. The selector REJECTS unknown names (exercise 3).
Live providers are only constructed when configuration is complete; no network call
happens at construction time. The mock provider is the default execution mode."""
from dataclasses import dataclass
from typing import Optional

from config import PROVIDER_ENV, require_config
from errors import ConfigError, ProviderError, UnknownProviderError

AVAILABLE = ("mock", "openai", "gemini")


@dataclass
class ProviderReply:
    text: str
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None


class MockProvider:
    """SIMULATED provider. Produces canned replies and can simulate failures."""
    name = "mock"
    mode = "mock"

    def __init__(self, fail_status=None, fail_times=None, raise_unexpected=False):
        self.fail_status = fail_status      # e.g. 401, 429, 503
        self.fail_times = fail_times        # None = fail every call; n = fail n times then succeed
        self.raise_unexpected = raise_unexpected
        self.calls = 0
        self._failed = 0

    def generate(self, messages, prompt):
        self.calls += 1
        if self.raise_unexpected:
            raise RuntimeError("simulated unexpected provider crash")
        if self.fail_status is not None and (self.fail_times is None or self._failed < self.fail_times):
            self._failed += 1
            raise ProviderError(f"Simulated provider failure ({self.fail_status})", status_code=self.fail_status)
        snippet = prompt if len(prompt) <= 60 else prompt[:57] + "..."
        return ProviderReply(f"[MOCK reply, not a real model] You said: '{snippet}' "
                             f"(context turns: {len(messages) // 2})")


def _wrap_sdk_error(exc):
    """Convert an SDK exception to ProviderError WITHOUT echoing its message (it can contain key fragments)."""
    status = getattr(exc, "status_code", None)
    if not isinstance(status, int):
        status = getattr(exc, "code", None)
    status = status if isinstance(status, int) else None
    return ProviderError(f"{type(exc).__name__}", status_code=status)


class OpenAIProvider:
    """LIVE provider (OpenAI Python SDK). Written from the SDK docs; not exercised in this submission."""
    name = "openai"
    mode = "live"

    def __init__(self, api_key, model):
        try:
            from openai import OpenAI
        except ImportError as exc:
            raise ConfigError("The 'openai' package is not installed. Run: pip install openai") from exc
        self._client = OpenAI(api_key=api_key)  # constructing the client makes no network call
        self.model = model

    def generate(self, messages, prompt):
        try:
            resp = self._client.chat.completions.create(
                model=self.model, messages=messages + [{"role": "user", "content": prompt}])
        except Exception as exc:  # noqa: BLE001
            raise _wrap_sdk_error(exc) from None
        usage = getattr(resp, "usage", None)
        return ProviderReply(resp.choices[0].message.content or "",
                             getattr(usage, "prompt_tokens", None), getattr(usage, "completion_tokens", None))


class GeminiProvider:
    """LIVE provider (Google Gen AI SDK). Written from the SDK docs; not exercised in this submission."""
    name = "gemini"
    mode = "live"

    def __init__(self, api_key, model):
        try:
            from google import genai
        except ImportError as exc:
            raise ConfigError("The 'google-genai' package is not installed. Run: pip install google-genai") from exc
        self._client = genai.Client(api_key=api_key)
        self.model = model

    def generate(self, messages, prompt):
        contents = [{"role": "user" if m["role"] == "user" else "model", "parts": [{"text": m["content"]}]}
                    for m in messages]
        contents.append({"role": "user", "parts": [{"text": prompt}]})
        try:
            resp = self._client.models.generate_content(model=self.model, contents=contents)
        except Exception as exc:  # noqa: BLE001
            raise _wrap_sdk_error(exc) from None
        usage = getattr(resp, "usage_metadata", None)
        return ProviderReply(resp.text or "", getattr(usage, "prompt_token_count", None),
                             getattr(usage, "candidates_token_count", None))


def normalise_name(name):
    if not isinstance(name, str) or not name.strip():
        raise UnknownProviderError(f"Provider name is empty. Available providers: {', '.join(AVAILABLE)}")
    return name.strip().lower()


def get_provider(name, env=None, mock=None):
    """Return a provider or raise. Never silently falls back to a different provider."""
    key = normalise_name(name)
    if key == "mock":
        return mock if mock is not None else MockProvider()
    if key in PROVIDER_ENV:
        api_key, model = require_config(key, env)   # clear local ConfigError, before any network call
        return OpenAIProvider(api_key, model) if key == "openai" else GeminiProvider(api_key, model)
    shown = name.strip()
    shown = shown if len(shown) <= 40 else shown[:37] + "..."
    raise UnknownProviderError(f"Unknown provider {shown!r}. Available providers: {', '.join(AVAILABLE)}")
