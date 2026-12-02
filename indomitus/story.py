"""Animated Story mode: multi-character 3D animated satire reels (reference: references/example4).

Pipeline (cheap -> expensive, everything cached per run so a retry never pays twice):
  1. Script        Claude    story with narrator + characters, 2-4 s shots, labels, voice casting, music brief
  2. Characters    Nano Banana  one character sheet each -> reused as references in every shot (consistency)
  3. Voices        Gemini TTS   a distinct voice per character + dramatic narrator, acted per line
  4. Music         Lyria        original instrumental bed (no copyright)
  5. Keyframes     Nano Banana  one per shot, built from the character sheets
  6. Motion        Veo 3.1 Fast image-to-video per shot (parallel, rate-limit safe, filter fallbacks)
  7. Assembly      ffmpeg       top labels, subtitles, voice over scene sound, ducked music, SFX, loudness
"""
import concurrent.futures as cf
import hashlib
import json
import textwrap
import threading
import time
from pathlib import Path

from . import config, media, models
from .ledger import Ledger, console

STYLE_GUIDE = """REFERENCE FORMAT (a viral Indian animated satire reel we want to match):
- 3D animated cartoon (stylized, game-engine/Pixar-like), exaggerated caricature characters, absurd blockbuster premise
  (e.g. Godzilla attacks Delhi, anime 'Domain Expansion' parody), fast 1-3 s action cuts, dramatic camera moves.
- A high-energy dramatic NARRATOR drives the story; CHARACTERS have short punchy lines with distinct comic voices.
- Comedy: hook in first 2 s, escalating chaos, character-based running jokes, a big absurd twist at the end.
- Big bold top LABELS for places/objects/counters ("DILLI", "DECOY", "1,00,000"), energetic phonk/action music, SFX."""

SCRIPT_PROMPT = """You are the head writer of a hit Indian animated satire channel. Write a {seconds}-second vertical reel.
Idea: {idea}
Visual style: {style}
{guide}

Rules:
- {shots} shots, each 2-4 seconds. Every shot has clear ACTION/MOTION (no static talking heads).
- 2-4 characters + a Narrator. Characters must be FICTIONAL or obviously exaggerated cartoon caricature TYPES described by
  look only (outfit, build, hair, props) - do not write real people's names in "look" or "visual".
- Spoken lines in natural Hinglish, written in Devanagari (for voice acting). Max 10 words per line. Not every shot needs a line.
- Cast each speaker a voice from: {voices}
Return ONLY JSON:
{{"title": str,
  "music": "instrumental music brief for an AI composer (genre, energy, instruments, bpm)",
  "characters": [{{"name": str, "look": "detailed visual design for a 3D cartoon character sheet", "voice": voice_name}}],
  "narrator_voice": voice_name,
  "shots": [{{"seconds": 2-4, "visual": "what happens, camera move, setting, which characters (by name)",
             "label": "1-3 word BIG top label or empty", "speaker": "Narrator|character name|none",
             "line": "Devanagari Hinglish line or empty", "subtitle": "same line in Roman Hinglish or empty",
             "acting": "how the line is delivered (e.g. panicking, heroic, sarcastic)",
             "sfx": one of [none, boom, impact, whoosh, riser, glitch, ding, pop, sad_trombone, tick_tock]}}]}}"""

SFX = {"boom", "impact", "whoosh", "riser", "glitch", "ding", "pop", "sad_trombone", "tick_tock"}
LABEL_FONT = "assets/fonts/Anton-Regular.ttf"
SUB_FONT = "assets/fonts/Hind-Bold.ttf"


def _cached_json(path: Path, fn):
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    val = fn()
    path.write_text(json.dumps(val, indent=1, ensure_ascii=False), encoding="utf-8")
    return val


def _text_file(run: Path, name: str, text: str):
    p = run / name
    p.write_text(text, encoding="utf-8")
    return p.relative_to(config.ROOT).as_posix()


def make_story(idea, seconds=30, style="stylized 3D animated cartoon", *, progress=lambda s: None):
    run = config.OUTPUT / ("story_" + hashlib.sha1(f"story-v1|{idea}|{seconds}|{style}".encode()).hexdigest()[:8])
    run.mkdir(parents=True, exist_ok=True)
    led = Ledger(run)
    lock = threading.Lock()
    t0 = time.time()
    console.rule(f"[bold cyan]INDOMITUS · Animated Story[/] · {run.name} · {seconds}s")

    # 1. Script (Claude) - the biggest quality lever, costs nothing extra
    progress("Writing story script (Claude)")
    n_shots = max(4, min(24, round(seconds / 2.8)))
    def write():
        ts = time.time()
        voices = ", ".join(f"{k} ({v})" for k, v in models.GEMINI_VOICES.items())
        raw = models.claude(SCRIPT_PROMPT.format(seconds=seconds, idea=idea, style=style, guide=STYLE_GUIDE,
                                                 shots=n_shots, voices=voices), timeout=300)
        led.add("script", "claude", 0, "subscription", secs=time.time() - ts,
                tin=models.LAST_USAGE.get("tin", 0), tout=models.LAST_USAGE.get("tout", 0))
        s = models.extract_json(raw)
        if not s.get("shots") or not s.get("characters"):
            raise ValueError("Story script missing shots or characters; not cached")
        return s
    script = _cached_json(run / "script.json", write)
    shots, chars = script["shots"], script["characters"]
    console.print(f"  [bold]{script.get('title')}[/] · {len(chars)} characters · {len(shots)} shots")

    # 2. Character sheets (consistency anchor for every shot)
    sheets = {}
    for i, c in enumerate(chars):
        progress(f"Designing character {i + 1}/{len(chars)}: {c['name']}")
        p = run / f"char{i}.png"
        if not p.exists():
            led.check(config.PRICES[config.ROUTES["image"]])
            ok = models.gemini_image_refs(
                f"Character design sheet, single character, full body, front view, plain light background. "
                f"{style}. {c['look']}. Expressive face, exaggerated proportions, high quality 3D render.", p)
            if ok:
                led.add("character", config.ROUTES["image"], config.PRICES[config.ROUTES["image"]], c["name"])
        if p.exists():
            sheets[c["name"]] = p

    # 3. Voices (Gemini TTS) - lock timing before paying for video
    voice_of = {c["name"]: c.get("voice", "Puck") for c in chars}
    voice_of["Narrator"] = script.get("narrator_voice", "Charon")
    for i, s in enumerate(shots):
        if s.get("line") and s.get("speaker", "none") != "none":
            a = run / f"voice{i}.wav"
            if not a.exists():
                progress(f"Voicing line {i + 1}: {s['speaker']}")
                models.gemini_tts(s["line"], voice_of.get(s["speaker"], "Puck"), a, s.get("acting", ""))
                led.add("voice", "gemini-tts", 0.002, f"shot {i + 1} {s['speaker']}")

    # 4. Music (Lyria)
    music = run / "music.wav"
    if not music.exists():
        progress("Composing music (Lyria)")
        try:
            models.lyria_music(script.get("music", "high energy cinematic phonk with dhol, comedic action, 120 bpm"), music)
            led.add("music", "lyria-002", 0.06, "30 s instrumental")
        except Exception as e:
            console.print(f"  [yellow]music skipped: {str(e)[:120]}[/]")

    # 5. Keyframes from character sheets
    for i, s in enumerate(shots):
        k = run / f"key{i}.png"
        if k.exists():
            continue
        progress(f"Drawing keyframe {i + 1}/{len(shots)}")
        refs = [p for n, p in sheets.items() if n in s.get("visual", "")][:3]
        led.check(config.PRICES[config.ROUTES["image"]])
        ok = models.gemini_image_refs(
            f"Vertical 9:16 cinematic frame from a {style} film. Use the attached character sheets for the exact "
            f"character designs. Scene: {s['visual']}. Dynamic composition, dramatic lighting, no text.", k, refs)
        if ok:
            led.add("keyframe", config.ROUTES["image"], config.PRICES[config.ROUTES["image"]], f"shot {i + 1}")
        else:
            media.fallback_background(k, i)

    # 6. Motion: Veo per shot, 3 in parallel (each call has its own retry + filter fallback)
    from .studio_media import veo_clip

    class SafeLedger:  # serialize ledger writes across threads
        def check(self, usd):
            with lock:
                led.check(usd)

        def add(self, *a, **k):
            with lock:
                led.add(*a, **k)

    done = {"n": 0}
    def animate(i):
        s = shots[i]
        speaking = s.get("speaker") not in (None, "", "none", "Narrator") and s.get("line")
        prompt = s["visual"] + (" The speaking character talks animatedly, mouth moving." if speaking else "")
        try:
            veo_clip(run, i, prompt, run / f"key{i}.png", 4, SafeLedger())
        except RuntimeError as e:
            if "filtered" not in str(e) and "input image" not in str(e):
                raise
            console.print(f"  [yellow]shot {i + 1}: Veo refused; using still[/]")
        with lock:
            done["n"] += 1
            progress(f"Animating shots (Veo): {done['n']}/{len(shots)} done")
    progress(f"Animating shots (Veo): 0/{len(shots)} done")
    with cf.ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(animate, range(len(shots))))

    # 7. Assembly
    progress("Editing: labels, subtitles, voices, music, SFX")
    clips, cues, t = [], [], 0.0
    for i, s in enumerate(shots):
        voice = run / f"voice{i}.wav"
        vlen = media.duration(voice) if voice.exists() else 0
        L = max(float(s.get("seconds", 3)), vlen + 0.15)
        src = run / f"motion{i}.mp4"
        clip = run / f"clip{i}.mp4"
        draw = ""
        if s.get("label"):
            draw += (f",drawtext=fontfile={LABEL_FONT}:textfile='{_text_file(run, f'label{i}.txt', s['label'].upper())}':"
                     f"fontsize=110:fontcolor=yellow:borderw=8:bordercolor=black:x=(w-text_w)/2:y=h*0.08")
        if s.get("subtitle"):
            draw += (f",drawtext=fontfile={SUB_FONT}:textfile='{_text_file(run, f'sub{i}.txt', textwrap.fill(s['subtitle'], 24))}':"
                     f"fontsize=62:fontcolor=white:borderw=6:bordercolor=black:line_spacing=-28:x=(w-text_w)/2:y=h*0.79")
        fit = f"scale={config.W}:{config.H}:force_original_aspect_ratio=increase,crop={config.W}:{config.H},setsar=1,fps={config.FPS}"
        if src.exists():
            vin = ["-i", src]
            vf = f"[0:v]{fit},tpad=stop_mode=clone:stop_duration=10{draw}[v]"
            scene = "[0:a]volume=0.35,apad[s]" if media.file_checks(src)["has_audio"] else "anullsrc=r=48000:cl=stereo[s]"
        else:  # still fallback with a gentle push-in
            vin = ["-loop", "1", "-i", run / f"key{i}.png"]
            vf = f"[0:v]{fit},zoompan=z='min(zoom+0.0015,1.2)':d=1:s={config.W}x{config.H}:fps={config.FPS}{draw}[v]"
            scene = "anullsrc=r=48000:cl=stereo[s]"
        ain = ["-i", voice] if voice.exists() else ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
        graph = f"{vf};{scene};[1:a]aresample=48000,apad[vo];[vo][s]amix=inputs=2:duration=longest:normalize=0[a]"
        media.ff(*vin, *ain, "-filter_complex", graph, "-map", "[v]", "-map", "[a]", "-t", f"{L:.3f}",
                 "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                 "-c:a", "aac", "-ar", "48000", "-ac", "2", clip)
        if s.get("sfx") in SFX:
            cues.append((s["sfx"], t + 0.05))
        clips.append(clip)
        t += L

    joined = run / "joined.mp4"
    lst = run / "concat.txt"
    lst.write_text("".join(f"file '{c.as_posix()}'\n" for c in clips))
    media.ff("-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", joined)

    final = run / "final.mp4"
    inputs, filt, mix = [], [], []
    idx = 1  # input 0 = joined video
    if music.exists():
        inputs += ["-stream_loop", "-1", "-i", music]
        # split the speech track: one copy is heard, one keys the ducking so music dips under voices
        filt.append("[0:a]asplit=2[dry][key]")
        filt.append(f"[{idx}:a]aresample=48000,volume=0.55,atrim=0:{t:.2f}[mus];"
                    "[mus][key]sidechaincompress=threshold=0.04:ratio=10:attack=15:release=350[duck]")
        mix += ["[dry]", "[duck]"]
        idx += 1
    else:
        mix.append("[0:a]")
    for j, (name, at) in enumerate(cues):
        p = config.ASSETS / "sfx" / f"{name}.wav"
        if p.exists():
            inputs += ["-i", p]
            ms = int(at * 1000)
            filt.append(f"[{idx}:a]adelay={ms}|{ms},volume=0.5[x{j}]")
            mix.append(f"[x{j}]")
            idx += 1
    filt.append(f"{''.join(mix)}amix=inputs={len(mix)}:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11[a]")
    media.ff("-i", joined, *inputs, "-filter_complex", ";".join(filt), "-map", "0:v", "-map", "[a]",
             "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{t:.3f}", final)

    checks = media.file_checks(final)
    console.print(f"  checks: {checks}")
    led.report()
    console.print(f"[bold green]✓ Story done[/] in {time.time() - t0:.0f}s → {final}")
    return final
