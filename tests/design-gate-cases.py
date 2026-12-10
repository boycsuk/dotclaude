#!/usr/bin/env python3
"""Behavioural contract for design-gate.py.

Run:  python3 tests/design-gate-cases.py
      python3 tests/design-gate-cases.py --pwsh PATH   # PowerShell command form too

Two guarantees, both during an /implement-ui run and never outside one. Nothing
is written or delegated until the references question was put to the user and
the project's existing design was read. And in a project with
docs/design/tokens.json, a write to a design or style file may not introduce a
value the tokens do not hold.
"""

import json
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pyhook  # noqa: E402

TOKENS = {
    "color": {"themes": [{"id": "dark", "name": "Dark"}],
              "tokens": [{"name": "bg", "value": {"dark": "#08090a", "light": "#FFFFFF"}, "usage": "x"},
                         {"name": "veil", "value": "rgba(0, 0, 0, 0.5)", "usage": "x"}]},
    "type": {"families": {"sans": "\"Acme Sans\", sans-serif"},
             "groups": [{"styles": [{"name": "body", "fontSize": "16px", "lineHeight": "24px"}]}]},
    "spacing": {"tokens": [{"name": "md", "value": "12px", "usage": "x"}]},
    "radius": {"tokens": [{"name": "r", "value": "8px", "usage": "x"}]},
}


def entry(role, content):
    return {"type": role, "message": {"role": role, "content": content}, "timestamp": "2026-01-01T00:00:00Z"}


def use(name, ident, **tool_input):
    return entry("assistant", [{"type": "tool_use", "id": ident, "name": name, "input": tool_input}])


def result(ident, text="ok"):
    return entry("user", [{"type": "tool_result", "tool_use_id": ident, "content": text}])


def skill(ident="s1"):
    return use("Skill", ident, skill="implement-ui")


def asked(header="Referencias", ident="q1", text="answered"):
    return [use("AskUserQuestion", ident, questions=[{"question": "?", "header": header, "options": []}]),
            result(ident, text)]


TYPED = entry("user", "<command-message>implement-ui</command-message>\n"
                      "<command-name>/implement-ui</command-name>")


def says(text, **extra):
    return dict(entry("user", text), **extra)


OTHER_COMMAND = says("<command-name>/commit</command-name>")


def read(root, name):
    return use("Read", "r-" + name, file_path=os.path.join(root, "docs", "design", name))


def both(root):
    return [read(root, "tokens.json"), read(root, "README.md")]


# (label, has design, tool, target, text, entries(root) or None, expected)
GATE = [
    ("no skill run: an ordinary edit passes", False, "Edit", "src/a.py", "x", lambda r: [], "allow"),
    ("no transcript: an ordinary edit passes", False, "Edit", "src/a.py", "x", None, "allow"),
    ("skill started, nothing asked", False, "Edit", "src/a.tsx", "x", lambda r: [skill()], "deny"),
    ("skill typed by the user, nothing asked", False, "Write", "src/a.tsx", "x", lambda r: [TYPED], "deny"),
    ("delegating before asking", False, "Agent", "", "x", lambda r: [skill()], "deny"),
    ("asked in Spanish", False, "Edit", "src/a.tsx", "x", lambda r: [skill()] + asked(), "allow"),
    ("asked in English", False, "Edit", "src/a.tsx", "x", lambda r: [skill()] + asked("References"), "allow"),
    ("another question does not count", False, "Edit", "src/a.tsx", "x",
     lambda r: [skill()] + asked("Layout"), "deny"),
    ("a question that never ran does not count", False, "Edit", "src/a.tsx", "x",
     lambda r: [skill()] + asked(text="InputValidationError: bad"), "deny"),
    ("asked before the skill started does not count", False, "Edit", "src/a.tsx", "x",
     lambda r: asked() + [skill()], "deny"),
    ("a second run asks again", False, "Edit", "src/a.tsx", "x",
     lambda r: [skill()] + asked() + [skill("s2")], "deny"),
    ("another skill is no design run", False, "Edit", "src/a.tsx", "x",
     lambda r: [use("Skill", "s", skill="commit")], "allow"),
    ("the skill's name in a tool result is no run", False, "Edit", "src/a.tsx", "x",
     lambda r: [result("z", "<command-name>/implement-ui</command-name>")], "allow"),
    ("existing design unread", True, "Edit", "src/a.py", "x", lambda r: [skill()] + asked(), "deny"),
    ("only the tokens read", True, "Edit", "src/a.py", "x",
     lambda r: [skill()] + asked() + [read(r, "tokens.json")], "deny"),
    ("existing design read", True, "Edit", "src/a.py", "x", lambda r: [skill()] + asked() + both(r), "allow"),
    ("a canvas artboard without the skill", False, "Write", "c/A.dc.html", "<p>", lambda r: [], "allow"),
    ("the user moved on before the question", False, "Edit", "src/a.py", "x",
     lambda r: [skill(), says("leave it, fix the backend")], "allow"),
    ("the user interrupted the run", False, "Agent", "", "x",
     lambda r: [TYPED, entry("user", [{"type": "text", "text": "[Request interrupted by user]"}])], "allow"),
    ("the user typed another command", False, "Edit", "src/a.py", "x", lambda r: [skill(), OTHER_COMMAND], "allow"),
    ("the skill's own text is no user message", False, "Edit", "src/a.tsx", "x",
     lambda r: [TYPED, says("# Implement UI", isMeta=True)], "deny"),
    ("a notification is no user message", False, "Edit", "src/a.tsx", "x",
     lambda r: [skill(), says("<task-notification>done</task-notification>"),
                says("[SYSTEM NOTIFICATION - NOT USER INPUT]")], "deny"),
    ("a compaction summary is no user message", False, "Edit", "src/a.tsx", "x",
     lambda r: [skill(), says("This session is being continued", isCompactSummary=True)], "deny"),
    ("a new run after the user moved on asks again", False, "Edit", "src/a.tsx", "x",
     lambda r: [skill(), says("leave it"), skill("s2")], "deny"),
    ("a canvas artboard after the question", False, "Write", "c/A.dc.html", "<p>",
     lambda r: [skill()] + asked(), "allow"),
]

VALUES = [
    ("a token color", "src/a.css", "a{color:#08090A}", "allow"),
    ("a short spelling of a token color", "src/a.css", "a{color:#fff}", "allow"),
    ("an opaque rgb of a token color", "src/a.css", "a{color:rgb(8, 9, 10)}", "allow"),
    ("a token rgba, spaced otherwise", "src/a.css", "a{background:rgba(0,0,0,.5)}", "allow"),
    ("a color outside the tokens", "src/a.css", "a{color:#123456}", "deny"),
    ("a short color outside the tokens", "src/a.css", "a{color:#abc}", "deny"),
    ("a short color late in a shorthand", "src/a.css", "a{border:1px solid #abc;}", "deny"),
    ("an rgb outside the tokens", "src/a.tsx", "const c = 'rgb(1,2,3)'", "deny"),
    ("a Tailwind arbitrary color", "src/a.tsx", "<b className='bg-[#123456]'/>", "deny"),
    ("an id selector is no color", "src/a.css", "#add { top: 0 }", "allow"),
    ("an anchor is no color", "src/a.html", "<a href='#facade'>", "allow"),
    ("an SVG reference is no color", "src/a.html", "<path fill='url(#fade)'/>", "allow"),
    ("an issue number is no color", "src/a.tsx", "// see (#123)", "allow"),
    ("a variable", "src/a.css", "a{color:var(--bg);font-size:var(--body)}", "allow"),
    ("a token type size in rem", "src/a.css", "a{font-size:1rem}", "allow"),
    ("a type size outside the tokens", "src/a.css", "a{font-size:15px}", "deny"),
    ("a JSX type size outside the tokens", "src/a.tsx", "s={{fontSize: 15}}", "deny"),
    ("a token radius", "src/a.css", "a{border-radius:8px 0}", "allow"),
    ("a round radius", "src/a.css", "a{border-radius:50%}", "allow"),
    ("a radius outside the tokens", "src/a.css", "a{border-radius:7px}", "deny"),
    ("a token family", "src/a.css", "a{font-family:\"Acme Sans\", sans-serif}", "allow"),
    ("a family outside the tokens", "src/a.css", "a{font-family:Inter, sans-serif}", "deny"),
    ("canvas spacing outside the tokens", "c/A.dc.html", "<p style='padding:13px'>", "deny"),
    ("canvas spacing from the tokens", "c/A.dc.html", "<p style='padding:12px 0;gap:1px'>", "allow"),
    ("spacing is not judged in code", "src/a.css", "a{padding:13px}", "allow"),
    ("native code, a color outside the tokens", "src/a.rs", "let c = \"#123456\";", "deny"),
    ("native code, rgb bytes outside the tokens", "src/a.rs", "Color::from_rgb8(1, 2, 3)", "deny"),
    ("native code, hex bytes of a token", "src/a.rs", "Color::from_rgb8(0x08, 9, 10)", "allow"),
    ("a test folder", "tests/a.css", "a{color:#123456}", "allow"),
    ("a folder that only contains the letters", "src/inspector/a.css", "a{color:#123456}", "deny"),
    ("a file that is no interface", "src/a.py", "c = '#123456'", "allow"),
    ("the tokens themselves", "docs/design/tokens.json", "\"#123456\"", "allow"),
]


def ready(root):
    return [skill()] + asked() + both(root)


def run(pwsh, root, target, tool, text, entries, old=None, **extra):
    tool_input = ({"prompt": text, "description": "d"} if tool == "Agent" else
                  pyhook.edit_input(os.path.join(root, target), text, tool))
    if old is not None:
        tool_input["old_string"] = old
    if entries is not None:
        extra["transcript_path"] = pyhook.write_transcript(os.path.dirname(root), entries(root))
    payload = pyhook.payload(tool, tool_input, cwd=root, **extra)
    code, out, err = pyhook.run("design-gate", payload, cwd=root, env={"CLAUDE_PROJECT_DIR": root}, pwsh=pwsh)
    return pyhook.verdict(code, out, err)


def project(design=True, tokens=None):
    root = os.path.join(tempfile.mkdtemp(prefix="design-gate-"), "proj")
    os.makedirs(root)
    if design:
        folder = os.path.join(root, "docs", "design")
        os.makedirs(folder)
        with open(os.path.join(folder, "tokens.json"), "w", encoding="utf-8") as fh:
            fh.write(json.dumps(TOKENS) if tokens is None else tokens)
        with open(os.path.join(folder, "README.md"), "w", encoding="utf-8") as fh:
            fh.write("# Design\n")
    return root


def main():
    args = pyhook.cli()
    failures = total = 0
    roots = []

    def fresh(**options):
        roots.append(project(**options))
        return roots[-1]

    for name, pwsh in pyhook.runners(args.pwsh):
        outcomes = [(label, run(pwsh, fresh(design=design), target, tool, text, entries), want)
                    for label, design, tool, target, text, entries, want in GATE]
        outcomes += [(label, run(pwsh, fresh(), target, "Write", text, ready), want)
                     for label, target, text, want in VALUES]

        root, none, css, bad = fresh(), (lambda r: []), "src/a.css", "a{color:#123456}"
        os.makedirs(os.path.join(root, "src"))
        with open(os.path.join(root, "src", "b.css"), "w", encoding="utf-8") as fh:
            fh.write(bad)
        beside = os.path.dirname(root)
        outcomes += [
            ("a subagent is not gated (its caller asked)",
             run(pwsh, root, "src/a.py", "Edit", "x", lambda r: [skill()], agent_id="a1"), "allow"),
            ("a subagent of a run uses the tokens", run(pwsh, root, css, "Write", bad, ready, agent_id="a1"), "deny"),
            ("a subagent outside a run", run(pwsh, root, css, "Write", bad, none, agent_id="a1"), "allow"),
            ("no run: any value", run(pwsh, root, css, "Write", bad, none), "allow"),
            ("no transcript: any value", run(pwsh, root, css, "Write", bad, None), "allow"),
            ("a follow-up message stays in the run",
             run(pwsh, root, css, "Write", bad, lambda r: ready(r) + [says("now the header")]), "deny"),
            ("another command ends the run",
             run(pwsh, root, css, "Write", bad, lambda r: ready(r) + [OTHER_COMMAND]), "allow"),
            ("an edit that keeps an old value",
             run(pwsh, root, css, "Edit", "a{color:#123456;top:0}", ready, old=bad), "allow"),
            ("a rewrite that keeps an old value",
             run(pwsh, root, "src/b.css", "Write", "b{color:#123456}", ready), "allow"),
            ("a style file of another project",
             run(pwsh, root, os.path.join(beside, "x.css"), "Write", bad, ready), "allow"),
            ("a canvas artboard in the scratchpad",
             run(pwsh, root, os.path.join(beside, "A.dc.html"), "Write", "<p style='color:#123456'>", ready), "deny"),
            ("unreadable tokens ask", run(pwsh, fresh(tokens="{broken"), css, "Write", bad, ready), "ask"),
            ("no tokens: any value", run(pwsh, fresh(design=False), css, "Write", bad, ready), "allow"),
        ]
        total += len(outcomes)
        for label, got, want in outcomes:
            if got != want:
                failures += 1
                print(f"  FAIL [{name}] {label}: want {want} got {got}")
    for root in roots:
        shutil.rmtree(os.path.dirname(root), ignore_errors=True)
    return pyhook.finish("design-gate", failures, total, args.pwsh)


if __name__ == "__main__":
    sys.exit(main())
