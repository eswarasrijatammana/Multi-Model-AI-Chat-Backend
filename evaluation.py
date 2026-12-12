"""Run everything and WRITE evaluation.csv and reports/mock_run_report.json.
Actual results are computed at run time; nothing is pre-filled."""
import csv
import json
import os
import subprocess
import sys
from datetime import datetime, timezone

import exercises
from conversation import Conversation
from service import ChatService
from test_cases import run_tests, HERE


def record_session():
    env = dict(os.environ); env["RETRY_BASE_SECONDS"] = "0.01"
    with open(os.path.join(HERE, "sample_inputs", "session1.txt"), encoding="utf-8") as fh:
        p = subprocess.run([sys.executable, "chat.py"], stdin=fh, capture_output=True, text=True,
                           cwd=HERE, env=env, timeout=60)
    with open(os.path.join(HERE, "sample_outputs", "session1_output.txt"), "w", encoding="utf-8") as out:
        out.write(p.stdout)
    return p.returncode


def main():
    print("=== TESTS ===")
    passed, total, rows = run_tests()
    print("\n=== EXERCISES ===")
    exercises.run()
    print("=== RECORDED SAMPLE SESSION ===")
    code = record_session()
    print(f"python chat.py < sample_inputs/session1.txt  -> exit code {code}; transcript saved to sample_outputs/session1_output.txt")

    # mock run report: mode, observed latency, result status (no key, no private prompt)
    result = ChatService(env={}).send(Conversation(), "mock", "Harmless example request.")
    report = {"mode": result.mode, "provider": result.provider, "status": result.status,
              "latency_ms": round(result.latency_ms, 3),
              "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "note": "MOCK run. Latency is of the simulated provider, not a real network call."}
    os.makedirs(os.path.join(HERE, "reports"), exist_ok=True)
    with open(os.path.join(HERE, "reports", "mock_run_report.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2)
    print("mock run report:", report)

    def group_result(group):
        g = [r for r in rows if r[1] == group]
        ok = sum(1 for r in g if r[5] == "PASS")
        return ok, len(g)

    summaries = []
    for tid, expected in (
        ("T01", "Unknown provider and blank or oversized prompts are rejected."),
        ("T02", "Two separate histories remain isolated and capped at five turns."),
        ("T03", "A simulated provider failure is visible, and all credentials remain outside source."),
    ):
        ok, n = group_result(tid)
        detail = "; ".join(r[4] for r in rows if r[1] == tid and r[0] in
                           {"T01": ("A07", "A08"), "T02": ("B02", "B03"), "T03": ("C01", "C11")}[tid])
        summaries.append((tid, expected, f"{ok}/{n} checks passed. Key evidence: {detail}", "PASS" if ok == n else "FAIL"))

    with open(os.path.join(HERE, "evaluation.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["Test", "Expected behavior", "Actual behavior", "Result"])
        w.writerows(summaries)
        w.writerow([])
        w.writerow(["Detail ID", "Group", "Check", "Expected", "Actual", "Result"])
        w.writerows(rows)
    print("\n=== T01-T03 (written to evaluation.csv) ===")
    for s in summaries:
        print(" | ".join(s))
    print(f"\nOVERALL: {passed}/{total} detail checks passed")


if __name__ == "__main__":
    main()
