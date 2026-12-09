---
paths:
  - "**/*.swift"
---
<!--
  Loaded when Claude reads a Swift file. Where a Swift test goes and how it
  is named; what makes a test good is tests.md.
-->

# Swift tests

**The project's own layout wins.** When the project already places or names its tests another way (its CLAUDE.md or its existing tests show it), follow the project and do not move what is there. These are the defaults for a project with no layout yet.

## Where a test goes
In `<App>Tests/<Type>Tests.swift`, where `<App>` is the app's folder and `<Type>` the type the file tests: `Order` in `Acme/Order.swift` is tested in `AcmeTests/OrderTests.swift`.

## How a test is named
A sentence saying the behaviour it checks, at least three words, each after the first starting with a capital letter.

- With XCTest, `test` comes first and the sentence starts with a capital:

  ```swift
  func testAPaidOrderCannotBeCancelled() {
      // ...
  }
  ```

- With Swift Testing, the function under `@Test` is the sentence in lower camel case:

  ```swift
  @Test func aPaidOrderCannotBeCancelled() {
      // ...
  }
  ```

Not `testCancel`, `test_cancel` or a name between backticks.

**Why:** one place and one way of naming let a reader find the tests of any code without searching, and make the list of test names read as what the code promises.
