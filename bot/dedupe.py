"""'Have I posted this before?' using perceptual hashes of video frames.

Matches re-uploads of the same clip even with a different file, caption,
re-encode, or small watermark. Heavy crops or mirrored edits can slip through.
"""
from pathlib import Path

import imagehash
from PIL import Image


def frame_hashes(frame_paths: list[Path]) -> list[str]:
    return [str(imagehash.phash(Image.open(p))) for p in frame_paths]


def is_duplicate(hashes: list[str], previous: list[dict], frame_distance: int,
                 matching_frames: int) -> dict | None:
    """Return the earlier post this clip duplicates, or None."""
    new = [imagehash.hex_to_hash(h) for h in hashes]
    for post in previous:
        old = [imagehash.hex_to_hash(h) for h in post.get("hashes", [])]
        if not old:
            continue
        hits = sum(1 for n in new if min(n - o for o in old) <= frame_distance)
        if hits >= min(matching_frames, len(new)):
            return post
    return None
