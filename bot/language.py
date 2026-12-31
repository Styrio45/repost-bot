"""English-only check: the text (title/description) and the spoken audio. What is said also tells a scene
of the novels from a lesson (bot/ears.py).

- Text: langdetect on the caption text (hashtags/mentions removed). Only a
  confident non-English result rejects, because short titles are unreliable.
- Audio: faster-whisper "base" detects the spoken language. Clips with no
  speech (music-only edits) pass; clips where people speak another language
  are rejected.
"""
import re

from . import ears

_model = None

EN_WORDS = set("""the a an and or but of to in on at for with from by is are was were be been being
this that these those it its he she they them his her their you your we our i me my not no
what when why how who which if then than so just only when all can will would should could
do does did have has had get got like vs versus when after before into about over""".split())


FOREIGN_WORDS = {
    "fr": set("le la les des une est et pour avec dans sur qui que pas sont ce cette mais ou je tu il elle nous vous ils aux du au leur quand comme très plus".split()),
    "es": set("el los las una para con por que es pero muy como cuando donde este esta son del al".split()),
    "de": set("der die das und ist nicht mit ein eine den dem wenn auch noch nur sehr wie ich du er sie wir ihr".split()),
    "pt": set("os uma não com para que é mas muito como quando onde este esta são do da dos das".split()),
    "it": set("il gli che non per una sono ma molto come quando dove questo questa del della".split()),
}


def _clean(text: str) -> str:
    text = re.sub(r"#\S+|@\S+|https?://\S+", " ", text or "")
    return re.sub(r"\s+", " ", text).strip()


def text_language(text: str) -> tuple[str | None, float]:
    t = _clean(text)
    letters = re.sub(r"[^\w]", "", t)
    if len(letters) < 20:
        return None, 0.0
    # Non-Latin scripts (Cyrillic, Arabic, CJK...) are never English
    latin = len(re.findall(r"[A-Za-z]", t))
    if latin < 0.5 * len(re.findall(r"[^\W\d_]", t)):
        return "non-latin", 1.0
    words = re.findall(r"[A-Za-z']+", t.lower())
    # Titles full of names (Custodes, Sanguinius...) fool the detector: any common
    # English word means it is English, and very short titles are not judged.
    if len(words) < 4 or sum(1 for w in words if w in EN_WORDS) >= 1:
        return ("en", 1.0) if len(words) >= 4 else (None, 0.0)
    # Only call it foreign when real function words of that language are there
    # (langdetect alone calls "Techpriest sales pitch meme" French).
    hits = {lang: sum(1 for w in words if w in ws) for lang, ws in FOREIGN_WORDS.items()}
    lang, n = max(hits.items(), key=lambda kv: kv[1])
    accents = len(re.findall(r"[àâçéèêëîïôûùüÿñæœäöß]", t.lower()))
    if n >= 2 or (n >= 1 and accents >= 1):
        try:
            from langdetect import DetectorFactory, detect_langs
            DetectorFactory.seed = 0
            best = detect_langs(t)[0]
            if best.lang != "en":
                return best.lang, best.prob
        except Exception:
            pass
        return lang, 0.95
    return None, 0.0


def audio_language(path: str) -> tuple[str | None, float, float, str]:
    """(language, probability, seconds of speech, words). language None = no speech."""
    global _model
    from faster_whisper import WhisperModel
    if _model is None:
        _model = WhisperModel("base", device="cpu", compute_type="int8")
    # Decode the audio with ffmpeg ourselves (16 kHz mono, first 60 s): avoids the
    # PyAV library, which breaks on some setups (e.g. Python 3.14 on Windows).
    import subprocess
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-t", "60", "-vn",
                          "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    audio = np.frombuffer(raw, dtype=np.float32)
    if audio.size < 16000:          # no audio track / less than 1 s
        return None, 0.0, 0.0, ""
    segments, info = _model.transcribe(audio, beam_size=1, vad_filter=True,
                                       condition_on_previous_text=False)
    said = list(segments)
    speech, words = sum(s.end - s.start for s in said), " ".join(s.text.strip() for s in said)
    if speech < 3:
        return None, 0.0, speech, words
    return info.language, info.language_probability, speech, words


def check(cfg: dict, clip: dict, path: str | None = None) -> str | None:
    """Reason the clip is not English, or None if it's fine."""
    lc = cfg.get("language") or {}
    want = lc.get("required", "en")
    if not want:
        return None
    if lc.get("check_text", True):
        lang, p = text_language(f"{clip.get('title', '')} {clip.get('description', '')}")
        if lang and lang != want and p >= lc.get("text_min_confidence", 0.9):
            return f"text is in '{lang}' ({p:.0%})"
    if path and lc.get("check_audio", True):
        try:
            lang, p, speech, words = audio_language(path)
        except Exception as e:
            print(f"[language] audio check skipped: {e}")
            return None
        # somebody who talks all along tells a story, or reads a scene of the novels (variety.watched)
        clip.update(speech=round(speech), scene=round(ears.scene(words[:700]), 2) if lang == "en" else 0)
        if lang and lang != want and p >= lc.get("audio_min_confidence", 0.6):
            return f"speech is in '{lang}' ({p:.0%}, {speech:.0f}s of speech)"
    return None
