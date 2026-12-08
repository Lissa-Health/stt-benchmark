"""Configuration loading for models and dataset manifest."""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import yaml

from .types import AudioItem, ModelConfig

_ENV_RE = re.compile(r"\$\{([A-Z0-9_]+)(?::-([^}]*))?\}")


def expand_env(value: str) -> str:
    """Expand ${VAR} and ${VAR:-default} in a string."""

    def repl(m: re.Match[str]) -> str:
        return os.environ.get(m.group(1), m.group(2) or "")

    return _ENV_RE.sub(repl, value)


def _expand(value: Any) -> Any:
    if isinstance(value, str):
        return expand_env(value)
    if isinstance(value, dict):
        return {k: _expand(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_expand(v) for v in value]
    return value


def load_models(path: Path) -> list[ModelConfig]:
    raw = _expand(yaml.safe_load(path.read_text()) or {})
    models = []
    for entry in raw.get("models", []):
        models.append(
            ModelConfig(
                id=entry["id"],
                kind=entry["kind"],
                model=entry["model"],
                provider=entry.get("provider", ""),
                adapter=entry.get("adapter", entry["kind"]),
                language=entry.get("language", "ru"),
                endpoint=entry.get("endpoint", ""),
                api_key_env=entry.get("api_key_env", ""),
                price_per_minute=entry.get("price_per_minute"),
                options={k: v for k, v in entry.items() if k not in {
                    "id", "kind", "model", "provider", "adapter", "language",
                    "endpoint", "api_key_env", "price_per_minute",
                }},
            )
        )
    return models


def is_ready(model: ModelConfig) -> bool:
    """API models need their key; local models need an endpoint."""
    if model.kind == "api":
        return bool(model.api_key_env and os.environ.get(model.api_key_env))
    if model.kind == "local_http":
        return bool(model.endpoint)
    return True


def load_dataset(path: Path, *, allow_consent: tuple[str, ...] = ("deidentified", "synthetic", "partner")) -> list[AudioItem]:
    """Load and validate the dataset manifest. Refuses PHI-unsafe entries."""
    raw = yaml.safe_load(path.read_text()) or {}
    root = path.parent
    audio_root = (root / raw.get("audio_root", "audio")).resolve()
    items: list[AudioItem] = []
    for entry in raw.get("items", []):
        consent = entry.get("consent", "unknown")
        if consent not in allow_consent:
            raise ValueError(f"dataset item {entry.get('id')}: consent={consent!r} is not allowed; deidentify the audio first")
        ref = entry.get("ref")
        if ref:
            ref = str((root / ref).resolve())
        items.append(
            AudioItem(
                id=entry["id"],
                path=str((audio_root / entry["file"]).resolve()),
                domain=entry.get("domain", "unknown"),
                consent=consent,
                ref=ref,
                duration_s=entry.get("duration_s"),
                tags=tuple(entry.get("tags", ())),
            )
        )
    return items
