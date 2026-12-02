"""Indomitus CLI.  Example:
  .venv\\Scripts\\python make_reel.py "Monday mornings in an Indian office" --format sarcastic_narrator --language hinglish
"""
import argparse
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from indomitus import config
from indomitus.pipeline import FORMATS, make_reel

ap = argparse.ArgumentParser(description="Indomitus - Indomitable Generations")
ap.add_argument("idea")
ap.add_argument("--format", default="sarcastic_narrator", choices=list(FORMATS))
ap.add_argument("--language", default="english", choices=list(config.VOICES))
ap.add_argument("--seconds", type=int, default=30)
ap.add_argument("--style", default="cinematic realistic photo")
ap.add_argument("--tier", default=config.TIER, choices=["test", "demo"])
a = ap.parse_args()
config.TIER = a.tier
make_reel(a.idea, a.format, a.language, a.seconds, a.style)
