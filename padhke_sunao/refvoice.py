"""Reference voices for Sooktam-2 from openly licensed, consented speech data. ensure_reference() never raises.

Sooktam-2 clones the voice of a short reference clip and needs the clip's exact transcript. The client cannot
record, and we never use random recordings of real people, so we pin ONE clip per language from sources whose
speakers consented to their voice being released for speech synthesis:

  hi: the sample reference prompt shipped by BharatGen inside the official Sooktam-2 repo itself
      (bharatgenai/sooktam2, file ref.wav; transcript taken from the repo's own test.py). License: the
      Sooktam-2 repository license (BharatGen Research License: non-commercial research use).
  gu: Google's crowdsourced Gujarati TTS corpus, OpenSLR SLR78 (CC BY-SA 4.0, Copyright 2018, 2019 Google, Inc.),
      female speaker 02898, file guf_02898_00398133886.wav. Read from a byte-exact Parquet copy on Hugging Face
      (1rsh/gujarati-f-openslr, validation split) so Kaggle can fetch ONE row group (~14 MB) instead of the
      875 MB OpenSLR zip. That copy's card says "apache-2.0", but the clip remains CC BY-SA 4.0 (the source
      license); see README "Voice credits".
  fallback for gu: the Hindi clip above (Sooktam-2 clones across languages; accent may be less natural).

Every clip is pinned by repo revision AND sha256 of the audio bytes, checked after download, then converted to
24 kHz mono 16-bit WAV (Sooktam-2 works at 24 kHz: target_sample_rate in its utils_infer.py; it also
resamples internally, so this is belt and braces) and cached.

Verified on 2026-12-26 by downloading both clips: hi = 1 ch, 16 bit, 24 kHz, 10.51 s; gu = 1 ch, 16 bit,
48 kHz, 5.38 s, ~52 dB SNR, no clipping.
"""
from __future__ import annotations

import hashlib
import io
import json
import logging
import os
import wave
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

log = logging.getLogger(__name__)

SOOKTAM_SAMPLE_RATE = 24000
MIN_SECONDS, MAX_SECONDS = 3.0, 12.0   # Sooktam-2 clips references longer than ~12 s itself
DEFAULT_CACHE = os.path.join(os.path.expanduser("~"), ".cache", "padhke_sunao", "voices")


@dataclass(frozen=True)
class RefSource:
    id: str
    kind: str                     # "hf_file" (one file in a repo) | "hf_parquet_row" (one row of a parquet file)
    repo_id: str
    repo_type: str                # "model" | "dataset"
    revision: str                 # pinned commit
    filename: str
    sha256: str                   # of the original audio bytes
    transcript: str               # exact words spoken in the clip
    transcript_lang: str
    credit: str
    row_group: Optional[int] = None
    row_index: Optional[int] = None
    audio_name: Optional[str] = None   # expected audio "path" inside the parquet row
    extra: dict = field(default_factory=dict)


SOOKTAM_HI_REF = RefSource(
    id="sooktam2_ref",
    kind="hf_file",
    repo_id="bharatgenai/sooktam2",
    repo_type="model",
    revision="6e5dd62f1672bea7911bdedda01c8aa6ac85b6cc",
    filename="ref.wav",
    sha256="e4d4e7df7bc1c11c746b7ea78fa3247740244212b99de5f82cddd5801cb212ec",
    transcript=("सर, मैं तब से यह कह रहा हूँ कि मैंने अपना टिकट कैंसल कर दिया है, लेकिन अब तक मेरे पैसे वापस नहीं "
                "आए हैं। आप इस मामले को देखेंगे भी या नहीं?"),
    transcript_lang="hi",
    credit="Sooktam-2 sample reference prompt (ref.wav), BharatGen, bharatgenai/sooktam2. "
           "Licensed by BharatGen under the BharatGen Research License.",
)

SLR78_GU_REF = RefSource(
    id="slr78_guf_02898_00398133886",
    kind="hf_parquet_row",
    repo_id="1rsh/gujarati-f-openslr",
    repo_type="dataset",
    revision="177b4160af48da0a6fee5dc42f52f89cbcf7e910",
    filename="data/validation-00000-of-00001.parquet",
    row_group=2,
    row_index=11,
    audio_name="guf_02898_00398133886.wav",
    sha256="c6d06e51ae395698613e5cee09363e8ff885123a6ecbb0e086a13b0c4987fd27",
    transcript="તેના મૂળની ગાંઠોની ચટની બનાવીને પણ ભાત સાથે ખવાય છે",
    transcript_lang="gu",
    credit="Crowdsourced high-quality Gujarati multi-speaker speech data set (OpenSLR SLR78), female speaker 02898, "
           "file guf_02898_00398133886.wav. Copyright 2018, 2019 Google, Inc. CC BY-SA 4.0. "
           "He et al., LREC 2020. Changed: resampled 48 kHz -> 24 kHz.",
)

# Tried in order; first that works wins.
REF_SOURCES: dict[str, list[RefSource]] = {
    "hi": [SOOKTAM_HI_REF],
    "gu": [SLR78_GU_REF, SOOKTAM_HI_REF],
}

Fetcher = Callable[[RefSource], bytes]


# ------------------------------------------------------------------ fetchers (network; lazy heavy imports)

def _token() -> Optional[str]:
    return os.environ.get("HF_TOKEN") or os.environ.get("HUGGING_FACE_HUB_TOKEN") or None


def _fetch_hf_file(src: RefSource) -> bytes:
    from huggingface_hub import hf_hub_download

    p = hf_hub_download(src.repo_id, src.filename, revision=src.revision, repo_type=src.repo_type, token=_token())
    return Path(p).read_bytes()


def _fetch_hf_parquet_row(src: RefSource) -> bytes:
    import pyarrow.parquet as pq

    def read(fobj) -> bytes:
        table = pq.ParquetFile(fobj).read_row_group(src.row_group, columns=["audio", "text"])
        audio = table.column("audio").to_pylist()[src.row_index]
        text = table.column("text").to_pylist()[src.row_index]
        if src.audio_name and audio.get("path") != src.audio_name:
            raise ValueError(f"row holds {audio.get('path')!r}, expected {src.audio_name!r}")
        if text.strip() != src.transcript.strip():
            raise ValueError("row transcript differs from the pinned transcript")
        return audio["bytes"]

    try:  # range reads: only the parquet footer + one row group (~14 MB) are downloaded
        from huggingface_hub import HfFileSystem

        prefix = "datasets/" if src.repo_type == "dataset" else ""
        with HfFileSystem(token=_token()).open(f"{prefix}{src.repo_id}@{src.revision}/{src.filename}", "rb",
                                               block_size=1 << 20) as f:
            return read(f)
    except Exception as e:  # fall back to downloading the whole file (~118 MB)
        log.warning("range read failed (%s: %s); downloading the whole parquet file", type(e).__name__, e)
        from huggingface_hub import hf_hub_download

        p = hf_hub_download(src.repo_id, src.filename, revision=src.revision, repo_type=src.repo_type,
                            token=_token())
        with open(p, "rb") as f:
            return read(f)


DEFAULT_FETCHERS: dict[str, Fetcher] = {"hf_file": _fetch_hf_file, "hf_parquet_row": _fetch_hf_parquet_row}


# ------------------------------------------------------------------ audio helpers (numpy + stdlib only)

def _read_wav(data: bytes):
    import numpy as np

    with wave.open(io.BytesIO(data)) as w:
        ch, width, sr, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
        frames = w.readframes(n)
    if width == 2:
        x = np.frombuffer(frames, "<i2").astype(np.float32) / 32768.0
    elif width == 4:
        x = np.frombuffer(frames, "<i4").astype(np.float32) / 2147483648.0
    elif width == 1:
        x = (np.frombuffer(frames, np.uint8).astype(np.float32) - 128.0) / 128.0
    else:
        raise ValueError(f"unsupported sample width {width}")
    if ch > 1:
        x = x.reshape(-1, ch).mean(axis=1)
    return x, sr


def _resample(x, sr_in: int, sr_out: int):
    import numpy as np

    if sr_in == sr_out:
        return x
    try:
        from math import gcd

        from scipy.signal import resample_poly  # band-limited; preinstalled on Kaggle

        g = gcd(sr_in, sr_out)
        return resample_poly(x, sr_out // g, sr_in // g).astype(np.float32)
    except ImportError:
        n_out = int(round(len(x) * sr_out / sr_in))
        return np.interp(np.linspace(0, len(x) - 1, n_out), np.arange(len(x)), x).astype(np.float32)


def _write_wav(path: Path, x, sr: int) -> None:
    import numpy as np

    pcm = (np.clip(x, -1.0, 1.0) * 32767).astype("<i2")
    tmp = path.with_suffix(".tmp")
    with wave.open(str(tmp), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())
    os.replace(tmp, path)


def _valid_clip(path: Path) -> bool:
    try:
        with wave.open(str(path)) as w:
            secs = w.getnframes() / float(w.getframerate())
            return w.getnchannels() == 1 and w.getframerate() == SOOKTAM_SAMPLE_RATE and \
                MIN_SECONDS <= secs <= MAX_SECONDS
    except Exception:
        return False


# ------------------------------------------------------------------ public API

def cache_dir_default() -> str:
    return os.environ.get("PADHKE_REF_CACHE") or DEFAULT_CACHE


def ensure_reference(lang: str, cache_dir: str | None = None, allow_download: bool = True,
                     fetchers: dict[str, Fetcher] | None = None) -> tuple[str, str] | None:
    """Return (wav_path, transcript) of the pinned reference clip for `lang`, downloading it if needed.

    Never raises. Returns None if no source works (offline, gated access refused, hash mismatch, ...).
    With allow_download=False only an already-cached clip is returned (used by tts.py unless the notebook
    opted in, so tests and offline runs never touch the network).
    """
    try:
        sources = REF_SOURCES.get(lang)
        if not sources:
            raise ValueError(f"no reference voice source for language {lang!r}")
        cache = Path(cache_dir or cache_dir_default())
        fetchers = fetchers or DEFAULT_FETCHERS
        for src in sources:
            wav_path = cache / f"{src.id}.wav"
            meta_path = cache / f"{src.id}.json"
            try:
                if wav_path.is_file() and meta_path.is_file() and _valid_clip(wav_path):
                    meta = json.loads(meta_path.read_text(encoding="utf-8"))
                    if meta.get("sha256") == src.sha256:
                        return str(wav_path), meta["transcript"]
                if not allow_download:
                    continue
                data = fetchers[src.kind](src)
                digest = hashlib.sha256(data).hexdigest()
                if digest != src.sha256:
                    raise ValueError(f"sha256 mismatch: got {digest[:12]}..., pinned {src.sha256[:12]}...")
                x, sr = _read_wav(data)
                secs = len(x) / float(sr)
                if not MIN_SECONDS <= secs <= MAX_SECONDS:
                    raise ValueError(f"clip is {secs:.1f} s, outside {MIN_SECONDS}-{MAX_SECONDS} s")
                cache.mkdir(parents=True, exist_ok=True)
                _write_wav(wav_path, _resample(x, sr, SOOKTAM_SAMPLE_RATE), SOOKTAM_SAMPLE_RATE)
                meta_path.write_text(json.dumps({
                    "source_id": src.id, "repo_id": src.repo_id, "revision": src.revision, "filename": src.filename,
                    "sha256": src.sha256, "transcript": src.transcript, "transcript_lang": src.transcript_lang,
                    "credit": src.credit, "seconds": round(secs, 2), "original_sample_rate": sr,
                }, ensure_ascii=False, indent=1), encoding="utf-8")
                if src.transcript_lang != lang:
                    log.warning("using %s-language reference voice %s for %s (cross-lingual fallback)",
                                src.transcript_lang, src.id, lang)
                return str(wav_path), src.transcript
            except Exception as e:  # try the next source
                log.warning("reference voice %s for %s unavailable: %s: %s", src.id, lang, type(e).__name__, e)
        return None
    except Exception as e:
        log.error("ensure_reference(%r) failed: %s: %s", lang, type(e).__name__, e)
        return None
