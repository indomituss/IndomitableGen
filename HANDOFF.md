# Handoff — Indomitus v1 (from Claude to ChatGPT/Codex)

## State (2026-12-02)
- Pipeline v1 written: `make_reel.py` → `indomitus/pipeline.py`
  1. script (Claude via `claude -p --output-format json`)
  2. image-prompt refine (ChatGPT via `codex exec`, ONE batched call)
  3. voice (edge-tts neural voices, free) — voice first locks timing
  4. visuals (Gemini `gemini-2.5-flash-image`, free tier; gradient fallback card if no quota)
  5. assemble (ffmpeg: Ken Burns motion, burned captions, swipe SFX on cuts, cue SFX, loudnorm -14 LUFS)
- `indomitus/config.py` = all knobs (tier, budgets, routing, prices, voices, caption look).
- `indomitus/ledger.py` = hard budget caps + live per-call display (tokens in/out, time, cost) + summary table (rich).
- Every step is cached in `output/reel_<hash>/` → rerunning the same idea costs nothing.
- First test run started: `python make_reel.py "Monday mornings in an Indian office" --language english`
  — NOT yet verified. The live token display was added after that run started.

## Known blockers
- Veo/TTS not visible on the AI Studio key (free tier). Billing failed with OR_BACR2_59 (profile was "Organization").
  $300 Cloud trial credits do NOT cover AI Studio Gemini API — use **Vertex AI** (`genai.Client(vertexai=True, project=..., location="us-central1")`)
  once the user has a Cloud free trial (Individual profile). Run ONE tiny Veo test and confirm credits paid it before more.
- Never ask the user to paste keys in chat.

## Next tasks (in order)
1. Run the test reel; fix any ffmpeg/JSON errors; watch `output/reel_*/final.mp4`.
2. Verify caption fonts render (drawtext fontfile relative to project root) and SFX volume balance.
3. Add level-1/2 review: Whisper word check (optional), Gemini Flash on 3–5 frames per shot; regenerate only on a clear, named failure; MAX_RETRIES=2, keep best.
4. Add `video` route: Veo 3.1 Fast (test tier) / hook shot on Standard (demo tier), cost via ledger before each call.
5. Studio web app (FastAPI + live progress, cost meter, reviewer log, replay mode) for the demo.

## Optimization rules (keep)
Cheap steps first, expensive last · retry only the failed component · cap retries · cache everything ·
subscriptions/free tier for text · per-reel and total hard caps · quality first, cost second.

## Update after first run (reel_ae9929fc, $0, 47.5 s, all checks passed)
- FIXED: Gemini "client has been closed" (now one shared client); Codex prompt now sent via stdin.
- Gemini image on free tier = 429 quota exhausted → shots use gradient fallback until Vertex/billing works.
- TODO: reel ran 47.5 s vs 30 s target → enforce word budget (~2.3 words/s) in script prompt or trim lines.
- Re-run the same command: script/voice are cached; prompts.json + shots were deleted so refine/images re-run.


## Astra repair and verification (2026-12-02)
- Both script and prompt refinement now explicitly use gpt-6-astra via Codex; no Claude/Opus calls were used.
- stdin transport verified live with Hindi, quotes and backslashes. Structured JSONL events provide separate input/output usage and explicit failures.
- Invalid/failed refinements no longer silently become cached successes. Cache version changed to avoid previous artifacts.
- Windows UTF-8 output and WinGet FFmpeg discovery fixed.
- Script response shape validated. Word-budget guidance added, but seconds remains a soft target: measured 23.68 s for a requested 15 s. Needs speech-duration-aware script rewriting; do not claim this is fixed.
- Gemini image quota still returns 429. Only one failed image request per run; placeholder markers support future retry and status.json explicitly reports degraded output.
- Three regression tests pass. Live Astra script/refinement and complete TTS/FFmpeg render passed, final has vertical video and audio.
- Verified artifact: output/reel_cc62484b/final.mp4. This is a placeholder preview, not realistic generated footage. No quality review of the audio performance has been performed.
- README corrected to describe implemented capabilities, rather than future providers/review.
