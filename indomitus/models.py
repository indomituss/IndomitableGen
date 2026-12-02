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
    LAST_USAGE.update(tin=0, tout=0)
    exe = shutil.which("codex.cmd") or shutil.which("codex")
    if not exe:
        raise RuntimeError("Codex CLI is not installed")
    r = subprocess.run(
        [exe, "exec", "--skip-git-repo-check", "--ephemeral", "--json",
         "-m", config.CODEX_MODEL, "-s", "read-only", "-"],
        input="Return only the requested content. Do not use tools or inspect files.\n\n" + prompt, capture_output=True, text=True, encoding="utf-8",
        timeout=timeout, cwd=config.ROOT)
    messages, errors = [], []
    for line in r.stdout.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("type") == "item.completed":
            item = event.get("item", {})
            if item.get("type") == "agent_message":
                messages.append(item.get("text", ""))
        if event.get("type") == "turn.completed":
            usage = event.get("usage", {})
            LAST_USAGE.update(tin=usage.get("input_tokens", 0), tout=usage.get("output_tokens", 0))
        if event.get("type") in {"error", "turn.failed"}:
            errors.append(str(event.get("message") or event.get("error")))
    if r.returncode or errors or not messages:
        raise RuntimeError("Astra call failed: " + ("; ".join(errors) or r.stderr[-500:] or "no final response"))
    return messages[-1].strip()


_CLIENT = None


def _gemini():
    """One shared client: a throwaway client gets garbage-collected and closes mid-request."""
    global _CLIENT
    if _CLIENT is None:
        from google import genai
        vk = os.environ.get("VERTEX_API_KEY")  # Vertex = free-trial credits; AI Studio key = free tier
        _CLIENT = genai.Client(vertexai=True, api_key=vk) if vk else genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    return _CLIENT


def gemini_text(prompt):
    return _gemini().models.generate_content(model=config.ROUTES["gemini_text"], contents=prompt).text


def gemini_image(prompt, out: Path):
    """Returns True if an image was written. Free tier may have no image quota -> False."""
    from google.genai import types
    LAST_USAGE.update(tin=0, tout=0)
    try:
        r = _gemini().models.generate_content(
            model=config.ROUTES["image"], contents=prompt,
            config=types.GenerateContentConfig(response_modalities=["IMAGE"],
                                               image_config=types.ImageConfig(aspect_ratio="9:16")))
        um = r.usage_metadata
        LAST_USAGE.update(tin=getattr(um, "prompt_token_count", 0) or 0, tout=getattr(um, "candidates_token_count", 0) or 0)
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
