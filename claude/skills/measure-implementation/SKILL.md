---
name: measure-implementation
description: Measures where one Claude Code session's implementation time went — building and testing, waiting for builds, permission-like waits, the user, the main thread idle while agents work, agents waiting to be resumed, the model's own work, and hours with no agent running — across the main thread and all its subagents, and compares it with the mean of the project's earlier sessions (which the measure-session hook records at every session's end). Use when the user asks how long an implementation took, why it was slow, whether a change in the way of working helped, or to compare sessions.
allowed-tools: Bash(python3 ~/.claude/skills/measure-implementation/scripts/measure.py*) Read
---

# Measure implementation

Run the measuring script from the project root and explain its table. It reads the session's transcript (`~/.claude/projects/<project>/<session>.jsonl`) and its subagents' (`<session>/subagents/*.jsonl`), so it needs no setup and changes nothing in the project.

The central `measure-session` hook runs the same script when every session ends and adds its line to `~/.claude/measurements/<project>.jsonl`, so the history is complete without anyone asking; this skill is how the user reads it.

## 1. Run it

```
python3 ~/.claude/skills/measure-implementation/scripts/measure.py
```

- With no arguments it measures the most recently written session of the current project — usually the one still running — and saves its line; the hook replaces that line with the whole session when it ends.
- `--session <id>` measures another session; `--no-save` measures without saving; `--top <n>` lists more of the longest waits and builds; `--json` prints the raw figures.
- Exit 2 means there was nothing to measure (no transcripts for this folder, or an unknown session id): say so and show the folder it looked in.

## 2. Read the table

Every row sums the main thread and every subagent. The rows with a share add up to the work time; the last two are outside it.

| Row | What it is | What a high value suggests |
|---|---|---|
| build and test | Bash calls running a build or test program (cargo, npm/pnpm/yarn test, pytest, go test, gradle, make…) | Builds per fix rather than per stretch, the full suite or every target in the loop, the slow test kind (`rules/tests.md`) |
| waiting for a build | `sleep`/`until` loops, and a subagent's wait between starting a background build and its notice | A build that could have run in the foreground, or too little else to do meanwhile |
| questions to the user | AskUserQuestion calls, until answered | Decisions that could have been decided and recorded |
| long waits (approval?) | Any other call that took over 2 minutes | Most often a permission prompt nobody answered (a hook's `ask`, an unlisted command); the list of longest waits names them |
| the user replying | The main thread's wait before each message the user sent | — |
| other tools | Every other call | — |
| main idle: agents working | The main thread's long waits with no call open, ending in an agent's notice | Normal while agents work; large with few agents means the lead waited |
| model: read, think, write | What is left | The real work; cutting the others is what shortens an implementation |
| agents waiting to resume | Gaps before a subagent was sent its next message (outside work) | Lanes left idle between steps |
| no agent running | Main-thread time with no subagent alive (outside work; sessions with agents only) | Hand-offs that waited on a decision, a merge or the user |

A forked skill (such as `/verify`) and a foreground Agent call are counted once, through the subagent that ran them. The rightmost column is the mean share of work in the project's earlier sessions (mean hours for the rows outside work). The list of longest builds names builds that ran for hours: one that long most likely waited on an approval.

## 3. Report

Lead with the two or three largest avoidable parts and what each suggests, then the comparison with the earlier sessions (empty on a project's first measurement). Name the longest waits and builds with their commands. Keep it to what the figures show: a long wait is "likely a permission prompt", not a proven one, unless the transcript says so.

## Limits

- Times come from the transcripts' timestamps; a gap is measured from the latest time seen, so a compaction summary stamped earlier cannot make one negative. A call still open when a transcript ends counts as the model's time.
- What counts as a build is the program at the start of each command of a shell line, from a fixed list; a project's own wrapper script counts only if its name is on it.
- A session interrupted and resumed in another session is two measurements; means compare only measurements made by the same version of the script.
