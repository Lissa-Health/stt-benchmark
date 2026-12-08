"""Adapter contract: every model, local or API-only, returns the same shape."""
from __future__ import annotations

from typing import Protocol

from ..types import AudioItem, ModelConfig, TranscriptionResult


class Adapter(Protocol):
    def transcribe(self, item: AudioItem, model: ModelConfig) -> TranscriptionResult: ...
