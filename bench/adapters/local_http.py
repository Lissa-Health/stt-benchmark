"""Adapter for the self-hosted stt-service (FastAPI, /transcribe)."""
from __future__ import annotations

import time
from pathlib import Path

import requests

from ..types import AudioItem, ModelConfig, TranscriptionResult


class LocalHttpAdapter:
    def transcribe(self, item: AudioItem, model: ModelConfig) -> TranscriptionResult:
        endpoint = model.endpoint.rstrip("/") + "/transcribe"
        timeout = float(model.options.get("timeout_s", 1800))
        t0 = time.perf_counter()
        with open(item.path, "rb") as fh:
            resp = requests.post(
                endpoint,
                files={"file": (Path(item.path).name, fh, "application/octet-stream")},
                data={"model": model.model, "language": model.language},
                timeout=timeout,
            )
        latency = time.perf_counter() - t0
        resp.raise_for_status()
        data = resp.json()
        return TranscriptionResult(
            text=data.get("transcript") or data.get("text") or "",
            latency_s=latency,
            model_id=model.id,
            audio_id=item.id,
            meta={
                "server_elapsed_s": data.get("elapsed"),
                "load_time_s": data.get("load_time"),
                "rtf": data.get("rtf"),
                "rss_mb": data.get("rss_mb"),
                "peak_mb": data.get("peak_mb"),
                "cpu_s": data.get("cpu_s"),
                "cpu_percent": data.get("cpu_percent"),
                "duration_s": data.get("duration"),
            },
        )
