"""Boundary + regression tests. Groups: A = rejection (T01), B = history isolation (T02),
C = failure visibility and credentials (T03), D = exercises. Results are computed when run."""
import os
import re
import subprocess
import sys
import asyncio

import streaming
import tools
from config import inspect_config
from conversation import Conversation
from errors import classify_status
from providers import MockProvider
from service import ChatService

HERE = os.path.dirname(os.path.abspath(__file__))
FAST = lambda _s: None  # no real sleeping in tests


def svc(**kw):
    return ChatService(env=kw.pop("env", {}), sleep=FAST, **kw)


def rejected(result, kind):
    return result.status == "rejected" and result.error_kind == kind


# ---------------- Group A: rejection and boundary inputs (T01)
def a_blank():
    s = svc(); r = s.send(Conversation(), "mock", "")
    return rejected(r, "empty_prompt") and s.mock.calls == 0, f"{r.status}/{r.error_kind}, provider calls={s.mock.calls}"

def a_whitespace():
    s = svc(); r = s.send(Conversation(), "mock", "  \n\t ")
    return rejected(r, "empty_prompt"), f"{r.status}/{r.error_kind}"

def a_none():
    r = svc().send(Conversation(), "mock", None)
    return rejected(r, "invalid_type"), f"{r.status}/{r.error_kind}"

def a_number():
    r = svc().send(Conversation(), "mock", 123)
    return rejected(r, "invalid_type"), f"{r.status}/{r.error_kind}"

def a_single_char():
    r = svc().send(Conversation(), "mock", "a")
    return r.status == "ok", r.status

def a_exact_limit():
    s = svc(); r = s.send(Conversation(), "mock", "x" * s.limit)
    return r.status == "ok", f"{r.status} at {s.limit} chars"

def a_over_limit():
    s = svc(); r = s.send(Conversation(), "mock", "x" * (s.limit + 1))
    return rejected(r, "prompt_too_long") and s.mock.calls == 0, f"{r.status}/{r.error_kind}, provider calls={s.mock.calls}"

def a_unknown_provider():
    s = svc(); r = s.send(Conversation(), "claude-x", "hello")
    return rejected(r, "unknown_provider") and s.mock.calls == 0, f"{r.status}/{r.error_kind}, provider calls={s.mock.calls}"

def a_empty_provider():
    r = svc().send(Conversation(), "", "hello")
    return rejected(r, "unknown_provider"), f"{r.status}/{r.error_kind}"

def a_provider_case():
    r = svc().send(Conversation(), "  MOCK ", "hello")
    return r.status == "ok" and r.provider == "mock", f"{r.status}/{r.provider}"

def a_rejected_not_stored():
    s = svc(); c = Conversation()
    s.send(c, "mock", ""); s.send(c, "nope", "hi"); s.send(c, "mock", "x" * (s.limit + 1))
    return len(c) == 0, f"history length after 3 rejected requests = {len(c)}"


# ---------------- Group B: history isolation and cap (T02)
def b_isolated():
    s = svc(); a, b = Conversation(name="A"), Conversation(name="B")
    s.send(a, "mock", "alpha question"); s.send(b, "mock", "beta question")
    ok = [t[0] for t in a.turns] == ["alpha question"] and [t[0] for t in b.turns] == ["beta question"]
    return ok and a._turns is not b._turns, f"A={[t[0] for t in a.turns]} B={[t[0] for t in b.turns]}"

def b_cap_five():
    s = svc(); c = Conversation()
    for i in range(1, 8):
        s.send(c, "mock", f"message {i}")
    users = [t[0] for t in c.turns]
    return len(c) == 5 and users[0] == "message 3" and users[-1] == "message 7", f"kept={users}"

def b_overflow_other_unaffected():
    s = svc(); a, b = Conversation(), Conversation()
    s.send(b, "mock", "only one")
    for i in range(8):
        s.send(a, "mock", f"a{i}")
    return len(a) == 5 and len(b) == 1, f"A={len(a)} turns, B={len(b)} turn"

def b_duplicates():
    s = svc(); c = Conversation()
    s.send(c, "mock", "same"); s.send(c, "mock", "same")
    return len(c) == 2, f"{len(c)} turns kept for a repeated message"

def b_invalid_max_turns():
    bad = []
    for value in (0, -1, 6, True, "5", None):
        try:
            Conversation(max_turns=value); bad.append(value)
        except ValueError:
            pass
    return not bad, f"accepted invalid values: {bad}"

def b_new_conversation():
    s = svc(); c = Conversation(); s.send(c, "mock", "hello")
    fresh = Conversation()
    return len(fresh) == 0 and len(c) == 1, f"old={len(c)} new={len(fresh)}"

def b_messages_copy():
    s = svc(); c = Conversation(); s.send(c, "mock", "hello")
    snapshot = c.messages; snapshot.clear(); snapshot2 = c.turns; snapshot2.clear()
    return len(c) == 1 and len(c.messages) == 2, f"history still {len(c)} turn after mutating copies"


# ---------------- Group C: failure visibility and credentials (T03)
def c_503_visible():
    s = svc(); s.simulate(503); r = s.send(Conversation(), "mock", "hello")
    return (r.status == "error" and r.error_kind == "unavailable" and "503" in r.message
            and s.mock.calls == 3 and r.retries == 2), f"{r.status}/{r.error_kind}, calls={s.mock.calls}, msg={r.message!r}"

def c_429_then_ok():
    s = svc(); s.simulate(429, times=1); r = s.send(Conversation(), "mock", "hello")
    return r.status == "ok" and s.mock.calls == 2 and r.retries == 1, f"{r.status}, calls={s.mock.calls}, retries={r.retries}"

def c_401_no_retry():
    s = svc(); s.simulate(401); r = s.send(Conversation(), "mock", "hello")
    return (r.status == "error" and r.error_kind == "auth" and s.mock.calls == 1
            and "key" in r.message.lower()), f"{r.status}/{r.error_kind}, calls={s.mock.calls}"

def c_unexpected_exception():
    s = svc(); s.mock.raise_unexpected = True; r = s.send(Conversation(), "mock", "hello")
    return r.status == "error" and r.error_kind == "unexpected", f"{r.status}/{r.error_kind}: {r.message}"

def c_failure_not_stored():
    s = svc(); c = Conversation(); s.simulate(503); s.send(c, "mock", "hello")
    return len(c) == 0, f"history length after failed call = {len(c)}"

def c_missing_credentials():
    r = svc(env={}).send(Conversation(), "openai", "hello")
    return (r.status == "error" and r.error_kind == "config" and "OPENAI_API_KEY" in r.message
            and "No network call" in r.message), f"{r.status}/{r.error_kind}: {r.message}"

def c_config_never_prints_key():
    secret = "SECRET-VALUE-XYZ"
    report = inspect_config({"OPENAI_API_KEY": secret, "OPENAI_MODEL": "some-model"})
    return secret not in repr(report) and report["openai"]["ready"] is True, f"openai ready={report['openai']['ready']}, secret absent from report"

def _cli(inp, extra_env=None):
    env = dict(os.environ); env["RETRY_BASE_SECONDS"] = "0.01"; env.update(extra_env or {})
    return subprocess.run([sys.executable, "chat.py"], input=inp, capture_output=True, text=True,
                          cwd=HERE, env=env, timeout=60)

def c_cli_shows_error():
    p = _cli("/simulate 503\nhello\n/quit\n")
    return p.returncode == 0 and "ERROR (unavailable)" in p.stdout and "Traceback" not in p.stderr, f"exit={p.returncode}, error line shown={'ERROR (unavailable)' in p.stdout}"

def c_cli_eof_clean():
    p = _cli("hello\n")
    return p.returncode == 0 and "Traceback" not in p.stderr and "[mock:mock]" in p.stdout, f"exit={p.returncode} after end of input"

def c_cli_unknown_provider_command():
    p = _cli("/provider banana\nhello\n/quit\n")
    return "REJECTED (unknown_provider)" in p.stdout and "[mock:mock]" in p.stdout, "unknown provider rejected, chat continued on mock"

def c_no_credentials_in_source():
    patterns = [re.compile(r"sk-[A-Za-z0-9_\-]{20,}"), re.compile(r"AIza[0-9A-Za-z_\-]{30,}")]
    hits, env_users = [], []
    token = "os." + "environ"
    for root, dirs, files in os.walk(HERE):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for fname in files:
            path = os.path.join(root, fname)
            try:
                text = open(path, encoding="utf-8").read()
            except (UnicodeDecodeError, OSError):
                continue
            if any(p.search(text) for p in patterns):
                hits.append(fname)
            if token in text and fname not in ("config.py", "chat.py", "test_cases.py", "evaluation.py", "live_test.py"):
                env_users.append(fname)
    has_env = os.path.exists(os.path.join(HERE, ".env"))
    return not hits and not has_env and not env_users, f"key-like strings in: {hits or 'none'}; .env present: {has_env}; unexpected env readers: {env_users or 'none'}"


# ---------------- Group D: exercise checks
def d_stream_combine():
    r = asyncio.run(streaming.collect(streaming.fake_stream()))
    return r.text == "Hello, world" and r.complete, f"text={r.text!r} complete={r.complete}"

def d_stream_interrupted():
    r = asyncio.run(streaming.collect(streaming.fake_stream(interrupt_after=2)))
    return r.text == "Hello, " and not r.complete and r.error, f"partial={r.text!r} complete={r.complete} error={r.error!r}"

def d_tool_valid():
    r = tools.safe_dispatch({"name": "add", "arguments": {"a": 2, "b": 3}})
    return r == {"ok": True, "tool": "add", "result": 5}, str(r)

def d_tool_unknown():
    r = tools.safe_dispatch({"name": "delete_everything", "arguments": {}})
    return r["ok"] is False and "Unknown tool" in r["error"], str(r)

def d_tool_bad_args():
    cases = [{"name": "add", "arguments": {"a": "2", "b": 3}}, {"name": "add", "arguments": {"a": True, "b": 1}},
             {"name": "word_count", "arguments": {}}, "not a dict", {"arguments": {}}]
    ok = all(tools.safe_dispatch(c)["ok"] is False for c in cases)
    return ok, f"{len(cases)} malformed calls all rejected"

def d_tool_negative_zero():
    a = tools.safe_dispatch({"name": "add", "arguments": {"a": -5, "b": 0}})
    return a["ok"] and a["result"] == -5, str(a)

def d_classify():
    got = {c: (classify_status(c).kind, classify_status(c).retry) for c in (401, 429, 503, 400, 500, None)}
    exp = {401: ("auth", False), 429: ("rate_limit", True), 503: ("unavailable", True),
           400: ("bad_request", False), 500: ("server_error", True), None: ("unknown", False)}
    return got == exp, str(got)


TESTS = [
    ("A01", "T01", "blank prompt rejected, provider not called", "rejected/empty_prompt", a_blank),
    ("A02", "T01", "whitespace-only prompt rejected", "rejected/empty_prompt", a_whitespace),
    ("A03", "T01", "None prompt rejected", "rejected/invalid_type", a_none),
    ("A04", "T01", "non-text prompt (123) rejected", "rejected/invalid_type", a_number),
    ("A05", "T01", "single-character prompt accepted (boundary)", "ok", a_single_char),
    ("A06", "T01", "prompt of exactly the limit accepted (boundary)", "ok", a_exact_limit),
    ("A07", "T01", "prompt of limit+1 rejected, provider not called", "rejected/prompt_too_long", a_over_limit),
    ("A08", "T01", "unknown provider rejected, provider not called", "rejected/unknown_provider", a_unknown_provider),
    ("A09", "T01", "empty provider name rejected", "rejected/unknown_provider", a_empty_provider),
    ("A10", "T01", "provider name is normalised, not guessed", "ok/mock", a_provider_case),
    ("A11", "T01", "rejected requests never enter history", "history length 0", a_rejected_not_stored),
    ("B01", "T02", "two conversations stay separate", "A and B each hold only their own turn", b_isolated),
    ("B02", "T02", "history capped at five turns (oldest dropped)", "5 turns, message 3..7", b_cap_five),
    ("B03", "T02", "overflow in A does not affect B", "A=5, B=1", b_overflow_other_unaffected),
    ("B04", "T02", "duplicate messages are both kept", "2 turns", b_duplicates),
    ("B05", "T02", "invalid max_turns (0, -1, 6, True, '5', None) rejected", "ValueError each", b_invalid_max_turns),
    ("B06", "T02", "a new conversation starts empty", "old=1 new=0", b_new_conversation),
    ("B07", "T02", "returned history is a copy", "history unchanged", b_messages_copy),
    ("C01", "T03", "simulated 503 is visible after retries", "error/unavailable, 3 calls", c_503_visible),
    ("C02", "T03", "429 then success is retried", "ok after 1 retry", c_429_then_ok),
    ("C03", "T03", "401 is not retried and points to configuration", "error/auth, 1 call", c_401_no_retry),
    ("C04", "T03", "unexpected provider exception does not crash", "error/unexpected", c_unexpected_exception),
    ("C05", "T03", "failed calls never enter history", "history length 0", c_failure_not_stored),
    ("C06", "T03", "missing credentials give a clear local error", "error/config naming OPENAI_API_KEY", c_missing_credentials),
    ("C07", "T03", "config inspection never reveals a key", "secret absent", c_config_never_prints_key),
    ("C08", "T03", "CLI shows the simulated failure and exits cleanly", "ERROR line, exit 0", c_cli_shows_error),
    ("C09", "T03", "CLI exits cleanly at end of input", "exit 0", c_cli_eof_clean),
    ("C10", "T03", "CLI /provider rejects unknown names", "REJECTED, chat continues", c_cli_unknown_provider_command),
    ("C11", "T03", "no credentials or .env in the project files", "none found", c_no_credentials_in_source),
    ("D01", "EX6", "three chunks combine", "Hello, world", d_stream_combine),
    ("D02", "EX6", "interrupted stream returns partial text, no exception", "partial 'Hello, '", d_stream_interrupted),
    ("D03", "EX7", "valid tool call accepted", "ok, result 5", d_tool_valid),
    ("D04", "EX7", "unknown tool name rejected", "rejected", d_tool_unknown),
    ("D05", "EX7", "malformed tool calls rejected", "all rejected", d_tool_bad_args),
    ("D06", "EX7", "tool boundary: negative and zero", "-5", d_tool_negative_zero),
    ("D07", "EX8", "401/429/503 classified correctly", "auth/rate_limit/unavailable", d_classify),
]


def run_tests():
    rows, passed = [], 0
    for tid, group, desc, expected, fn in TESTS:
        try:
            ok, actual = fn()
            ok = bool(ok)
        except Exception as exc:  # noqa: BLE001
            ok, actual = False, f"test crashed: {type(exc).__name__}: {exc}"
        passed += int(ok)
        rows.append((tid, group, desc, expected, actual, "PASS" if ok else "FAIL"))
        print(f"{tid} [{group}] {'PASS' if ok else 'FAIL'}  {desc}\n      actual: {actual}")
    print(f"\nRESULT: {passed}/{len(TESTS)} tests passed")
    return passed, len(TESTS), rows


if __name__ == "__main__":
    run_tests()
