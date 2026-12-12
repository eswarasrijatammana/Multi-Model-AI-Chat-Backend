# Independent Implementation Sequence (written answers)

Runnable parts: `python exercises.py`. Default mode is MOCK; no real model or network is used.

## 1. Commercial LLM APIs: boundaries
See `ARCHITECTURE.md`. Three parts: client (user terminal), application server (this backend) and the provider API. **The application server holds the API key** (environment variable); the client never sees it and the provider receives it only in the request.

## 2. OpenAI architecture and authentication: inspect configuration first
`config.inspect_config()` and `python chat.py --check-config` report whether each provider has a key and model set, as booleans only, with no network call and no key ever printed. With nothing configured, asking for `openai` returns:

> ERROR (config): OPENAI_API_KEY is not set. Export it in your shell; never put keys in source files; OPENAI_MODEL is not set. Choose a currently supported model from your account documentation. No network call was made.

No model name is hard-coded: the learner must choose a currently supported one from their own account documentation.

## 3. Gemini integration: provider selector
`providers.get_provider` accepts `mock`, `openai`, `gemini` (case and surrounding spaces ignored). Anything else, including an empty name, raises `UnknownProviderError` and the chat shows `REJECTED (unknown_provider)`. It never silently picks another provider (tests A08, A09, and a mutation check that a silent fallback makes the test fail).

## 4. Sending prompts and handling responses: fixtures and recorded UI responses
Fixtures are in `fixtures/`; the UI response recorded for each is in `sample_outputs/ui_responses.txt`.

| Fixture | UI response (mock mode) |
|---|---|
| valid text | `[mock:mock] [MOCK reply, not a real model] You said: '...'` plus a latency/usage line |
| empty text | `REJECTED (empty_prompt): The message is empty. Please type something.` |
| exception | `ERROR (unexpected): Unexpected provider failure (RuntimeError). The chat is still running.` |

## 5. Conversation management
Each `Conversation` owns its own list (max 5 turns, oldest dropped). After 7 messages in A and 1 in B, A holds messages 3 to 7 and B holds only its own (tests B01 to B07, including duplicates, invalid `max_turns`, copies and `/new`).

## 6. Streaming and async
`streaming.fake_stream` is an async generator yielding `Hello`, `, `, `world`; `collect` combines them to `Hello, world`. With `interrupt_after=2`, `collect` returns the partial text `Hello, ` with `complete=False` and the error text instead of raising. This is simulated and standalone: it is not wired into the CLI or a real provider.

## 7. Function calling and structured API responses
`tools.dispatch` accepts only registered tools (`word_count`, `add`) with exactly the expected, correctly typed arguments. A valid `add` call returns 5; an unknown tool name such as `delete_everything` is rejected, as are malformed calls (wrong types, booleans as numbers, missing arguments, non-objects). The dispatcher is not connected to a model.

## 8. Errors, rate limits and cost management
| Status | Meaning | Decision |
|---|---|---|
| 401 | Bad or missing credentials | Do not retry. Correct the configuration (check the key). |
| 429 | Rate limit | Retry with exponential backoff (honour a Retry-After value if given), up to 2 retries, then report it. |
| 503 | Provider temporarily unavailable | Retry up to 2 times, then show a temporary-failure message. |

Cost management here: bounded history (5 turns), a prompt length cap, a token estimate (about 4 characters per token) and a usage line using **hypothetical example prices** ($1.00 per million input tokens, $2.00 per million output tokens). These are not real provider prices; check the provider pricing page before relying on any figure.
