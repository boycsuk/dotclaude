---
paths:
  - "**/{i18n,l10n,locale,locales,translations,lang}/**"
  - "**/*.{strings,stringsdict,xcstrings,arb}"
  - "**/strings.xml"
  - "**/*.{tsx,jsx,vue,svelte,swift,kt,html}"
---
<!--
  Loaded when Claude reads a translation catalogue or a UI source file. It
  governs the words a person reads in the product's interface, not chat
  replies (the output style) nor READMEs (/readme).
-->

# Interface words

Check each text a person reads in the interface against these before handing it in. Change only what breaks one; a text that already passes stays as it is.

- Every text says what this is, what happened, or what to do next. Name the real thing: "{host} has not answered since 14:02".
- Write only facts the code shows. If a text needs a cause, a time or a step you cannot point to, leave the text and report it.
- A title names the screen or the task ("Sign in to {host}"), never a mood. An error says what failed, then the step that fixes it. An empty state says why it is empty and the action that fills it.
- An empty state or a placeholder where the person writes or asks says what can be asked or done there, with concrete examples. Never an open invitation.
- A key is a verb and its object: "Delete the session". Keys, labels and column heads are fragments; the sentence rules are for sentences.
- A setting says what it does when on; off only if it is not the opposite.
- The program never names itself or says "we". Leave the subject out or use the impersonal form: "Remembered for this project on this machine". The person ("you") and other actors stay named: the reader must know who acts. The product's name stays only in the window title, the version line and file or command names.
- A thing is the subject only of what it literally does. Branches do not travel, keys do not vanish, pages do not talk.
- Make a promise only where the code keeps it; say the fact it rests on: "Encrypted connection (HTTPS)".
- Use the word a person would say at a colleague's desk. One idea per sentence, or two joined by "and", "because" or "so". Split what needs a second read.
- A colon introduces a list, an example or a value, never a reveal. Join clauses with a full stop, not a semicolon or a dash.
- A list is as long as the facts: no triplet for rhythm, no catch-all at its end. Write "not X" only where the reader expects X. End on the last fact, never on a maxim that repeats it.
- No jokes, no comments on the person, no exclamation marks, no emoji, no apology, no courtesy formulas. Sentence case everywhere.
- One name for one thing in every text and language; the project's glossary decides, where it has one.
- Write each language as its readers speak it: their form of address, their question and quotation marks, their usual word for each thing. Translate the meaning, not the words.
- Read every text aloud as if it were alone on the screen. If it could sit on another product's page, rewrite it with a fact.

**Why:** a person reads the interface to know what is happening and what to do next. A fact answers that; a slogan, a welcome or a promise the code does not keep makes them read twice and trust the screen less.
