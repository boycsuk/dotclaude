#!/usr/bin/env python3
"""Behavioural contract for claude/hooks/measure-session.py.

Run:  python3 tests/measure-session-cases.py [--pwsh PATH]

On SessionEnd the hook measures the session that ended (its transcript and its
subagents') through the measure-implementation skill's script and adds one
line to ~/.claude/measurements/<project>.jsonl, saying nothing: a session's
exit must never wait on it or show its output, and a payload it cannot use
leaves the history untouched.
"""

import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pyhook  # noqa: E402

SLUG = "-work-shop"
SESSION = "11111111-2222-3333-4444-555555555555"


def entry(seconds, kind, **extra):
    base = {"type": kind, "timestamp": f"2026-12-01T10:{seconds // 60:02d}:{seconds % 60:02d}.000Z"}
    base.update(extra)
    return base


TRANSCRIPT = [
    entry(0, "user", message={"role": "user", "content": "fix the total"}),
    entry(10, "assistant", message={"role": "assistant", "content": [
        {"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": "cargo test -p shop"}}]}),
    entry(70, "user", message={"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t1"}]}),
    entry(80, "assistant", message={"role": "assistant", "content": [{"type": "text", "text": "done"}]}),
]


def make_home(home):
    folder = os.path.join(home, ".claude", "projects", SLUG)
    os.makedirs(folder)
    path = os.path.join(folder, SESSION + ".jsonl")
    with open(path, "w", encoding="utf-8") as fh:
        for item in TRANSCRIPT:
            fh.write(json.dumps(item) + "\n")
    return path


def history(home):
    path = os.path.join(home, ".claude", "measurements", SLUG + ".jsonl")
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def main():
    args = pyhook.cli(__doc__)
    failures, total = [], 0

    def check(name, condition, detail=""):
        nonlocal total
        total += 1
        if not condition:
            failures.append(f"{name}: {detail}")

    for pwsh in [None] + ([args.pwsh] if args.pwsh else []):
        form = "powershell" if pwsh else "python"
        with tempfile.TemporaryDirectory(prefix="measure-session-") as home:
            transcript = make_home(home)
            payload = {"hook_event_name": "SessionEnd", "reason": "prompt_input_exit", "session_id": SESSION,
                       "transcript_path": transcript, "cwd": "/work/shop"}
            code, out, err = pyhook.run("measure-session", payload, env=pyhook.home_env(home), pwsh=pwsh)
            saved = history(home)
            check(f"[{form}] records the ended session", code == 0 and len(saved) == 1
                  and saved[0].get("session") == SESSION and saved[0].get("build_s") == 60,
                  f"exit {code}, saved {saved}, stderr {err[-300:]}")
            check(f"[{form}] says nothing", out is None, f"stdout {out}")

            code, out, _ = pyhook.run("measure-session", dict(payload, reason="clear"),
                                      env=pyhook.home_env(home), pwsh=pwsh)
            check(f"[{form}] a session measured again keeps one line", code == 0 and len(history(home)) == 1,
                  f"exit {code}, {len(history(home))} line(s)")

        with tempfile.TemporaryDirectory(prefix="measure-session-") as home:
            for name, bad in (("no transcript path", {"hook_event_name": "SessionEnd"}),
                              ("a transcript that does not exist",
                               {"hook_event_name": "SessionEnd",
                                "transcript_path": os.path.join(home, "missing.jsonl")}),
                              ("a payload that is not JSON", "{not json")):
                code, out, _ = pyhook.run("measure-session", bad, env=pyhook.home_env(home), pwsh=pwsh)
                check(f"[{form}] {name}: exits 0, writes nothing, says nothing",
                      code == 0 and out is None and not os.path.exists(os.path.join(home, ".claude", "measurements")),
                      f"exit {code}, stdout {out}")

    for failure in failures:
        print("FAIL", failure)
    sys.exit(pyhook.finish("measure-session", len(failures), total, args.pwsh))


if __name__ == "__main__":
    main()
