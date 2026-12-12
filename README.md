# Multi-Model AI Chat Backend (Week 02)

An interactive command-line chat with a provider selector, bounded conversation history, normalised results, a usage estimate and clear error handling.

## Execution mode (important)
**MOCK / SIMULATED by default.** All test evidence in this repository comes from the mock provider: replies are canned text (marked `[MOCK reply, not a real model]`) and the reported latency is that of the simulation, not of a network call. **No real model was called and no API key was used for the submitted results.**

Live providers (OpenAI, Gemini) are implemented as optional adapters from the SDK documentation, but they were **not executed** in this submission, so their behaviour against a real account is untested. If you have an approved key, follow "Optional: one live test" and record your own result.

## Requirements
- Python 3.8 or later
- Mock mode uses only the standard library (`requirements.txt` has no packages)
- Optional, live mode only: `pip install -r requirements-live.txt` (`openai`, `google-genai`)

## Setup
```bash
git clone <your-repository-url>
cd <repository>/week-02
# optional: python -m venv .venv   (then activate it)
```

## Execution commands
```bash
python chat.py                    # interactive chat, mock mode (type /quit to exit)
python chat.py --check-config     # show which providers are ready; no network, no keys printed
python chat.py < sample_inputs/session1.txt     # replay the recorded sample session
python test_cases.py              # 36 boundary/regression tests
python exercises.py               # the 8 independent exercises
python evaluation.py              # runs everything, writes evaluation.csv and reports/mock_run_report.json
```

### Chat commands
`/help`, `/providers`, `/provider <name>` (unknown names are rejected), `/simulate <401|429|503|off>` (make the mock fail), `/history`, `/usage`, `/new` (separate new conversation), `/quit`.

### Optional: one live test (only with an approved key)
Enable ONE provider first. Choose a currently supported model from your own account documentation (none is hard-coded here). Set variables in your shell, never in a file in the repository.
```bash
# macOS / Linux
export OPENAI_API_KEY="..."; export OPENAI_MODEL="<model from your account docs>"
# Windows PowerShell
$env:OPENAI_API_KEY="..."; $env:OPENAI_MODEL="<model from your account docs>"

pip install -r requirements-live.txt
python live_test.py openai          # one harmless short request
```
`live_test.py` saves only the mode, observed latency and result status to `reports/live_test_report.json`; it does not store the key or the prompt. Without configuration it stops with a clear local error and makes no network call.

## Normalised result
Every request returns a `ChatResult`: `status` (ok / rejected / error), `provider`, `mode`, `text`, `error_kind`, `message`, `latency_ms`, token counts, `usage_source`, example `cost_usd` and `retries`. The chat shows rejections and errors as lines (`REJECTED (...)`, `ERROR (...)`) and never crashes or exits with an exception.

## Rules enforced
- Blank, whitespace-only, non-text or oversized prompts (default limit 1000 characters, set `MAX_PROMPT_CHARS` to change) are rejected before any provider call.
- Unknown provider names (including an empty one) are rejected; there is no silent fallback.
- History holds at most 5 turns per conversation; each conversation object has its own list. Rejected and failed requests are not stored.
- 401 is not retried; 429 and 503 are retried with backoff (2 retries) and then reported.
- Keys come only from environment variables read in `config.py`; no keys, `.env` or private prompts are in the repository.

## Usage estimate (hypothetical prices)
The usage line uses **hypothetical example prices** ($1.00 per million input tokens, $2.00 per million output tokens) and a rough estimate of about 4 characters per token. These are illustrations, not real provider prices or a real bill.

## Test record (actual results from `python evaluation.py`; full detail in `evaluation.csv`)
| Test | Expected behavior | Actual behavior | Result |
|---|---|---|---|
| T01 | Unknown provider and blank or oversized prompts are rejected. | 11/11 checks passed. | PASS |
| T02 | Two separate histories remain isolated and capped at five turns. | 7/7 checks passed. | PASS |
| T03 | A simulated provider failure is visible, and all credentials remain outside source. | 11/11 checks passed. | PASS |

Totals: 36/36 detail checks. The tests were also checked against deliberately broken code (no history cap, shared history list, silent provider fallback); each breakage made the matching test fail.

## Files
`chat.py` CLI | `service.py` validation, retries, normalised result, usage | `providers.py` selector, mock and live adapters | `config.py` environment configuration | `conversation.py` bounded history | `errors.py` exceptions and status classification | `streaming.py` simulated async stream | `tools.py` tool dispatcher | `exercises.py`, `independent_exercises.md`, `ARCHITECTURE.md` | `test_cases.py`, `evaluation.py`, `evaluation.csv`, `evaluation_report.md` | `fixtures/`, `sample_inputs/`, `sample_outputs/`, `reports/` | `live_test.py` (optional)

## Key observations
1. Validating input and configuration before any provider call means bad input and missing keys cost nothing and fail with a clear local message.
2. Treating "failure" as a normal result (status plus kind) keeps the CLI alive for 401, 429, 503 and unexpected exceptions alike.
3. A mutation check showed that passing tests are only meaningful if they fail on broken code.

## Known limitations
- Mock mode only was run; live adapters are untested against real accounts, and SDK error handling relies on the status code or code attribute of SDK exceptions.
- Streaming and tool calling are simulated separately; they are not wired into the CLI or into a real provider.
- History is in memory only and is lost on exit.
- Token counts are rough estimates and prices are hypothetical.
- Mock latency (a fraction of a millisecond) says nothing about real provider latency.
