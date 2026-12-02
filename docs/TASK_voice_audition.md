# Task: best-voice selection ("voice audition") — for the next agent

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
