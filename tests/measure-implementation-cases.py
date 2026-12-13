#!/usr/bin/env python3
"""Behavioural contract for claude/skills/measure-implementation/scripts/measure.py.

Run:  python3 tests/measure-implementation-cases.py

The skill reads the script's JSON to tell the user where a session's time went
and how it compares with the project's earlier measurements. Each case builds a
fake projects folder with a main transcript and its subagents' transcripts, at
timestamps whose sums are known, and runs the script the way the skill does.
"""

import json
import os
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pyhook  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(REPO, "claude/skills/measure-implementation/scripts/measure.py")
PROJECT = "/work/shop"
SLUG = re.sub(r"[^A-Za-z0-9]", "-", os.path.abspath(PROJECT))  # how Claude Code names the folder, "D--work-shop" on Windows
SESSION = "11111111-2222-3333-4444-555555555555"


def ts(seconds):
    minutes, sec = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"2026-12-01T{10 + hours:02d}:{minutes:02d}:{sec:02d}.000Z"


def prompt(t, text):
    return {"type": "user", "timestamp": ts(t), "message": {"role": "user", "content": text}}


def call(t, ident, name, **tool_input):
    return {"type": "assistant", "timestamp": ts(t), "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": ident, "name": name, "input": tool_input}]}}


def result(t, ident):
    return {"type": "user", "timestamp": ts(t), "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": ident, "content": "ok"}]}}


def reply(t):
    return {"type": "assistant", "timestamp": ts(t), "message": {"role": "assistant", "content": [
        {"type": "text", "text": "done"}]}}


def notice(t, text="<task-notification><status>completed</status></task-notification>"):
    """A background task's notice: a `user` entry nobody typed."""
    return {"type": "user", "timestamp": ts(t), "message": {"role": "user", "content": text}}


def compaction(t):
    """A compaction summary, stamped with a time from before the compaction."""
    return {"type": "user", "isCompactSummary": True, "timestamp": ts(t),
            "message": {"role": "user", "content": "This session is being continued from a previous one."}}


def write(path, entries, junk=False):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        for entry in entries:
            fh.write(json.dumps(entry) + "\n")
        if junk:
            fh.write("{not json\n")


MAIN = [
    prompt(0, "implement the plan"),
    call(10, "m1", "Bash", command="cargo test -p shop --lib"),
    result(70, "m1"),                               # build 60 s
    call(80, "m2", "AskUserQuestion", questions=[]),
    result(380, "m2"),                              # question 300 s
    reply(390),
    prompt(1000, "go on"),                          # the user answered 610 s later
    call(1010, "m3", "Agent", prompt="review it"),
    result(1500, "m3"),                             # foreground agent, not counted twice
    reply(1600),
    {"type": "queue-operation", "timestamp": ts(1900)},  # 300 s idle until an agent's notice
    reply(1910),
]
WORKER = [
    prompt(100, "Implement the cart total"),
    call(100, "a1", "Bash", command="git commit -q -F msg.txt"),
    result(400, "a1"),                              # long wait 300 s
    call(400, "a2", "Bash", command="sleep 30; grep -q DONE build.log"),
    result(430, "a2"),                              # build wait 30 s
    call(430, "a3", "Bash", command="cargo build -p shop"),
    result(530, "a3"),                              # build 100 s
    call(530, "a4", "Read", file_path="/work/shop/src/lib.rs"),
    result(531, "a4"),
    reply(1300),
]
REVIEWER = [
    prompt(1300, "Review the cart total change for bugs"),
    call(1310, "r1", "Bash", command="git diff main"),
    result(1320, "r1"),
    reply(1500),
]
RESUMED = [
    prompt(1500, "Build the storage lane; a reviewer will read it afterwards"),
    call(1510, "s1", "Monitor", command="until grep -q DONE log; do sleep 5; done"),
    result(1510, "s1"),                             # Monitor returns at once
    notice(1550),                                   # waiting on background work 40 s
    reply(1560),
    prompt(1590, "go on with step 2"),              # resumed 30 s later: not work, not the user
    reply(1600),
]


REAL = "aaaaaaaa-2222-3333-4444-555555555555"
REAL_MAIN = [
    prompt(0, "start"),
    call(10, "k1", "Skill", skill="verify"),
    result(400, "k1"),                              # a forked skill: its agent runs 20-390
    reply(410),
    compaction(200),                                # stamped earlier: no negative gap
    {"type": "queue-operation", "timestamp": ts(1000)},
    prompt(1005, "next"),                           # the user replied: 410-1005 is 595 s
    call(1010, "k2", "Bash", command='git commit -q -m "fix: x\n\nRed-test: cargo test -p shop"'),
    result(1015, "k2"),                             # a commit naming cargo is not a build
    call(1015, "k2b", "Bash", command="cd crates/make-thing && ls"),
    result(1016, "k2b"),
    call(1016, "k2c", "Bash", command='grep -rn "thread::sleep" src'),
    result(1017, "k2c"),
    call(1020, "k3", "Bash", command="cd crates/shop && cargo test --lib"),
    result(1080, "k3"),                             # build 60 s
    reply(1090),
    notice(1500),                                   # main idle, waiting for an agent: 410 s
    reply(1510),
    {"type": "user", "timestamp": ts(1511), "message": "a message that is a string"},
    {"type": "assistant", "timestamp": ts(1512), "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": ["not", "a", "string"], "name": "Bash", "input": {}}]}},
    call(1520, "k4", "Read", file_path="/work/shop/notes→2.md"),
    result(1700, "k4"),                             # long wait 180 s, named with a non-ASCII path
    reply(1710),
]
FORKED = [
    prompt(20, "Run the verification chain"),
    call(30, "f1", "Bash", command="cargo test"),
    result(330, "f1"),                              # build 300 s
    reply(390),
]
BACKGROUND = [
    prompt(1000, "Implement step 2"),
    call(1010, "w1", "Bash", command="cargo build -p shop", run_in_background=True),
    result(1011, "w1"),
    reply(1012),
    notice(1400),                                   # its own background build: 388 s, not a resume
    reply(1410),
    compaction(1005),
    reply(1420),
    dict(prompt(1600, "The coordinator sent a message: go on"), isMeta=True,
         origin={"kind": "coordinator"}),        # resumed: 180 s, stored as a meta entry
    dict(notice(1610, "Lane two finished its build."), isMeta=True,
         origin={"kind": "task-notification"}),  # a notice known by its origin, not its words
    reply(1650),
]


def real_tree(root):
    folder = os.path.join(root, SLUG)
    write(os.path.join(folder, REAL + ".jsonl"), REAL_MAIN)
    subagents = os.path.join(folder, REAL, "subagents")
    write(os.path.join(subagents, "agent-f.jsonl"), FORKED)
    write(os.path.join(subagents, "agent-w.jsonl"), BACKGROUND)
    with open(os.path.join(subagents, "agent-f.meta.json"), "w", encoding="utf-8") as fh:
        json.dump({"agentType": "general-purpose", "description": None}, fh)
    with open(os.path.join(subagents, "agent-w.meta.json"), "w", encoding="utf-8") as fh:
        json.dump({"agentType": "general-purpose", "description": "Lane two, step 2"}, fh)


SHARED = ("build_s", "build_wait_s", "question_s", "long_wait_s", "user_wait_s", "other_tools_s",
          "agents_wait_s", "model_s")


def project_tree(root, junk=False, with_agents=True):
    folder = os.path.join(root, SLUG)
    write(os.path.join(folder, SESSION + ".jsonl"), MAIN, junk)
    if with_agents:
        subagents = os.path.join(folder, SESSION, "subagents")
        write(os.path.join(subagents, "agent-a.jsonl"), WORKER)
        write(os.path.join(subagents, "agent-b.jsonl"), REVIEWER)
        write(os.path.join(subagents, "agent-c.jsonl"), RESUMED)
        with open(os.path.join(subagents, "agent-b.meta.json"), "w", encoding="utf-8") as fh:
            json.dump({"agentType": "code-reviewer", "description": "Check the cart change"}, fh)
        with open(os.path.join(subagents, "agent-c.meta.json"), "w", encoding="utf-8") as fh:
            json.dump({"agentType": "general-purpose", "description": "Storage lane, step 1"}, fh)
    return folder


def saved_lines(path):
    if not os.path.exists(path):
        return 0
    with open(path, encoding="utf-8") as fh:
        return len(fh.read().splitlines())


def run(root, *args, env=None):
    proc = subprocess.run([sys.executable, SCRIPT, "--projects-root", root, "--project", PROJECT, *args],
                          capture_output=True, encoding="utf-8", errors="replace",
                          env=dict(os.environ, **(env or {})))
    try:
        data = json.loads(proc.stdout)
    except ValueError:
        data = None
    return proc.returncode, data, proc.stderr


def main():
    pyhook.cli(__doc__)
    failures, total = [], 0

    def check(name, condition, detail=""):
        nonlocal total
        total += 1
        if not condition:
            failures.append(f"{name}: {detail}")

    with tempfile.TemporaryDirectory(prefix="measure-") as root:
        project_tree(root)
        history = os.path.join(root, "history.jsonl")
        code, data, err = run(root, "--json", "--history", history)
        check("runs on the latest session", code == 0 and data is not None, f"exit {code}, stderr {err[:300]}")
        if data:
            m = data["measurement"]
            expected = {
                "session": SESSION,
                "agents": 3,
                "reviews": 1,
                "build_calls": 2,
                "build_s": 160,
                "build_wait_s": 70,                 # sleep 30 s, Monitor 40 s
                "question_s": 300,
                "long_wait_s": 300,
                "user_wait_s": 610,
                "wall_s": 1910,
                "agent_s": 1470,                    # the resumed agent's 30 s gap is not work
                "idle_s": 410,                      # 0-100 and 1600-1910: no agent running
                "agents_wait_s": 300,
                "resume_wait_s": 30,
            }
            for key, value in expected.items():
                check(f"measures {key}", m.get(key) == value, f"got {m.get(key)!r}, want {value!r}")
            parts = m.get("work_s", 0)
            check("work time is every transcript minus the foreground agent call",
                  parts == 1910 + 1470 - 490, f"got {parts}")
            check("model time is what no tool and no wait took",
                  m.get("model_s") == parts - 160 - 70 - 300 - 300 - 610 - 300 - 11, f"got {m.get('model_s')}")
            check("the shared rows add up to the work time", sum(m.get(k) or 0 for k in SHARED) == parts,
                  f"got {sum(m.get(k) or 0 for k in SHARED)} of {parts}")
            longest = (data.get("longest_waits") or [{}])[0]
            check("the longest wait is named with its command",
                  longest.get("s") == 300 and "git commit" in longest.get("what", ""), f"got {longest}")
            check("first run has no earlier mean", data.get("previous") == {"count": 0}, f"got {data.get('previous')}")
        check("saves the measurement", saved_lines(history) == 1, f"got {saved_lines(history)} line(s)")

        code, data, _ = run(root, "--json", "--history", history)
        check("a session is never compared with itself", data is not None and data["previous"] == {"count": 0},
              f"got {data and data.get('previous')}")
        check("measuring a session again replaces its line", saved_lines(history) == 1,
              f"got {saved_lines(history)} line(s)")

        later = os.path.join(root, SLUG, "99999999-2222-3333-4444-555555555555.jsonl")
        write(later, [prompt(0, "a small fix"), call(5, "x1", "Bash", command="cargo test -p shop"),
                      result(65, "x1"), reply(70)])
        code, data, _ = run(root, "--json", "--history", history)
        check("a newer session is the default and compares with the earlier one",
              data is not None and data["measurement"]["session"].startswith("9999")
              and data["previous"].get("count") == 1 and data["previous"].get("build_calls") == 2,
              f"got {data and data.get('previous')}")
        check("each session keeps its own line", saved_lines(history) == 2, f"got {saved_lines(history)} line(s)")

        code, data, _ = run(root, "--json", "--no-save", "--history", os.path.join(root, "none.jsonl"))
        check("--no-save writes nothing", code == 0 and not os.path.exists(os.path.join(root, "none.jsonl")))

        code, data, err = run(root, "--json", "--no-save", "--session", "nope")
        check("an unknown session is refused with exit 2", code == 2 and "nope" in err, f"exit {code}, {err[:200]}")

        code, text, _ = run(root, "--no-save")
        check("the default output is text, not JSON", code == 0 and text is None)

    with tempfile.TemporaryDirectory(prefix="measure-") as root:
        real_tree(root)
        code, data, err = run(root, "--json", "--no-save")
        check("real transcript shapes do not crash", code == 0 and data is not None, f"exit {code}, {err[-300:]}")
        if data:
            m = data["measurement"]
            expected = {
                "wall_s": 1710,
                "agents": 2,
                "reviews": 0,
                "build_calls": 3,                   # k3, the forked agent's, the background one
                "build_s": 361,
                "build_wait_s": 398,                # a subagent waiting for its own background builds
                "long_wait_s": 180,                 # not the forked /verify
                "user_wait_s": 595,                 # the reply after a queue entry, not reduced by a compaction
                "resume_wait_s": 180,               # only the coordinator's message
                "agents_wait_s": 410,
                "other_tools_s": 7,                 # commit, ls, grep: none is a build or a wait
                "agent_s": 840,
                "work_s": 2160,                     # the forked skill's 390 s counted once
                "model_s": 209,
                "idle_s": 690,
            }
            for key, value in expected.items():
                check(f"real shapes: {key}", m.get(key) == value, f"got {m.get(key)!r}, want {value!r}")
            check("real shapes: the shared rows add up to the work time",
                  sum(m.get(k) or 0 for k in SHARED) == m.get("work_s"),
                  f"got {sum(m.get(k) or 0 for k in SHARED)} of {m.get('work_s')}")
            waits = data.get("longest_waits") or []
            check("a forked skill is not listed as a wait", [w.get("s") for w in waits] == [180], f"got {waits}")
        code, _, err = run(root, "--no-save", env={"PYTHONIOENCODING": "cp1252"})
        check("the text report prints a non-ASCII command on a code-page console", code == 0, f"exit {code}, {err[-200:]}")

        history = os.path.join(root, "history.jsonl")
        with open(history, "w", encoding="utf-8") as fh:
            fh.write("{broken line kept\n")
            fh.write(json.dumps({"version": 0, "session": "old", "work_s": 10, "build_s": 5}) + "\n")
        code, data, _ = run(root, "--json", "--history", history)
        check("a record of another version is not averaged", data is not None and data["previous"] == {"count": 0},
              f"got {data and data.get('previous')}")
        with open(history, encoding="utf-8") as fh:
            kept = fh.read()
        check("saving keeps lines it cannot read", "{broken line kept" in kept and '"old"' in kept, kept[:200])

    with tempfile.TemporaryDirectory(prefix="measure-") as root:
        project_tree(root, junk=True, with_agents=False)
        code, data, err = run(root, "--json", "--no-save")
        check("a broken line is skipped, not fatal", code == 0 and data is not None, f"exit {code}, {err[:200]}")
        if data:
            m = data["measurement"]
            check("no agents means no idle figure", m.get("agents") == 0 and m.get("idle_s") is None,
                  f"got agents {m.get('agents')}, idle {m.get('idle_s')}")

    with tempfile.TemporaryDirectory(prefix="measure-") as root:
        code, data, err = run(root, "--json", "--no-save")
        check("a project with no transcripts is refused with exit 2", code == 2 and err, f"exit {code}")

    for failure in failures:
        print("FAIL", failure)
    sys.exit(pyhook.finish("measure-implementation", len(failures), total, has_windows_form=False))


if __name__ == "__main__":
    main()
