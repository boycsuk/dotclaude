# Design craft

What makes a canvas good rather than merely complete. Read it at step 1,
before the first artboard, and go through §3 again on every artboard before
showing it. The mechanics of the canvas (pages, files, components,
`<dc-import>`) are `design-canvas.md`; this file is about the choices.

## 1. Tokens derived from the product

When the project has no tokens yet, derive them from the product and the
people who use it: what they do with it, for how long, and in what light.
Write the reason for the type family, the accent and the density in a note
on the canvas. Then ask what you would have chosen for *any* product of its
kind, and change what matches: a first palette taken from habit is the one
every generated interface shares.

## 2. Look at real products, then draw directions

- Before a new screen or a significant component, look at how about five
  well-made products solve the same thing, through the web when you can
  reach it. Most should be products of the same kind and density as this
  one. Note how each lays out its busiest view, its states and its one
  primary action, not only how it looks.
- Name each one in a sticky note beside the design, with what you took from
  it. Without the web, say so in the note and name what you know instead.
- A new screen starts on the explorations page as **two or three genuinely
  different directions**, side by side: a different layout or hierarchy, not
  the same one recoloured. Refine none of them until the user chooses one
  (AskUserQuestion, with each direction named and its trade-off). The chosen
  one is promoted; the others stay as explorations.

## 3. Craft — checked on every artboard

- Hierarchy comes from weight and colour before size. Make secondary text
  quieter rather than everything louder.
- Start with more whitespace than seems needed, then remove it. Spacing is on
  the token scale, larger between groups than within one.
- Two or three type sizes per component, no more.
- A border only where background contrast, spacing or a shadow cannot
  separate two things. On a dark theme, elevation shows by lightness.
- One primary action per screen; every other action is quieter.
- Every state is drawn: empty, loading, error, disabled with its reason, and
  content too long for its place.
- Real content, never filler, and as uneven as the real thing: names of
  different lengths, plausible numbers with their units, one item that failed
  or is late. Tidy sample data hides what breaks a layout. Draw only the data
  the brief or the project gives; what is missing is a gap, said in a note.
- On a screen people work in, the content sets the density: rows, tables and
  lists as close as the token sizes allow, with the room kept for the gaps
  between groups.
- A frame is for one thing a person acts on as a whole. Group with spacing and
  alignment first; a frame inside a frame is never needed.
- Colour carries meaning: a state, the selection, the primary action, a series
  in a chart. Each colour on a screen can be named for what it says, and
  pressable controls still look pressable.
- An icon is there when it is the control, or when it tells apart what the
  words alone do not. Labels in sentence case.
- A figure stands where the person acts on it, with what it is measured
  against; when several compete, the one the screen exists for leads.
- Every decorative element (glow, blur, gradient, glass, illustration) shows
  something the person can name — focus, a layer above another, a microphone
  listening. One that says nothing is removed.
- Motion is restrained and has a purpose; under reduced motion it stands
  still.
- Every text follows `~/.claude/rules/interface-words.md`.

## 4. Look at it before the user does

- Look at each artboard once at its size and once as a **thumbnail**: the
  thing the screen exists for still leads.
- **Cover the product's name**: the screen still reads as this product, made
  of its own data, and not as any app of its kind.
- Every reason a note gives shows in the drawing; check each one.
- Say in the hand-in what you fixed this way, or that you could not see the
  artboards and checked the markup instead.

## 5. Building it

- For every state the spec names, first write the test that renders it and
  see it fail, then build the state (`~/.claude/rules/tests.md`).
- Accessible from the start: every control reached and used from the
  keyboard in a sensible order, the contrast the tokens give, and the stack's
  accessibility checker passing.
- Verification (step 5 of the skill) compares the image of what the code draws
  against the artboard, and **measures** what can be measured instead of
  eyeballing it: contrast ratios, sizes and spacing in pixels against the
  tokens, the order focus moves in, text that overflows.
