"""Interactive command-line chat with a provider selector.
Default mode is MOCK (simulated). Type /help for commands; /quit exits cleanly."""
import argparse
import sys

from config import inspect_config
from conversation import Conversation
from errors import ConfigError, UnknownProviderError
from providers import AVAILABLE
from service import ChatService, render_result

HELP = """Commands:
  /help                 show this help
  /providers            list providers and whether they are ready
  /provider <name>      switch provider (unknown names are rejected)
  /simulate <401|429|503|off>   make the MOCK provider fail (to see error handling)
  /history              show the current conversation (max 5 turns)
  /usage                session usage estimate (HYPOTHETICAL example prices)
  /new                  start a new, separate conversation
  /quit                 exit
Anything else is sent as a message."""


def short(text, limit=70):
    return text if len(text) <= limit else text[:limit - 3] + f"... ({len(text)} chars)"


def print_providers(service):
    report = inspect_config(service.env)
    for name in AVAILABLE:
        info = report[name]
        state = "ready" if info["ready"] else "not ready: " + "; ".join(info["problems"])
        print(f"  {name:7s} {state}")


def handle_command(line, state, service):
    parts = line.split(maxsplit=1)
    cmd, arg = parts[0].lower(), (parts[1].strip() if len(parts) > 1 else "")
    if cmd in ("/quit", "/exit"):
        return False
    if cmd == "/help":
        print(HELP)
    elif cmd == "/providers":
        print_providers(service)
    elif cmd == "/provider":
        try:
            provider = service.check_provider(arg)
            state["provider"] = provider.name
            print(f"Provider set to {provider.name} ({provider.mode}).")
        except UnknownProviderError as exc:
            print(f"REJECTED (unknown_provider): {str(exc).rstrip('.')}. Keeping '{state['provider']}'.")
        except ConfigError as exc:
            print(f"ERROR (config): {str(exc).rstrip('.')}. Keeping '{state['provider']}'.")
    elif cmd == "/simulate":
        if arg.lower() == "off":
            service.simulate(None)
            print("Mock failures turned off.")
        elif arg in ("401", "429", "503"):
            service.simulate(int(arg))
            print(f"Mock provider will now fail with {arg}.")
        else:
            print("Usage: /simulate <401|429|503|off>")
    elif cmd == "/history":
        if not len(state["conv"]):
            print("(history is empty)")
        for i, (u, a) in enumerate(state["conv"].turns, 1):
            print(f"  {i}. you: {short(u)}\n     bot: {short(a)}")
    elif cmd == "/usage":
        print(f"  requests ok: {state['ok']} | ~{state['tin']} in / ~{state['tout']} out tokens | "
              f"example cost ${state['cost']:.6f} (HYPOTHETICAL prices, not a real bill)")
    elif cmd == "/new":
        state["conv"] = Conversation(name=f"conversation-{state['n'] + 1}")
        state["n"] += 1
        print("Started a new conversation (history is empty).")
    else:
        print(f"Unknown command {cmd!r}. Type /help.")
    return True


def run(argv=None, service=None):
    parser = argparse.ArgumentParser(description="Multi-model AI chat backend (mock mode by default)")
    parser.add_argument("--provider", default="mock", help="mock (default), openai or gemini")
    parser.add_argument("--check-config", action="store_true", help="show configuration status and exit")
    args = parser.parse_args(argv)
    service = service or ChatService()

    if args.check_config:
        print("Configuration check (no network call; keys are never printed):")
        print_providers(service)
        return 0

    state = {"provider": "mock", "conv": Conversation(), "n": 1, "ok": 0, "tin": 0, "tout": 0, "cost": 0.0}
    try:
        service.check_provider(args.provider)
        state["provider"] = args.provider.strip().lower()
    except (UnknownProviderError, ConfigError) as exc:
        print(f"Could not use provider {args.provider!r}: {exc}\nFalling back to 'mock' because you asked for a provider that is not available.")

    print("MULTI-MODEL AI CHAT BACKEND")
    print(f"Mode: {'MOCK (simulated replies, no real model)' if state['provider'] == 'mock' else 'LIVE'} | "
          f"provider: {state['provider']} | max prompt: {service.limit} chars | history: 5 turns")
    print("Type /help for commands, /quit to exit.")
    interactive = sys.stdin.isatty()
    while True:
        try:
            line = input("\nYou> ")
        except EOFError:
            print("\n(end of input) Goodbye.")
            return 0
        except KeyboardInterrupt:
            print("\nGoodbye.")
            return 0
        if not interactive:
            print(short(line, 60))  # echo piped input so transcripts are readable
        try:
            if line.strip().startswith("/"):
                if not handle_command(line.strip(), state, service):
                    print("Goodbye.")
                    return 0
                continue
            result = service.send(state["conv"], state["provider"], line)
            print(render_result(result))
            if result.status == "ok":
                state["ok"] += 1
                state["tin"] += result.input_tokens
                state["tout"] += result.output_tokens
                state["cost"] += result.cost_usd
        except Exception as exc:  # noqa: BLE001 - the chat must never crash
            print(f"ERROR (unexpected): {type(exc).__name__}. The chat is still running.")


if __name__ == "__main__":
    sys.exit(run())
