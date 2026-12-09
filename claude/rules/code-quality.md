---
paths:
  - "**/*.{ts,tsx,js,jsx,mjs,cjs,py,pyi,rs,go,java,kt,kts,rb,php,c,h,cc,cpp,cxx,hpp,hh,cs,swift,scala,clj,ex,exs,erl,hs,ml,sql,vue,svelte,sh,bash,ps1,html}"
---
<!--
  Loaded when Claude reads a source file matching paths: above. There is no
  description: key — it is inert for rules (only Skills act on it). Caveat:
  path-scoped rules fire on Read, not on file *creation* — see
  anthropics/claude-code#23478. The "read 2-3 sibling files first" rule below
  mitigates this: reading a sibling pulls this rule in before you write.
-->

# Code Quality

## Match existing conventions before inventing new ones
Before writing new code in an area you have not touched this session, read 2-3 sibling files in the same module/folder and mimic their patterns: naming style, error handling, file structure, formatting, abstractions, import style, test layout. Treat them as the baseline unless explicitly asked to refactor. Consistency across the codebase is more valuable than locally-optimal "better" patterns — fragmenting the style fragments comprehension.

**Escape clause:** if the existing pattern is genuinely harmful (security flaw, broken type safety, an anti-pattern documented in this project's `Don't` section), do NOT replicate it. Surface the concern to the user and ask whether to refactor or to follow the existing style as-is for now.

**The project comes first.** What a project's own CLAUDE.md and code already do wins over these general rules; say so when they differ. When the code contradicts a rule the project wrote down, the code is what runs: point out the mismatch and ask, do not decide which one wins. A new folder with no files has nothing to copy: follow the project's rules and these.

## Make the smallest complete change
Before writing code, go down this list and stop at the first step that holds:

1. Does it need to exist? A change that serves nothing that was asked is not made.
2. Is it already in this code? Search before writing (next section), then use it.
3. Does the standard library or the platform do it?
4. Does a dependency the project already has do it?
5. Is it one line a reader understands at a glance?
6. Only then, write the least code that turns its failing tests green.

Be lazy about the solution, never about the change: reach every caller, test and configuration the change touches, and finish it. However small the change, never cut validation where input crosses a trust boundary, error handling that prevents data loss, security, accessibility, or anything that was asked for. A deliberate shortcut goes in the report with its limit and what should trigger the full version, never in a code comment.

## Search before writing
Before a new component, type or function, search the code for one that already does it, with the words of what you are about to build and then with other words when the first search shows nothing that fits. Use what you find. A new piece that resembles an existing one says, in the report, why the existing one does not do. Code written again beside code that already does it is twice the code to keep in step, and the two drift apart.

## Fix a failure at its root
- Before editing, find every caller of the code that fails.
- Find the cause, not the symptom, and fix it once in the shared code instead of patching each caller.
- The fix brings a test that builds and fails on the code before it and passes after it (see `tests.md`).

## Names and values
- A value with a meaning gets a name: `SECONDS_PER_DAY`, not `86400`; `ADMIN_ROLE`, not `"admin"`.
- A value used once, whose meaning is plain from its own line, may stay as it is: `if status == 200`.
- Do not move values into a configuration nobody asked for: a named constant beside the code that uses it is enough.
- Files and folders get descriptive names, without abbreviations.

## Strict typing
- Type everything the language lets you type; leverage the type system to prevent errors at compile time.
- No `any`, and no annotation that silences the checker (`@ts-ignore`, `# type: ignore`, `#[allow(...)]`) without its reason on the same line or the line before.
- Strict typing never means inventing wrapper types nobody needs: use the types the language and the project already have.

## Explicit error handling
- Every failure is returned to the caller or logged, with enough context to find its cause. Nothing is swallowed: no empty `catch`, no `except: pass`, no result thrown away unread.
- Production code takes no shortcut that crashes: no `unwrap`, `expect` or `panic!` in Rust, no non-null `!` in TypeScript. Tests may use them.
- Code you move or merge keeps its error handling and its validation.

## Structured logging
- Levels (debug, info, warn, error) with structured key-value context, not sentences.
- Log where an error is handled, and at every boundary (a call to another system, a file, the network): what was asked, what came back and how long it took. Elsewhere, log only when the task asks for it.
- Never log a secret or personal data (see `security.md`); clean text from outside before it reaches a log, so it cannot forge lines.
- Print only from the program's entry point; everywhere else, use the project's logger.

## Comments: default to none; earn each one
Comment the **why**, never the **what** — well-named identifiers describe the what. All comments in English.

- **Deletion test, applied before writing any comment:** if a competent reader gets the same information from the line plus its identifier names, the comment must not exist.
- **Comments that earn their place** (the only ones to write): a workaround with a link to the issue it dodges; a non-obvious invariant or constraint; a counterintuitive decision ("looks wrong but is correct because…"); a reference to an external spec, RFC, or regulation; a warning about consequences of changing the code.
- **Never write:** comments that paraphrase the code; comments that narrate the session or the change ("added X per request", "fixed the bug here"); decorative section banners; comments that reference the conversation with the user; `TODO` or `FIXME` — pending work goes in the report or the project's tracker, never in the code.
- **Comments describe the code as it is, not the process that produced it.** Never write plan or roadmap positions ("Step 7, deliberately last", "Phase 2", "milestone 3"), speculation about future work ("the fallback, if it ever stalls, is…"), or pointers into the project's own docs ("see CLAUDE.md, 'Scope non-goals'", "SPEC.md §4", "(DESIGN.md §5)"). Plans finish and docs get renumbered, so these rot into riddles; when the reason matters, state it in the comment itself. Links to issues, RFCs and vendor docs are fine. The `comment-hygiene` hook flags the mechanical cases on every edit.
- **Length:** one line by default. Multi-line only for genuinely complex invariants.
- **When editing code, delete comments the change makes obsolete** — don't edit around them.

## Document public functions with the language's native doc format
Doc comments are the deliberate exception to "never the what" — they are the API contract, not inline commentary.

- Every exported/public function, method, class, and module gets a doc comment in the language's native format: JSDoc, Python docstring (PEP 257), rustdoc `///`, godoc, Javadoc, C# XML docs, PHPDoc, a Svelte `<!-- @component -->` with JSDoc for its props.
- Where the language runs the examples in documentation, as Rust's doc-tests do, they run.
- Structure: one-line imperative summary; parameters and return value only when name + type don't already say it; errors/exceptions thrown; side effects.
- Do not duplicate what the type system already declares (TypeScript: no types in `@param`; typed Python: no types in the docstring) — consistent with "Strict typing" above.
- Private/internal helpers: document only if behavior is non-obvious; otherwise the name suffices.
- Follow the docstring style the project already uses (Google vs NumPy vs reST) — see "Match existing conventions".

## Leave lint, types and formatting to the tools
Lint and type errors surface on their own: the `verify-on-edit` hook runs the project's linter/type checker after each edit (TS/JS when the project defines `lint`/`typecheck` scripts, Python, Rust, Go), and an enabled LSP plugin reports diagnostics. Formatting belongs to the project's formatter. Do not spend the context window fixing style by hand.

## Tests
How tests are written and when they run: `tests.md`, loaded with this file.

## TOON for LLM payloads
For a flat, uniform tabular payload sent to an LLM, consider TOON (https://github.com/toon-format/toon, ~20-60% fewer tokens than JSON); JSON stays better for nested or sparse data, CSV for pure tables. The `@toon-format/toon` package is a new dependency (confirm first); encoding a one-off payload by hand is fine.

## Verify external references
Only recommend libraries, functions, and APIs that verifiably exist and are currently maintained. If uncertain about a method signature or version, say so explicitly. Prefer well-known, actively maintained packages.

## Match logic to the real-world domain
Before choosing a data structure or algorithm, verify it maps correctly to the actual use case. A Queue (FIFO) for a support line, not a Stack (LIFO). If the requirement is ambiguous, ask — do not guess.

## Scalability awareness
Write for the load the project states (one person, a team, the public). State the time and space complexity of non-trivial algorithms. What is fine for one person breaks for many:
- a check followed by a write with no lock between them; a list that only grows; the same work repeated in every process;
- O(n²) where O(n log n) is achievable; N+1 queries; missing indexes; synchronous calls that should be async.

A large slowdown against the expected load is a problem to fix; a small gain is a suggestion to mention. A performance budget is written as a criterion with a measure ("loads 1,000 rows in under 30 ms").

## Flat over nested ("no Hadouken Code")
- Reject what is invalid at the top of a function with early returns, and keep the normal path flat. At most two levels of nesting.
- Split code by job, never by line count, and never into helpers that exist only to make another function shorter.
- Short is not cryptic: a name or a step the reader has to decode is not simpler.
- Between two options of the same size, take the one that is right on the edge cases.
