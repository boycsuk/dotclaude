---
paths:
  - "**/*.rs"
---
<!--
  Loaded when Claude reads a Rust file. Where a Rust test goes and how it
  is named; what makes a test good is tests.md.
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
