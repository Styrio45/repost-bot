"""A voice speaks in a clip: is it a scene of the novels (its characters speak, something happens), a lesson
(somebody explains the universe), or a song?

A small classifier weighs the words that are heard (data/ears.npz, trained on 180 clips sorted by ear on
31 December 2026). With voices it had never heard: 8 scenes in 10 are recognised, 1 lesson in 9 is taken for
a scene. It only reads the words: whether the clip is a joke is seen in its pictures (bot/footage.py).
"""
import re
from collections import Counter
from pathlib import Path

import numpy as np

WEIGHTS = Path(__file__).resolve().parent.parent / "data" / "ears.npz"
_known = None


def split(text: str) -> list[str]:
    """The words, and the marks that a dialogue has more of."""
    text = text.lower().replace("’", "'")
    return re.findall(r"[a-z']+", text) + ['"'] * min(text.count('"'), 3) + ["!"] * min(text.count("!"), 4) + ["?"] * min(text.count("?"), 4)


def scene(text: str) -> float:
    """0 (a lesson, a song, nothing said) to 1 (a scene of the novels)."""
    global _known
    if _known is None:
        w = np.load(WEIGHTS)
        _known = {word: i for i, word in enumerate(w["words"].tolist())}, w["weights"]
    at, weights = _known
    said = split(text)
    if len(said) < 10:
        return 0.0
    x = np.zeros(len(at) + 1)
    for word, n in Counter(w for w in said if w in at).items():
        x[at[word]] = 3 * (n / len(said)) ** 0.5
    x[-1] = 1
    z = x @ weights
    p = np.exp(z - z.max())
    return float(p[0] / p.sum())
