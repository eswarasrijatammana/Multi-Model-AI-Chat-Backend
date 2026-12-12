"""Chat service: validates the prompt, selects the provider, retries per policy and returns a
NORMALISED ChatResult. It never raises to the caller."""
import math
import time
from dataclasses import dataclass, asdict
from typing import Optional

from config import max_prompt_chars, retry_base_seconds
from errors import (ConfigError, ErrorPolicy, PromptRejected, ProviderError,
                    UnknownProviderError, classify_status)
from providers import MockProvider, get_provider, normalise_name

# HYPOTHETICAL EXAMPLE PRICES (USD per 1,000,000 tokens). NOT real provider prices.
EXAMPLE_PRICE_PER_M_INPUT = 1.00
EXAMPLE_PRICE_PER_M_OUTPUT = 2.00


def estimate_tokens(text):
    """Rough estimate: about 4 characters per token (approximation, not a real tokenizer)."""
    return math.ceil(len(text) / 4) if text else 0


def example_cost_usd(tokens_in, tokens_out):
    return (tokens_in * EXAMPLE_PRICE_PER_M_INPUT + tokens_out * EXAMPLE_PRICE_PER_M_OUTPUT) / 1_000_000


def validate_prompt(prompt, limit):
    if not isinstance(prompt, str):
        raise PromptRejected("invalid_type", "The message must be text.")
    text = prompt.strip()
    if not text:
        raise PromptRejected("empty_prompt", "The message is empty. Please type something.")
    if len(text) > limit:
        raise PromptRejected("prompt_too_long", f"The message is too long ({len(text)} characters; limit {limit}).")
    return text


@dataclass
class ChatResult:
    status: str                      # ok | rejected | error
    provider: str = ""
    mode: str = ""                   # mock | live
    text: str = ""
    error_kind: Optional[str] = None
    message: str = ""
    latency_ms: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0
    usage_source: str = ""
    cost_usd: float = 0.0
    retries: int = 0

    def to_dict(self):
        return asdict(self)


def render_result(r):
    """What the user sees in the terminal for a result."""
    if r.status == "ok":
        return (f"[{r.mode}:{r.provider}] {r.text}\n"
                f"  latency {r.latency_ms:.1f} ms | ~{r.input_tokens} in / ~{r.output_tokens} out tokens "
                f"({r.usage_source}) | example cost ${r.cost_usd:.6f} (HYPOTHETICAL prices)")
    if r.status == "rejected":
        return f"REJECTED ({r.error_kind}): {r.message}"
    return f"ERROR ({r.error_kind}): {r.message}"


class ChatService:
    def __init__(self, env=None, sleep=time.sleep, max_retries=2):
        self.env = env
        self.sleep = sleep
        self.max_retries = max_retries
        self.limit = max_prompt_chars(env)
        self.base_delay = retry_base_seconds(env)
        self.mock = MockProvider()

    def simulate(self, status=None, times=None):
        """Configure the mock provider to fail with an HTTP status (None turns failures off)."""
        self.mock.fail_status = status
        self.mock.fail_times = times
        self.mock._failed = 0

    def check_provider(self, name):
        """Validate a provider name/configuration without any network call. Raises on problems."""
        return get_provider(name, env=self.env, mock=self.mock)

    def send(self, conversation, provider_name, prompt):
        started = time.perf_counter()
        shown = provider_name if isinstance(provider_name, str) else str(type(provider_name).__name__)
        try:
            text = validate_prompt(prompt, self.limit)
        except PromptRejected as exc:
            return ChatResult("rejected", provider=shown[:40], error_kind=exc.kind, message=exc.message)
        try:
            provider = self.check_provider(provider_name)
        except UnknownProviderError as exc:
            return ChatResult("rejected", provider=shown[:40], error_kind="unknown_provider", message=str(exc))
        except ConfigError as exc:
            return ChatResult("error", provider=normalise_name(provider_name), error_kind="config", message=str(exc))

        name, mode = provider.name, provider.mode
        attempt = 0
        while True:
            try:
                reply = provider.generate(conversation.messages, text)
                break
            except ProviderError as exc:
                policy = classify_status(exc.status_code)
                if policy.retry and attempt < self.max_retries:
                    delay = exc.retry_after if exc.retry_after is not None else self.base_delay * (2 ** attempt)
                    self.sleep(delay)
                    attempt += 1
                    continue
                suffix = f" (gave up after {attempt} retries)" if attempt else ""
                return ChatResult("error", provider=name, mode=mode, error_kind=policy.kind,
                                  message=policy.user_message + suffix, retries=attempt,
                                  latency_ms=(time.perf_counter() - started) * 1000)
            except Exception as exc:  # noqa: BLE001 - never let a provider crash the chat
                return ChatResult("error", provider=name, mode=mode, error_kind="unexpected",
                                  message=f"Unexpected provider failure ({type(exc).__name__}). The chat is still running.",
                                  retries=attempt, latency_ms=(time.perf_counter() - started) * 1000)

        latency = (time.perf_counter() - started) * 1000
        if reply.input_tokens is not None and reply.output_tokens is not None:
            tin, tout, source = reply.input_tokens, reply.output_tokens, "reported by provider"
        else:
            tin = estimate_tokens(text) + sum(estimate_tokens(m["content"]) for m in conversation.messages)
            tout, source = estimate_tokens(reply.text), "estimated"
        conversation.add_turn(text, reply.text)  # only successful turns enter the history
        return ChatResult("ok", provider=name, mode=mode, text=reply.text, latency_ms=latency,
                          input_tokens=tin, output_tokens=tout, usage_source=source,
                          cost_usd=example_cost_usd(tin, tout), retries=attempt)
