---
paths:
  - "**/*.{ts,tsx,js,jsx,mjs,cjs,py,pyi,rs,go,java,kt,kts,rb,php,c,h,cc,cpp,cxx,hpp,hh,cs,swift,scala,clj,ex,exs,erl,hs,ml,sql,vue,svelte,sh,bash,ps1,html}"
---
<!--
  Same paths: as code-quality.md and security.md (keep the glob identical by
  hand: check.py compares only those two). Loaded on Read of a source file.
  The per-language rules (rust-tests.md, typescript-tests.md, …) add where a
  test goes and how it is named; the project's own layout wins over them.
-->

# Tests

## Leave one good test for risky logic
Risky logic leaves at least one test that fails when the logic breaks: a branch, a loop, a parser, money, security, a write to stored data, a bug fix. A trivial change needs none.

## Expected results come from the spec, never from the code
Before writing a test, list its cases: the normal one and at least one edge or failure case, each with the result it expects. Take each expected result from what was asked and the project's documents, never from what the code returns: a test that restates the code proves nothing. Ask only if the expected behaviour is unclear.

## Red first
Write each test before the code it checks and see it fail on the code before the change. A test that already passes there proves nothing the change brings. A test of new behaviour that does not build without the new code counts as failing.

A bug fix brings the test that reproduces the bug: it builds and fails on the code before the fix, and passes after it. Unlike a test of new behaviour, one that does not build before the fix shows no bug, so it does not count. Once green, the cleanup of the change is its own commit, touching no test.

## Choose the kind of test
- A stated rule (a conversion, a format, a validation, a round trip) gets a property test over many generated inputs.
- Output a person or a client reads (a response, a command's output, a screen) gets a snapshot, with what changes between runs filtered out.
- Test the entry point production uses: a test that calls the inner function passes while the wrapper, gate or config in front of it drops the input.

## Existing tests are not yours to bend
Never change or delete an existing test — test, assertion, snapshot, fixture or recorded seed — to make a change pass, unless the task is to change it or the user approved it. If a change cannot pass without it, stop and say "this cannot be done as specified", with the test and why. An approved change is named in the report with its old and new expectation.

## Flaky tests are fixed at their cause
A test that fails only sometimes is never retried, given more time, given a sleep or skipped on one system until it passes: its cause is found and fixed.

## Test as you build, verify broadly at the end
While implementing, write the tests with the code and run what is cheap and close: the typecheck and the tests of what you changed and of the modules that depend on it (its reverse dependencies: in Cargo the crates that use it, in a monorepo the packages that import it). Leave the whole suite, every target and the slow checks for the verification at the end (`/verify`), so a long build does not run after every small step. The project's CLAUDE.md may name its own commands for each.

## Build per stretch, not per fix
In a compiled language the build, not the writing, is what a test cycle costs, and what multiplies it is how many times it runs. Work a stretch at a time: write all its red tests, build once and see them fail; write the fixes, build once and see them pass; commit each fix without building again. Between builds use only the typecheck. Run the test kind that builds fastest for what you are testing, and never two kinds in one cycle.

**Why:** measured on a 25-crate Rust workspace (2026-12), compiling and running tests took 44 % of the agents' time at about 24 builds per agent, while each build after a one-line change took only about a minute: the count, not the build, was the cost.
