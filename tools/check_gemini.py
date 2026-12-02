"""Verify the Gemini API key works and list relevant models (free call)."""
import os
from pathlib import Path
from dotenv import load_dotenv
from google import genai

load_dotenv(Path(__file__).resolve().parent.parent / ".env")
k = os.environ.get("GEMINI_API_KEY", "")
print("prefix:", k[:3] + "...")
try:
    c = genai.Client(api_key=k)
    names = [m.name for m in c.models.list()]
    print("KEY WORKS -", len(names), "models visible")
    for n in names:
        if any(s in n for s in ("veo", "tts", "image", "flash", "pro")):
            print("  ", n)
except Exception as e:
    print("ERROR:", type(e).__name__, str(e)[:400])
