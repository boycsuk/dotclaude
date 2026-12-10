---
name: implement-ui
description: Use when the user hands over a design or mockup, or asks to build, replicate, extend or restyle a web or desktop UI beyond a trivial tweak, from the project's Design canvas (made with the Artifact tool), an HTML mockup, a screenshot, a Claude Design handoff bundle, or no reference yet. Keeps the design ordered and current in docs/design/ (tokens.json, a README index, one spec per component and screen).
argument-hint: "[design reference: path, URL or canvas link]"
---

# Implement UI

Replicating a design by pasting the whole mockup into context and coding top to
bottom is how UI work goes wrong: values get invented, sections bleed into each
other, and nothing is verified until the end. Repeating it per screen is how a
design falls apart: every screen grows its own buttons and tables. This skill
enforces the opposite — **one ordered design that every screen reuses, then
tokens, then a written spec, then a confirmed plan, then one unit at a time,
each verified before the next.**

The design lives in two places, each with one job: the drawing in the
project's single Design canvas (`references/design-canvas.md`), and everything
the code needs in `docs/design/` (`references/design-spec.md`).
The canvas is optional; `docs/design/` is not.

## 0. Before anything: references, the existing design, the inputs

The `design-gate` hook refuses every write and every subagent until the first
two are done, on every run.

**Ask about references.** One AskUserQuestion question, its header exactly
`References` (`Referencias` in Spanish): look for references before designing?

- **Search for references**: study real products that solve the same thing
  (`references/design-craft.md` §2). Recommend it for a new screen or a
  significant component when the user brought no design.
- **Use what there is**: the project's design, plus whatever the user
  brought. Recommend it in every other case.

Ask it even when the user handed over a design; batch it with any other
question already pending. A subagent cannot ask: the main session asks before
delegating, and the brief carries the answer.

**Load the existing design.** Read `docs/design/tokens.json` and
`docs/design/README.md` with the Read tool when they exist. From then on this
request uses the project's tokens, components and conventions, whatever a
reference shows: take its layout and behaviour, and translate its colors,
type, spacing and components into the project's. A value no token covers is
agreed with the user and added to `tokens.json` before it is drawn or coded;
the hook refuses colors, type sizes, radii and font families the file does
not hold.

### Locate the inputs

If the skill was invoked with arguments (an `ARGUMENTS:` line at the end of
this skill), they are the design reference for this request — a file path, a
URL or a canvas link. Classify it among the kinds below instead of asking for
one; the other inputs are still located as usual.

Identify, asking only for what you cannot detect:

- **Design documentation outside `docs/design/`.** A `docs/ui.md` from the
  old template, a style guide, a design folder, a design section in another
  doc: read `references/migrate-design-docs.md`, which finds the candidates by
  name and by content, and offer their migration before anything else.
- **The project's design.** From `docs/design/README.md`: its
  canvas, the component and screen index, and what is still `designed` or
  `implemented`. When it names a canvas, compare the canvas's listed version
  with the one recorded (`design-canvas.md`, The published version) before
  anything else; a different one means web edits whose specs must be
  regenerated first.
- **The design reference** for this request. One of, in order of preference:
  - the project's **Design canvas** (a claude.ai `…/artifact/…` link, made
    from the Design type). Designs are made there in Claude Code: the Artifact
    tool's `quickstart` with intent `design`, not the `artifact-design` skill,
    which only styles ordinary artifact pages. No design yet: step 1 makes
    one;
  - a Claude Design handoff bundle (a zip/directory carrying a component tree
    + tokens + assets + spec);
  - an HTML mockup file;
  - one or more screenshots/images.
- **The target.** Web or desktop, and which UI toolkit (React, iced, egui,
  Slint, Tauri, Qt…); where components live. Read 2-3 sibling components
  before writing any (rules/workflow.md) so new code matches the project's
  conventions — existing conventions win over mockup idioms.
- **How to run it.** The dev server and its URL for web, the run command and
  default window size for desktop (check CLAUDE.md). Step 5's verification
  depends on it.

**Never read a large reference whole.** Read a mockup in passes: first the
`<style>`/`<head>` block (tokens, step 2), then the body one top-level section
at a time. Read a canvas one artboard at a time. The reference is a quarry,
not a listing to transcribe.

## 1. Make or extend the design

When the user wants a UI and brings no reference, the deliverable is the
design, not code. Read `references/design-craft.md` (tokens from the product,
real products if the user asked for references, two or three directions to
choose from, the craft list checked on every artboard) and `references/design-canvas.md`, and follow them:

- **One canvas per project.** Extend the canvas `docs/design/README.md` names;
  start one only when it names none.
- **Reuse before you draw.** Inventory `docs/design/components/` and say which
  components the request reuses, extends with a parameter or variant, or
  needs new. A new screen mounts the existing components; it never redraws
  them.
- **Lay it out like `docs/design/`**: artboards under `components/`, `screens/` or
  `explorations/`, each on its page; every component option declared as a
  parameter, every call site explicit, variants and narrow layouts drawn.
- **Experiments are explorations**, outside the main index, until the user
  promotes or discards them.

Iterate with the user until they approve the canvas, then continue with its
link.

## 2. Tokens into docs/design/tokens.json

Before any spec or component code, settle the design system: colors,
typography scale, spacing scale, radii, elevation/shadows, and component
states (hover/active/disabled/focus). Follow `references/design-tokens.md`.

- With `docs/design/tokens.json` present, it wins over the reference (step 0):
  map each value of the reference to the token with the same purpose, and ask
  the user about the ones no token covers.
- Without it, in a project that already has an interface, extract the tokens
  from its theme or style files: that is its design.
- Without either, extract them from the reference (a canvas's installed token
  set or its artboards' inline styles; a mockup's `<style>` block).
- Either way write the result to `docs/design/tokens.json`.
- Wire them into the project's mechanism: CSS custom properties, Tailwind
  config/theme, or the framework's theme file — whichever the project already
  uses; the canvas uses the same values inline.
- From here on, **the spec and the code reference tokens, never raw hex or raw
  pixels**.

Show the user the token changes briefly before moving on — tokens are the
contract everything else builds on, and a wrong extraction poisons every
section.

## 3. Write the spec into docs/design/

Read `references/design-spec.md` now and follow it. Every component and screen
this request touches gets its spec, and `docs/design/README.md` gets its rows,
sections entry and canvas version.

- **From a canvas**: write one `docs/design/screens/<screen>/README.md` per screen
  artboard and one `docs/design/components/<component>/README.md` per component,
  each ending in an `## Acceptance` checklist. Write the spec one screen at a
  time, reading only that screen's artboard and the components it imports. A
  canvas step 1 did not build is first checked against
  `references/design-canvas.md` and, with the user's yes, restructured to it.
  Every new item starts as `designed` in the index.
- **From a mockup, screenshots or a handoff bundle**: there are no parameters
  to read, so the spec of each piece is written as it is implemented in step 5,
  from the reference and the code (a bundle's own spec is the starting point).

Sizes are tokens plus responsive behaviour, never pixels.

**Close the open questions before building.** Collect every `TBD` in the spec
and ask them in batches through AskUserQuestion (up to four per call), then
write the answers into the spec. A `TBD` the user leaves open stays listed
under that file's `## Open questions`, and the code for it waits. The spec is
what steps 4-5 build from: a gap left here becomes a guess in the code.

**Specs that already exist** mean the canvas changed: regenerate the changed
ones (keeping their `Code:` line and `## Accepted deviations`), read
`git diff docs/design/`, and reset the changed components and screens to
`designed`. Steps 4-5 then cover only those.

## 4. Agree the component tree

Map each component and each screen region to a file in the project's layout,
reusing existing code components wherever one already covers the pattern. The
tree is `docs/design/components/` plus the candidate components the screen specs
list.

**Build order: components first, screens after.** Leaf components (those
that mount no other component) come first, then the components that compose
them, then the screens. A defect in a shared component is then fixed once,
before every screen that uses it inherits it. Propose the tree and the build
order via AskUserQuestion and let the user confirm or reorder.

If the work adds or renames user-reachable screens, update `## Sections` in
`docs/design/README.md` in the same pass.

## 5. Implement unit by unit

Work through the confirmed order, **one unit per iteration** (a component,
or one section of a screen), and gate each unit on verification before
starting the next. Never implement two units between checks — errors compound
silently and context degrades.

Per unit:

1. Re-read only that unit: the component's spec, or the screen spec and
   the specs of the components it uses, or the matching fragment of the
   mockup.
2. Implement it using the tokens from step 2 and the project's existing
   components. A component exposes the parameters its spec lists, with the
   same names, defaults and allowed values, emits its listed events, and
   handles its listed keys. Copy is the spec's text, verbatim. Include the
   states the reference shows. Write the files into the spec's `Code:` line
   (writing the spec now when step 3 deferred it) and mark it `implemented`
   in the index.
3. **Verify** (the gate). A component is checked against its variants
   artboard, every variant and state; a screen against its artboard, at its
   default and its narrow size. Get an image of what the code draws, in the
   spec's state, compare it against the reference, list the concrete
   differences, fix them, and look again; measure what can be measured
   (contrast, sizes and spacing against the tokens, focus order, overflow)
   rather than judging it by eye. Then walk the unit's
   `## Acceptance` list and tick each line only once you have seen it hold.
   Both depend on the target, so read `references/visual-verification.md` at
   the first unit: browser MCP for web; the toolkit's windowless rendering for
   desktop (iced, egui, Slint, Tauri…); a capture of the running window for
   any other toolkit; a screenshot from the user as the last resort. A canvas
   is private to the user's claude.ai login, so no tool can open it: ask the
   user for a screenshot of the artboard to compare against.
4. Only when the unit matches and every acceptance line is ticked (or the
   user accepts what remains), mark it `verified` and move to the next. A
   difference the user wants kept goes back into the canvas
   (`design-canvas.md`, Write-back); only what a canvas cannot draw becomes an
   `## Accepted deviations` line.

## 6. Final pass

- Check every screen at its default size and its narrow size (a mobile width
  for web, the minimum window size for desktop); fix the breaks.
- Every row of the `docs/design/README.md` index this request touched reads
  `verified`; name any that does not, and why. Its canvas version is the one
  the canvas lists now.
- Run `/verify` (tests, typecheck, linter).
- Run `/update-docs`: it reconciles `docs/design/` against what actually shipped
  AND catches the `user-stories.md` side — a new user-reachable screen is a
  behavioral contract change, not just a visual one.
- Suggest `/commit` — one commit per coherent chunk, not one per screenshot fix.

## Guardrails

- No new dependencies without explicit confirmation — a mockup's CDN fonts or
  icon packs are a request to make, not a decision to inherit.
- Do not invent values the reference does not define; mark unknowns `TBD` in
  `docs/design/` rather than guessing.
- Fidelity to the reference never overrides the project's conventions or
  accessibility basics (semantic elements, focus states, contrast).
