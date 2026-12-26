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
