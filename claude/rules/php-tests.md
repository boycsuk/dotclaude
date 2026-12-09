---
paths:
  - "**/*.php"
---
<!--
  Loaded when Claude reads a PHP file. Where a PHP test goes and how it
  is named; what makes a test good is tests.md.
-->

# PHP tests

**The project's own layout wins.** When the project already places or names its tests another way (its CLAUDE.md or its existing tests show it), follow the project and do not move what is there. These are the defaults for a project with no layout yet.

## Where a test goes
- A test of one class on its own goes under `tests/Unit/`.
- A test through the application (a request, the database, a queue) goes under `tests/Feature/`.
- Each file is named after what it tests, with `Test` at the end: `OrderTest.php`. Folders beneath `tests/Unit/` and `tests/Feature/` may group them.

## How a test is named
`test`, then a sentence saying the behaviour it checks, each word starting with a capital letter, at least three words:

```php
public function testAPaidOrderCannotBeCancelled(): void
{
    // ...
}
```

Not `testCancel` or `test_a_paid_order_cannot_be_cancelled`.

**Why:** one place and one way of naming let a reader find the tests of any code without searching, and make the list of test names read as what the code promises.
