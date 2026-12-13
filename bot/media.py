"""ffmpeg helpers: probe, grab frames, convert to vertical 9:16."""
import json
import re
import subprocess
from pathlib import Path


def probe(path: str) -> dict:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height:format=duration", "-of", "json", path],
        capture_output=True, text=True, check=True).stdout
    j = json.loads(out)
    s = j["streams"][0]
    return {"width": int(s["width"]), "height": int(s["height"]),
            "duration": float(j["format"]["duration"])}


def frames(path: str, outdir: Path, n: int = 5, width: int = 512) -> list[Path]:
    """Extract n frames evenly spread through the clip (10%..90%)."""
    outdir.mkdir(parents=True, exist_ok=True)
    dur = probe(path)["duration"]
    stem = Path(path).stem
    result = []
    for i in range(n):
        t = dur * (0.1 + 0.8 * i / max(n - 1, 1))
        out = outdir / f"{stem}_f{i}.png"     # PNG: newer ffmpeg builds refuse some JPEG inputs
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", path,
             "-frames:v", "1", "-vf", f"scale={width}:-2,format=rgb24", str(out)],
            check=True)
        if out.exists():
            result.append(out)
    return result


def make_vertical(path: str, safe: bool = False, small: bool = False) -> str:
    """Re-encode EVERY clip to exactly 1080x1920, the Reels/TikTok format.

    - exactly 9:16 sources: just scaled (4K -> 1080x1920 with Lanczos, sharper than 1080p)
    - any other shape (landscape, square, or TALLER than 9:16 like 1080x2400 phone
      recordings, which Instagram refuses): fitted on a blurred 9:16 background,
      nothing is cut off
    - default: source frame rate up to 60 fps, CRF 17 up to 20 Mb/s, AAC 192k
    - safe=True (used when Instagram refused a file): 30 fps, CRF 20 up to 10 Mb/s
    - small=True (last chance): 30 fps, bitrate chosen so the file stays under ~20 MB
      (every file Instagram accepted so far was under 22 MB, the refused ones 32-68 MB)
    """
    info = probe(path)
    out = str(Path(path).with_name(Path(path).stem + ("_igsmall.mp4" if small else "_igsafe.mp4" if safe else "_ig.mp4")))
    ratio = info["height"] / max(info["width"], 1)
    if abs(ratio - 16 / 9) < 0.01:                  # exactly 9:16
        vf = ["-vf", "scale=1080:1920:flags=lanczos,setsar=1,format=yuv420p"]
        maps = ["-map", "0:v:0", "-map", "0:a:0?"]
    else:
        fc = ("[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
              "boxblur=20:5[bg];[0:v]scale=1080:1920:force_original_aspect_ratio=decrease:flags=lanczos[fg];"
              "[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1,format=yuv420p[v]")
        vf = ["-filter_complex", fc]
        maps = ["-map", "[v]", "-map", "0:a:0?"]
    has_audio = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries",
                                "stream=index", "-of", "csv=p=0", path],
                               capture_output=True, text=True).stdout.strip() != ""
    extra_in = [] if has_audio else ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
    if not has_audio:               # Instagram is more reliable with an audio track
        maps = [m if m != "0:a:0?" else "1:a:0" for m in maps] + ["-shortest"]
    if small:
        dur = max(float(info.get("duration") or 60), 1)
        kbps = int(max(1500, min(6000, 20_000 * 8 / dur - 192)))
        quality = ["-fpsmax", "30", "-b:v", f"{kbps}k", "-maxrate", f"{kbps}k",
                   "-bufsize", f"{kbps * 2}k", "-g", "60"]
    else:
        quality = (["-fpsmax", "30", "-crf", "20", "-maxrate", "10M", "-bufsize", "20M", "-g", "60"] if safe else
                   ["-fpsmax", "60", "-crf", "17", "-maxrate", "15M", "-bufsize", "30M", "-g", "120"])
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", path, *extra_in, *vf, *maps,
         "-c:v", "libx264", "-profile:v", "high", "-level", "4.2", "-preset", "medium", *quality,
         "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
         "-movflags", "+faststart", out],
        check=True)
    return out


def describe(path: str) -> str:
    """Short technical summary, for the logs."""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height,r_frame_rate,codec_name:format=duration,bit_rate,size",
                        "-of", "default=nw=1", path], capture_output=True, text=True).stdout
    return " ".join(r.split())


def scene_changes(path: str) -> list[float]:
    """Timestamps (s) of scene cuts, detected on a small copy of the video."""
    r = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", path, "-an", "-vf",
         "scale=320:-2,select='gt(scene,0.3)',showinfo", "-f", "null", "-"],
        capture_output=True, text=True)
    return [float(m) for m in re.findall(r"pts_time:([0-9.]+)", r.stderr)]


def best_segment(path: str, length: float) -> str:
    """Cut the `length`-second window with the most scene changes (= most action).

    Skips the first 5 s and last 15 s (logos, end cards). Returns the new file path.
    """
    dur = probe(path)["duration"]
    if dur <= length:
        return path
    cuts = scene_changes(path)
    lo, hi = min(5.0, dur - length), max(min(dur - 15.0, dur) - length, 0.0)
    best_t, best_n = lo, -1
    t = lo
    while t <= max(hi, lo):
        n = sum(1 for c in cuts if t <= c < t + length)
        if n > best_n:
            best_t, best_n = t, n
        t += 2.0
    out = str(Path(path).with_name(Path(path).stem + "_cut.mp4"))
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{best_t:.2f}", "-i", path, "-t", str(length),
         "-c:v", "libx264", "-preset", "fast", "-crf", "12", "-c:a", "aac", "-b:a", "256k",
         "-movflags", "+faststart", out], check=True)
    return out
