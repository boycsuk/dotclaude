# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

`dotclaude` is the **source of truth** for a portable Claude Code setup. It does not produce a runtime artifact — it produces files that get copied into `~/.claude/` (the user's global Claude Code config) and from there into individual projects via the `/init-project` skill.

There is no build, no test suite, no linter. The "release" is `./install.sh` (or `install.ps1`) on a developer's machine, plus `git push`. Treat changes as if they were live config: a broken `settings.json` or hook script breaks every project that later runs `/init-project`.

## Layout — what lives where, and why

**Two-tier model (centralized core + per-project surface).** The reusable
artifacts — hooks, agents, skills, rules, output-styles — are CENTRAL: they
live in `claude/`, `install.sh` copies them into `~/.claude/`, and the
harness applies them to every project automatically. Improving the master repo
and re-running `install.sh` propagates to all projects at once — no per-project
update. Only the project-specific surface (CLAUDE.md, docs/, a settings stub,
scaffolds) is deployed per project by `/init-project`. See DESIGN.md §23.

```
dotclaude/
├── install.sh / install.ps1     # bootstrap: installs claude/ into ~/.claude/ (MERGES settings)
├── CLAUDE.md                    # ← THIS FILE (project guide for Claude Code)
├── DESIGN.md                    # rationale for every architectural choice
├── README.md                    # human-facing install/usage doc
├── check.py                     # the coherence validator — run before EVERY commit
├── scripts/smoke-guards.py      # run by both installers last: each guard must block a canned case through its wired command
├── scripts/sandbox-readiness.py # then one line: can the optional Bash sandbox run here, and the install command if not (never installs)
├── tests/                       # the behavioural net (see "Operating in this repo")
│   ├── <hook>-cases.py                 # one matrix per hook (pyhook.py runs them as production does)
│   ├── install-cases.py / init-seed-cases.py / mcp-merge-cases.py / …   # installer + deployer
│   ├── inject.py                       # injects one regression into a scratch copy
│   ├── check-selftest.sh               # asserts check.py fails on what it claims
│   ├── run-matrices.py                 # runs every *-cases.py (what CI runs per OS)
│   ├── run-skill-evals.py + skill-evals/  # manual only: `claude plugin eval` over the skills (real model calls)
│   └── stubs.py / pyhook.py            # portable fake binaries, PATHs and HOME isolation
├── .github/workflows/matrices.yml      # CI: check.py + every matrix on Linux, macOS, Windows
├── claude/                      # = ~/.claude/ — installed there, applies to ALL projects (no dot, so
│   │                            #   Claude Code never loads it as this repo's own config)
│   ├── settings.json            # base permissions + hooks + attribution (install resolves OS form)
│   ├── hooks/                   # one .py per hook (+ _lib/ helpers, + the statusline script)
│   ├── agents/                  # researcher, code-reviewer, debugger, db-inspector
│   ├── rules/                   # progressive-disclosure conventions
│   ├── skills/                  # workflow skills (verify, commit, audit, update-docs, …)
│   │   └── init-project/        # the deployer skill
│   │       ├── SKILL.md                 # the router; loads a reference per phase (progressive disclosure)
│   │       ├── references/              # update-mode.md, stack-interview.md, mcp-and-db.md
│   │       └── scripts/detect-drift.py  # drift report for --update
│   ├── output-styles/           # opt-in tone/language conventions (dotclaude.md)
│   └── templates/project/       # the PER-PROJECT skeleton (deployed by /init-project; replaced wholesale on install)
│       ├── init.sh / init.ps1       # internal deployer — copies only per-project files
│       ├── CLAUDE.md.template       # per-project CLAUDE.md with {{placeholders}}
│       ├── CHANGELOG.md.template    # Keep-a-Changelog starter
│       ├── .gitignore.template
│       ├── obsolete.json            # artifacts dotclaude stopped shipping; init prunes their hook entries
│       ├── lsp-plugins.json         # official LSP plugins -> language-server binary (for --lsp=<plugin>)
│       ├── scripts/prune-obsolete.py  # the pruning, shared by init.sh and init.ps1
│       ├── scripts/update-projects.py # --update --recursive <dir>: finds every deployed project and runs init in each
│       ├── permissions/             # permission rules a flag merges into the project stub (codebase-memory-mcp)
│       ├── scripts/merge-permissions.py  # that merge, shared by init.sh and init.ps1
│       ├── mcp/                     # one fragment per MCP server (xcode, playwright, codebase-memory-mcp);
│       │                            # ./.mcp.json is COMPOSED from these, never copied
│       ├── scaffolds/               # infra templates (Dockerfile, compose, deploy.sh, …)
│       ├── docs/                    # portable contract docs (backend.md, user-stories.md, conventions.md, README.md)
│       └── .claude/
│           ├── settings.json        # per-project STUB (base config is central; this only ADDS, e.g. MCP perms)
│           └── settings.local.json.example  # personal overrides (gitignored once renamed)
```

**Two CLAUDE.md files exist intentionally.** This one (repo-level) tells Claude how to work *inside this repo*. `claude/templates/project/CLAUDE.md.template` is the per-project file that gets deployed elsewhere. Don't confuse them.

## Critical architectural constraints

### 1. The skill plans, the user executes — do not merge them back

`claude/skills/init-project/SKILL.md` deliberately does NOT run `init.sh` itself. It detects the stack, runs the interview, then **prints** the exact `bash …/init.sh [--lsp=<plugin>] [--codebase-memory] [--xcode] [--ui]` command for the user to run from a normal terminal. After the user confirms `deploy OK`, the skill resumes with `Edit` to fill placeholders.

The temptation to "just run the script from the skill" via a `!`-prefixed shell block is real and was tried — it fails reliably for reasons that are not in our control:

- The permission matcher rejects compound shell constructs (`&&`, `||`, `>`, `2>`, pipes, multiple statements), `$HOME` expansion against binaries other than `bash`, and treats exit non-zero as a fatal skill abort. References: anthropics/claude-code #16561, #43713, #14956.
- Claude Code's progressive-disclosure loader reads `.claude/rules/*.md` into context while the skill runs. That races with the file copy and produces `cp: cannot create regular file …: File exists` against paths that were just `rm -rf`'d. Reference: #35096.
- An audit of every public scaffolding skill (anthropics/skills, vercel-labs/skills, etc.) confirmed none of them attempt in-skill file deployment — they all delegate to an external script the user runs.

If you're tempted to "fix" the skill so it runs `init.sh` automatically, **don't.** Read DESIGN.md §15 first. The split is intentional.

### 2. One hook, one implementation: every hook is Python; the shell pairs that remain stay in lockstep

New hooks are a single `claude/hooks/<name>.py` (shared helpers in `hooks/_lib/`), wired as `python3 "$HOME"/.claude/hooks/<name>.py`; `install.ps1` rewrites that to the Python it verified, so one file serves both platforms (DESIGN.md §36). Each declares `# hook-kind: guard|advisory|rewrite|notice|feedback` on its first line — check.py derives the rules from it (a guard decides through `hookio.deny/ask`, an advisory hook delivers `hookio.context`, a Stop `notice` speaks only through `hookio.notice` so it never resumes the turn, a PostToolUse `feedback` hook reports through `hookio.feedback`). No hook ships as a `.sh`/`.ps1` pair any more (DESIGN.md §39); do not add one.

The pairs that remain are `install.sh` ↔ `install.ps1` and `claude/templates/project/init.sh` ↔ `init.ps1`: **when you change one, change the other in the same commit**. Diverging silently breaks Windows users; the `--pwsh` matrices are how you check, locally and in CI (`.github/workflows/matrices.yml`).

### 3. Re-running the installer must be idempotent and never touch user content

`install.sh` refreshes the central artifacts it owns in `~/.claude/{hooks,agents,skills,rules,output-styles}` by removing only the files it shipped **last time** (tracked in `~/.claude/.dotclaude-manifest`) and then copying the current set — files the user added to those directories are left alone, and files this repo stops shipping are still cleaned up. Do **not** "simplify" this back to an `rm -rf` per directory: that was the previous form and it silently deleted the user's own skills/agents/rules on every re-install (DESIGN.md §29). `claude/templates/project/` *is* replaced wholesale — nothing user-owned lives there. The base `settings.json` is **merged** into `~/.claude/settings.json` preserving the user's own keys. It does **not** touch `~/.claude/CLAUDE.md` at all — the repo's `CLAUDE.md` is this repo's maintenance guide, not user global preferences, so it is never copied out. The user can `git pull && ./install.sh` repeatedly without losing global preferences.

If you change install behaviour, preserve this: the installer owns the central artifacts, keeps the user's own settings keys (replacing only the owned `permissions`/`hooks`/`attribution`, with a backup when the user had entries there), and leaves everything else in `~/.claude/` (CLAUDE.md, projects/, credentials) untouched.

### 4. The template is a starting point, not a finished product

`claude/templates/project/.claude/` ships a neutral skeleton. Stack-specific additions (deploy-vercel skills, Django agents, etc.) belong **in each project**, not here. The bar for adding something to `claude/templates/project/` is: *every* future project would benefit. See DESIGN.md §3, §6, §13 for the reasoning.

When `/compound` (a skill inside the template) suggests promoting a project-local artifact to the global template, the workflow is:
1. Apply the change in `claude/templates/project/.claude/` here.
2. Atomic commit describing what was learned.
3. `git push`. Other machines run `git pull && ./install.sh`.

## How the pieces fit together at runtime

1. **Bootstrap / propagation.** User runs `./install.sh` in a clone of this repo. It installs the central config — `claude/{hooks,agents,skills,rules,output-styles}` and the base `settings.json` (MERGED into the user's, never clobbering their personal keys) — into `~/.claude/`, resolving the OS hook form (`.sh` on Unix, `.ps1` + PowerShell rules on Windows). It also copies `claude/templates/project/` into `~/.claude/`. **Re-running `install.sh` after a master-repo change is how the improvement reaches every project at once** — the central artifacts apply to all projects via the harness.

2. **Per-project plan.** In any project, the user opens Claude Code and types `/init-project`. The skill (`claude/skills/init-project/SKILL.md`):
   - **First-time projects only:** asks whether the user wants to describe the project up-front (SKILL.md §0). If yes, that description biases the recommended option in every subsequent question (project type, framework, Docker, deployment, MCPs, DB) — the questions and their answer sets stay the same, only the order and "(Recommended)" tag changes. If no, the interview runs neutrally. Skipped on re-runs (the description already lives in the project's CLAUDE.md). See DESIGN.md §16.
   - Detects platform (Linux/macOS/WSL → `sh`, Windows → `ps1`).
   - Detects stack from `package.json` / `pyproject.toml` / `Cargo.toml` / `go.mod` etc., or interviews via AskUserQuestion if empty.
   - Asks which MCPs to authorize (multiSelect).
   - Detects SQL stack for the `db-inspector` agent.
   - Prints the exact terminal command (`bash ~/.claude/templates/project/init.sh [--lsp=<plugin>] [--codebase-memory] [--xcode] [--ui]`) for the user to run.

3. **User executes.** From a normal terminal (not from inside Claude Code), the user runs the printed command. `init.sh` copies only the per-project files (CLAUDE.md, CHANGELOG.md, docs/, the settings.json stub, .gitignore), composes `.mcp.json` from the `mcp/` fragments the flags select (`--xcode` → xcode, `--ui` → playwright, `--codebase-memory` → codebase-memory-mcp plus its read-only tool permissions), installs the official LSP plugin at project scope for each `--lsp=<plugin>` (catalog: `lsp-plugins.json`), prunes hook entries for artifacts listed in `obsolete.json`, writes any requested scaffolds, and prints `init.sh: deploy OK`. The central hooks/agents/skills/rules/output-styles are NOT copied — they already live in `~/.claude/`. See decision 15 in DESIGN.md for why this is split from the skill.

4. **Per-project personalize.** The user returns to Claude Code and confirms. The skill resumes and fills `{{placeholders}}` in the deployed `CLAUDE.md` and `settings.json` using the `Edit` tool, then verifies the deploy.

5. **In the deployed project.** The hooks, agents, skills, rules, and output-styles come from `~/.claude/` (central) and apply automatically — they are NOT in the project. Claude Code merges the project's `.claude/settings.json` stub (MCP perms, project overrides) on top of the central `~/.claude/settings.json` (base permissions + hooks). The central hooks (verify-on-edit, guard-destructive, guard-push-main, guard-commit, guard-dependencies, guard-readonly-agents, design-gate, read-before-write, detect-secrets, comment-hygiene, sync-mirror-docs, design-sync, guard-central-config, reinject-rules, turn-end-notice, measure-session, and the code-intelligence pair code-intel-context / explore-graph-prompt) and permissions therefore apply in every project; `guard-push-main` blocks force push always and direct push to main/master unless `"allowPushToMain": true` is set in `.claude/settings.local.json` (see DESIGN.md §18). `guard-central-config` blocks editing the installed `~/.claude/` config from inside a project — edit the source in `claude/` and re-run `./install.sh` (see §23).

6. **Re-runs.** To pick up master-repo improvements to the central artifacts, the user runs `git pull && ./install.sh` in the dotclaude clone — that updates `~/.claude/` for every project at once. `/init-project --update` inside a project only re-seeds missing per-project files and drift-reports `settings.local.json.example`; it no longer refreshes hooks/agents/skills/rules (those are central). The skill still offers new `CLAUDE.md.template` bullets for the user to opt into (§1d) and offers to remove obsolete MCP servers and directories reported by `detect-drift.py` (§1e) — all asked before the deploy command is printed, so the user runs the terminal once. See DESIGN.md §19, §23.

## When to update what

| You discovered… | Edit… |
|---|---|
| A bug in the deployer | `claude/skills/init-project/SKILL.md` or `claude/templates/project/init.sh` / `init.ps1` |
| A new always-on guarantee for every project | One `claude/hooks/<name>.py` with a `# hook-kind:` line + its entry in `claude/settings.json` (`install.ps1` derives the Windows form) + `tests/<name>-cases.py` |
| A reusable workflow every project should have | New skill in `claude/skills/` |
| A convention all projects should follow | Add to the right file in `claude/rules/` (and mirror in `claude/templates/project/docs/conventions.md`) |
| A specialist agent useful everywhere | New agent in `claude/agents/` |
| A reusable tone/output convention | `claude/output-styles/dotclaude.md` (on by default: install sets `outputStyle` when absent) |
| A new flag or behavior in the deploy step | `claude/templates/project/init.sh` AND `init.ps1` (keep them in lockstep), then update `claude/skills/init-project/SKILL.md` to mention the flag in the printed command |
| A new portable doc convention every project should seed | `claude/templates/project/docs/` (the seed) + entry in `claude/skills/update-docs/SKILL.md` (the maintainer) |
| A change to the `--update` re-deploy or drift-reconciliation flow | `claude/templates/project/init.sh` AND `init.ps1` (in lockstep) + `claude/skills/init-project/references/update-mode.md` §1b/§1c/§1d/§1e |
| Anything stack-specific | **Stop.** It probably belongs in the project, not the template |

## Non-obvious decisions worth re-reading

DESIGN.md captures the reasoning behind every structural choice — read it before any architecture-level change. The ones most likely to bite you if you skip it:

- §2: one neutral template + interview, not stack variants.
- §3: progressive disclosure via `rules/`. Keep `CLAUDE.md.template` under 200 lines.
- §5: hooks parse JSON via `python3 -c`, not `jq`. Don't reintroduce `jq`.
- §7: model selection — `inherit` everywhere except mechanical components (verify, changes, resume-context) which override to Haiku. `researcher` inherits (architectural synthesis is reasoning; quick lookups go to the built-in Explore agent). Do NOT downgrade reasoning-heavy agents. Reasoning agents (`researcher`, `debugger`, `code-reviewer`) also pin `effort: high` in frontmatter; `db-inspector` inherits both model and effort. **A skill's `model:` applies to the rest of the caller's turn unless it also sets `context: fork`** — that is why `verify`, `changes` and `resume-context` fork, and check.py fails a skill that pins a model without forking (DESIGN.md §27).
- §9: Bash runs allow-by-default (`allow: ["Bash", …]`); the `deny` list + the `guard-destructive` hook (matches ALL Bash, blocks RCE/inline interpreters) are the safety net. `ask` still gates impactful ops (push, dep installs, chmod). Revised 2026-07-09 — see the §9 note before touching permissions.
- §10: hooks are deterministic guarantees, not advisory. If safety is non-negotiable, it goes in a hook, not in `CLAUDE.md`.
- §13 (superseded): Serena and Graphify were removed, and `--serena` is now an unknown flag (exit 9). Their hook entries in old projects are pruned through `claude/templates/project/obsolete.json` on every deploy — when you retire any artifact, add it there (check.py fails if an entry still names something shipped).
- §14: `db-inspector` is an agent (not a skill, not only the MCP) and is read-only by allow/denylist enforced in its prompt.
- §17: portable `docs/` seeded for every project (backend.md + user-stories.md + conventions.md + README.md; the visual contract is `docs/design/`, created by `/implement-ui`, §46) and maintained via `/update-docs`; each doc is self-maintained for editors without skills. `conventions.md` is the repo-versioned copy of the coding conventions — present in every clone, unlike the personal `~/.claude/rules/` — so non-Claude-Code tools follow the same conventions. Coverage-over-depth: every capability listed, even briefly.
- §18: `guard-push-main` is opt-out via `"allowPushToMain": true` in `.claude/settings.local.json` (gitignored). Force push stays blocked regardless, and a push that publishes or deletes a tag asks the user (the opt-out does not cover tags).
- §19/§23: after centralization (§23), `init.sh --update` only seeds missing per-project files and drift-reports `settings.local.json.example`; the old three-class hook/agent/skill/rule refresh is gone (those update via `git pull && ./install.sh`). `/init-project` still diffs CLAUDE.md bullets for non-destructive reconciliation.

## Operating in this repo

- **Run `python3 check.py` before every commit.** It is the closest thing this repo has to a test suite: one check per duplication the architecture requires (`.sh`/`.ps1` pairs, `.py` hook kinds and wiring, the obsolete manifest, the LSP catalog, documented opt-outs, `install.ps1` deriving its rules from `settings.json`, doc inventories, shared extension globs, no inline interpreters in skills, hook wiring — no `if` gates, every shipped hook wired, the advisory delivery channel — that each safety hook still HAS a matrix (it never runs one) and guard-push-main's known-bypass cases, DESIGN.md's structural headings, JSON validity, and script syntax: `bash -n` on every `.sh`, a static ban on heredocs inside `$( )` that `bash -n` on bash 4.2+ cannot see, every `.py` compiled, and `.ps1` parsed when `pwsh` is on PATH and kept ASCII-only, since Windows PowerShell 5.1 reads a BOM-less script in the ANSI code page). `.sh`/`.ps1` pairs are checked for existence only; their behaviour agrees only as far as the `--pwsh` matrices show. It prints its own check count on every run, so don't hard-code that number here or in DESIGN.md — a stale count is the same drift this validator exists to catch. It exists because prose asking for lockstep did not hold — four of five spot-checked duplications had already diverged. See DESIGN.md §25.
- **After touching a safety hook, run its case matrix** — `tests/<hook>-cases.py` for each hook (`advisory-hooks-cases.py` covers reinject-rules and sync-mirror-docs, `explore-graph-prompt-cases.py` the two code-intel `.py` hooks; the statusline has its own). Each prints its case count, so none is written here. Their cases also feed PowerShell command text with `tool_name: "PowerShell"` — the shell guards are wired under `Bash|PowerShell`, so a hook that only checks for `Bash` is silently off for the PowerShell tool. Add `--pwsh <path>` to run every case through the exact PowerShell command form `install.ps1` writes when Claude Code is older than 2.1.139 or its version cannot be read; on 2.1.139+ it writes exec form (`command`: python.exe, `args`: [hook]), which the plain-python runner already is (DESIGN.md §48). Every one of these hooks shipped defects that reading them did not reveal, so a newly discovered case goes in the matrix *before* the fix. See DESIGN.md §18, §26 and §27.
- **After touching a deployer or installer, run their matrices** — `tests/mcp-merge-cases.py` (composition, prerequisite exit codes), `tests/update-prune-cases.py` (obsolete hook pruning through both init scripts), `tests/lsp-plugin-cases.py` (`--lsp`, never fatal), `tests/update-projects-cases.py` (`--update --recursive`: detection, confirmation, what it must never touch), `tests/detect-drift-cases.py` (the skill's drift report: BOM, corrupt and `null` input answer UNKNOWN, never clean), `tests/init-seed-cases.py` (seed-only, `.gitignore` merge, symlinks, scaffolds) and `tests/install-cases.py` (settings merge preserves personal keys, manifest add/remove cycle, unparseable-settings backup). Both take `--pwsh <path>`.
- **Writing a new hook:** one `claude/hooks/<name>.py`, `# hook-kind: guard|advisory|rewrite` on line 1, helpers from `hooks/_lib/` (`hookio` for output — never print to stderr for the model —, `shellwords` to parse commands instead of regex over the raw string), `sys.dont_write_bytecode = True` before the imports and `import bootstrap` before any other `_lib` module (it turns on the per-user bytecode cache outside `hooks/`; check.py enforces it), heavy imports (`shellwords`, `subprocess`) only past the cheap prefilter (`hookio.mentions`), `hookio.entrypoint(main)` as the exit (a crash then makes a guard ask instead of exiting 1, which allows the call; check.py enforces it), and a `tests/<name>-cases.py` built on `tests/pyhook.py` so `--pwsh` exercises the Windows command form: `pyhook.cli()`, `payload()`/`edit_input()` for production-shaped input, `run()` (it has a timeout), `verdict()` for the one crash rule (stderr at exit 0 is a crash), `git_repo()`/`local_settings()` for fixtures, `finish()` for the last line. check.py fails if no matrix runs the hook, or if its matcher names PowerShell or NotebookEdit and no matrix sends one. After changing a matrix or the harness, run `python3 tests/vacuity-check.py`: every hook must have a matrix that fails against a no-op stub. Add it to the hook inventories in this file and `claude/templates/project/README.md` (check 5). Retiring a hook means adding it to `claude/templates/project/obsolete.json`.
- **Hook entries in `settings.json` carry no `if:` gates, on purpose.** An `if` pattern is prefix-anchored, so it reopens exactly the wrapped-form bypasses the hooks' own parsers close (`"if": "Bash(git push *)"` let `git -C /repo push origin main` through unjudged, while the matrix passed because it invokes the hook directly). Every hook self-gates and exits 0 fast on non-matches. DESIGN.md §27(b).
- **An advisory hook must deliver through `hookSpecificOutput.additionalContext` on stdout, never stderr.** With exit 0, stderr goes to the debug log only — three hooks were inert for months that way. DESIGN.md §17 (2026-08-15 revision).
- **After touching `check.py`, run `bash tests/check-selftest.sh`** — it injects each regression check.py claims to catch and asserts it fails, plus a control run on a pristine copy. A validator nobody tests passes on a broken repo: this one shipped blind to every central skill (a `glob("**/*.md")` that silently skips dot-directories) and the self-test is what found it.
- Beyond that, validation is manual: after editing `init.sh`, dry-run it in a throwaway directory.
- **After changing a skill's description or a question/confirmation gate, run `python3 tests/run-skill-evals.py`** (add `--case '<glob>'` to narrow it). It packs `claude/skills/` into a throwaway plugin and runs `tests/skill-evals/` through `claude plugin eval`: which skill fires for a realistic prompt, and that `/audit` and `/commit` stop where their gates say. Every run is a billed model call, so it is never in CI; the default is one arm, one run per case and a 5 USD ceiling.
- **CI covers macOS and Windows**: `.github/workflows/matrices.yml` runs check.py, the self-test (Unix) and `tests/run-matrices.py` on ubuntu, macos and windows runners — on Windows under both `pwsh` and Windows PowerShell 5.1, the version every stock Windows machine has and the one that broke `install.ps1` outright. Read results with `gh run list` / `gh run view --log-failed`.
- **To test on the real Windows from WSL**, copy the tracked files to a folder under `/mnt/c/...` and run the matrices with the Windows Python: `python.exe -u tests/run-matrices.py --pwsh powershell.exe` (and `pwsh.exe`), with `PYTHONIOENCODING=utf-8` exported through `WSLENV`. Run them from the Windows filesystem, not `\\wsl$`. The matrices isolate the home through `pyhook.home_env` (Windows ignores `HOME` and reads `USERPROFILE`).
- **To test the PowerShell side on Linux**, download the portable tarball (`powershell-<v>-linux-x64.tar.gz` from the PowerShell releases) and run `HOME=/tmp/fakehome pwsh -NoProfile -File install.ps1`. Note `$HOME` is **read-only inside** a PowerShell session — isolating it by assigning `$HOME` in the script does not work and will write to your real `~/.claude`; set the `HOME` env var in the *parent* process instead. (If you do clobber it, `bash ./install.sh` restores everything; personal keys in `settings.json` survive either way.)
- **Parse-checking a `.ps1` proves nothing about whether it runs.** A syntax pass over all twelve `.ps1` files reported clean while `guard-push-main.ps1` was dead on arrival: `return if (...) {...}` is a runtime error, and PowerShell unwraps a one-element array slice into a bare string (so `$rest[0]` is its first *character*, and `git push` was never recognised as a push). Always pipe real hook input through the `.ps1` and check both the exit code and stderr — `tests/guard-push-main-cases.py --pwsh` does exactly that. Wrap every array slice in `@(...)`. And run it the way Claude Code does: a `"shell": "powershell"` hook goes through `-Command`, which turns `exit 2` into a non-blocking `1` unless the command ends in `; exit $LASTEXITCODE` — every `.ps1` guard shipped inert while its matrix, run with `-File`, passed. `tests/pyhook.py` `ps1_hook` is that form; `tests/install-cases.py --pwsh` runs the command the installer wrote.
- Commits are atomic per concern (one fix, one decision). Commit messages follow the existing log style — terse, imperative, scope-prefixed (`fix(init-project): …`).
- The repo enforces a project-wide rule (also in user memory, and denied by the `guard-commit` hook): **never add `Co-Authored-By` or any AI signature trailer to commits.** Don't add one even if a tool defaults to it.
