<!--
  No frontmatter / no paths: — this rule is always-on (same priority as
  CLAUDE.md), and non-fork subagents load it too. Workflow conventions
  (branching, commits, CHANGELOG, verification) are not tied to a file type,
  so they cannot be path-scoped: a commit or a branch is not a file Claude
  reads. The hooks named below deliver their own deny messages and opt-outs
  (allowPushToMain, allowCommitTrailers), so those details are not restated.
-->

# Workflow

## Branching
One branch per feature/fix (`feature/<name>`, `fix/<name>`); never commit straight on main unless the project chose to work on main (`allowPushToMain` in `.claude/settings.local.json`). Merge into main locally (`--no-ff`) only when complete and verified. Pushing is the user's decision: push only when they choose it (`/commit`'s push option, offered only where `allowPushToMain` is set) or ask in their own words; never push a feature branch or a tag unasked, never force-push. The `guard-push-main` hook enforces the main and force cases.

## Atomic, descriptive commits
- One logical change per commit; never a refactor mixed with a feature. Prefer a new commit over `--amend`, and never skip the hooks with `--no-verify`.
- Follow the repo's log style (e.g. `fix(scope): summary`): imperative, lower case, no full stop, subject at most 60 characters. A commit that changes code has a body, after a blank line, saying why in lines of at most 72 characters; a formatting change or a typo may go without.
- No file-by-file list of changes, none of the AI-tell words `/commit` lists, English, plain text, no attribution trailers — the `guard-commit` hook enforces the last.

## Work in small chunks
One function, one bug, one feature at a time. A task handed to an agent stays small enough for one review in one sitting: a few files and a diff of a few hundred lines; split a bigger one before it starts. Agents succeed far less often on large patches (about 20 % under 50 lines, 3 % over 200, SWE-Bench Mobile), and a reviewer's attention falls past 200-400 lines.

## Done means verified, with evidence
Test as you build, cheaply: the typecheck and the tests of what you changed. Leave the whole suite, every target and the slow checks for the final verification, so a long build does not run after every step (`rules/tests.md`; the project's CLAUDE.md may name the commands). A task is done only when it compiles, passes its tests (if any) and is logged in `CHANGELOG.md` — `/verify`, then `/commit` (it handles the CHANGELOG). When you claim done, show the evidence: quote the command that proves it and its result, or the `/verify` report; never "should work". A subagent's "success" is not verification.

## Ask what matters, decide the rest
Ask when what the user wants is ambiguous, and before anything about money, security, the machine, a destructive change or a very large one (schema or data model, architecture, API shape, a new dependency); never write code on a guess about those. A doubt about *how* that the project's code and docs do not settle: decide it, in this order — official documentation, what the community does, your judgment — taking between equally good options the one easier to undo and closer to what exists, and say what you chose in the report. For a non-trivial feature (more than ~3 files, ambiguous requirements, or an architectural decision) use `/plan-feature`.

## Read sibling files before generating code
Before writing new code in an area, read 2-3 sibling files and match their conventions (escape clause for harmful patterns: `rules/code-quality.md`).

## Challenge assumptions
If something is unclear or suboptimal, say so and offer alternatives: flag tradeoffs, name risks, propose better options. **Never agree just to be agreeable** — back corrections with official documentation first, then community experience. Sycophancy is a failure mode; honest disagreement is the contract.
