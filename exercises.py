"""Runnable parts of the eight independent exercises. Written answers: independent_exercises.md."""
import asyncio
import json
import os

import streaming
import tools
from config import inspect_config
from conversation import Conversation
from errors import classify_status
from providers import MockProvider
from service import ChatService, render_result

HERE = os.path.dirname(os.path.abspath(__file__))


def ex1_boundaries():
    print("Exercise 1 - boundaries: see ARCHITECTURE.md. The API key is held ONLY by the application server")
    print("(the backend process, read from an environment variable). The client never sees it and the")
    print("provider only receives it in the request header.")


def ex2_missing_credentials():
    print("Exercise 2 - inspect configuration before any network call")
    print(json.dumps(inspect_config({}), indent=2))
    r = ChatService(env={}).send(Conversation(), "openai", "hello")
    print("UI response:", render_result(r))


def ex3_selector():
    print("Exercise 3 - selector rejects unknown names")
    svc = ChatService(env={})
    for name in ("mock", "MOCK", "gpt-5-turbo-ultra", ""):
        print(f"  {name!r:22} ->", render_result(svc.send(Conversation(), name, "hi")).splitlines()[0][:110])


def ex4_fixtures():
    print("Exercise 4 - fixtures and recorded UI responses")
    lines = []
    for fname in ("valid_text.json", "empty_text.json", "exception.json"):
        fx = json.load(open(os.path.join(HERE, "fixtures", fname), encoding="utf-8"))
        svc = ChatService(env={}, sleep=lambda s: None)
        svc.mock.raise_unexpected = fx["behavior"] == "raise_unexpected"
        out = render_result(svc.send(Conversation(), "mock", fx["prompt"]))
        lines.append(f"[{fx['name']}] prompt={fx['prompt']!r}\n{out}\n")
        print(lines[-1])
    with open(os.path.join(HERE, "sample_outputs", "ui_responses.txt"), "w", encoding="utf-8") as fh:
        fh.write("UI responses recorded for each fixture (mode: MOCK)\n\n" + "\n".join(lines))


def ex5_conversations():
    print("Exercise 5 - two independent conversations")
    svc = ChatService(env={})
    a, b = Conversation(name="A"), Conversation(name="B")
    for i in range(1, 8):
        svc.send(a, "mock", f"A message {i}")
    svc.send(b, "mock", "B message 1")
    print("  A keeps:", [t[0] for t in a.turns])
    print("  B keeps:", [t[0] for t in b.turns])


def ex6_streaming():
    print("Exercise 6 - async streaming (simulated)")
    print("  full   :", asyncio.run(streaming.collect(streaming.fake_stream())))
    print("  cut off:", asyncio.run(streaming.collect(streaming.fake_stream(interrupt_after=2))))


def ex7_tools():
    print("Exercise 7 - tool dispatcher")
    print("  valid  :", tools.safe_dispatch({"name": "word_count", "arguments": {"text": "one two three"}}))
    print("  unknown:", tools.safe_dispatch({"name": "format_disk", "arguments": {}}))


def ex8_errors():
    print("Exercise 8 - error classification")
    for code in (401, 429, 503):
        p = classify_status(code)
        print(f"  {code}: kind={p.kind} retry={p.retry} action='{p.action}'")


def run():
    for fn in (ex1_boundaries, ex2_missing_credentials, ex3_selector, ex4_fixtures,
               ex5_conversations, ex6_streaming, ex7_tools, ex8_errors):
        fn()
        print()


if __name__ == "__main__":
    run()
