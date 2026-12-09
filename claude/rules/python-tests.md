---
paths:
  - "**/*.{py,pyi}"
---
<!--
  Loaded when Claude reads a Python file. Where a Python test goes and how it
  is named; what makes a test good is tests.md.
-->

# Python tests

**The project's own layout wins.** When the project already places or names its tests another way (its CLAUDE.md or its existing tests show it), follow the project and do not move what is there. These are the defaults for a project with no layout yet.

## Where a test goes
In `tests/test_<module>.py`, one file per module it tests, directly in the `tests/` folder of the code's component: `orders.py` in `tests/test_orders.py`. `conftest.py` and the code the tests share hold no test and stay in `tests/`.

## How a test is named
`test_`, then a sentence saying the behaviour it checks, its words joined by `_`, at least three of them:

```python
def test_a_paid_order_cannot_be_cancelled():
    ...
```

Not `test_cancel`, `test_it_works` or `testCancel`.

**Why:** one place and one way of naming let a reader find the tests of any code without searching, and make the list of test names read as what the code promises.
