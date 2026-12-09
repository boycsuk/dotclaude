# hook-kind: feedback
"""PostToolUse hook: run the project's linter/typechecker on an edited file and report failures.

Auto-detects the stack (JS/TS scripts `typecheck`/`lint` with the runner the
lockfile names, ruff/mypy, `cargo check` of the edited crate, go vet). Silent when nothing applies, when a
tool is missing, and when a check times out: a timeout is the budget's fault,
not the code's, and reporting it makes Claude "fix" errors that do not exist.
Failures go back to Claude
through hookio.feedback (exit 2), so it corrects them on the next turn.

Each check is bounded by VERIFY_TIMEOUT seconds (default 15; the matrix
overrides it), under the 60s per-hook timeout in settings.json, and the checks
of one edit run concurrently, so the wait is the slowest check, not the sum.
A report is capped at MAX_LINES per check, keeping the edited file's lines
first: a project with existing lint debt otherwise re-injected its whole
report on every edit, and whole-project checks are labelled as such so Claude
does not "fix" files the edit never touched.

A Rust project whose builds take turns (a `target/build.lock` in the project
or a folder above it, as parallel agents' worktrees below a main checkout
share) runs its check under `flock` on that lock, so an edit's check never
competes with a build for memory: it waits inside its budget and stays silent
when its turn does not come.
"""

import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "_lib"))

import bootstrap  # noqa: E402,F401
import hookio  # noqa: E402

JS = {"ts", "tsx", "mts", "cts", "js", "jsx", "mjs", "cjs"}
LOCK_RUNNERS = (("bun.lockb", "bun"), ("bun.lock", "bun"), ("pnpm-lock.yaml", "pnpm"), ("yarn.lock", "yarn"))
MAX_LINES = 40
WHOLE, THIS_FILE, THIS_CRATE = "whole project", "this file", "this crate"
# What `flock -E` exits with when the build lock stayed taken past the budget.
LOCK_BUSY = 75


def trim(output, file):
    """`output` cut to MAX_LINES, the lines naming the edited file kept first, order preserved."""
    lines = output.splitlines()
    if len(lines) <= MAX_LINES:
        return output
    name = os.path.basename(file)
    ranked = sorted(range(len(lines)), key=lambda i: (name not in lines[i], i))
    kept = sorted(ranked[:MAX_LINES])
    cut = len(lines) - len(kept)
    return "\n".join(lines[i] for i in kept) + f"\n... {cut} more line(s) cut; run /verify for the full report"


def build_lock(root):
    """The lock file a project's builds take turns on (`target/build.lock` here or in a parent), or None."""
    folder = os.path.abspath(root)
    while True:
        lock = os.path.join(folder, "target", "build.lock")
        if os.path.isfile(lock):
            return lock
        parent = os.path.dirname(folder)
        if parent == folder:
            return None
        folder = parent


def run(check, root, file):
    """The failure report of one (label, scope, argv) check, or None when it passes or cannot run."""
    label, scope, argv = check
    exe = shutil.which(argv[0])
    if not exe:
        return None
    timeout = int(os.environ.get("VERIFY_TIMEOUT") or 15)
    command = [exe] + argv[1:]
    # A project whose builds take turns (a parallel agent's worktree finds the
    # main checkout's lock above it) waits its turn inside the budget, and a
    # check that never gets it is silent like any other timeout.
    lock = build_lock(root) if argv[0] == "cargo" else None
    flock = shutil.which("flock") if lock else None
    if flock:
        command = [flock, "-w", str(timeout), "-E", str(LOCK_BUSY), lock] + command
    try:
        proc = subprocess.run(command, cwd=root, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=timeout)
    except (subprocess.TimeoutExpired, OSError):
        return None
    if proc.returncode == 0 or (flock and proc.returncode == LOCK_BUSY):
        return None
    return f"{label} ({scope}) failed:\n{trim((proc.stdout + proc.stderr).rstrip(), file)}\n"


def js_checks(root):
    if not os.path.isfile(os.path.join(root, "package.json")):
        return []
    runner = next((r for lock, r in LOCK_RUNNERS
                   if os.path.exists(os.path.join(root, lock)) and shutil.which(r)), "npm")
    try:
        with open(os.path.join(root, "package.json"), encoding="utf-8-sig") as fh:
            scripts = json.load(fh).get("scripts") or {}
    except (OSError, ValueError, AttributeError):
        return []
    # Under "scripts" specifically: a grep over the whole file once matched
    # dependency names and ran scripts that do not exist.
    return [(name, WHOLE, [runner, "run", name, "--silent"])
            for name in ("typecheck", "lint") if name in scripts]


def python_checks(root, file):
    checks = []
    if any(os.path.exists(os.path.join(root, f)) for f in ("pyproject.toml", "ruff.toml", ".ruff.toml")):
        checks.append(("ruff", THIS_FILE, ["ruff", "check", file]))
    try:
        with open(os.path.join(root, "pyproject.toml"), encoding="utf-8") as fh:
            if "[tool.mypy]" in fh.read():
                checks.append(("mypy", THIS_FILE, ["mypy", file]))
    except OSError:
        pass
    return checks


def package_name(text):
    """`[package] name` of a Cargo.toml's text, or None (a virtual workspace has none)."""
    try:
        import tomllib                           # Python 3.11+
    except ImportError:
        tomllib = None
    if tomllib:
        try:
            name = tomllib.loads(text).get("package", {}).get("name")
        except (tomllib.TOMLDecodeError, AttributeError):
            return None
        return name if isinstance(name, str) else None
    import re
    section = None
    for line in text.splitlines():
        header = re.match(r"\s*\[([^\[\]]+)\]\s*(#.*)?$", line)
        if header:
            section = header.group(1).strip()
            continue
        found = re.match(r"\s*name\s*=\s*[\"']([^\"']+)[\"']", line)
        if section == "package" and found:
            return found.group(1)
    return None


def crate_of(root, file):
    """The package of the nearest Cargo.toml above `file` (within `root`), or None.

    The nearest manifest decides: one without a package (a virtual workspace)
    means the whole workspace, never a crate further up.
    """
    folder = os.path.dirname(os.path.abspath(file))
    while inside(os.path.join(folder, "x"), root):
        manifest = os.path.join(folder, "Cargo.toml")
        if os.path.isfile(manifest):
            try:
                with open(manifest, encoding="utf-8") as fh:
                    return package_name(fh.read())
            except (OSError, UnicodeDecodeError):
                return None
        if os.path.normcase(folder) == os.path.normcase(os.path.abspath(root)):
            return None
        folder = os.path.dirname(folder)
    return None


def rust_checks(root, file):
    """`cargo check` of the edited file's crate: cheap while editing; clippy and the suite are /verify's."""
    base = ["cargo", "check", "--quiet", "--message-format=short"]
    crate = crate_of(root, file)
    if crate:
        return [("cargo check", THIS_CRATE, base + ["-p", crate])]
    return [("cargo check", WHOLE, base)]


def checks_for(root, file, ext):
    if ext in JS:
        return js_checks(root)
    if ext in ("py", "pyi"):
        return python_checks(root, file)
    if ext == "rs" and os.path.isfile(os.path.join(root, "Cargo.toml")):
        return rust_checks(root, file)
    if ext == "go" and os.path.isfile(os.path.join(root, "go.mod")):
        return [("go vet", WHOLE, ["go", "vet", "./..."])]
    return []


def inside(file, root):
    """True when `file` is under `root` (separator-anchored; case-folded where the FS is)."""
    f, r = os.path.normcase(os.path.abspath(file)), os.path.normcase(os.path.abspath(root))
    return f.startswith(r.rstrip(os.sep) + os.sep)


def main():
    payload = hookio.read_payload()
    tool_input = payload.get("tool_input")
    file = tool_input.get("file_path") if isinstance(tool_input, dict) else None
    root = os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    if not isinstance(file, str) or not file or not os.path.isdir(root) or not inside(file, root):
        return 0
    ext = file.rsplit(".", 1)[-1].lower() if "." in os.path.basename(file) else ""
    checks = checks_for(root, file, ext)
    if not checks:
        return 0
    with ThreadPoolExecutor(max_workers=len(checks)) as pool:
        errors = [e for e in pool.map(lambda c: run(c, root, file), checks) if e]
    if not errors:
        return 0
    header = f"Checks failed after editing {file}."
    if any(f"({WHOLE})" in e for e in errors):
        header += (" Whole-project checks also report problems in files this edit did not touch: "
                   "fix what this edit caused unless asked to do more.")
    return hookio.feedback(header + "\n" + "\n".join(errors))


if __name__ == "__main__":
    hookio.entrypoint(main)
