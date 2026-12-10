# hook-kind: guard
"""PreToolUse hook on Edit|Write|Agent: an /implement-ui run asks for references first and uses the project's tokens.

Nothing here applies outside a run. A run starts with a Skill call or the typed
command and ends when the user types another command, or interrupts or writes
before the question was asked.

1. Writing and delegating are denied until an AskUserQuestion headed
   "References" (or "Referencias") was put to the user and, where the project
   has a design, docs/design/tokens.json and docs/design/README.md were Read.
   Each run asks again. A subagent is not gated: it cannot ask, and its caller
   was.
2. With docs/design/tokens.json, a write to a design or style file may not
   introduce a color, type size, radius or font family (on a canvas, also a
   spacing) whose value the tokens do not hold. Only values the write adds
   count. Files outside the project are not judged, except canvas artboards,
   which are edited in the scratchpad.
"""

import os
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "_lib"))

import bootstrap  # noqa: E402,F401
import hookio  # noqa: E402
from transcript import entries_mentioning  # noqa: E402

SKILL = "implement-ui"
COMMAND = f"<command-name>/{SKILL}</command-name>"
ANY_COMMAND = "<command-name>"
HEADERS = ("references", "referencias")
DESIGN_FILES = ("docs/design/tokens.json", "docs/design/README.md")
CANVAS = ".dc.html"
STYLE_EXTENSIONS = (".css", ".scss", ".sass", ".less", ".tsx", ".jsx", ".vue", ".svelte", ".astro", ".html")
NATIVE_EXTENSIONS = (".rs", ".swift", ".kt", ".dart", ".qml", ".slint")
NOT_JUDGED = re.compile(r"(^|/)(docs|node_modules|vendor|target|dist|build|tests?|__tests__|specs?|fixtures?|mocks?)/"
                        r"|[._-](tests?|specs?|stories)\.[a-z]+$", re.I)

LONG_HEX = re.compile(r"(?<![\w&/])#([0-9a-fA-F]{8}|[0-9a-fA-F]{6})(?![\w-])")
SHORT_HEX = re.compile(r"(?:[:\"'\[]\s*#([0-9a-fA-F]{3,4})(?![\w-])"
                       r"|(?<![\w&/(])#([0-9a-fA-F]{3,4})(?=\s*[;\"'}\]!]))")
REFERENCE = re.compile(r"\bhref\s*=\s*\{?[\"'][^\"']*[\"']|\burl\([^)]*\)", re.I)
COLOR_CALL = re.compile(r"\b(?:rgba?|hsla?|oklch)\(\s*[^()$]*\)", re.I)
RGB8 = re.compile(r"\bfrom_rgba?8\(\s*(\w+)\s*,\s*(\w+)\s*,\s*(\w+)")
SIZE = re.compile(r"\b(font-size|fontSize|border-radius|borderRadius)\s*:\s*[\"']?([^;,\"'}\n]+)")
SPACING = re.compile(r"\b(padding|margin|gap)(?:-[a-z]+)*\s*:\s*[\"']?([^;,\"'}\n]+)")
FAMILY = re.compile(r"\b(?:font-family|fontFamily)\s*:\s*([^;}\n]+)")
LENGTH = re.compile(r"(?<![\w.(-])-?(\d*\.?\d+)(px|rem)?(?![\w.%])")
GENERIC = {"serif", "sans-serif", "monospace", "cursive", "fantasy", "system-ui", "ui-sans-serif", "ui-serif",
           "ui-monospace", "inherit", "initial", "unset"}
HAIRLINES = {0.0, 1.0, 2.0}


def hex_color(digits):
    d = digits.lower()
    if len(d) in (3, 4):
        d = "".join(c * 2 for c in d)
    return "#" + (d[:6] if d[6:] == "ff" else d)


def call_color(text):
    """A color function in one spelling, an opaque rgb() as its hex; None when it holds no literal."""
    name, args = re.match(r"(\w+)\(\s*(.*?)\s*\)$", text.lower(), re.S).groups()
    parts = [p for p in re.split(r"[\s,/]+", args) if p]
    if not any(re.match(r"[\d.]", p) for p in parts):
        return None
    if name.startswith("rgb") and len(parts) >= 3 and all(p.isdigit() and int(p) < 256 for p in parts[:3]):
        if len(parts) == 3 or parts[3] in ("1", "1.0", "100%"):
            return "#%02x%02x%02x" % tuple(int(p) for p in parts[:3])
    return name.rstrip("a") + "(" + ",".join(re.sub(r"^\.", "0.", p) for p in parts) + ")"


def colors(text):
    text = REFERENCE.sub("", text)
    short = [a or b for a, b in SHORT_HEX.findall(text)]
    found = {hex_color(m) for m in LONG_HEX.findall(text) + short}
    found |= {c for c in map(call_color, COLOR_CALL.findall(text)) if c}
    for parts in RGB8.findall(text):
        try:
            found.add("#%02x%02x%02x" % tuple(int(p, 0) for p in parts))
        except ValueError:
            continue
    return found


def pixels(number, unit):
    return round(float(number) * (16 if unit == "rem" else 1), 2)


def lengths(text, pattern):
    """{pixels: how the text spells it} of every length given to a property `pattern` matches."""
    found = {}
    for prop, value in pattern.findall(text):
        for number, unit in LENGTH.findall(value):
            if unit or prop in ("fontSize", "borderRadius"):
                found[pixels(number, unit)] = f"{prop}: {number}{unit}"
    return found


def families(text):
    """{name: how the text spells it} of the first family in each font-family."""
    found = {}
    for value in FAMILY.findall(text):
        first = value.split(",")[0].strip().strip("\"'`").strip()
        if re.match(r"[A-Za-z][\w -]*$", first) and first.lower() not in GENERIC:
            found[first.lower()] = f"font-family: {first}"
    return found


def no_tokens():
    return {"colors": set(), "lengths": set(), "families": set()}


def token_values(node, into):
    """Add to `into` every color, length and family spelled anywhere in tokens.json."""
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "families" and isinstance(value, dict):
                into["families"] |= {name.strip().strip("\"'").lower()
                                     for stack in value.values() for name in str(stack).split(",")}
            elif key == "family":
                into["families"].add(str(value).lower())
            if key not in ("usage", "name", "version", "fontWeight", "weight"):
                token_values(value, into)
    elif isinstance(node, list):
        for value in node:
            token_values(value, into)
    elif isinstance(node, str):
        into["colors"] |= colors(":" + node)
        into["lengths"] |= {pixels(n, u) for n, u in LENGTH.findall(node)}
    elif isinstance(node, (int, float)) and not isinstance(node, bool):
        into["lengths"].add(pixels(node, ""))


def values_outside(text, kind, tokens):
    """The values in `text` that `tokens` does not hold, as the model should see them."""
    found = colors(text) - tokens["colors"]
    if kind == "native":
        return found
    spaces = lengths(text, SPACING) if kind == "canvas" else {}
    found |= {shown for px, shown in lengths(text, SIZE).items() if px and px not in tokens["lengths"]}
    found |= {shown for px, shown in spaces.items() if px not in HAIRLINES | tokens["lengths"]}
    return found | {shown for name, shown in families(text).items() if name not in tokens["families"]}


def asks_for_references(tool_input):
    questions = tool_input.get("questions")
    return isinstance(questions, list) and any(
        isinstance(q, dict) and str(q.get("header", "")).strip().lower() in HEADERS for q in questions)


def typed_by_user(entry, text):
    """Whether `text` is a message the user wrote, not one the harness injected."""
    return (entry.get("type") == "user" and not entry.get("isMeta") and not entry.get("isCompactSummary")
            and not text.lstrip().startswith(("<", "[SYSTEM NOTIFICATION")))


def design_run(path):
    """(running, references asked, design files read) for the last /implement-ui run in a transcript."""
    if not isinstance(path, str):
        return False, False, set()
    needles = [SKILL.encode(), b"AskUserQuestion", b'"Read"']
    started = asked = False
    read, question = set(), None
    for entry in entries_mentioning(path, needles):
        message = entry.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if isinstance(content, str):
            content = [{"type": "text", "text": content}]
        if entry.get("isSidechain") or not isinstance(content, list):
            continue
        for block in content:
            if not isinstance(block, dict):
                continue
            kind, inp = block.get("type"), block.get("input")
            inp = inp if isinstance(inp, dict) else {}
            name = block.get("name") if kind == "tool_use" else None
            text = str(block.get("text")) if kind == "text" and entry.get("type") == "user" else ""
            if COMMAND in text or (name == "Skill" and str(inp.get("skill", "")).split(":")[-1] == SKILL):
                started, asked, read, question = True, False, set(), None
                needles.append(b'"user"')
            elif ANY_COMMAND in text or (text and not asked and typed_by_user(entry, text)):
                started = False
            elif name == "AskUserQuestion" and asks_for_references(inp):
                question = str(block.get("id"))
                needles.append(question.encode())
            elif kind == "tool_result" and question and block.get("tool_use_id") == question:
                asked = asked or "InputValidationError" not in str(block.get("content"))
            elif name == "Read":
                target = "/" + str(inp.get("file_path", "")).replace("\\", "/")
                read |= {f for f in DESIGN_FILES if target.endswith("/" + f)}
    return started, asked, read


def gate(asked, read, root):
    """Why a call in a run must wait, or None."""
    if not asked:
        return ("ask the user first whether to look for references: one AskUserQuestion question with the header "
                "exactly \"References\" (\"Referencias\" in Spanish), as implement-ui step 0 says. It is asked on "
                "every run, even when the user brought a design")
    missing = [f for f in DESIGN_FILES if f not in read and os.path.isfile(os.path.join(root, f))]
    if missing:
        return (f"this project already has a design. Read {' and '.join(missing)} with the Read tool first, and "
                f"build on its tokens and components")
    return None


def kind_of(target, root):
    """"canvas", "style" or "native" for a file whose values are judged, else None."""
    if target.endswith(CANVAS):
        return "canvas"
    try:
        rel = os.path.relpath(target, root).replace("\\", "/")
    except ValueError:
        return None
    if rel.startswith("../") or NOT_JUDGED.search(rel):
        return None
    ext = os.path.splitext(target)[1].lower()
    return "style" if ext in STYLE_EXTENSIONS else "native" if ext in NATIVE_EXTENSIONS else None


def existing(target):
    try:
        with open(target, encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except OSError:
        return ""


def judge_values(tool_input, target, root):
    path = os.path.join(root, DESIGN_FILES[0])
    kind = kind_of(target, root)
    new = tool_input.get("content", tool_input.get("new_string"))
    if not kind or not isinstance(new, str) or not os.path.isfile(path):
        return
    old = existing(target) if "content" in tool_input else str(tool_input.get("old_string") or "")
    added = values_outside(new, kind, no_tokens()) - values_outside(old, kind, no_tokens())
    if not added:
        return
    data = hookio.load_json(path)
    if not isinstance(data, dict):
        hookio.ask(f"{DESIGN_FILES[0]} cannot be read as JSON, so the values this write adds were not checked "
                   f"against the project's tokens.")
        return
    tokens = no_tokens()
    token_values(data, tokens)
    unknown = sorted(values_outside(new, kind, tokens) & added)
    if unknown:
        hookio.deny(f"BLOCKED: {os.path.basename(target)} adds values that are not in {DESIGN_FILES[0]}: "
                    f"{', '.join(unknown[:8])}. Use the project's token for that purpose. If none fits, the "
                    f"design system is changing: agree the new token with the user, add it to "
                    f"{DESIGN_FILES[0]}, then write this again.")


def main():
    payload = hookio.read_payload()
    tool_input = payload.get("tool_input")
    if not isinstance(tool_input, dict):
        return 0
    root = hookio.project_dir(payload)
    target = tool_input.get("file_path")
    target = os.path.join(payload.get("cwd") or root, target) if isinstance(target, str) and target else None
    running, asked, read = design_run(payload.get("transcript_path"))
    if not running:
        return 0
    if not payload.get("agent_id"):
        reason = gate(asked, read, root)
        if reason:
            hookio.deny(f"BLOCKED: {reason}.")
            return 0
    if target and payload.get("tool_name") in ("Edit", "Write"):
        judge_values(tool_input, target, root)
    return 0


if __name__ == "__main__":
    hookio.entrypoint(main)
