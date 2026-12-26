"""Speak the summary with BharatGen Sooktam-2 TTS. synthesize() NEVER raises: on any failure it returns None.

Sources (checked 2026-12-26):
  - https://huggingface.co/bharatgenai/sooktam2 (discussions page, "Use this model" snippet):
        AutoModel.from_pretrained("bharatgenai/sooktam2", trust_remote_code=True, device_map="auto")
  - https://huggingface.co/Renderlib-dev/sooktam2 (mirror of the official card, code references bharatgenai/sooktam2):
        wav, sr, _ = model.infer(ref_file=..., ref_text=..., gen_text=..., tokenizer="cls",
                                 cls_language="hindi", file_wave=<out path>)
    It is a voice-cloning (F5-style) model: it NEEDS a short (3-10 s) clean reference clip AND its exact
    transcript. Setup on the card: Python 3.10, clone the repo and run `sh setup-cls.sh` (installs its deps).
    Supports 12 languages incl. Hindi and Gujarati. License: BharatGen non-commercial.
  Checked in the repo code (src/f5_tts/infer/cls_tokenizer_v2.py): cls_language only changes behaviour for
  urdu/punjabi (transliteration), so "gujarati"/"english" are safe; text with characters outside Indic scripts +
  basic Latin raises inside Sooktam (our templates only emit those). Loading needs the repo's `f5_tts` package
  and its deps (setup-cls.sh: indic-unified-parser, indic-numtowords, ...), which must be installed on Kaggle.

Reference voice resolution (first that exists wins):
  1. a user clip: SOOKTAM_REF_AUDIO[lang] (env PADHKE_REF_AUDIO_<LANG>) with transcript SOOKTAM_REF_TEXT[lang];
  2. the pinned open-licence clip from padhke_sunao.refvoice (Sooktam-2's own sample prompt for Hindi, Google's
     CC BY-SA 4.0 OpenSLR SLR78 corpus for Gujarati; see README "Voice credits"). Only a cached copy is used
     unless env PADHKE_REF_DOWNLOAD=1 (set by the Kaggle notebook), so tests/offline runs never hit the network.
Never use a recording of a real third party who did not consent to voice synthesis.
"""
from __future__ import annotations

import logging
import os
import threading
from pathlib import Path
from typing import Any, Optional

log = logging.getLogger(__name__)

SOOKTAM_MODEL_ID = "bharatgenai/sooktam2"
# Pinned commit: trust_remote_code runs the repo's Python, so never load whatever is at HEAD. Same revision as
# refvoice.SOOKTAM_HI_REF (head on 2026-12-26: hf_auto.py, weights and src/f5_tts all present).
SOOKTAM_REVISION = "6e5dd62f1672bea7911bdedda01c8aa6ac85b6cc"
SOOKTAM_TOKENIZER = "cls"
SOOKTAM_LANGUAGE = {"hi": "hindi", "gu": "gujarati", "en": "english"}

_ASSET_DIR = Path(__file__).resolve().parent / "assets" / "voices"
# Reference clip (3-10 s, clean, mono WAV) per language. Override with PADHKE_REF_AUDIO_<LANG>.
SOOKTAM_REF_AUDIO = {
    lang: os.environ.get(f"PADHKE_REF_AUDIO_{lang.upper()}", str(_ASSET_DIR / f"ref_{lang}.wav"))
    for lang in ("gu", "hi", "en")
}
# The EXACT words spoken in each USER reference clip (or override via env). Only used with a user clip.
SOOKTAM_REF_TEXT = {
    "gu": os.environ.get("PADHKE_REF_TEXT_GU", "નમસ્તે, હું તમને આ કાગળમાં શું લખ્યું છે તે વાંચીને સંભળાવીશ."),
    "hi": os.environ.get("PADHKE_REF_TEXT_HI", "नमस्ते, इस कागज़ में लिखी बात ध्यान से सुनिए।"),
    "en": os.environ.get("PADHKE_REF_TEXT_EN", "Hello, I will read out what is written on this paper for you."),
}

_model: Any = None
_load_error: Optional[str] = None
_lock = threading.Lock()


def _load_model():
    """Load Sooktam-2 once. A failed load is remembered so a batch does not retry it for every document."""
    global _model, _load_error
    with _lock:
        if _model is not None:
            return _model
        if _load_error is not None:
            raise RuntimeError(f"Sooktam-2 unavailable (earlier load failed): {_load_error}")
        try:
            from transformers import AutoModel  # lazy: heavy deps only when speaking

            _model = AutoModel.from_pretrained(SOOKTAM_MODEL_ID, trust_remote_code=True, device_map="auto",
                                               revision=SOOKTAM_REVISION)
            log.info("loaded %s", SOOKTAM_MODEL_ID)
            return _model
        except Exception as e:
            _load_error = f"{type(e).__name__}: {e}"
            raise


def reset_cache() -> None:
    """Forget the loaded model / remembered load failure (tests, or retry after fixing the environment)."""
    global _model, _load_error
    with _lock:
        _model, _load_error = None, None


def _write_wav(wav, sr: int, out_path: str) -> None:
    import numpy as np

    if hasattr(wav, "detach"):  # torch tensor
        wav = wav.detach().float().cpu().numpy()
    data = np.asarray(wav, dtype=np.float32).squeeze()
    try:
        import soundfile as sf

        sf.write(out_path, data, int(sr))
        return
    except ImportError:
        pass
    import wave

    pcm = (np.clip(data, -1.0, 1.0) * 32767).astype("<i2")
    with wave.open(out_path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(sr))
        w.writeframes(pcm.tobytes())


def resolve_reference(lang: str) -> tuple[str, str]:
    """(clip path, transcript): user clip if configured, else the pinned open-licence clip. Raises if none."""
    user = SOOKTAM_REF_AUDIO.get(lang)
    if user and Path(user).is_file():
        return user, SOOKTAM_REF_TEXT[lang]
    from padhke_sunao import refvoice

    got = refvoice.ensure_reference(lang, allow_download=os.environ.get("PADHKE_REF_DOWNLOAD") == "1")
    if got is None:
        raise FileNotFoundError(f"no reference voice for {lang!r}: no user clip at {user} and no cached open clip "
                                "(set PADHKE_REF_DOWNLOAD=1 to download it; see padhke_sunao/refvoice.py)")
    return got


def synthesize(text: str, lang: str, out_path: str) -> str | None:
    """Write speech for `text` to `out_path` (WAV). Returns out_path, or None on ANY failure (logged)."""
    try:
        if not text or not text.strip():
            raise ValueError("empty text")
        if lang not in SOOKTAM_LANGUAGE:
            raise ValueError(f"unsupported language {lang!r}")
        ref_audio, ref_text = resolve_reference(lang)
        model = _load_model()
        Path(out_path).parent.mkdir(parents=True, exist_ok=True)
        result = model.infer(
            ref_file=ref_audio, ref_text=ref_text, gen_text=text.strip(),
            tokenizer=SOOKTAM_TOKENIZER, cls_language=SOOKTAM_LANGUAGE[lang], file_wave=out_path,
        )
        out = Path(out_path)
        if not (out.is_file() and out.stat().st_size > 44):  # model did not write it itself: write ourselves
            wav, sr = result[0], result[1]
            _write_wav(wav, sr, out_path)
        if out.is_file() and out.stat().st_size > 44:
            return out_path
        raise RuntimeError("no audio produced")
    except Exception as e:  # never raise: the text summary is still shown/usable without audio
        log.error("TTS failed (lang=%s, out=%s): %s: %s", lang, out_path, type(e).__name__, e)
        return None
