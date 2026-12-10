"""Shared data types for the STT benchmark harness."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ModelConfig:
    """One benchmark candidate, local or API-only."""

    id: str
    kind: str  # local_http | api | mock
    model: str
    provider: str = ""
    adapter: str = ""
    language: str = "ru"
    endpoint: str = ""
    api_key_env: str = ""
    price_per_minute: float | None = None
    options: dict[str, Any] = field(default_factory=dict)

    def public_dict(self) -> dict[str, Any]:
        d = dict(self.__dict__)
        d.pop("api_key_env", None)
        return d


@dataclass(frozen=True)
class AudioItem:
    """One audio sample with optional reference transcript."""

    id: str
    path: str
    domain: str
    consent: str  # deidentified | synthetic | partner | public
    ref: str | None = None
    duration_s: float | None = None
    tags: tuple[str, ...] = ()


@dataclass
class TranscriptionResult:
    """Raw adapter output."""

    text: str
    latency_s: float
    model_id: str
    audio_id: str
    meta: dict[str, Any] = field(default_factory=dict)
    error: str | None = None


@dataclass
class EvalRecord:
    """One persisted benchmark row (JSONL)."""

    run_id: str
    model_id: str
    audio_id: str
    text: str
    ref: str | None
    metrics: dict[str, float | None]
    latency_s: float
    rtf: float | None
    meta: dict[str, Any]
    error: str | None
    created_at: str
