"""ffmpeg helpers: probe, grab frames, convert to vertical 9:16."""
import json
import re
import subprocess
from pathlib import Path


class NoVideo(Exception):
    """The file only has sound: a TikTok photo post."""


def probe(path: str) -> dict:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height:format=duration", "-of", "json", path],
        capture_output=True, text=True, check=True).stdout
    j = json.loads(out)
    if not j.get("streams"):
        raise NoVideo("photo post, not a video")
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


def strip(path: str, px: int = 64) -> list:
    """Small grey pictures all along the clip, two a second (ten minutes at most)."""
    from PIL import Image
    raw = subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-t", "600", "-i", path, "-an",
         "-vf", f"fps=2,scale={px}:{px}:flags=area,format=gray", "-f", "rawvideo", "-"],
        check=True, capture_output=True).stdout
    return [Image.frombytes("L", (px, px), raw[i:i + px * px]) for i in range(0, len(raw), px * px)]


def make_vertical(path: str) -> str:
    """Re-encode EVERY clip to Instagram's Reels format, whatever the source.

    Instagram rejects many TikTok/YouTube files as they are (HEVC "bytevc1" video,
    index at the end of the file, odd frame rates...). Output: H.264 High,
    yuv420p, max 30 fps, 1080 px wide, AAC 48 kHz stereo, index at the start.
    Landscape and square clips get a blurred 9:16 background.
    """
    info = probe(path)
    out = str(Path(path).with_name(Path(path).stem + "_ig.mp4"))
    if info["height"] >= 1.7 * info["width"]:      # already (about) 9:16
        vf = ["-vf", "scale=1080:-2:flags=lanczos,fps=30,format=yuv420p"]
        maps = ["-map", "0:v:0", "-map", "0:a:0?"]
    else:
        # (the background is blurred small, then enlarged: it looks the same, and a scene of seven minutes is
        # ready in two minutes instead of eight)
        fc = ("[0:v]scale=270:480:force_original_aspect_ratio=increase,crop=270:480,boxblur=5:5,"
              "scale=1080:1920:flags=bicubic[bg];[0:v]scale=1080:-2[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,"
              "fps=30,format=yuv420p[v]")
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
         "-c:v", "libx264", "-profile:v", "high", "-level", "4.1", "-preset", "veryfast", "-crf", "21",
         "-maxrate", "8M", "-bufsize", "16M", "-g", "60",
         "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2",
         "-movflags", "+faststart", out],
        check=True)
    return out


def for_tiktok(path: str) -> str:
    """The original file when any phone can read it (vertical H.264 + AAC): no quality is lost.
    Anything else is converted by make_vertical()."""
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                          "stream=codec_type,codec_name,pix_fmt,width,height", "-of", "json", path],
                         capture_output=True, text=True, check=True).stdout
    streams = json.loads(out)["streams"]
    v = next(s for s in streams if s["codec_type"] == "video")
    audio = [s["codec_name"] for s in streams if s["codec_type"] == "audio"]
    if v["codec_name"] != "h264" or v.get("pix_fmt") != "yuv420p" or audio[:1] != ["aac"] or \
            v["width"] < 720 or v["height"] < 1.7 * v["width"]:
        return make_vertical(path)
    new = str(Path(path).with_name(Path(path).stem + "_tt.mp4"))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", path, "-map", "0:v:0", "-map", "0:a:0",
                    "-c", "copy", "-movflags", "+faststart", new], check=True)
    return new


def thumbnail(path: str) -> str | None:
    """A small picture of the clip for the app's list, or None."""
    out = str(Path(path).with_name(Path(path).stem + "_thumb.jpg"))
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{probe(path)['duration'] * 0.25:.2f}",
                        "-i", path, "-frames:v", "1", "-vf", "scale=360:-2", "-q:v", "5", out], capture_output=True)
    return out if r.returncode == 0 and Path(out).exists() else None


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
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", "-b:a", "128k",
         "-movflags", "+faststart", out], check=True)
    return out
