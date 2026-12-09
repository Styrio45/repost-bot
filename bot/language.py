"""English-only check: the text (title/description) and the spoken audio.

- Text: langdetect on the caption text (hashtags/mentions removed). Only a
  confident non-English result rejects, because short titles are unreliable.
- Audio: faster-whisper "tiny" detects the spoken language. Clips with no
  speech (music-only edits) pass; clips where people speak another language
  are rejected.
"""
import re

_model = None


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
    try:
        from langdetect import DetectorFactory, detect_langs
        DetectorFactory.seed = 0
        best = detect_langs(t)[0]
        return best.lang, best.prob
    except Exception:
        return None, 0.0


def audio_language(path: str) -> tuple[str | None, float, float]:
    """(language, probability, seconds of speech). language None = no speech."""
    global _model
    from faster_whisper import WhisperModel
    if _model is None:
        _model = WhisperModel("tiny", device="cpu", compute_type="int8")
    segments, info = _model.transcribe(path, beam_size=1, vad_filter=True,
                                       condition_on_previous_text=False)
    speech = sum(s.end - s.start for s in segments)
    if speech < 3:
        return None, 0.0, speech
    return info.language, info.language_probability, speech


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
            lang, p, speech = audio_language(path)
        except Exception as e:
            print(f"[language] audio check skipped: {e}")
            return None
        if lang and lang != want and p >= lc.get("audio_min_confidence", 0.6):
            return f"speech is in '{lang}' ({p:.0%}, {speech:.0f}s of speech)"
    return None
