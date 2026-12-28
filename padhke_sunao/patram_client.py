"""Single entry point for calling Patram 1.5. Everything else talks to PatramClient, never to the model directly.

Backends:
- MockBackend: deterministic, no GPU. Used by all tests and local dev.
- HFBackend:   real model via transformers on a Kaggle GPU (implemented by TL-1). Lazy-imports torch.
"""
from __future__ import annotations

from typing import Protocol


class PatramBackend(Protocol):
    def generate(self, image_path: str, prompt: str) -> str:
        """Return the raw text the model produced for this image + prompt."""
        ...


class MockBackend:
    """Returns canned outputs. `responses` maps image_path -> raw text. Unknown images get a default."""

    def __init__(self, responses: dict[str, str] | None = None, default: str = "{}"):
        self.responses = responses or {}
        self.default = default
        self.calls: list[tuple[str, str]] = []

    def generate(self, image_path: str, prompt: str) -> str:
        self.calls.append((image_path, prompt))
        return self.responses.get(image_path, self.default)


class PatramClient:
    def __init__(self, backend: PatramBackend):
        self.backend = backend

    def generate(self, image_path: str, prompt: str) -> str:
        return self.backend.generate(image_path, prompt)


# ---------------------------------------------------------------------------------------------------------------
# HFBackend (added by TL-1). Real Patram 1.5 via transformers. GPU only; never instantiated in tests.
#
# Sources (checked 2026-12-26):
#   - Model card https://huggingface.co/bharatgenai/Patram1.5-7B : id "bharatgenai/Patram1.5-7B" (gated: accept
#     the conditions and set HF_TOKEN), loaded with AutoProcessor + AutoModelForImageTextToText,
#     trust_remote_code=True, torch_dtype=bfloat16, greedy decoding (do_sample=False). Tested by BharatGen with
#     torch 2.10.0 + transformers 4.57.6 + accelerate, einops, pillow. The card's pipeline example uses chat
#     messages [{"role": "user", "content": [{"type": "image", ...}, {"type": "text", ...}]}].
#   - The full example (examples/hf_examples.py) is gated and was NOT readable from here, so the exact
#     processor call is UNVERIFIED. generate() therefore tries the standard multimodal chat-template call first
#     and falls back to "template text + processor(images=...)", remembering whichever works.
# ---------------------------------------------------------------------------------------------------------------
import logging as _logging

PATRAM_MODEL_ID = "bharatgenai/Patram1.5-7B"
PATRAM_REVISION: str | None = None          # pin a commit hash here once the Kaggle run confirms a working one
# Modules kept out of 4-bit quantization (vision tower / projector quantize badly). Names are a GUESS for a
# SigLIP2 + Olmo-3 model; bitsandbytes ignores names that do not exist. VERIFY on Kaggle via model.named_modules().
BNB_SKIP_MODULES: list[str] = ["vision_tower", "vision_model", "multi_modal_projector", "lm_head"]

_hf_log = _logging.getLogger(__name__ + ".hf")


def _pick_compute_dtype(torch):
    """bf16 on Ampere+ (compute capability >= 8), else fp16 (Kaggle T4 = 7.5 has no native bf16)."""
    if torch.cuda.is_available() and torch.cuda.get_device_capability(0)[0] >= 8:
        return torch.bfloat16
    return torch.float16


class HFBackend:
    """Runs Patram 1.5 with transformers. Model + processor load once, in __init__."""

    def __init__(self, model_id: str = PATRAM_MODEL_ID, load_in_4bit: bool = True, max_new_tokens: int = 512,
                 dtype: str | None = None, revision: str | None = PATRAM_REVISION, device_map: str | None = "auto"):
        import torch  # lazy: heavy deps only on the GPU path
        from transformers import AutoModelForImageTextToText, AutoProcessor

        self._torch = torch
        self.model_id = model_id
        self.max_new_tokens = max_new_tokens
        compute_dtype = getattr(torch, dtype) if dtype else _pick_compute_dtype(torch)
        self.processor = AutoProcessor.from_pretrained(model_id, trust_remote_code=True, revision=revision)
        kwargs = dict(trust_remote_code=True, revision=revision, torch_dtype=compute_dtype)
        if device_map:  # None: load on CPU, then move to "cuda" below (Hugging Face ZeroGPU needs a module-level .to("cuda"))
            kwargs["device_map"] = device_map
        if load_in_4bit:
            from transformers import BitsAndBytesConfig

            kwargs["quantization_config"] = BitsAndBytesConfig(
                load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True,
                bnb_4bit_compute_dtype=compute_dtype, llm_int8_skip_modules=BNB_SKIP_MODULES,
            )
        self.model = AutoModelForImageTextToText.from_pretrained(model_id, **kwargs)
        if not device_map and not load_in_4bit:
            self.model.to("cuda")
        self.model.eval()
        self.compute_dtype = compute_dtype
        self._strategy: str | None = None  # which input-building path worked ("chat" or "text+images")
        _hf_log.info("loaded %s (4bit=%s, dtype=%s)", model_id, load_in_4bit, compute_dtype)

    # -- input building ------------------------------------------------------------------------------------
    def _inputs_chat(self, image, prompt: str):
        messages = [{"role": "user", "content": [{"type": "image", "image": image}, {"type": "text", "text": prompt}]}]
        return self.processor.apply_chat_template(messages, add_generation_prompt=True, tokenize=True,
                                                  return_dict=True, return_tensors="pt")

    def _inputs_text_images(self, image, prompt: str):
        messages = [{"role": "user", "content": [{"type": "image"}, {"type": "text", "text": prompt}]}]
        text = self.processor.apply_chat_template(messages, add_generation_prompt=True, tokenize=False)
        return self.processor(text=[text], images=[image], return_tensors="pt")

    def _build_inputs(self, image, prompt: str):
        order = ["chat", "text+images"]
        if self._strategy:
            order.remove(self._strategy)
            order.insert(0, self._strategy)
        errors = []
        for name in order:
            fn = self._inputs_chat if name == "chat" else self._inputs_text_images
            try:
                inputs = fn(image, prompt)
                if "input_ids" not in inputs:
                    raise ValueError("processor returned no input_ids")
                if self._strategy != name:
                    _hf_log.info("Patram input strategy: %s", name)
                self._strategy = name
                return inputs
            except Exception as e:  # try the next documented way
                errors.append(f"{name}: {type(e).__name__}: {e}")
        raise RuntimeError("could not build Patram inputs; " + " | ".join(errors))

    def _to_device(self, inputs):
        device = self.model.device
        out = {}
        for k, v in dict(inputs).items():
            if hasattr(v, "to"):
                v = v.to(device, dtype=self.compute_dtype) if v.is_floating_point() else v.to(device)
            out[k] = v
        return out

    # -- PatramBackend protocol -----------------------------------------------------------------------------
    def generate(self, image_path: str, prompt: str) -> str:
        from PIL import Image

        image = Image.open(image_path).convert("RGB")
        inputs = self._to_device(self._build_inputs(image, prompt))
        input_len = inputs["input_ids"].shape[-1]
        with self._torch.inference_mode():
            out = self.model.generate(**inputs, max_new_tokens=self.max_new_tokens, do_sample=False)
        new_tokens = out[:, input_len:] if out.shape[-1] > input_len else out
        decode = getattr(self.processor, "batch_decode", None) or self.processor.tokenizer.batch_decode
        return decode(new_tokens, skip_special_tokens=True)[0].strip()
