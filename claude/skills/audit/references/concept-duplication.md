# Duplicated concepts and the architecture that unifies them

The part of the **Duplication & simplification** category that copy
detectors cannot see. `jscpd` finds text pasted twice; it does not find one
concept decided in several places, each written its own way: six definitions
of "running", three readers of the same settings, two paths that notify a
change, an error turned into words in four modules. None of them is a copy,
so none shows up as one, and they are the duplication that costs most: the
copies drift apart, a fix lands in one and not the others, and a new feature
has to learn every variant.

Read this file when the user selected Duplication. It changes how that
category is investigated, reported and followed up. The rest of the skill
(§0, the two rounds, the detectors) applies unchanged.

## 1. Fan out per subsystem, not per module

A duplicated concept lives *between* modules, so an agent that sees one
module cannot see it. Split the scope by **subsystem or concern** instead: a
slice that crosses modules and owns one kind of decision, such as
persistence, process supervision, settings, notifications and events, errors
and user-facing words, permissions and secrets, the UI's state, the build
and packaging. Name the slices from the project's own structure (its
CLAUDE.md, its top-level folders, its main types) before dispatching.

- **Light:** one pass yourself, over the slices most likely to duplicate
  (state, settings, errors, I/O).
- **Medium:** one `researcher` per slice, single digits in total.
- **Deep:** one `researcher` per slice, then a skeptical `code-reviewer` per
  surviving concept whose job is to refute it ("these are two different
  concepts", "one already delegates to the other").

Brief each agent to return, per concept it finds:

1. **The concept**, in one line: the single decision being made ("whether an
   implementation is waiting for the person").
2. **Every place that decides it today**, each as `path:line`, with how it
   differs from the others (a different rule, a missing case, its own copy
   of the data).
3. **What the divergence already breaks**, if anything: a concrete input
   that gets two answers, a bug report, a test that pins one variant.
4. **The single owner** it proposes: a type, module or service that decides
   it once, named after what it decides, and where it would live.
5. **What gets deleted** when every user moves to the owner, file by file or
   function by function.
6. **Who must move**: every caller, test and configuration that reaches one
   of the old places.

Cheap leads to hand the agents before they read: near-identical names
across modules (`*Status`, `*State`, `*Kind`, `*Error`), enums with the same
variants, structs that mirror each other field by field, the same constant
or literal in several files, functions with the same verb on the same noun,
and every `match`/`switch` over the same enum outside its owner.

## 2. Verify every concept at the source

A sweep sounds equally sure whether or not it is right. Before a concept
reaches the report, open at least two of the places it names and confirm
they decide the same thing differently. Drop a concept whose places turn
out to delegate to one another, or to be two different decisions that only
share a name; say in the report how many were dropped.

## 3. Report: the owners map

Report the concepts as a map, grouped by subsystem and ordered by what the
divergence costs (what it breaks first, then how many places it spans):

| Concept | Decided today in | Proposed owner | Deleted | Breaks today |
|---|---|---|---|---|
| Whether an implementation waits for the person | `ready.rs:540`, `task_run.rs:1724`, `runs.rs:679` | `PersonAction`, decided once in the domain | `sorted()`, `not_set_up`'s fallback | a stopped database spends the agent's attempts |

Then, per subsystem, the **options** with their cost, the complete one
first and recommended:

- **Complete:** one owner per concept, every user moved, every old place
  deleted, and a test or lint that keeps a new copy from appearing (an
  exhaustive `match`, a forbidden call, a type that cannot be built
  elsewhere).
- **Partial:** the owner exists and the riskiest users move; the rest stay,
  listed.
- **Minimal:** fix only the divergence that breaks something today.

Each option says what it deletes and roughly how many files it touches. The
usual report rules still apply: `path:line`, confidence, and what was not
covered.

## 4. Next step: decide the architecture

Add this option to the defect mode's next steps (§5) whenever the map holds
a concept: **decide the architecture**. On it:

1. Ask, through AskUserQuestion, one question per subsystem with the options
   above (at most four questions per call; several calls for a large map).
   An answer that asks for an explanation or another option gets it, and
   the question is asked again.
2. Record each decision with its reason where the project keeps decisions
   (a `SPEC-<name>.md` at the root, DESIGN.md, or the project's equivalent).
3. Hand the decided architecture to `/plan-feature`, which writes the plan
   with, for each step: the failing test that shows the old behaviour or the
   missing guarantee, the owner to build, the users to move, and the
   **deleted** list. Order the steps in waves that do not step on each other:
   each step owns a disjoint set of files, an owner's contract lands before
   its users move, and the step that moves an owner's last user deletes the
   old code in the same step.

Never start moving code off the back of the map without that decision: an
architecture change touches code the user did not ask to change, and it is
theirs to choose.
