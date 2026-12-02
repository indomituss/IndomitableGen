"""ffmpeg helpers: free, local, deterministic. All quality work that needs no AI lives here."""
import subprocess
import shutil
import os
from functools import lru_cache
from pathlib import Path

from . import config


@lru_cache
def executable(name):
    found = shutil.which(name)
    if found:
        return found
    packages = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft/WinGet/Packages"
    matches = sorted(packages.glob(f"Gyan.FFmpeg*/**/{name}.exe"))
    if matches:
        return str(matches[-1])
    raise RuntimeError(f"{name} not found; install FFmpeg or add its bin directory to PATH")


def ff(*args):

    subprocess.run([executable("ffmpeg"), "-y", "-loglevel", "error", *map(str, args)], check=True, cwd=config.ROOT)


def duration(path):
    r = subprocess.run([executable("ffprobe"), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def fallback_background(out: Path, idx: int):
    """Stylized gradient card used when no image model is available."""
    palettes = ["0x1a1a2e:0xe94560", "0x0f3460:0x16c79a", "0x2d132c:0xee4540", "0x222831:0xf2a365"]
    c0, c1 = palettes[idx % len(palettes)].split(":")
    ff("-f", "lavfi", "-i", f"gradients=s={config.W}x{config.H}:c0={c0}:c1={c1}:x0=0:y0=0:x1={config.W}:y1={config.H}:d=1",
       "-frames:v", "1", out)


def shot_clip(image: Path, audio: Path, caption_file: Path, out: Path, zoom_in=True):
    """Ken Burns motion + burned-in caption + the line's voice, padded for comic timing."""
    d = duration(audio) + config.LINE_PAD_S
    frames = int(d * config.FPS)
    z = "min(zoom+0.0009,1.15)" if zoom_in else "if(eq(on,1),1.15,max(zoom-0.0009,1.0))"
    vf = (f"scale={config.W * 2}:{config.H * 2}:force_original_aspect_ratio=increase,crop={config.W * 2}:{config.H * 2},"
          f"zoompan=z='{z}':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={config.W}x{config.H}:fps={config.FPS},"
          f"drawtext=fontfile={config.CAPTION_FONT}:textfile='{caption_file.relative_to(config.ROOT).as_posix()}':"
          f"fontsize={config.CAPTION_SIZE}:fontcolor=white:borderw=6:bordercolor=black:"
          f"x=(w-text_w)/2:y=h*0.68:line_spacing=10")
    ff("-i", image, "-i", audio, "-vf", vf, "-af", f"apad=pad_dur={config.LINE_PAD_S}",
       "-t", f"{d:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
       "-c:a", "aac", "-ar", "48000", "-ac", "2", out)
    return d


def concat_with_sfx(clips, cut_times, sfx_cues, out: Path):
    """Join shots, drop a whoosh on every cut plus planned cues, normalize loudness."""
    lst = out.parent / "concat.txt"
    lst.write_text("".join(f"file '{c.as_posix()}'\n" for c in clips))
    joined = out.parent / "joined.mp4"
    ff("-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", joined)

    cues = [("swipe", t) for t in cut_times] + sfx_cues
    inputs, filt = [], []
    for i, (name, t) in enumerate(cues):
        p = config.ASSETS / "sfx" / f"{name}.wav"
        if not p.exists():
            continue
        inputs += ["-i", p]
        ms = max(0, int(t * 1000))
        filt.append(f"[{len(inputs) // 2}:a]adelay={ms}|{ms},volume=0.35[s{i}]")
    labels = "".join(f[f.rfind("["):] for f in filt)
    n = len(filt) + 1
    graph = ";".join(filt + [f"[0:a]{labels}amix=inputs={n}:normalize=0,loudnorm=I={config.TARGET_LUFS}:TP=-1.5:LRA=11[a]"])
    ff("-i", joined, *inputs, "-filter_complex", graph, "-map", "0:v", "-map", "[a]",
       "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", out)


def file_checks(path: Path):
    """Level-0 review: free structural checks."""
    r = subprocess.run([executable("ffprobe"), "-v", "error", "-show_entries", "stream=codec_type,width,height", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True)
    s = r.stdout
    return {"has_video": "video" in s, "has_audio": "audio" in s,
            "vertical": f"{config.W},{config.H}" in s, "duration_s": round(duration(path), 2)}


def motion_clip(video: Path, audio: Path, caption_file: Path, out: Path, scene_gain=0.22):
    """Real Veo footage fitted to its voice line: crop to 9:16, hold last frame if short,
    caption on top, narration over Veo's ambient sound."""
    d = duration(audio) + config.LINE_PAD_S
    vf = (f"scale={config.W}:{config.H}:force_original_aspect_ratio=increase,crop={config.W}:{config.H},"
          f"setsar=1,fps={config.FPS},tpad=stop_mode=clone:stop_duration=10,"
          f"drawtext=fontfile={config.CAPTION_FONT}:textfile='{caption_file.relative_to(config.ROOT).as_posix()}':"
          f"fontsize={config.CAPTION_SIZE}:fontcolor=white:borderw=6:bordercolor=black:"
          f"x=(w-text_w)/2:y=h*0.68:line_spacing=10")
    has_scene_audio = file_checks(video)["has_audio"]
    if has_scene_audio:
        af = (f"[0:a]volume={scene_gain},apad[s];[1:a]apad=pad_dur={config.LINE_PAD_S}[v];"
              f"[v][s]amix=inputs=2:duration=first:normalize=0[a]")
    else:
        af = f"[1:a]apad=pad_dur={config.LINE_PAD_S}[a]"
    ff("-i", video, "-i", audio, "-filter_complex", f"[0:v]{vf}[vout];{af}",
       "-map", "[vout]", "-map", "[a]", "-t", f"{d:.3f}",
       "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
       "-c:a", "aac", "-ar", "48000", "-ac", "2", out)
    return d
