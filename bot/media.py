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


def make_vertical(path: str) -> str:
    """Re-encode EVERY clip to Instagram's Reels format, whatever the source.

    Instagram rejects many TikTok/YouTube files as they are (HEVC "bytevc1" video,
    index at the end of the file, odd frame rates...). Output: H.264 High,
    yuv420p, source frame rate up to 60 fps, 1080 px wide (the most Instagram/TikTok
    display: 4K sources are downscaled here with Lanczos, sharper than a 1080p source),
    high bitrate (CRF 17, up to 20 Mb/s), AAC 192 kb/s, index at the start.
    Landscape and square clips get a blurred 9:16 background.
    """
    info = probe(path)
    out = str(Path(path).with_name(Path(path).stem + "_ig.mp4"))
    if info["height"] >= 1.7 * info["width"]:      # already (about) 9:16
        vf = ["-vf", "scale=1080:-2:flags=lanczos,format=yuv420p"]
        maps = ["-map", "0:v:0", "-map", "0:a:0?"]
    else:
        fc = ("[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
              "boxblur=20:5[bg];[0:v]scale=1080:-2[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,"
              "format=yuv420p[v]")
        vf = ["-filter_complex", fc]
        maps = ["-map", "[v]", "-map", "0:a:0?"]
    has_audio = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries",
                                "stream=index", "-of", "csv=p=0", path],
                               capture_output=True, text=True).stdout.strip() != ""
    extra_in = [] if has_audio else ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
    if not has_audio:               # Instagram is more reliable with an audio track
        maps = [m if m != "0:a:0?" else "1:a:0" for m in maps] + ["-shortest"]
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", path, *extra_in, *vf, *maps,
         "-fpsmax", "60",                  # keep the source frame rate (60 fps stays 60)
         "-c:v", "libx264", "-profile:v", "high", "-level", "4.2", "-preset", "medium", "-crf", "17",
         "-maxrate", "20M", "-bufsize", "40M", "-g", "120",
         "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
         "-movflags", "+faststart", out],
        check=True)
    return out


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
