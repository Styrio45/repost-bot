"""Is this clip made of film, animation or game footage? Such clips are never queued.

Official Warhammer videos closed the Instagram account, and a title rarely says what an edit is made
of. An open image model (OpenAI CLIP) describes frames spread over the clip; a small classifier,
trained on clips sorted by eye (data/footage.npz), says how much each frame looks like footage
rather than artwork, miniatures or a meme picture.
"""
import json
import os
import subprocess
import urllib.request
from pathlib import Path

import numpy as np

WEIGHTS = Path(__file__).resolve().parent.parent / "data" / "footage.npz"
CACHE = Path(os.environ.get("ASTRA_MODELS") or Path.home() / ".cache" / "astra-models")
# the same open model in several places, in case one disappears
SOURCES = [
    "https://huggingface.co/Xenova/clip-vit-base-patch32/resolve/main/onnx/vision_model.onnx",
    "https://clip-as-service.s3.us-east-2.amazonaws.com/models-436c69702d61732d53657276696365/onnx/ViT-B-32/visual.onnx",
    "https://storage.googleapis.com/ailia-models/clip/ViT-B32-encode_image.onnx",
]
FRAMES = 16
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
    """Frames spread evenly over the clip: the middle of the picture, without the bars around it."""
    info = json.loads(subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
         "stream=width,height:format=duration", "-of", "json", path],
        capture_output=True, text=True, check=True).stdout)
    v, seconds = info["streams"][0], float(info["format"]["duration"])
    middle = "crop=iw:iw*0.62:0:(ih-iw*0.62)/2," if v["height"] > 1.3 * v["width"] else ""
    raw = subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-i", path, "-vf",
         f"fps={FRAMES}/{seconds:.3f},{middle}scale=224:224:force_original_aspect_ratio=increase"
         ":flags=bicubic,crop=224:224", "-frames:v", str(FRAMES), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, 224, 224, 3)


def rate(path: str) -> float:
    """0 (artwork, miniatures, memes) to 1 (footage): the average over the readable frames."""
    ready()
    session, w = _eyes
    shots = pictures(path)
    shots = shots[shots.reshape(len(shots), -1).std(1) > PLAIN] if len(shots) else shots
    if not len(shots):
        return 0.0
    return float((1 / (1 + np.exp(-(_describe(session, shots) @ w["weights"] + w["bias"])))).mean())


def check(cfg: dict, path: str) -> str:
    """Why this clip must not be posted, or ""."""
    limit = (cfg.get("footage") or {}).get("max_share", 0.3)
    share = rate(path)
    return f"film, animation or game footage ({share:.0%})" if share > limit else ""
