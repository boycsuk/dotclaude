---
paths:
  - "**/*.{kt,kts}"
---
<!--
  Loaded when Claude reads a Kotlin file. Where a Kotlin test goes and how it
  is named; what makes a test good is tests.md.
-->

# Kotlin tests

**The project's own layout wins.** When the project already places or names its tests another way (its CLAUDE.md or its existing tests show it), follow the project and do not move what is there. These are the defaults for a project with no layout yet.

## Where a test goes
- A test that runs on the machine goes under `src/test/`, in the same package folders as the code it tests: `app/src/test/kotlin/com/acme/orders/OrderTest.kt` for `app/src/main/kotlin/com/acme/orders/Order.kt`.
- A test that runs on a device or an emulator goes under `src/androidTest/`, in the same way.
- No `@Test` under `src/main/`.

## How a test is named
The function under `@Test` is a sentence saying the behaviour it checks, in lower camel case, at least three words:

```kotlin
@Test
fun aPaidOrderCannotBeCancelled() {
    // ...
}
```

Not `cancel`, `cancel_isCorrect` or a name between backticks: older Android versions do not accept spaces in a function's name, so one form serves every test.

**Why:** one place and one way of naming let a reader find the tests of any code without searching, and make the list of test names read as what the code promises.
