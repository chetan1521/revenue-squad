"""Evaluation harness: synthetic drift scenarios, builder mutations, model comparison."""

import sys

# I-7 again: the eval scripts print ✅/❌ and are not started through squad.cli, so a Windows
# cp1252 console (or a redirect to a file) crashed them after the results were saved.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")
