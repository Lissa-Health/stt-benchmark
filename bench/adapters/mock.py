"""Deterministic adapter used by the harness tests."""
from __future__ import annotations

import random
import time
from pathlib import Path

from ..types import AudioItem, ModelConfig, TranscriptionResult


class MockAdapter:
    def __init__(self, noise: float = 0.0) -> None:
        self.noise = noise

    def transcribe(self, item: AudioItem, model: ModelConfig) -> TranscriptionResult:
        t0 = time.perf_counter()
        ref = ""
        if item.ref:
            ref = Path(item.ref).read_text(encoding="utf-8").strip()
        words = ref.split()
        rng = random.Random(f"{item.id}:{model.id}")
        if self.noise and words:
            n = max(1, int(len(words) * self.noise))
            for _ in range(n):
                i = rng.randrange(len(words))
                words[i] = words[i][:-1] if len(words[i]) > 1 else "?"
        return TranscriptionResult(
            text=" ".join(words),
            latency_s=time.perf_counter() - t0,
            model_id=model.id,
            audio_id=item.id,
            meta={"mock": True},
        )
