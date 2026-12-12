# Evaluation Report (Week 02)

## Execution mode
**MOCK / SIMULATED.** Every result below comes from the mock provider or from local code. No real model, network call or API key was used. Live adapters exist but were not executed.

## Run report (mode, observed latency, result status)
See `reports/mock_run_report.json`: mode `mock`, status `ok`, latency a fraction of a millisecond (simulated provider, not a network call). No live report exists because no approved key was available; `live_test.py` creates `reports/live_test_report.json` when run with one.

## Test record (actual results; detail in `evaluation.csv`)
| Test | Expected behavior | Actual behavior | Result |
|---|---|---|---|
| T01 | Unknown provider and blank or oversized prompts are rejected. | 11/11 checks passed. | PASS |
| T02 | Two separate histories remain isolated and capped at five turns. | 7/7 checks passed. | PASS |
| T03 | A simulated provider failure is visible, and all credentials remain outside source. | 11/11 checks passed. | PASS |

Boundary inputs covered: blank, whitespace, None, number, single character, exactly the limit, limit + 1, empty provider name, duplicates, invalid `max_turns` (0, -1, 6, True, "5", None), negative and zero tool arguments. Regression: `python evaluation.py` re-runs every test each time.

Mutation check (done once, not part of the shipped scripts): removing the history cap, sharing one history list, and silently falling back to mock for unknown names each made the matching test fail; restoring the code made them pass again.

## Limitations
Mock only; live adapters untested; streaming and tools are simulated and standalone; token counts are estimates; prices are hypothetical.

## Full console output
```
=== TESTS ===
A01 [T01] PASS  blank prompt rejected, provider not called
      actual: rejected/empty_prompt, provider calls=0
A02 [T01] PASS  whitespace-only prompt rejected
      actual: rejected/empty_prompt
A03 [T01] PASS  None prompt rejected
      actual: rejected/invalid_type
A04 [T01] PASS  non-text prompt (123) rejected
      actual: rejected/invalid_type
A05 [T01] PASS  single-character prompt accepted (boundary)
      actual: ok
A06 [T01] PASS  prompt of exactly the limit accepted (boundary)
      actual: ok at 1000 chars
A07 [T01] PASS  prompt of limit+1 rejected, provider not called
      actual: rejected/prompt_too_long, provider calls=0
A08 [T01] PASS  unknown provider rejected, provider not called
      actual: rejected/unknown_provider, provider calls=0
A09 [T01] PASS  empty provider name rejected
      actual: rejected/unknown_provider
A10 [T01] PASS  provider name is normalised, not guessed
      actual: ok/mock
A11 [T01] PASS  rejected requests never enter history
      actual: history length after 3 rejected requests = 0
B01 [T02] PASS  two conversations stay separate
      actual: A=['alpha question'] B=['beta question']
B02 [T02] PASS  history capped at five turns (oldest dropped)
      actual: kept=['message 3', 'message 4', 'message 5', 'message 6', 'message 7']
B03 [T02] PASS  overflow in A does not affect B
      actual: A=5 turns, B=1 turn
B04 [T02] PASS  duplicate messages are both kept
      actual: 2 turns kept for a repeated message
B05 [T02] PASS  invalid max_turns (0, -1, 6, True, '5', None) rejected
      actual: accepted invalid values: []
B06 [T02] PASS  a new conversation starts empty
      actual: old=1 new=0
B07 [T02] PASS  returned history is a copy
      actual: history still 1 turn after mutating copies
C01 [T03] PASS  simulated 503 is visible after retries
      actual: error/unavailable, calls=3, msg='Provider temporarily unavailable (503). Please try again later. (gave up after 2 retries)'
C02 [T03] PASS  429 then success is retried
      actual: ok, calls=2, retries=1
C03 [T03] PASS  401 is not retried and points to configuration
      actual: error/auth, calls=1
C04 [T03] PASS  unexpected provider exception does not crash
      actual: error/unexpected: Unexpected provider failure (RuntimeError). The chat is still running.
C05 [T03] PASS  failed calls never enter history
      actual: history length after failed call = 0
C06 [T03] PASS  missing credentials give a clear local error
      actual: error/config: OPENAI_API_KEY is not set. Export it in your shell; never put keys in source files; OPENAI_MODEL is not set. Choose a currently supported model from your account documentation. No network call was made.
C07 [T03] PASS  config inspection never reveals a key
      actual: openai ready=True, secret absent from report
C08 [T03] PASS  CLI shows the simulated failure and exits cleanly
      actual: exit=0, error line shown=True
C09 [T03] PASS  CLI exits cleanly at end of input
      actual: exit=0 after end of input
C10 [T03] PASS  CLI /provider rejects unknown names
      actual: unknown provider rejected, chat continued on mock
C11 [T03] PASS  no credentials or .env in the project files
      actual: key-like strings in: none; .env present: False; unexpected env readers: none
D01 [EX6] PASS  three chunks combine
      actual: text='Hello, world' complete=True
D02 [EX6] PASS  interrupted stream returns partial text, no exception
      actual: partial='Hello, ' complete=False error='Stream interrupted after 2 chunk(s)'
D03 [EX7] PASS  valid tool call accepted
      actual: {'ok': True, 'tool': 'add', 'result': 5}
D04 [EX7] PASS  unknown tool name rejected
      actual: {'ok': False, 'error': "Unknown tool: 'delete_everything'. Allowed tools: add, word_count"}
D05 [EX7] PASS  malformed tool calls rejected
      actual: 5 malformed calls all rejected
D06 [EX7] PASS  tool boundary: negative and zero
      actual: {'ok': True, 'tool': 'add', 'result': -5}
D07 [EX8] PASS  401/429/503 classified correctly
      actual: {401: ('auth', False), 429: ('rate_limit', True), 503: ('unavailable', True), 400: ('bad_request', False), 500: ('server_error', True), None: ('unknown', False)}

RESULT: 36/36 tests passed

=== EXERCISES ===
Exercise 1 - boundaries: see ARCHITECTURE.md. The API key is held ONLY by the application server
(the backend process, read from an environment variable). The client never sees it and the
provider only receives it in the request header.

Exercise 2 - inspect configuration before any network call
{
  "mock": {
    "ready": true,
    "problems": []
  },
  "openai": {
    "api_key_env": "OPENAI_API_KEY",
    "key_present": false,
    "model_env": "OPENAI_MODEL",
    "model_set": false,
    "ready": false,
    "problems": [
      "OPENAI_API_KEY is not set",
      "OPENAI_MODEL is not set"
    ]
  },
  "gemini": {
    "api_key_env": "GEMINI_API_KEY",
    "key_present": false,
    "model_env": "GEMINI_MODEL",
    "model_set": false,
    "ready": false,
    "problems": [
      "GEMINI_API_KEY is not set",
      "GEMINI_MODEL is not set"
    ]
  }
}
UI response: ERROR (config): OPENAI_API_KEY is not set. Export it in your shell; never put keys in source files; OPENAI_MODEL is not set. Choose a currently supported model from your account documentation. No network call was made.

Exercise 3 - selector rejects unknown names
  'mock'                 -> [mock:mock] [MOCK reply, not a real model] You said: 'hi' (context turns: 0)
  'MOCK'                 -> [mock:mock] [MOCK reply, not a real model] You said: 'hi' (context turns: 0)
  'gpt-5-turbo-ultra'    -> REJECTED (unknown_provider): Unknown provider 'gpt-5-turbo-ultra'. Available providers: mock, openai, gemini
  ''                     -> REJECTED (unknown_provider): Provider name is empty. Available providers: mock, openai, gemini

Exercise 4 - fixtures and recorded UI responses
[valid_text] prompt='Explain what a provider selector does in one sentence.'
[mock:mock] [MOCK reply, not a real model] You said: 'Explain what a provider selector does in one sentence.' (context turns: 0)
  latency 0.0 ms | ~14 in / ~29 out tokens (estimated) | example cost $0.000072 (HYPOTHETICAL prices)

[empty_text] prompt=''
REJECTED (empty_prompt): The message is empty. Please type something.

[exception] prompt='hello'
ERROR (unexpected): Unexpected provider failure (RuntimeError). The chat is still running.


Exercise 5 - two independent conversations
  A keeps: ['A message 3', 'A message 4', 'A message 5', 'A message 6', 'A message 7']
  B keeps: ['B message 1']

Exercise 6 - async streaming (simulated)
  full   : StreamResult(text='Hello, world', complete=True, error=None)
  cut off: StreamResult(text='Hello, ', complete=False, error='Stream interrupted after 2 chunk(s)')

Exercise 7 - tool dispatcher
  valid  : {'ok': True, 'tool': 'word_count', 'result': 3}
  unknown: {'ok': False, 'error': "Unknown tool: 'format_disk'. Allowed tools: add, word_count"}

Exercise 8 - error classification
  401: kind=auth retry=False action='correct configuration'
  429: kind=rate_limit retry=True action='retry with backoff'
  503: kind=unavailable retry=True action='retry, then show temporary failure'

=== RECORDED SAMPLE SESSION ===
python chat.py < sample_inputs/session1.txt  -> exit code 0; transcript saved to sample_outputs/session1_output.txt
mock run report: {'mode': 'mock', 'provider': 'mock', 'status': 'ok', 'latency_ms': 0.009, 'generated_at': '2026-12-08T06:25:01+00:00', 'note': 'MOCK run. Latency is of the simulated provider, not a real network call.'}

=== T01-T03 (written to evaluation.csv) ===
T01 | Unknown provider and blank or oversized prompts are rejected. | 11/11 checks passed. Key evidence: rejected/prompt_too_long, provider calls=0; rejected/unknown_provider, provider calls=0 | PASS
T02 | Two separate histories remain isolated and capped at five turns. | 7/7 checks passed. Key evidence: kept=['message 3', 'message 4', 'message 5', 'message 6', 'message 7']; A=5 turns, B=1 turn | PASS
T03 | A simulated provider failure is visible, and all credentials remain outside source. | 11/11 checks passed. Key evidence: error/unavailable, calls=3, msg='Provider temporarily unavailable (503). Please try again later. (gave up after 2 retries)'; key-like strings in: none; .env present: False; unexpected env readers: none | PASS

OVERALL: 36/36 detail checks passed
```
