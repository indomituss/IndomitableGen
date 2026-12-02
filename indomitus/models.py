"""Thin wrappers around each AI provider. Subscriptions run headless via their CLIs."""
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

from dotenv import load_dotenv

from . import config

load_dotenv(config.ROOT / ".env")
LAST_USAGE = {"tin": 0, "tout": 0}   # token usage of the most recent call, read by the ledger


def _extract_json(text):
    m = re.search(r"```(?:json)?\s*(\{.*?\}|\[.*?\])\s*```", text, re.S) or re.search(r"(\{.*\}|\[.*\])", text, re.S)
    if not m:
        raise ValueError("no JSON in model output:\n" + text[:500])
    return json.loads(m.group(1))


def claude(prompt, timeout=240):
    exe = shutil.which("claude") or "claude"
    r = subprocess.run([exe, "-p", prompt, "--max-turns", "1", "--output-format", "json"], capture_output=True,
                       text=True, encoding="utf-8", timeout=timeout)
    if r.returncode:
        raise RuntimeError("claude failed: " + r.stderr[:300])
    j = json.loads(r.stdout)
    u = j.get("usage", {})
    LAST_USAGE.update(tin=u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0)
                      + u.get("cache_creation_input_tokens", 0), tout=u.get("output_tokens", 0))
    return j.get("result", "").strip()


def codex(prompt, timeout=300):
    exe = shutil.which("codex") or shutil.which("codex.cmd") or "codex"
    # prompt goes via stdin ("-"): Windows argument quoting mangles JSON passed on the command line
    r = subprocess.run([exe, "exec", "--skip-git-repo-check", "-s", "read-only", "-"], input=prompt,
                       capture_output=True, text=True, encoding="utf-8", timeout=timeout, cwd=config.ROOT)
    if r.returncode:
        raise RuntimeError("codex failed: " + r.stderr[-300:])
    m = re.search(r"tokens used\s*([\d,]+)", r.stderr + r.stdout)
    LAST_USAGE.update(tin=int(m.group(1).replace(",", "")) if m else 0, tout=0)
    return r.stdout.strip()


_CLIENT = None


def _gemini():
    """One shared client: a throwaway client gets garbage-collected and closes mid-request."""
    global _CLIENT
    if _CLIENT is None:
        from google import genai
        _CLIENT = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    return _CLIENT


def gemini_text(prompt):
    return _gemini().models.generate_content(model=config.ROUTES["gemini_text"], contents=prompt).text


def gemini_image(prompt, out: Path):
    """Returns True if an image was written. Free tier may have no image quota -> False."""
    from google.genai import types
    try:
        r = _gemini().models.generate_content(
            model=config.ROUTES["image"], contents=prompt,
            config=types.GenerateContentConfig(response_modalities=["IMAGE"],
                                               image_config=types.ImageConfig(aspect_ratio="9:16")))
        um = r.usage_metadata
        LAST_USAGE.update(tin=um.prompt_token_count or 0, tout=um.candidates_token_count or 0)
        for part in r.candidates[0].content.parts:
            if part.inline_data:
                out.write_bytes(part.inline_data.data)
                return True
    except Exception as e:
        print("   image model unavailable:", str(e)[:160])
    return False


async def _tts(text, voice, rate, pitch, out):
    import edge_tts
    await edge_tts.Communicate(text, voice, rate=rate, pitch=pitch).save(str(out))


def tts(text, out: Path, language="english", style="sarcastic"):
    import asyncio
    s = config.VOICE_STYLE.get(style, config.VOICE_STYLE["default"])
    asyncio.run(_tts(text, config.VOICES.get(language, config.VOICES["english"]), s["rate"], s["pitch"], out))


extract_json = _extract_json
