---
paths:
  - "**/*.{ts,tsx,mts,cts}"
---
<!--
  Loaded when Claude reads a TypeScript file. Where a TypeScript test goes and how it
  is named; what makes a test good is tests.md.
-->

# TypeScript tests

**The project's own layout wins.** When the project already places or names its tests another way (its CLAUDE.md or its existing tests show it), follow the project and do not move what is there. These are the defaults for a project with no layout yet.

## Where a test goes
In `<file>.test.ts` beside the file it tests, in the same folder: `cart.ts` in `cart.test.ts`, `Cart.tsx` in `Cart.test.tsx`, a Svelte component `Cart.svelte` in `Cart.svelte.test.ts`.

## How a test is named
The string given to `it` or `test` is a sentence saying the behaviour it checks, at least three words:

```ts
describe("cart", () => {
  it("a paid order cannot be cancelled", () => {
    // ...
  });
});
```

Not `it("works")` or `test("cancel")`. `describe` groups the tests and may name the code they are about. A name built at run time (`it.each`, a template string) keeps its words a sentence too.

**Why:** one place and one way of naming let a reader find the tests of any code without searching, and make the list of test names read as what the code promises.
