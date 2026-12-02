# Indomitus

Local reel pipeline using Astra through Codex for scripts and batched image-prompt refinement, Edge TTS for narration, Gemini for images, and FFmpeg for assembly.

Run:
```
.venv\Scripts\python make_reel.py "Monday mornings in an Indian office" --seconds 15
```

Astra is explicitly selected in `indomitus/config.py`. The reel CLI uses Astra for text generation. Text calls use subscription capacity; the ledger's $0 means no incremental API charge recorded, not unlimited usage.

The CLI can render placeholder previews if Google image generation is unavailable. The studio reports image failures and retains successful shots for retry.

Tests: `.venv\Scripts\python -m unittest discover -s tests -v`


## IndomitusGen Studio

Launch from this checkout: `.venv\Scripts\python studio_server.py`. Open http://127.0.0.1:8765.

Pick 15, 30, or 60 seconds, or enter a custom duration of 8 to 120 seconds.
The studio tries Claude Sonnet first for reel scripts and falls back to ChatGPT
Astra through Codex if Claude is unavailable or cannot produce a usable script.
Install the Codex CLI and sign in on the machine running the studio. ChatGPT
Astra also refines the shot prompts in one call, and Gemini creates the images. Narration runs before paid visuals. The optional
Veo opening adds a four-second shot with generated scene audio. Remaining shots
use animated stills. Configure the existing Vertex key in the local environment.
Set VERTEX_PROJECT if using another project.

The studio shows estimated generation spend and reuses saved scripts, prompts,
narration, and successful frames. An accepted Veo operation is also saved so a
status timeout can resume without a duplicate paid submission. A local cap is
checked before paid requests. Google billing and trial credit attribution are
reported separately by Google.

Import videos or generate a reel, then trim, split, reorder, caption, adjust
speed and volume, add a soundtrack, and export a vertical MP4. Browser storage
saves the timeline and soundtrack settings, and media stays in the local output
folder. The final export includes the soundtrack mix and caption overlays.
