# Task: Veo voices directed by Claude — for the next agent (ChatGPT)

## USER DECISION (overrides anything below)
Voices = **Veo + Claude**:
- **Veo 3.1 native speech is the voice engine.** Every speaking shot is rendered by Veo with `generateAudio=True` and the
  exact line quoted in the prompt, so the character speaks with real lip-sync. Use the clip's own audio.
- **Claude (`models.claude`) is the voice director and judge** (it cannot produce audio): it writes the per-line
  delivery direction that goes into the Veo prompt (emotion, pace, emphasis, accent: Hindi/Hinglish/English), and after
  rendering, Gemini listens (`models.gemini_watch`) and Claude decides keep vs. re-render (max 1 re-render per shot).
- Gemini TTS / VoiceStudio are fallbacks ONLY when Veo refuses a shot or returns no usable speech.
- Narrator lines (no on-screen speaker): Veo can't lip-sync off-screen narration — use Gemini TTS for narrator lines.

---
(Original broader brief, for reference:)

Read README.md, HANDOFF.md, indomitus/story.py, indomitus/story_review.py, indomitus/models.py
(gemini_tts, gemini_watch, codex, claude, _vertex_post), indomitus/studio_media.py (veo_clip),
studio_server.py, studio/index.html, studio/studio.js first. Keys live in .env — never print/copy/commit them.

## Goal
In Animated Story mode, generate each spoken line with several voice engines and keep the best one per line.

1. **Gemini TTS** — existing `models.gemini_tts` (Vertex REST, global, gemini-2.5-flash-tts).
2. **Veo native speech** — Veo 3.1 speaks with lip-sync when `generateAudio=True` and the prompt quotes the line.
   Render speaking shots with speech, extract the clip audio as a candidate take. If it wins, keep the clip's own
   audio for that shot (true lip-sync).
3. **VoiceStudio** (https://voicestudio.sh, github.com/debpalash/VoiceStudio) — installed on this laptop by the user.
   Find the install + how to start it; local API on port 3900 (OpenAI-compatible routes, /mcp). Discover the real TTS
   endpoint (/docs or /openapi.json) and add `models.voicestudio_tts(text, voice, out, direction)`.
   Default OmniVoice weights are NON-COMMERCIAL — prefer a commercial-friendly engine and document which one.
   Laptop: RTX 3050 4 GB VRAM, 15 GB RAM.
4. **Judge** — Claude/Astra cannot make audio. Gemini listens to each take
   (`models.gemini_watch(path, prompt, mime="audio/wav")`) and scores naturalness, emotion vs. acting direction,
   pronunciation (Hindi/Hinglish/English), clarity; Claude (`models.claude`) or Astra (`models.codex`) picks.
   Rule: Veo speaking take wins ties (lip-sync), else best TTS take over Veo visuals. Cache all takes and verdicts.

## UI
"Voice engine" selector: Auto (audition) / Gemini / VoiceStudio / Veo speech. Default Auto. Show winner per line.

## Tests / budget / safety
- Live test: one English, one Hindi (Devanagari), one Hinglish line. Keep live spend under $4.
- Unit tests (no network): selection logic; VoiceStudio offline -> other engines still work.
- No cloning of real people. VoiceStudio cloning only from the user's own voice when explicitly provided.

## Commit rules
`git -c user.name=indomituss -c user.email=kartikaychawla1@gmail.com commit ...`, no AI co-author trailers,
then `git push origin main` (https://github.com/indomituss/IndomitableGen).
