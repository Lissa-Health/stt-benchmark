"""API-only STT adapters: Deepgram, Azure Speech, OpenAI, Yandex SpeechKit.

Keys are read from environment variables only; nothing is stored in configs.
Adapters are intentionally thin: request -> text, latency is measured locally.
"""
from __future__ import annotations

import base64
import json
import os
import subprocess
import tempfile
import time
from pathlib import Path

import requests

from ..types import AudioItem, ModelConfig, TranscriptionResult
from .base import Adapter


class _ApiAdapter:
    adapter_name = ""

    def _key(self, model: ModelConfig) -> str:
        key = os.environ.get(model.api_key_env or "", "")
        if not key:
            raise RuntimeError(f"{model.id}: missing API key in ${model.api_key_env}")
        return key

    def _result(self, item: AudioItem, model: ModelConfig, text: str, t0: float, **meta) -> TranscriptionResult:
        return TranscriptionResult(
            text=text,
            latency_s=time.perf_counter() - t0,
            model_id=model.id,
            audio_id=item.id,
            meta=meta,
        )


class DeepgramAdapter(_ApiAdapter):
    adapter_name = "deepgram"

    def transcribe(self, item: AudioItem, model: ModelConfig) -> TranscriptionResult:
        key = self._key(model)
        params = {
            "model": model.model,
            "language": model.language,
            "smart_format": "true",
            "punctuate": "true",
        }
        params.update({
            k: (str(v).lower() if isinstance(v, bool) else str(v))
            for k, v in model.options.get("query", {}).items()
        })
        t0 = time.perf_counter()
        with open(item.path, "rb") as fh:
            resp = requests.post(
                model.endpoint or "https://api.deepgram.com/v1/listen",
                params=params,
                headers={"Authorization": f"Token {key}", "Content-Type": "application/octet-stream"},
                data=fh,
                timeout=float(model.options.get("timeout_s", 600)),
            )
        resp.raise_for_status()
        data = resp.json()
        text = data["results"]["channels"][0]["alternatives"][0]["transcript"]
        return self._result(item, model, text, t0, request_id=data.get("metadata", {}).get("request_id"))


class AzureSpeechAdapter(_ApiAdapter):
    adapter_name = "azure_speech"

    def transcribe(self, item: AudioItem, model: ModelConfig) -> TranscriptionResult:
        key = self._key(model)
        endpoint = (model.endpoint or "").rstrip("/")
        if not endpoint:
            raise RuntimeError(f"{model.id}: AZURE_SPEECH_ENDPOINT is not set")
        url = f"{endpoint}/speechtotext/transcriptions:transcribe?api-version=2024-11-15"
        definition = {
            "locales": [model.language],
            "profanityFilterMode": "None",
            "channels": [0, 1],
        }
        t0 = time.perf_counter()
        with open(item.path, "rb") as fh:
            resp = requests.post(
                url,
                headers={"Ocp-Apim-Subscription-Key": key},
                files={
                    "audio": (Path(item.path).name, fh, "application/octet-stream"),
                    "definition": (None, json.dumps(definition), "application/json"),
                },
                timeout=float(model.options.get("timeout_s", 600)),
            )
        resp.raise_for_status()
        data = resp.json()
        text = " ".join(p.get("text", "") for p in data.get("phrases", [])).strip()
        return self._result(item, model, text, t0, duration_ms=data.get("durationMilliseconds"))


class OpenAISpeechAdapter(_ApiAdapter):
    adapter_name = "openai_speech"

    def transcribe(self, item: AudioItem, model: ModelConfig) -> TranscriptionResult:
        key = self._key(model)
        t0 = time.perf_counter()
        with open(item.path, "rb") as fh:
            resp = requests.post(
                model.endpoint or "https://api.openai.com/v1/audio/transcriptions",
                headers={"Authorization": f"Bearer {key}"},
                files={"file": (Path(item.path).name, fh, "application/octet-stream")},
                data={"model": model.model, "language": model.language, "response_format": "json"},
                timeout=float(model.options.get("timeout_s", 600)),
            )
        resp.raise_for_status()
        return self._result(item, model, resp.json().get("text", ""), t0)


class YandexSpeechKitAdapter(_ApiAdapter):
    """Sync v1 recognize endpoint; sends raw mono PCM 16 kHz."""

    adapter_name = "yandex_speechkit"

    def _pcm16k(self, path: str) -> str:
        out = Path(tempfile.mkdtemp(prefix="stt-bench-")) / "audio.pcm"
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", path, "-ar", "16000", "-ac", "1", "-f", "s16le", str(out)],
            check=True,
        )
        return str(out)

    def transcribe(self, item: AudioItem, model: ModelConfig) -> TranscriptionResult:
        key = self._key(model)
        chunk_seconds = float(model.options.get("chunk_seconds", 0) or 0)
        raw = _pcm16k_bytes(item.path)
        if chunk_seconds > 0:
            step = int(chunk_seconds * 16000) * 2
            chunks = [raw[i:i + step] for i in range(0, len(raw), step)]
        else:
            chunks = [raw]
        t0 = time.perf_counter()
        texts: list[str] = []
        for chunk in chunks:
            resp = requests.post(
                model.endpoint or "https://stt.api.cloud.yandex.net/speech/v1/stt:recognize",
                params={"lang": "ru-RU", "topic": "general", "format": "lpcm", "sampleRateHertz": "16000"},
                headers={"Authorization": f"Api-Key {key}"},
                data=chunk,
                timeout=float(model.options.get("timeout_s", 600)),
            )
            resp.raise_for_status()
            texts.append(resp.json().get("result", ""))
        return self._result(item, model, " ".join(t for t in texts if t), t0)


def _pcm16k_bytes(path: str) -> bytes:
    proc = subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", path,
         "-ar", "16000", "-ac", "1", "-f", "s16le", "-"],
        capture_output=True, check=True,
    )
    return proc.stdout


def _wav_chunks(path: str, chunk_seconds: float) -> tuple[list[Path], tempfile.TemporaryDirectory]:
    import wave

    tmp = tempfile.TemporaryDirectory(prefix="stt-bench-chunks-")
    raw = _pcm16k_bytes(path)
    step = int(chunk_seconds * 16000) * 2
    chunks: list[Path] = []
    for idx, start in enumerate(range(0, len(raw), step)):
        data = raw[start:start + step]
        if not data:
            continue
        out = Path(tmp.name) / f"chunk-{idx:03d}.wav"
        with wave.open(str(out), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(16000)
            wf.writeframes(data)
        chunks.append(out)
    return chunks, tmp


class OpenRouterAdapter(_ApiAdapter):
    """OpenRouter unified STT endpoint (base64 JSON protocol)."""

    adapter_name = "openrouter_speech"

    def transcribe(self, item: AudioItem, model: ModelConfig) -> TranscriptionResult:
        key = self._key(model)
        chunk_seconds = float(model.options.get("chunk_seconds", 0) or 0)
        t0 = time.perf_counter()
        texts: list[str] = []
        costs: list[float] = []
        seconds: list[float] = []
        last_generation_id = None
        tmp = None
        try:
            if chunk_seconds > 0:
                chunk_paths, tmp = _wav_chunks(item.path, chunk_seconds)
            else:
                chunk_paths = [Path(item.path)]
            for chunk_path in chunk_paths:
                audio = base64.b64encode(chunk_path.read_bytes()).decode("ascii")
                payload: dict = {
                    "model": model.model,
                    "input_audio": {"data": audio, "format": "wav"},
                }
                if model.language:
                    payload["language"] = model.language.split("-")[0]
                payload.update(model.options.get("body", {}))
                resp = requests.post(
                    model.endpoint or "https://openrouter.ai/api/v1/audio/transcriptions",
                    headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                    json=payload,
                    timeout=float(model.options.get("timeout_s", 600)),
                )
                resp.raise_for_status()
                data = resp.json()
                texts.append(data.get("text", ""))
                usage = data.get("usage") or {}
                if usage.get("cost") is not None:
                    costs.append(float(usage["cost"]))
                if usage.get("seconds") is not None:
                    seconds.append(float(usage["seconds"]))
                last_generation_id = resp.headers.get("X-Generation-Id") or last_generation_id
        finally:
            if tmp is not None:
                tmp.cleanup()
        return self._result(
            item, model, " ".join(t for t in texts if t), t0,
            api_cost_usd=sum(costs) if costs else None,
            api_seconds=sum(seconds) if seconds else None,
            generation_id=last_generation_id,
        )


_ADAPTERS = {
    a.adapter_name: a
    for a in (
        DeepgramAdapter,
        AzureSpeechAdapter,
        OpenAISpeechAdapter,
        YandexSpeechKitAdapter,
        OpenRouterAdapter,
    )
}


def build_api_adapter(name: str) -> Adapter:
    if name not in _ADAPTERS:
        raise ValueError(f"unknown API adapter: {name!r}; known: {sorted(_ADAPTERS)}")
    return _ADAPTERS[name]()
