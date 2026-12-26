"""refvoice.ensure_reference + tts reference resolution. Fake fetchers only: no network."""
import dataclasses
import hashlib
import io
import json
import sys
import types
import wave

import numpy as np
import pytest

import padhke_sunao.tts as tts
from padhke_sunao import refvoice


def wav_bytes(seconds=5.0, sr=48000, channels=1, width=2):
    n = int(seconds * sr)
    x = (0.3 * np.sin(2 * np.pi * 220 * np.arange(n) / sr)).astype(np.float32)
    if channels == 2:
        x = np.stack([x, x], axis=1).reshape(-1)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(width)
        w.setframerate(sr)
        w.writeframes((x * 32767).astype("<i2").tobytes())
    return buf.getvalue()


def pinned(src, data):
    return dataclasses.replace(src, sha256=hashlib.sha256(data).hexdigest())


@pytest.fixture
def sources(monkeypatch):
    """Replace the pinned sources by fakes with matching hashes; returns (gu_bytes, hi_bytes, calls)."""
    gu, hi = wav_bytes(5.38, 48000), wav_bytes(10.5, 24000)
    gu_src, hi_src = pinned(refvoice.SLR78_GU_REF, gu), pinned(refvoice.SOOKTAM_HI_REF, hi)
    monkeypatch.setitem(refvoice.REF_SOURCES, "gu", [gu_src, hi_src])
    monkeypatch.setitem(refvoice.REF_SOURCES, "hi", [hi_src])
    calls = []

    def fetch(src):
        calls.append(src.id)
        return {gu_src.id: gu, hi_src.id: hi}[src.id]

    return {"hf_parquet_row": fetch, "hf_file": fetch}, calls


def test_pinned_sources_are_complete_and_consistent():
    for lang, srcs in refvoice.REF_SOURCES.items():
        assert srcs[0].transcript_lang == lang  # primary clip is in the right language
        for s in srcs:
            assert len(s.sha256) == 64 and len(s.revision) == 40 and s.transcript and s.credit
    gu = refvoice.SLR78_GU_REF
    assert gu.row_group == 2 and gu.row_index == 11 and gu.audio_name == "guf_02898_00398133886.wav"
    assert "CC BY-SA 4.0" in gu.credit and "Google" in gu.credit
    assert refvoice.SOOKTAM_HI_REF.repo_id == "bharatgenai/sooktam2" and refvoice.SOOKTAM_HI_REF.filename == "ref.wav"


def test_download_resample_cache_and_transcript(tmp_path, sources):
    fetchers, calls = sources
    path, text = refvoice.ensure_reference("gu", cache_dir=str(tmp_path), fetchers=fetchers)
    assert text == refvoice.SLR78_GU_REF.transcript
    with wave.open(path) as w:
        assert (w.getnchannels(), w.getsampwidth(), w.getframerate()) == (1, 2, 24000)
        assert abs(w.getnframes() / 24000 - 5.38) < 0.01
    meta = json.loads((tmp_path / "slr78_guf_02898_00398133886.json").read_text(encoding="utf-8"))
    assert meta["original_sample_rate"] == 48000 and "CC BY-SA" in meta["credit"]
    # second call: served from cache, no fetch; also works offline
    assert refvoice.ensure_reference("gu", cache_dir=str(tmp_path), fetchers=fetchers) == (path, text)
    assert refvoice.ensure_reference("gu", cache_dir=str(tmp_path), allow_download=False) == (path, text)
    assert calls == ["slr78_guf_02898_00398133886"]


def test_hash_mismatch_falls_back_to_hindi_clip_for_gujarati(tmp_path, sources, caplog):
    fetchers, calls = sources
    tampered = dict(fetchers, hf_parquet_row=lambda src: wav_bytes(5.0))  # different bytes -> sha mismatch
    path, text = refvoice.ensure_reference("gu", cache_dir=str(tmp_path), fetchers=tampered)
    assert path.endswith("sooktam2_ref.wav") and text == refvoice.SOOKTAM_HI_REF.transcript
    assert "sha256 mismatch" in caplog.text
    assert not (tmp_path / "slr78_guf_02898_00398133886.wav").exists()  # never cache unverified audio


@pytest.mark.parametrize("bad", ["raise", "too_short", "too_long", "not_wav"])
def test_bad_sources_return_none_never_raise(tmp_path, monkeypatch, bad):
    data = {"too_short": wav_bytes(1.0), "too_long": wav_bytes(20.0), "not_wav": b"RIFF garbage", "raise": b""}[bad]
    src = pinned(refvoice.SOOKTAM_HI_REF, data)
    monkeypatch.setitem(refvoice.REF_SOURCES, "hi", [src])

    def fetch(s):
        if bad == "raise":
            raise OSError("401 gated repo")
        return data

    assert refvoice.ensure_reference("hi", cache_dir=str(tmp_path), fetchers={"hf_file": fetch}) is None


def test_offline_without_cache_and_unknown_language(tmp_path):
    assert refvoice.ensure_reference("hi", cache_dir=str(tmp_path), allow_download=False) is None
    assert refvoice.ensure_reference("ta", cache_dir=str(tmp_path)) is None


def test_stereo_input_is_downmixed(tmp_path, monkeypatch):
    data = wav_bytes(4.0, 22050, channels=2)
    monkeypatch.setitem(refvoice.REF_SOURCES, "hi", [pinned(refvoice.SOOKTAM_HI_REF, data)])
    path, _ = refvoice.ensure_reference("hi", cache_dir=str(tmp_path), fetchers={"hf_file": lambda s: data})
    with wave.open(path) as w:
        assert w.getnchannels() == 1 and w.getframerate() == 24000 and abs(w.getnframes() / 24000 - 4.0) < 0.01


def test_parquet_row_fetcher_checks_row_identity(monkeypatch):
    """The real parquet fetcher with fake pyarrow + HfFileSystem: right row -> bytes, wrong row -> error."""
    src = refvoice.SLR78_GU_REF
    rows = {"audio": [{"bytes": b"x", "path": "other.wav"}] * 11 + [{"bytes": b"AUDIO", "path": src.audio_name}],
            "text": ["t"] * 11 + [src.transcript]}
    seen = {}

    class Table:
        def column(self, name):
            return types.SimpleNamespace(to_pylist=lambda: rows[name])

    class PF:
        def __init__(self, f):
            pass

        def read_row_group(self, i, columns):
            seen["rg"] = i
            return Table()

    class FS:
        def __init__(self, token=None):
            pass

        def open(self, path, mode, block_size):
            seen["path"] = path
            return io.BytesIO(b"")

    pa, pq = types.ModuleType("pyarrow"), types.ModuleType("pyarrow.parquet")
    pq.ParquetFile = PF
    hub = types.ModuleType("huggingface_hub")
    hub.HfFileSystem = FS
    monkeypatch.setitem(sys.modules, "pyarrow", pa)
    monkeypatch.setitem(sys.modules, "pyarrow.parquet", pq)
    monkeypatch.setitem(sys.modules, "huggingface_hub", hub)
    assert refvoice._fetch_hf_parquet_row(src) == b"AUDIO"
    assert seen == {"rg": 2, "path": f"datasets/1rsh/gujarati-f-openslr@{src.revision}/{src.filename}"}
    rows["text"][11] = "something else"
    hub.hf_hub_download = lambda *a, **k: (_ for _ in ()).throw(OSError("offline"))
    with pytest.raises(Exception):
        refvoice._fetch_hf_parquet_row(src)


# ------------------------------------------------------------------ tts integration

class FakeSooktam:
    def __init__(self):
        self.kw = {}

    def infer(self, **kw):
        self.kw = kw
        return np.zeros(2400, dtype=np.float32), 24000, None


@pytest.fixture
def fake_model(monkeypatch):
    tts.reset_cache()
    m = FakeSooktam()
    tf = types.ModuleType("transformers")
    tf.AutoModel = types.SimpleNamespace(from_pretrained=lambda *a, **k: m)
    monkeypatch.setitem(sys.modules, "transformers", tf)
    yield m
    tts.reset_cache()


def test_tts_uses_open_clip_when_no_user_clip(tmp_path, monkeypatch, sources, fake_model):
    fetchers, _ = sources
    monkeypatch.setitem(tts.SOOKTAM_REF_AUDIO, "gu", str(tmp_path / "no_user_clip.wav"))
    monkeypatch.setenv("PADHKE_REF_CACHE", str(tmp_path / "cache"))
    # pre-populate the cache as the notebook's reference-voice step would
    path, text = refvoice.ensure_reference("gu", fetchers=fetchers)
    monkeypatch.delenv("PADHKE_REF_DOWNLOAD", raising=False)
    out = str(tmp_path / "o.wav")
    assert tts.synthesize("આ વીજળીનું બિલ છે.", "gu", out) == out
    assert fake_model.kw["ref_file"] == path and fake_model.kw["ref_text"] == text


def test_tts_user_clip_overrides_open_clip(tmp_path, monkeypatch, sources, fake_model):
    fetchers, _ = sources
    monkeypatch.setenv("PADHKE_REF_CACHE", str(tmp_path / "cache"))
    refvoice.ensure_reference("hi", fetchers=fetchers)
    user = tmp_path / "ref_hi.wav"
    user.write_bytes(wav_bytes(5.0, 24000))
    monkeypatch.setitem(tts.SOOKTAM_REF_AUDIO, "hi", str(user))
    assert tts.synthesize("नमस्ते", "hi", str(tmp_path / "o.wav"))
    assert fake_model.kw["ref_file"] == str(user) and fake_model.kw["ref_text"] == tts.SOOKTAM_REF_TEXT["hi"]


def test_tts_no_clip_anywhere_no_download_returns_none(tmp_path, monkeypatch, fake_model):
    monkeypatch.setitem(tts.SOOKTAM_REF_AUDIO, "hi", str(tmp_path / "none.wav"))
    monkeypatch.setenv("PADHKE_REF_CACHE", str(tmp_path / "empty"))
    monkeypatch.delenv("PADHKE_REF_DOWNLOAD", raising=False)
    called = []
    monkeypatch.setitem(refvoice.DEFAULT_FETCHERS, "hf_file", lambda s: called.append(s) or b"")
    assert tts.synthesize("नमस्ते", "hi", str(tmp_path / "o.wav")) is None
    assert called == []  # no network attempt without the opt-in env var


def test_notebook_fetches_reference_voices_before_tts_and_records_credits():
    from pathlib import Path

    nb = json.loads((Path(__file__).resolve().parent.parent / "notebooks" / "kaggle_batch_run.ipynb").read_text("utf-8"))
    code = ["".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code"]
    i_f0 = next(i for i, c in enumerate(code) if "# STEP f0: reference voices" in c)
    i_f = next(i for i, c in enumerate(code) if "# STEP f: speak the demo subset" in c)
    assert i_f0 < i_f
    cell = code[i_f0]
    assert "refvoice.ensure_reference" in cell and "voice_credits.json" in cell and "PYTEST_CURRENT_TEST" in cell
    assert "from padhke_sunao.tts" not in cell  # tts reads its env vars at import time: import only in step f
