"""Have Gemini (Vertex) watch reference reels and write a detailed style breakdown."""
import sys, time
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent))
from pathlib import Path
from indomitus import models
from google.genai import types

PROMPT = """You are a viral short-form video director analysing an Instagram/YouTube reel (it may be a screen recording; ignore phone UI).
Report precisely, in English, with timestamps:
1. VISUAL STYLE: realistic / 3D animated / cartoon / mixed? Render quality, lighting, camera moves, shot lengths, number of cuts.
2. CHARACTERS: who/what appears. Are they depictions of real, identifiable public figures? If yes, name who they appear to depict and how (realistic likeness, caricature, voice impression).
3. FULL SCRIPT: transcribe all spoken dialogue/narration verbatim with speaker labels and timestamps (original language, Hindi/Hinglish as spoken).
4. VOICE & AUDIO: narrator vs character dialogue, voice tone/energy, lip-sync present?, music, sound effects, meme sounds.
5. COMEDY STRUCTURE: hook in first 2s, escalation, punchline, why it's funny.
6. TEXT ON SCREEN: captions style, font, position, emojis.
7. WHAT MAKES IT HIGH QUALITY vs a cheap AI slideshow.
Be concrete; this will be used to reproduce the *format and quality level*."""

for path in sys.argv[1:]:
    p = Path(path)
    for attempt in range(4):
        try:
            r = models._gemini().models.generate_content(
                model="gemini-3.5-flash",
                contents=[types.Part.from_bytes(data=p.read_bytes(), mime_type="video/mp4"), PROMPT])
            out = p.with_suffix(".analysis.md"); out.write_text(r.text, encoding="utf-8")
            print(f"==== {p.name} ====\n{r.text}\n"); break
        except Exception as e:
            print(f"{p.name}: attempt {attempt+1} failed: {str(e)[:200]}"); time.sleep(15)
