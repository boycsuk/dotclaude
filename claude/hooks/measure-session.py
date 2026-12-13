# hook-kind: recorder
"""SessionEnd hook: measure the session that ended and add it to the project's history.

Every session is measured, so the history the measure-implementation skill
compares against is complete whether or not anyone asked for a report. The
measuring itself is the skill's script (one owner); this hook only hands it
the transcript that ended. The line goes to
~/.claude/measurements/<project>.jsonl and replaces the session's earlier line
when a resumed session ends again.

SILENT BY CONSTRUCTION. A SessionEnd hook cannot change anything and Claude
Code drops its stdout, so it prints nothing; a payload it cannot use, a
missing transcript or a crash leaves the history as it was and exits 0, since
a session's exit must never wait on a measurement. Its `timeout` in
settings.json raises SessionEnd's 1.5-second budget: a long session's
transcripts take about two seconds to read.
"""

import importlib.util
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "_lib"))

import bootstrap  # noqa: E402,F401
import hookio  # noqa: E402

SCRIPT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                      "skills", "measure-implementation", "scripts", "measure.py")


def main():
    path = hookio.read_payload().get("transcript_path")
    if not isinstance(path, str) or not os.path.isfile(path) or not os.path.isfile(SCRIPT):
        return 0
    spec = importlib.util.spec_from_file_location("measure_implementation", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.record(path)
    return 0


if __name__ == "__main__":
    hookio.entrypoint(main)
