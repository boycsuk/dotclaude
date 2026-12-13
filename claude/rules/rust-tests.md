---
paths:
  - "**/*.rs"
---
<!--
  Loaded when Claude reads a Rust file. Where a Rust test goes, how it is
  named and how to run it cheaply; what makes a test good is tests.md.
-->

# Rust tests

**The project's own layout wins.** When the project already places or names its tests another way (its CLAUDE.md or its existing tests show it), follow the project and do not move what is there. These are the defaults for a project with no layout yet.

## Where a test goes
- A test of one module goes in that module's own file, in its test module:

  ```rust
  #[cfg(test)]
  mod tests {
      use super::*;

      #[test]
      fn a_paid_order_cannot_be_cancelled() {
          // ...
      }
  }
  ```

- A test of the crate from outside, through its public interface, goes in `tests/<feature>.rs` beside the crate's `Cargo.toml`: one file per feature, directly in `tests/`. Code the tests share, holding no test itself, may sit in a folder such as `tests/common/mod.rs`.

## How a test is named
A sentence saying the behaviour it checks, its words joined by `_`, at least three of them: `a_paid_order_cannot_be_cancelled`, `an_empty_cart_has_no_total`. Not `test_cancel`, `it_works` or `cancel_2`.

**Why:** one place and one way of naming let a reader find the tests of any code without searching, and make the list of test names read as what the code promises.

## The build and test loop
- Between builds, `cargo check -p <crate>`: it builds no code and answers in seconds.
- Build one package and one target per run: `cargo test -p <crate> --lib <filter>` or `--test <name> -- <filter>`, never the whole workspace or every target while working. Other targets (another OS, wasm, release, the binary-size budget) and the full suite run once, at the final verification.
- Logic that needs no database, network, files or child process gets unit tests in its module and runs with `--lib`: that rebuilds the crate once, while an integration test rebuilds the library and then its own test binary.
- Before tuning the build (linker, debug info, backend, splitting crates), measure where the time goes: `cargo build --timings`, and for one crate `-Ztime-passes` (nightly flags; `RUSTC_BOOTSTRAP=1` for a measurement only, never in the project's configuration). On a large crate the linker is often under a second while code generation and metadata take most of the build.

**Why:** in a 376,000-line crate a one-line change cost 5 s to check, 51 s to build the library, 17 s for its integration test binary (0.7 s of it linking) and 24 s for its unit tests alone; a smaller but generic-heavy crate cost 36 s, so splitting by size alone would not have helped.
