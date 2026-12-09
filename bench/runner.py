"""Benchmark runner: dataset x models, resumable JSONL output."""
from __future__ import annotations

import hashlib
import json
import time
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from .adapters import build_adapter
from .metrics import cer, medical_metrics, wer
from .types import AudioItem, EvalRecord, ModelConfig, TranscriptionResult


def _sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def cache_key(model: ModelConfig, item: AudioItem, audio_sha: str) -> str:
    payload = json.dumps(
        {"model": model.public_dict(), "audio": audio_sha, "ref": item.ref},
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha256(payload.encode()).hexdigest()


def _load_glossary(path: Path | None) -> list[list[str]]:
    if not path or not path.exists():
        return []
    import yaml

    raw = yaml.safe_load(path.read_text()) or {}
    return [list(entry.get("forms", [])) for entry in raw.get("terms", []) if entry.get("forms")]


def _done_keys(out_path: Path) -> set[str]:
    done: set[str] = set()
    if not out_path.exists():
        return done
    for line in out_path.read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if row.get("key") and not row.get("error"):
            done.add(row["key"])
    return done


class Runner:
    def __init__(
        self,
        models: list[ModelConfig],
        items: list[AudioItem],
        out_path: Path,
        *,
        glossary_path: Path | None = None,
        retries: int = 2,
        backoff_s: float = 5.0,
        limit: int | None = None,
    ) -> None:
        self.models = models
        self.items = items[:limit] if limit else items
        self.out_path = out_path
        self.glossary = _load_glossary(glossary_path)
        self.retries = retries
        self.backoff_s = backoff_s
        self.run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    def _eval(self, res: TranscriptionResult, item: AudioItem) -> dict[str, float | None]:
        ref = Path(item.ref).read_text(encoding="utf-8").strip() if item.ref else None
        metrics: dict[str, float | None] = {"wer": None, "cer": None}
        if ref:
            metrics["wer"] = wer(ref, res.text)
            metrics["cer"] = cer(ref, res.text)
            metrics.update(medical_metrics(ref, res.text, self.glossary))
        return metrics

    def _record(self, model: ModelConfig, item: AudioItem, res: TranscriptionResult, key: str) -> dict:
        ref = Path(item.ref).read_text(encoding="utf-8").strip() if item.ref else None
        rtf = res.meta.get("rtf")
        if rtf is None and item.duration_s and res.latency_s:
            rtf = res.latency_s / item.duration_s
        rec = EvalRecord(
            run_id=self.run_id,
            model_id=model.id,
            audio_id=item.id,
            text=res.text,
            ref=ref,
            metrics=self._eval(res, item),
            latency_s=res.latency_s,
            rtf=rtf,
            meta=res.meta,
            error=res.error,
            created_at=datetime.now(timezone.utc).isoformat(),
        )
        row = asdict(rec)
        row["key"] = key
        row["model_kind"] = model.kind
        row["domain"] = item.domain
        api_cost = res.meta.get("api_cost_usd")
        if api_cost is not None:
            row["cost_usd"] = float(api_cost)
        elif model.price_per_minute and item.duration_s:
            row["cost_usd"] = model.price_per_minute * item.duration_s / 60
        return row

    def run(self) -> dict[str, int]:
        self.out_path.parent.mkdir(parents=True, exist_ok=True)
        done = _done_keys(self.out_path)
        stats = {"ran": 0, "skipped": 0, "failed": 0}
        for model in self.models:
            adapter = build_adapter(model)
            for item in self.items:
                if not Path(item.path).exists():
                    stats["failed"] += 1
                    continue
                key = cache_key(model, item, _sha256(item.path))
                if key in done:
                    stats["skipped"] += 1
                    continue
                res: TranscriptionResult | None = None
                for attempt in range(self.retries + 1):
                    try:
                        res = adapter.transcribe(item, model)
                        break
                    except Exception as exc:  # noqa: BLE001 - recorded, not swallowed
                        res = TranscriptionResult(
                            text="", latency_s=0.0, model_id=model.id,
                            audio_id=item.id, error=f"{type(exc).__name__}: {exc}",
                        )
                        if attempt < self.retries:
                            time.sleep(self.backoff_s * (2 ** attempt))
                row = self._record(model, item, res, key)
                with self.out_path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(row, ensure_ascii=False) + "\n")
                if row["error"]:
                    stats["failed"] += 1
                else:
                    stats["ran"] += 1
                    done.add(key)
        return stats
