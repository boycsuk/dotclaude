---
name: resume-context
description: Rebuilds project context at the start of a session by reading CLAUDE.md, recent CHANGELOG entries, git log, and any work in flight (a SPEC.md, unfinished design units, unmerged branches). Use when opening a new session on an ongoing project or returning after a break. For summarizing the current uncommitted diff specifically, use changes instead.
model: haiku
context: fork
background: false
allowed-tools: Bash(git rev-parse:*) Bash(git log:*) Bash(git status:*) Bash(git branch:*) Read Glob
---

# Resume Context

## 1. Read project state

Every git step here runs with the **Bash tool**, never as an injected `!` block: an injected command that exits non-zero aborts the whole skill, and outside a git repository every git command does (exit 128). A failing git step is never fatal; report it and go on.

1. `git rev-parse --is-inside-work-tree`. If it fails, the folder is **not a git repository**: say so in the summary, skip every other git step in this skill (here and in step 2), and continue with the files.
2. `git status` for the working tree and the branch.
3. `git log --oneline -10`. In a repository with no commits yet it fails (exit 128): report "no commits yet".

Then read the project docs with the **Read tool** (not shell `cat`/`head`/`test` — those are not portable to Windows and trip the permission matcher):
- Read `CLAUDE.md` if it exists.
- Read the first ~50 lines of `CHANGELOG.md` if it exists.

A missing file just returns an error from Read — skip it and move on; do not treat it as fatal.

Rules load themselves — the central ones in `~/.claude/rules/` (always-on ones are already in context; `paths:`-scoped ones attach when you read a matching file) and any the project adds in `.claude/rules/`. Do not go looking for them.

## 2. Look for work in flight

Each of these is optional; skip silently whatever is absent.

- **Specs**: Glob `SPEC*.md` at the project root (written by `/plan-feature`, meant to be implemented in a later session). For each, Read only its "Steps in order" and "Open questions" sections.
- **Design units**: if `docs/design/README.md` exists, Read only its component and screen status tables and list the rows whose status is not `verified`.
- **Unmerged branches**: only inside a git repository with commits. Run `git branch --list main master` with the Bash tool, then `git branch --no-merged main` (or `master`); if neither exists or the command fails, skip this.

## 3. Summarize for the user

Return a summary in four blocks:

- **Current state**: branch, recent commits (or "no commits yet"), files not committed — or "not a git repository" when step 1 found none.
- **Recent relevant changes**: from the CHANGELOG `[Unreleased]` section and the latest released entries.
- **Active architectural decisions**: from CLAUDE.md — the `WHY` section in template-derived projects, or whatever section documents decisions and constraints otherwise. Omit this block only if CLAUDE.md has neither.
- **Work apparently in progress**: inferred from `git status` + last commit message, plus step 2: each spec with its next step and open questions, design units not yet `verified`, unmerged branches. One line each.

If auto-memory notes appear in your context, weave the relevant ones into the summary — do not go looking for them on disk.

Keep the summary scannable: bullets, no prose paragraphs.
