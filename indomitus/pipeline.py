"""Reel pipeline. Cheap steps first, expensive steps last, every step cached so reruns cost nothing."""
import hashlib
import json
import time
from pathlib import Path
from subprocess import TimeoutExpired

from . import config, media, models
from .ledger import Ledger, console


def _u():
    return dict(tin=models.LAST_USAGE["tin"], tout=models.LAST_USAGE["tout"])

FORMATS = {
    "animated_story": "Multi-character animated satire story (see story.py)",
    "sarcastic_narrator": "Deadpan sarcastic narrator roasting an everyday situation. Hook in line 1 (<2s). "
                          "Build with 3-5 escalating observations, final line is the punchline twist.",
    "pov": "POV reel: 'POV: ...' hook, then relatable escalating moments, ironic ending.",
    "fake_news": "Fake breaking-news anchor reporting a trivial event with extreme seriousness.",
}

SCRIPT_PROMPT = """You are a top Indian short-form comedy writer. Write a {seconds}-second vertical reel.
Idea: {idea}
Format: {fmt}
Language: {language}
Return ONLY JSON:
{{"title": str, "lines": [{{"text": spoken narration for this shot, "caption": 2-6 word on-screen caption,
"visual": vivid description of the image for this line, "sfx": one of [none, boom, ding, pop, sad_trombone, record_scratch_none, glitch, impact, riser, tick_tock]}}]}}
Use 3-6 lines and aim for {word_budget} spoken words TOTAL. Use complete thoughts and fit the time budget. Comic timing first. When the brief requests a named subject, keep their exact name in the visual description for every relevant shot. Frame invented scenes as AI-generated fiction or parody."""

REFINE_PROMPT = """Rewrite each image prompt so an image model produces a striking, coherent 9:16 frame for a comedy reel.
Keep the SAME main character described identically in every prompt (consistency). Retain any requested named subject verbatim. Add camera angle, lighting, style: {style}.
No text in images. Return ONLY a JSON list of strings, same order and count.
Prompts: {prompts}"""


def _cached(path: Path, fn):
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    val = fn()
    path.write_text(json.dumps(val, indent=1, ensure_ascii=False), encoding="utf-8")
    return val


def make_reel(idea, fmt="sarcastic_narrator", language="english", seconds=30, style="cinematic realistic photo", *, studio=False, hook=False, motion=False, audio=None, progress=lambda stage: None):
    hook = hook and not motion  # full motion already animates the opening
    if fmt == "animated_story":
        from .story import make_story
        return make_story(idea, seconds, style, motion=motion if studio else True, hook=hook, audio=audio, progress=progress)
    from .story import named_subjects
    requested = named_subjects(idea)
    run_id = hashlib.sha1(f"{('studio-v2', hook, motion) if (studio and motion) else (('studio-v2', hook) if studio else 'v2')}|{config.CODEX_MODEL}|{idea}|{fmt}|{language}|{seconds}|{style}".encode()).hexdigest()[:8]
    run = config.OUTPUT / f"reel_{run_id}"
    run.mkdir(parents=True, exist_ok=True)
    led = Ledger(run)
    t0 = time.time()
    console.rule(f"[bold cyan]INDOMITUS[/] · Indomitable Generations · run {run.name} · tier={config.TIER}")
    console.print(f"  idea=[bold]{idea}[/]  format={fmt}  lang={language}  {seconds}s  style={style}")

    progress("Writing script")
    console.print("[bold]1/5[/] script - " + ("Claude Sonnet" if studio else "Astra"))
    narration_seconds = seconds - (4 if hook else 0)

    def write_script():
        prompt = SCRIPT_PROMPT.format(
            seconds=narration_seconds, idea=idea, fmt=FORMATS[fmt], language=language,
            word_budget=max(5, int((narration_seconds - 1) * 1.9)),
        )
        providers = (("claude-sonnet", models.claude), ("codex", models.codex)) if studio else (("codex", models.codex),)
        for provider, generate in providers:
            ts = time.time()
            try:
                result = models.extract_json(generate(prompt))
                if not isinstance(result, dict) or not isinstance(result.get("lines"), list) or not 1 <= len(result["lines"]) <= 6:
                    raise ValueError("Script must contain one to six shots")
                for line in result["lines"]:
                    if not isinstance(line, dict) or not all(isinstance(line.get(k), str) and line[k].strip() for k in ("text", "caption", "visual")):
                        raise ValueError("Each script line needs text, caption and visual strings")
            except (OSError, RuntimeError, TimeoutExpired, ValueError):
                if provider == "codex":
                    raise
                progress("Writing script with ChatGPT")
                console.print("Claude Sonnet could not write the script. Trying ChatGPT via Codex.")
                continue
            led.add("script", provider, 0, "subscription", secs=time.time() - ts, **_u())
            return result

    script = _cached(run / "script.json", write_script)
    lines = script["lines"]
    if any(not any(name.casefold() in line["visual"].casefold() for line in lines) for name in requested):
        raise RuntimeError("The shot plan omitted a requested person. Use Animated Story for named subjects.")

    # 2. Prompt refinement (ChatGPT via Codex), ONE batched call for all shots
    progress("Refining shots")
    console.print("[bold]2/5[/] image prompts · [green3]ChatGPT refine[/]")
    def refine():
        raw = [l["visual"] for l in lines]
        if not config.USE_PROMPT_REFINE:
            return raw
        ts = time.time()
        out = models.extract_json(models.codex(REFINE_PROMPT.format(style=style, prompts=json.dumps(raw))))
        led.add("prompt_refine", "codex", 0, "subscription", secs=time.time() - ts, **_u())
        if not isinstance(out, list) or len(out) != len(raw) or not all(isinstance(p, str) and p.strip() for p in out):
            raise ValueError("Astra refinement must return one nonempty string per shot; result was not cached")
        return out
    prompts = _cached(run / "prompts.json", refine)
    for i, line in enumerate(lines):
        subjects = [name for name in requested if name.casefold() in line["visual"].casefold()]
        if subjects:
            prompts[i] = "Keep the exact recognizable likeness of " + ", ".join(subjects) + ". " + prompts[i]

    # 3. Voice first: lock timing before any visual spend
    progress("Recording narration")
    console.print("[bold]3/5[/] voice · [magenta]neural TTS[/]")
    for i, l in enumerate(lines):
        a = run / f"line{i}.mp3"
        if not a.exists():
            ts = time.time()
            models.tts(l["text"], a, language)
            led.add("voice", "edge-tts", 0, f"line {i}, {len(l['text'])} chars", secs=time.time() - ts)

    # 4. Visuals: image per shot (Gemini), fallback card if quota unavailable
    progress("Generating visuals")
    console.print("[bold]4/5[/] visuals · [cyan]Gemini image[/]")
    images_available = True
    fallback_shots = []
    for i, p in enumerate(prompts):
        img = run / f"shot{i}.png"
        marker = run / f"shot{i}.placeholder"
        if img.exists() and not marker.exists():
            continue
        ts = time.time()
        led.check(config.PRICES[config.ROUTES["image"]])
        progress(f"Generating image {i + 1} of {len(prompts)}")
        ok = models.gemini_image(p, img)  # each shot retries on its own; one failure no longer skips the rest
        if ok:
            marker.unlink(missing_ok=True)
            led.add("image", config.ROUTES["image"], config.PRICES[config.ROUTES["image"]], f"shot {i}", secs=time.time() - ts, **_u())
        else:
            images_available = False
            fallback_shots.append(i)
            marker.write_text("Image provider unavailable", encoding="utf-8")
            media.fallback_background(img, i)
            console.print(f"  [dim]shot {i}: fallback card (no image quota)[/]")

    if studio and fallback_shots:
        raise RuntimeError("Google image generation was unavailable. Cached successful shots can be reused on retry.")
    still_shots = []
    if motion:
        # Full motion: every keyframe becomes a real Veo clip (image-to-video), sized to its voice line
        from .studio_media import veo_clip
        for i, p in enumerate(prompts):
            progress(f"Animating shot {i + 1} of {len(prompts)} (Veo)")
            try:
                veo_clip(run, i, p, run / f"shot{i}.png", media.duration(run / f"line{i}.mp3") + config.LINE_PAD_S, led, text_fallback=not requested)
            except RuntimeError as e:
                if "filtered" not in str(e) and "input image" not in str(e):
                    raise  # real outage: stop, cached shots resume on retry
                still_shots.append(i + 1)  # only this shot falls back to an animated still
                console.print(f"  [yellow]shot {i + 1}: Veo refused it twice; using animated still[/]")
    if hook:
        from .studio_media import veo_hook
        progress("Generating Veo opening")
        veo_hook(run, prompts[0], led)

    # 5. Assemble: motion, captions, cut whooshes, cue SFX, loudness
    progress("Rendering reel")
    console.print("[bold]5/5[/] assemble · ffmpeg (local, free)")
    clips, cuts, cues, t = [], [], [], 0.0
    for i, l in enumerate(lines):
        cap = run / f"cap{i}.txt"
        cap.write_text(l["caption"].upper(), encoding="utf-8")
        clip = run / f"clip{i}.mp4"
        if motion and (run / f"motion{i}.mp4").exists():
            d = media.motion_clip(run / f"motion{i}.mp4", run / f"line{i}.mp3", cap, clip)
        else:
            d = media.shot_clip(run / f"shot{i}.png", run / f"line{i}.mp3", cap, clip, zoom_in=i % 2 == 0)
        if i:
            cuts.append(max(0, t - 0.1))
        if l.get("sfx") in {"boom", "ding", "pop", "sad_trombone", "glitch", "impact", "riser", "tick_tock"}:
            cues.append((l["sfx"], t + 0.05))
        clips.append(clip)
        t += d
    final = run / "final.mp4"
    if studio:
        from .studio_media import fit_duration
        raw = run / "assembled.mp4"
        media.concat_with_sfx(clips, cuts, cues, raw)
        fit_duration(raw, final, seconds, run / "hook.mp4" if hook else None)
    else:
        media.concat_with_sfx(clips, cuts, cues, final)

    checks = media.file_checks(final)
    console.print(f"\n  checks: {checks}")
    (run / "status.json").write_text(json.dumps({"checks": checks, "fallback_shots": fallback_shots, "target_seconds": seconds, "duration_over_target": checks["duration_s"] > seconds + 1, "model": config.CODEX_MODEL}, indent=2), encoding="utf-8")
    if still_shots:
        progress(f"Ready - shot(s) {still_shots} used stills (Veo safety filter)")
    if fallback_shots:
        console.print("[yellow]Preview only: placeholder backgrounds were used; generated imagery is unavailable.[/]")
    led.report()
    console.print(f"[bold green]✓ Done[/] in {time.time() - t0:.0f}s → {final}")
    return final
