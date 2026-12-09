"""Aggregate benchmark JSONL into a Markdown table."""
from __future__ import annotations

import json
import statistics
from collections import defaultdict
from pathlib import Path

_METRICS = ("wer", "cer", "term_recall", "critical_recall")

_TOP_LEVEL = ("rtf", "latency_s")


def _mean(values: list[float]) -> float | None:
    return statistics.fmean(values) if values else None


def _values(rows: list[dict], key: str) -> list[float]:
    if key in _TOP_LEVEL:
        return [r[key] for r in rows if r.get(key) is not None]
    return [r["metrics"][key] for r in rows if r.get("metrics", {}).get(key) is not None]


def _fmt(v: float | None, digits: int = 3) -> str:
    return "—" if v is None else f"{v:.{digits}f}"


def build_report(jsonl_path: Path) -> str:
    rows = [json.loads(line) for line in jsonl_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    # A retried row can leave an earlier error in the JSONL: keep one row per
    # (model, audio, cache key), preferring a success over a failure.
    latest: dict[tuple, dict] = {}
    for row in rows:
        key = (row.get("model_id"), row.get("audio_id"), row.get("key"))
        prev = latest.get(key)
        if prev is None or (prev.get("error") and not row.get("error")):
            latest[key] = row
    rows = list(latest.values())
    by_model: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        if not row.get("error"):
            by_model[row["model_id"]].append(row)
    header = "| model | n | WER | CER | term recall | critical recall | RTF | latency p50, s | cost, USD |"
    lines = [header, "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for model, model_rows in sorted(by_model.items()):
        metrics = {m: _mean(_values(model_rows, m)) for m in _METRICS}
        latencies = _values(model_rows, "latency_s")
        rtf = _mean(_values(model_rows, "rtf"))
        cost = sum(r.get("cost_usd") or 0 for r in model_rows)
        lines.append(
            f"| {model} | {len(model_rows)} | {_fmt(metrics['wer'])} | {_fmt(metrics['cer'])} | "
            f"{_fmt(metrics['term_recall'])} | {_fmt(metrics['critical_recall'])} | {_fmt(rtf)} | "
            f"{_fmt(statistics.median(latencies) if latencies else None, 2)} | {cost:.4f} |"
        )
    failed = [r for r in rows if r.get("error")]
    if failed:
        lines += ["", f"Failed rows: {len(failed)}", ""]
        for r in failed[:20]:
            lines.append(f"- {r['model_id']} / {r['audio_id']}: {r['error']}")
    return "\n".join(lines) + "\n"
