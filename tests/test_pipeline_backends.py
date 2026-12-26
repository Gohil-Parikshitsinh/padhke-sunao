"""HFBackend + TTS tests with FAKE torch/transformers modules: exercises control flow, never loads a model."""
import contextlib
import sys
import types
import wave

import pytest
from PIL import Image

import padhke_sunao.tts as tts
from padhke_sunao.patram_client import PATRAM_MODEL_ID, HFBackend, PatramClient


class FT:
    """Minimal fake tensor: 2-D list with shape, slicing, .to(), is_floating_point()."""

    def __init__(self, rows, floating=False):
        self.rows, self.floating, self.device, self.dtype = rows, floating, "cpu", None

    @property
    def shape(self):
        return (len(self.rows), len(self.rows[0]))

    def __getitem__(self, idx):
        _, cols = idx
        return FT([r[cols] for r in self.rows], self.floating)

    def to(self, device, dtype=None):
        t = FT(self.rows, self.floating)
        t.device, t.dtype = device, dtype
        return t

    def is_floating_point(self):
        return self.floating


def make_fakes(chat_template_tokenizes=True):
    torch = types.ModuleType("torch")
    torch.float16, torch.bfloat16 = "fp16", "bf16"
    torch.cuda = types.SimpleNamespace(is_available=lambda: True, get_device_capability=lambda i=0: (7, 5))
    torch.inference_mode = contextlib.nullcontext
    rec = {}

    class Proc:
        def apply_chat_template(self, messages, add_generation_prompt, tokenize, **kw):
            rec.setdefault("templates", []).append((messages, tokenize, kw))
            if tokenize:
                if not chat_template_tokenizes:
                    raise TypeError("images not supported in chat template")
                assert messages[0]["content"][0]["type"] == "image" and "image" in messages[0]["content"][0]
                return {"input_ids": FT([[1, 2, 3]]), "pixel_values": FT([[0.5]], floating=True)}
            return "<image>prompt"

        def __call__(self, text, images, return_tensors):
            rec["proc_call"] = (text, images)
            return {"input_ids": FT([[1, 2, 3, 4]]), "pixel_values": FT([[0.5]], floating=True)}

        def batch_decode(self, toks, skip_special_tokens):
            rec["decoded"] = toks.rows
            return ['  {"doc_type": {"value": "bank_letter"}}  ']

    class Model:
        device = "cuda:0"

        def eval(self):
            return self

        def generate(self, **kw):
            rec["gen_kwargs"] = kw
            n = kw["input_ids"].shape[1]
            return FT([list(range(n)) + [90, 91]])

    def proc_from_pretrained(mid, **kw):
        rec["proc_args"] = (mid, kw)
        return Proc()

    def model_from_pretrained(mid, **kw):
        rec["model_args"] = (mid, kw)
        return Model()

    tf = types.ModuleType("transformers")
    tf.AutoProcessor = types.SimpleNamespace(from_pretrained=proc_from_pretrained)
    tf.AutoModelForImageTextToText = types.SimpleNamespace(from_pretrained=model_from_pretrained)
    tf.BitsAndBytesConfig = lambda **kw: ("bnb", kw)
    return torch, tf, rec


@pytest.fixture
def img(tmp_path):
    p = tmp_path / "doc.png"
    Image.new("RGB", (8, 8), "white").save(p)
    return str(p)


def install(monkeypatch, **kw):
    torch, tf, rec = make_fakes(**kw)
    monkeypatch.setitem(sys.modules, "torch", torch)
    monkeypatch.setitem(sys.modules, "transformers", tf)
    return rec


def test_import_does_not_pull_heavy_deps():
    import subprocess

    code = "import sys, padhke_sunao.pipeline, padhke_sunao.tts, padhke_sunao.patram_client; " \
           "print(any(m in sys.modules for m in ('torch', 'transformers')))"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "False"


def test_hfbackend_4bit_load_args_and_generate(monkeypatch, img):
    rec = install(monkeypatch)
    be = HFBackend()
    mid, kw = rec["model_args"]
    assert mid == PATRAM_MODEL_ID == "bharatgenai/Patram1.5-7B"
    assert kw["trust_remote_code"] and kw["device_map"] == "auto" and kw["torch_dtype"] == "fp16"  # T4 -> fp16
    bnb = kw["quantization_config"][1]
    assert bnb["load_in_4bit"] and bnb["bnb_4bit_compute_dtype"] == "fp16" and bnb["bnb_4bit_quant_type"] == "nf4"
    assert rec["proc_args"][1]["trust_remote_code"]

    out = PatramClient(be).generate(img, "PROMPT")
    assert out == '{"doc_type": {"value": "bank_letter"}}'
    assert rec["gen_kwargs"]["do_sample"] is False and rec["gen_kwargs"]["max_new_tokens"] == 512
    assert rec["gen_kwargs"]["pixel_values"].dtype == "fp16" and rec["gen_kwargs"]["input_ids"].dtype is None
    assert rec["gen_kwargs"]["input_ids"].device == "cuda:0"
    assert rec["decoded"] == [[90, 91]]  # prompt tokens stripped
    assert be._strategy == "chat"


def test_hfbackend_bf16_no_quant(monkeypatch):
    rec = install(monkeypatch)
    sys.modules["torch"].cuda.get_device_capability = lambda i=0: (8, 0)
    HFBackend(load_in_4bit=False, max_new_tokens=64)
    kw = rec["model_args"][1]
    assert kw["torch_dtype"] == "bf16" and "quantization_config" not in kw


def test_hfbackend_falls_back_to_text_plus_images(monkeypatch, img):
    rec = install(monkeypatch, chat_template_tokenizes=False)
    be = HFBackend()
    be.generate(img, "PROMPT")
    assert rec["proc_call"][0] == ["<image>prompt"] and be._strategy == "text+images"
    assert rec["decoded"] == [[90, 91]]
    n_templates = len(rec["templates"])
    be.generate(img, "PROMPT")  # remembered strategy: only the template-text call happens
    assert len(rec["templates"]) == n_templates + 1


# ------------------------------------------------------------------ TTS

@pytest.fixture(autouse=True)
def _reset_tts():
    tts.reset_cache()
    yield
    tts.reset_cache()


def test_tts_never_raises_on_bad_input(tmp_path):
    assert tts.synthesize("", "gu", str(tmp_path / "a.wav")) is None
    assert tts.synthesize("नमस्ते", "ta", str(tmp_path / "a.wav")) is None


def test_tts_missing_reference_clip_returns_none(tmp_path, monkeypatch):
    monkeypatch.setitem(tts.SOOKTAM_REF_AUDIO, "gu", str(tmp_path / "nope.wav"))
    monkeypatch.setenv("PADHKE_REF_CACHE", str(tmp_path / "empty_cache"))  # no cached open clip either
    monkeypatch.delenv("PADHKE_REF_DOWNLOAD", raising=False)
    assert tts.synthesize("નમસ્તે", "gu", str(tmp_path / "a.wav")) is None


def test_tts_load_failure_cached_and_returns_none(tmp_path, monkeypatch):
    ref = tmp_path / "ref.wav"
    ref.write_bytes(b"x" * 100)
    monkeypatch.setitem(tts.SOOKTAM_REF_AUDIO, "hi", str(ref))
    calls = []
    tf = types.ModuleType("transformers")

    def boom(*a, **k):
        calls.append(1)
        raise OSError("no network")

    tf.AutoModel = types.SimpleNamespace(from_pretrained=boom)
    monkeypatch.setitem(sys.modules, "transformers", tf)
    assert tts.synthesize("नमस्ते", "hi", str(tmp_path / "a.wav")) is None
    assert tts.synthesize("नमस्ते", "hi", str(tmp_path / "b.wav")) is None
    assert len(calls) == 1  # not retried for every document


def test_tts_success_writes_wav_with_correct_args(tmp_path, monkeypatch):
    import numpy as np

    ref = tmp_path / "ref_gu.wav"
    ref.write_bytes(b"x" * 100)
    monkeypatch.setitem(tts.SOOKTAM_REF_AUDIO, "gu", str(ref))
    seen = {}

    class FakeSooktam:
        def infer(self, **kw):
            seen.update(kw)
            return np.zeros(2400, dtype=np.float32), 24000, None  # does not write file_wave itself

    tf = types.ModuleType("transformers")
    tf.AutoModel = types.SimpleNamespace(from_pretrained=lambda *a, **k: FakeSooktam())
    monkeypatch.setitem(sys.modules, "transformers", tf)
    out = str(tmp_path / "out" / "s.wav")
    assert tts.synthesize("આ વીજળીનું બિલ છે.", "gu", out) == out
    assert seen["cls_language"] == "gujarati" and seen["tokenizer"] == "cls" and seen["ref_file"] == str(ref)
    assert seen["gen_text"] == "આ વીજળીનું બિલ છે." and seen["ref_text"] == tts.SOOKTAM_REF_TEXT["gu"]
    with wave.open(out) as w:
        assert w.getframerate() == 24000 and w.getnframes() == 2400
