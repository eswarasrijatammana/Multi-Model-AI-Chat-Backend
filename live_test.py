"""OPTIONAL live test: one harmless short request to ONE provider, only if you have an approved key.
    python live_test.py openai      (needs OPENAI_API_KEY and OPENAI_MODEL in your environment)
    python live_test.py gemini      (needs GEMINI_API_KEY and GEMINI_MODEL)
Saves mode, observed latency and result status to reports/live_test_report.json.
It never stores the key or the prompt. Without configuration it stops with a clear local error
and makes NO network call. This script was not run in the submitted evidence (no key available)."""
import json
import os
import sys
from datetime import datetime, timezone

from conversation import Conversation
from errors import ConfigError, UnknownProviderError
from service import ChatService

HERE = os.path.dirname(os.path.abspath(__file__))
HARMLESS_PROMPT = "Reply with the single word: ok"


def main(argv):
    if len(argv) != 2:
        print("Usage: python live_test.py <openai|gemini>")
        return 2
    service = ChatService()
    try:
        service.check_provider(argv[1])          # local configuration check, no network
    except (UnknownProviderError, ConfigError) as exc:
        print(f"Cannot run live test: {exc}")
        return 2
    result = service.send(Conversation(), argv[1], HARMLESS_PROMPT)
    report = {"mode": result.mode, "provider": result.provider, "status": result.status,
              "error_kind": result.error_kind, "latency_ms": round(result.latency_ms, 1),
              "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    os.makedirs(os.path.join(HERE, "reports"), exist_ok=True)
    with open(os.path.join(HERE, "reports", "live_test_report.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2)
    print("Live test finished:", report)
    return 0 if result.status == "ok" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
