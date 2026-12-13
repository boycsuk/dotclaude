#!/usr/bin/env python3
"""Measure where one Claude Code session's implementation time went.

Lives in a FILE, not an inline `python3 -c`, because the central
guard-destructive hook blocks inline interpreters. Run from the project root:

    python3 ~/.claude/skills/measure-implementation/scripts/measure.py [--session ID] [--json] [--no-save]

Reads the session's transcript and its subagents' transcripts
(~/.claude/projects/<project>/<session>.jsonl and <session>/subagents/*.jsonl),
times every tool call from its request to its result, and every gap the
transcripts show, and splits the work into building and testing, waiting for a
build, questions to the user, long waits (most often a permission prompt
nobody answered yet), the user's own replies, the main thread idle while agents
work, other tools, and what is left: the model reading, thinking and writing.
Each measurement is one line of ~/.claude/measurements/<project>.jsonl, replaced
when the session is measured again, and is compared with the mean of the
project's other sessions measured the same way.

Exit 2 when there is nothing to measure; a broken transcript line is skipped.
"""

import argparse
import glob
import json
import os
import re
import sys
from datetime import datetime

sys.dont_write_bytecode = True

VERSION = 2
LONG_WAIT_S = 120
SEGMENT = re.compile(r"&&|\|\||[;|\n]")
PREFIX = re.compile(r"^\s*\(?\s*(?:(?:[A-Za-z_][A-Za-z0-9_]*=\S*|time|env|nice|command|timeout\s+\S+"
                    r"|nix\s+develop\s+-c)\s+)*")
BUILD_PROGRAMS = {"cargo", "cargo-nextest", "cargo-slot.sh", "merge-check.sh", "pytest", "tox", "jest", "vitest",
                  "tsc", "mvn", "mvnw", "gradle", "gradlew", "make", "ctest", "ninja", "xcodebuild"}
BUILD_SUBCOMMANDS = {"npm": {"test", "build", "check", "lint"}, "pnpm": {"test", "build", "check", "lint"},
                     "yarn": {"test", "build", "check", "lint"}, "bun": {"test", "build", "check", "lint"},
                     "go": {"build", "test", "vet"}, "dotnet": {"build", "test"}, "swift": {"build", "test"}}
WAIT_PROGRAMS = {"sleep", "until", "while"}
SHELLS = {"bash", "sh", "zsh"}
NOTICE = re.compile(r"\s*(<task-notification>|\[SYSTEM NOTIFICATION|<system-reminder>|Another Claude session)")
REVIEW = re.compile(r"\breview|\brevis", re.I)
REVIEW_START = re.compile(r"\W*(review|revis)", re.I)
SENDERS = {"human": "prompt", "coordinator": "prompt", "task-notification": "notice", "peer": "notice"}
BACKGROUND_WAIT_TOOLS = {"Monitor", "TaskOutput", "BashOutput"}
SPAWNING_TOOLS = {"Agent", "Task", "Skill"}
SHARED = ("build_s", "build_wait_s", "question_s", "long_wait_s", "user_wait_s", "other_tools_s",
          "agents_wait_s", "model_s")
NUMBERS = ("wall_s", "work_s", "agent_s", "agents", "reviews", "build_calls", "resume_wait_s", "idle_s") + SHARED


def stamp(value):
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def events(path):
    """The transcript's entries that carry a timestamp, in file order; broken lines are skipped."""
    out = []
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            if isinstance(entry, dict) and stamp(entry.get("timestamp")) is not None:
                out.append(entry)
    return out


def message(entry):
    value = entry.get("message")
    return value if isinstance(value, dict) else {}


def parts(entry):
    content = message(entry).get("content")
    return [p for p in content if isinstance(p, dict)] if isinstance(content, list) else []


def said(entry):
    """("prompt", text) for a message someone sent, ("notice", text) for one nobody typed, else None.

    The entry's `origin` says who sent it when it is there (the coordinator's
    message to a subagent is stored as a meta entry); without one, the words
    tell a notice. Compaction summaries, other meta entries and tool results
    are none of these.
    """
    if entry.get("type") != "user" or entry.get("isCompactSummary"):
        return None
    origin = entry.get("origin")
    sender = origin.get("kind") if isinstance(origin, dict) else None
    if entry.get("isMeta") and sender not in SENDERS:
        return None
    content = message(entry).get("content")
    if isinstance(content, str):
        text = content
    elif isinstance(content, list) and not any(p.get("type") == "tool_result" for p in parts(entry)):
        text = " ".join(str(p.get("text", "")) for p in parts(entry) if p.get("type") == "text")
    else:
        return None
    if sender in SENDERS:
        return SENDERS[sender], text
    return ("notice" if NOTICE.match(text) else "prompt"), text


def programs(command):
    """(program, next word) for each simple command of a shell line."""
    out = []
    for segment in SEGMENT.split(command):
        words = PREFIX.sub("", segment).split()
        if words and words[0] in SHELLS and len(words) > 1 and not words[1].startswith("-"):
            words = words[1:]
        if words:
            out.append((os.path.basename(words[0]), words[1] if len(words) > 1 else ""))
    return out


def kind(name, tool_input):
    if name in ("Agent", "Task") and not tool_input.get("run_in_background"):
        return "agent"
    if name == "AskUserQuestion":
        return "question"
    if name in BACKGROUND_WAIT_TOOLS:
        return "build_wait"
    if name == "Bash":
        found = programs(str(tool_input.get("command", "")))
        if any(p in BUILD_PROGRAMS or word in BUILD_SUBCOMMANDS.get(p, ()) for p, word in found):
            return "build"
        if any(p in WAIT_PROGRAMS for p, _ in found):
            return "build_wait"
    return "other"


def describe(name, tool_input):
    """A short name for a call, for the lists of longest waits and builds."""
    text = (tool_input.get("command") or tool_input.get("skill") or tool_input.get("description")
            or tool_input.get("file_path") or "")
    return f"{name}: {' '.join(str(text).split())[:120]}"


def transcript(path, subagent=False):
    """Span, calls and gaps of one transcript.

    Gaps are measured from the latest time seen, so a compaction summary
    stamped earlier never makes one negative. A gap before a prompt is the
    user replying in the main thread and the caller resuming a subagent; a gap
    before a notice with no call open is waiting on background work; in the
    main thread a long gap with no call open before anything else (a queue
    entry, an attachment) is idle, unless a prompt follows it.
    """
    entries = events(path)
    if not entries:
        return None
    times = [stamp(e["timestamp"]) for e in entries]
    gaps = {"prompt": 0.0, "notice": 0.0, "idle": 0.0}
    calls, open_calls, first_prompt, latest = [], {}, None, times[0]
    for index, entry in enumerate(entries):
        t = times[index]
        gap = max(0.0, t - latest)
        latest = max(latest, t)
        what = said(entry)
        if what and what[0] == "prompt":
            if first_prompt is None:
                first_prompt = what[1]
            else:
                gaps["prompt"] += gap
        elif what and what[0] == "notice":
            if not open_calls:
                gaps["notice"] += gap
        elif entry.get("type") not in ("assistant", "user") and not open_calls:
            following = next((said(e) for e in entries[index + 1:] if e.get("type") in ("assistant", "user")), None)
            if following and following[0] == "prompt":
                gaps["prompt"] += gap
            elif not subagent and gap >= LONG_WAIT_S:
                gaps["idle"] += gap
        for part in parts(entry):
            ident = part.get("id") if part.get("type") == "tool_use" else part.get("tool_use_id")
            if not isinstance(ident, str):
                continue
            if part.get("type") == "tool_use":
                tool_input = part.get("input") if isinstance(part.get("input"), dict) else {}
                open_calls[ident] = {"start": t, "name": part.get("name"), "kind": kind(part.get("name"), tool_input),
                                     "background": bool(tool_input.get("run_in_background")),
                                     "label": describe(part.get("name"), tool_input)}
            elif part.get("type") == "tool_result" and ident in open_calls:
                done = open_calls.pop(ident)
                done["end"] = max(t, done["start"])
                calls.append(done)
    start, end = min(times), max(times)
    resume = gaps["prompt"] if subagent else 0.0
    return {"span": end - start - resume, "start": start, "end": end, "calls": calls, "gaps": gaps,
            "subagent": subagent, "first_prompt": first_prompt or ""}


def is_review(path, agent):
    """A code-reviewer agent, or one whose launch description (or, without one, first words) says review."""
    try:
        with open(path[: -len(".jsonl")] + ".meta.json", encoding="utf-8") as fh:
            meta = json.load(fh)
    except (OSError, ValueError):
        meta = None
    if isinstance(meta, dict) and (meta.get("agentType") or meta.get("description")):
        return meta.get("agentType") == "code-reviewer" or bool(REVIEW.search(str(meta.get("description") or "")))
    return bool(REVIEW_START.match(agent["first_prompt"]))


def covered(spans, start, end):
    """Seconds of [start, end] covered by at least one of the spans."""
    total, cursor = 0.0, start
    for s, e in sorted((max(s, start), min(e, end)) for s, e in spans):
        if e <= max(s, cursor):
            continue
        total += e - max(s, cursor)
        cursor = e
    return total


def measure(main_path, top=5):
    """The measurement, the longest waits and the longest builds of a session, or (None, [], [])."""
    main = transcript(main_path)
    if main is None:
        return None, [], []
    folder = os.path.splitext(main_path)[0]
    agents, reviews = [], 0
    for path in sorted(glob.glob(os.path.join(folder, "subagents", "*.jsonl"))):
        agent = transcript(path, subagent=True)
        if agent is not None:
            agents.append(agent)
            reviews += is_review(path, agent)
    starts = [a["start"] for a in agents]
    spent = {"build": 0.0, "build_wait": 0.0, "question": 0.0, "agent": 0.0, "long_wait": 0.0, "other": 0.0}
    builds, waits, build_calls = [], [], 0
    for call in (c for t in [main] + agents for c in t["calls"]):
        took = call["end"] - call["start"]
        what = call["kind"]
        if call["name"] in SPAWNING_TOOLS and not call["background"] \
                and any(call["start"] <= s <= call["end"] for s in starts):
            what = "agent"
        elif what == "other" and took >= LONG_WAIT_S and not call["background"]:
            what = "long_wait"
            waits.append((took, call["label"]))
        if what == "build":
            build_calls += 1
            builds.append((took, call["label"]))
        spent[what] += took
    background = sum(a["gaps"]["notice"] for a in agents)
    agents_wait = main["gaps"]["notice"] + main["gaps"]["idle"]
    user_wait = main["gaps"]["prompt"]
    work = sum(t["span"] for t in [main] + agents) - spent["agent"]
    result = {
        "version": VERSION,
        "session": os.path.basename(folder),
        "started": datetime.fromtimestamp(main["start"]).astimezone().isoformat(timespec="minutes"),
        "wall_s": main["end"] - main["start"],
        "work_s": work,
        "agent_s": sum(a["span"] for a in agents),
        "agents": len(agents),
        "reviews": reviews,
        "build_calls": build_calls,
        "build_s": spent["build"],
        "build_wait_s": spent["build_wait"] + background,
        "question_s": spent["question"],
        "long_wait_s": spent["long_wait"],
        "user_wait_s": user_wait,
        "other_tools_s": spent["other"],
        "agents_wait_s": agents_wait,
        "resume_wait_s": sum(a["gaps"]["prompt"] for a in agents),
        "idle_s": (main["end"] - main["start"]
                   - covered([(a["start"], a["end"]) for a in agents], main["start"], main["end"])) if agents else None,
    }
    rounded = {k: (round(v) if isinstance(v, float) else v) for k, v in result.items()}
    rounded["model_s"] = rounded["work_s"] - sum(rounded[k] for k in SHARED if k != "model_s")

    def listed(items):
        return [{"s": round(took), "what": label} for took, label in sorted(items, reverse=True)[:top]]
    return rounded, listed(waits), listed(builds)


def load_history(path):
    """(the file's lines, the records among them) — lines that are no record are kept as they are."""
    if not os.path.exists(path):
        return [], []
    lines, records = [], []
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.rstrip("\n")
            if not line:
                continue
            try:
                record = json.loads(line)
            except ValueError:
                record = None
            record = record if isinstance(record, dict) and record.get("session") else None
            lines.append((line, record))
            if record:
                records.append(record)
    return lines, records


def summary(records):
    """Mean hours and mean shares of work of the records measured by this version."""
    same = [r for r in records if r.get("version") == VERSION]
    out = {"count": len(same)}
    for key in NUMBERS:
        values = [r[key] for r in same if isinstance(r.get(key), (int, float))]
        if values:
            out[key] = round(sum(values) / len(values), 1)
    for key in SHARED:
        shares = [r[key] / r["work_s"] for r in same
                  if isinstance(r.get(key), (int, float)) and isinstance(r.get("work_s"), (int, float)) and r["work_s"]]
        if shares:
            out[key + "_share"] = round(sum(shares) / len(shares), 3)
    return out


def save(path, lines, measurement):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    kept = [line for line, record in lines if not record or record.get("session") != measurement["session"]]
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        for line in kept + [json.dumps(measurement)]:
            fh.write(line + "\n")
    os.replace(tmp, path)


def default_history(main_path):
    """~/.claude/measurements/<the transcript's project folder>.jsonl, named as Claude Code named that folder."""
    project = os.path.basename(os.path.dirname(os.path.abspath(main_path)))
    return os.path.join(os.path.expanduser("~"), ".claude", "measurements", project + ".jsonl")


def record(main_path, history=None):
    """Measure the session whose main transcript is `main_path` and save it; None when there is nothing to measure.

    The measure-session hook calls this on SessionEnd.
    """
    measurement, _, _ = measure(main_path)
    if measurement is not None:
        path = history or default_history(main_path)
        save(path, load_history(path)[0], measurement)
    return measurement


def hours(seconds):
    return "-" if seconds is None else f"{seconds / 3600:.2f} h"


def text_report(measurement, previous, longest, builds):
    work = measurement["work_s"] or 1
    lines = [f"session {measurement['session']} started {measurement['started']}",
             f"wall {hours(measurement['wall_s'])}, work {hours(measurement['work_s'])} "
             f"(main thread plus {measurement['agents']} agents, {measurement['reviews']} of them reviews)",
             "",
             f"{'part':<27}{'this session':>13}{'share':>8}{'mean of ' + str(previous['count']) + ' earlier':>20}"]
    rows = [("build and test", "build_s"), ("waiting for a build", "build_wait_s"),
            ("questions to the user", "question_s"), ("long waits (approval?)", "long_wait_s"),
            ("the user replying", "user_wait_s"), ("other tools", "other_tools_s"),
            ("main idle: agents working", "agents_wait_s"), ("model: read, think, write", "model_s"),
            ("agents waiting to resume", "resume_wait_s"), ("no agent running", "idle_s")]
    for label, key in rows:
        value = measurement[key]
        if key in SHARED:
            share = f"{100 * value / work:.0f} %"
            mean = f"{100 * previous[key + '_share']:.0f} %" if key + "_share" in previous else "-"
        else:
            share, mean = "", hours(previous.get(key)) if key in previous else "-"
        lines.append(f"{label:<27}{hours(value):>13}{share:>8}{mean:>20}")
    lines.append(f"{'build calls':<27}{measurement['build_calls']:>13}{'':>8}{previous.get('build_calls', '-')!s:>20}")
    lines.append(f"builds per transcript {measurement['build_calls'] / (measurement['agents'] + 1):.1f}")
    lines.append("agents waiting to resume and no agent running are outside the work time; the shares add up to it")
    for title, items in (("longest waits (over 2 min, not a build: often a prompt nobody answered)", longest),
                         ("longest builds (a very long one may have waited on an approval)", builds)):
        if items:
            lines.append("")
            lines.append(title)
            lines.extend(f"  {w['s'] / 60:6.1f} min  {w['what']}" for w in items)
    return "\n".join(lines)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--project", default=os.getcwd(), help="project folder (default: the current one)")
    ap.add_argument("--projects-root", default=os.path.join(os.path.expanduser("~"), ".claude", "projects"))
    ap.add_argument("--session", help="session id (default: the most recently written one)")
    ap.add_argument("--history", help="history file (default: ~/.claude/measurements/<project>.jsonl)")
    ap.add_argument("--no-save", action="store_true", help="do not add this measurement to the history")
    ap.add_argument("--json", action="store_true", help="print JSON instead of a table")
    ap.add_argument("--top", type=int, default=5, help="how many of the longest waits and builds to list")
    args = ap.parse_args()

    slug = re.sub(r"[^A-Za-z0-9]", "-", os.path.abspath(args.project))
    folder = os.path.join(args.projects_root, slug)
    if args.session:
        main_path = os.path.join(folder, args.session + ".jsonl")
        if not os.path.isfile(main_path):
            print(f"no transcript for session {args.session} in {folder}", file=sys.stderr)
            return 2
    else:
        found = sorted(glob.glob(os.path.join(folder, "*.jsonl")), key=os.path.getmtime)
        if not found:
            print(f"no session transcripts in {folder}", file=sys.stderr)
            return 2
        main_path = found[-1]

    measurement, longest, builds = measure(main_path, args.top)
    if measurement is None:
        print(f"nothing to measure in {main_path}", file=sys.stderr)
        return 2
    history = args.history or default_history(main_path)
    lines, records = load_history(history)
    previous = summary([r for r in records if r.get("session") != measurement["session"]])
    if not args.no_save:
        save(history, lines, measurement)
    if args.json:
        print(json.dumps({"measurement": measurement, "previous": previous, "longest_waits": longest,
                          "longest_builds": builds, "history": history}))
    else:
        print(text_report(measurement, previous, longest, builds))
    return 0


if __name__ == "__main__":
    sys.exit(main())
