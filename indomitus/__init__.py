"""Indomitus engine.

Windows consoles and subprocess pipes often default to a legacy code page (cp1252 'charmap')
that cannot print characters like arrows, Hindi or emoji. Force UTF-8 for every entry point
(CLI, studio server, tests) and never crash on an unprintable character.
"""
import os
import sys

os.environ.setdefault("PYTHONIOENCODING", "utf-8")
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
