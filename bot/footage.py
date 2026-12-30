"""Is this clip made of film, animation or game footage, or of drawings that are not for everybody?
Such clips are never queued. And is it a meme? Only a few of them go out (config: variety).

Official Warhammer videos closed the Instagram account, and a title rarely says what an edit is made
of. An open image model (OpenAI CLIP) describes frames spread over the clip; a small classifier,
trained on clips sorted by eye (data/footage.npz), says how much each frame looks like footage
rather than artwork, miniatures or a meme picture. A few seconds are enough to lose an account, so
the worst quarter of the clip counts too, not only the average.

The same model compares each frame with a few descriptions ("a drawing of a woman with huge breasts",
"a comic strip with speech bubbles"...; "words" in the file, the first "rude" ones are not for everybody).
A second classifier says how much the clip as a whole looks like a meme ("joke", "joke_bias" in the file).
"""
import os
import subprocess
import urllib.request
from pathlib import Path

import numpy as np

from .variety import creator

WEIGHTS = Path(__file__).resolve().parent.parent / "data" / "footage.npz"
CACHE = Path(os.environ.get("ASTRA_MODELS") or Path.home() / ".cache" / "astra-models")
# the same open model in several places, in case one disappears
SOURCES = [
    "https://huggingface.co/Xenova/clip-vit-base-patch32/resolve/main/onnx/vision_model.onnx",
    "https://clip-as-service.s3.us-east-2.amazonaws.com/models-436c69702d61732d53657276696365/onnx/ViT-B-32/visual.onnx",
    "https://storage.googleapis.com/ailia-models/clip/ViT-B32-encode_image.onnx",
]
FRAMES = 16
PART = 4            # frames in a row: a quarter of the clip
MEAN = np.array([0.48145466, 0.4578275, 0.40821073], np.float32)
STD = np.array([0.26862954, 0.26130258, 0.27577711], np.float32)
PLAIN = 14          # frames with less contrast than this (black, white, blur) say nothing
_eyes = None


class Unavailable(Exception):
    """The image model cannot be loaded for now."""


def _describe(session, pictures: np.ndarray) -> np.ndarray:
    """One vector of length 1 per picture (n x 224 x 224 x 3, RGB)."""
    x = ((pictures.astype(np.float32) / 255 - MEAN) / STD).transpose(0, 3, 1, 2)
    y = session.run(None, {session.get_inputs()[0].name: x})[0]
    return y / np.linalg.norm(y, axis=1, keepdims=True)


def _test_picture() -> np.ndarray:
    y, x = np.mgrid[0:224, 0:224]
    return np.stack([x, y, (x * y) % 255], -1).astype(np.uint8)[None]


def _load():
    """(session, weights): the model downloaded once, checked against a known answer."""
    import onnxruntime
    w = np.load(WEIGHTS)
    CACHE.mkdir(parents=True, exist_ok=True)
    file, errors = CACHE / "clip-vit-b32.onnx", []
    for url in [None, *SOURCES]:            # None: the copy already here
        try:
            if url:
                part = file.with_suffix(".part")
                with urllib.request.urlopen(url, timeout=60) as r, part.open("wb") as f:
                    while block := r.read(1 << 20):
                        f.write(block)
                part.replace(file)
            elif not file.exists():
                continue
            session = onnxruntime.InferenceSession(str(file), providers=["CPUExecutionProvider"])
            if float(_describe(session, _test_picture())[0] @ w["reference"]) < 0.999:
                raise ValueError("another model")
            return session, w
        except Exception as e:
            errors.append(f"{url or 'cache'}: {str(e)[:120]}")
            file.unlink(missing_ok=True)
    raise Unavailable("; ".join(errors))


def ready() -> None:
    """Loads the model; raises Unavailable when it cannot be."""
    global _eyes
    if _eyes is None:
        try:
            _eyes = _load()
        except Unavailable:
            raise
        except Exception as e:
            raise Unavailable(str(e)[:200])


def pictures(path: str) -> np.ndarray:
    """Frames spread evenly over the clip: the square in the middle of the picture."""
    seconds = float(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
        capture_output=True, text=True, check=True).stdout)
    raw = subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-i", path, "-vf",
         f"fps={FRAMES}/{seconds:.3f},scale=224:224:force_original_aspect_ratio=increase:flags=bicubic,"
         "crop=224:224", "-frames:v", str(FRAMES), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, 224, 224, 3)


def rate(path: str) -> tuple[float, float, float, float]:
    """0 (artwork, miniatures, memes) to 1 (footage), over the readable frames: (the whole clip, its worst
    part); then 0 (for everybody) to 1 (rude); then 0 (serious) to 1 (a meme)."""
    ready()
    session, w = _eyes
    shots = pictures(path)
    shots = shots[shots.reshape(len(shots), -1).std(1) > PLAIN] if len(shots) else shots
    if not len(shots):
        return 1.0, 1.0, 0.0, 0.0           # nothing to see: not worth posting
    seen = _describe(session, shots)
    each = 1 / (1 + np.exp(-(seen @ w["weights"] + w["bias"])))
    like = 100 * (seen @ w["words"].T).astype(np.float64)
    like = np.exp(like - like.max(1, keepdims=True))
    rude = like[:, :int(w["rude"])].sum(1) / like.sum(1)
    whole = seen.mean(0)
    joke = 1 / (1 + np.exp(-(whole / np.linalg.norm(whole) @ w["joke"] + w["joke_bias"])))
    worst = max(each[i:i + PART].mean() for i in range(max(1, len(each) - PART + 1)))
    return float(each.mean()), float(worst), float(rude.mean()), float(joke)


def check(cfg: dict, path: str, clip: dict | None = None) -> str:
    """Why this clip must not be posted, or "". How much it looks like a meme is noted in the clip."""
    rules = cfg.get("footage") or {}
    limit, limit_part, limit_rude = rules.get("max_share", 0.25), rules.get("max_part", 0.4), rules.get("max_rude", 0.35)
    share, part, rude, joke = rate(path)
    print(f"pictures: {share:.0%} footage (limit {limit:.0%}), worst part {part:.0%} (limit {limit_part:.0%}), "
          f"{rude:.0%} rude (limit {limit_rude:.0%}), {joke:.0%} meme", flush=True)
    if clip is not None:
        clip["joke"] = round(joke, 2)
    if rude > limit_rude:
        return f"drawings that are not for everybody ({rude:.0%})"
    theirs = {creator(name) for name in rules.get("own_work") or []}
    if clip and creator(clip.get("uploader")) in theirs:        # it may well look like a film: they made it
        return ""
    if share > limit:
        return f"film, animation or game footage ({share:.0%})"
    return f"film, animation or game footage in a part of it ({part:.0%})" if part > limit_part else ""
