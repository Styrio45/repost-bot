"""'Have I posted this before?' using perceptual hashes of video frames.

Matches re-uploads of the same clip even with a different file, caption,
re-encode, or small watermark. Heavy crops or mirrored edits can slip through.
"""

import imagehash
from PIL import Image


from PIL import ImageOps


def frame_hashes(frame_paths: list, mirrored: bool = False) -> list[str]:
    """The prints of these pictures (files, or pictures already open)."""
    out = []
    for p in frame_paths:
        img = p if isinstance(p, Image.Image) else Image.open(p)
        out.append(str(imagehash.phash(ImageOps.mirror(img) if mirrored else img)))
    return out


def _informative(h) -> bool:
    """Black/white/blank frames hash to (almost) all 0 or all 1 bits: useless for matching."""
    bits = int(h.hash.sum())
    return 4 < bits < 60


def is_duplicate(hashes: list[str], previous: list[dict], frame_distance: int,
                 matching_frames: int, mirror_hashes: list[str] | None = None) -> dict | None:
    """Return the earlier post this clip duplicates (also if flipped left-right), or None."""
    for variant in (hashes, mirror_hashes or []):
        new = [h for h in (imagehash.hex_to_hash(x) for x in variant) if _informative(h)]
        if not new:
            continue
        need = min(matching_frames, len(new))
        for post in previous:
            old = [h for h in (imagehash.hex_to_hash(x) for x in post.get("hashes", [])) if _informative(h)]
            if not old:
                continue
            hits = sum(1 for n in new if min(n - o for o in old) <= frame_distance)
            if hits >= need:
                return post
    return None
