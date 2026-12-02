"""ffmpeg helpers: probe, grab frames, convert to vertical 9:16."""
import json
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
        out = outdir / f"{stem}_f{i}.jpg"
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", path,
             "-frames:v", "1", "-vf", f"scale={width}:-2", "-q:v", "4", str(out)],
            check=True)
        if out.exists():
            result.append(out)
    return result


def make_vertical(path: str) -> str:
    """Landscape clips get a blurred 9:16 background so they fit Shorts/TikTok."""
    info = probe(path)
    if info["height"] >= info["width"]:
        return path
    out = str(Path(path).with_name(Path(path).stem + "_vertical.mp4"))
    fc = ("[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
          "boxblur=20:5[bg];[0:v]scale=1080:-2[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,format=yuv420p[v]")
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", path, "-filter_complex", fc,
         "-map", "[v]", "-map", "0:a?", "-c:v", "libx264", "-preset", "veryfast",
         "-crf", "21", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", out],
        check=True)
    return out
