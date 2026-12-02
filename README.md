# Indomitus

Local reel pipeline using Astra through Codex for scripts and batched image-prompt refinement, Edge TTS for narration, Gemini for images, and FFmpeg for assembly.

Run:
```
.venv\Scripts\python make_reel.py "Monday mornings in an Indian office" --seconds 15
```

Astra is explicitly selected in `indomitus/config.py`. No Claude calls are made by the pipeline. Text calls use subscription capacity; the ledger's $0 means no incremental API charge recorded, not unlimited usage.

Gemini image access currently returns quota errors. Such runs are placeholder previews, not generated-footage results. Placeholder markers allow images to be retried later. The pipeline does not yet generate video footage or perform semantic video review.

Tests: `.venv\Scripts\python -m unittest discover -s tests -v`
