"""Aggregate benchmark JSONL into a Markdown table."""
from __future__ import annotations

import json
import statistics
from collections import defaultdict
from pathlib import Path

_METRICS = ("wer", "cer", "term_recall", "critical_recall", "critical_precision", "negation_missing", "negation_extra")

_TOP_LEVEL = ("rtf", "latency_s")


def _mean(values: list[float]) -> float | None:
    return statistics.fmean(values) if values else None


def _values(rows: list[dict], key: str) -> list[float]:
    if key in _TOP_LEVEL:
        return [r[key] for r in rows if r.get(key) is not None]
    return [r["metrics"][key] for r in rows if r.get("metrics", {}).get(key) is not None]


def _meta_values(rows: list[dict], key: str) -> list[float]:
    return [r["meta"][key] for r in rows if r.get("meta", {}).get(key) is not None]


def _fmt(v: float | None, digits: int = 3) -> str:
    return "—" if v is None else f"{v:.{digits}f}"


def _percentile(values: list[float], pct: float) -> float | None:
    """Nearest-rank percentile; used for the Stage 0 latency p95 gate."""
    if not values:
        return None
    ordered = sorted(values)
    rank = max(1, -(-int(pct * len(ordered)) // 100))
    return ordered[min(rank, len(ordered)) - 1]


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
    header = (
        "| model | n | WER | CER | term recall | critical recall | critical precision | "
        "neg missing | neg extra | RTF | latency p50, s | latency p95, s | peak RAM, MB | CPU avg, % | load s | cost, USD |"
    )
    lines = [header, "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    for model, model_rows in sorted(by_model.items()):
        metrics = {m: _mean(_values(model_rows, m)) for m in _METRICS}
        latencies = _values(model_rows, "latency_s")
        rtf = _mean(_values(model_rows, "rtf"))
        peak = max(_meta_values(model_rows, "peak_mb") or [0]) or None
        cpu = _mean(_meta_values(model_rows, "cpu_percent"))
        load = max(_meta_values(model_rows, "load_time_s") or [0]) or None
        cost = sum(r.get("cost_usd") or 0 for r in model_rows)
        lines.append(
            f"| {model} | {len(model_rows)} | {_fmt(metrics['wer'])} | {_fmt(metrics['cer'])} | "
            f"{_fmt(metrics['term_recall'])} | {_fmt(metrics['critical_recall'])} | "
            f"{_fmt(metrics['critical_precision'])} | {_fmt(metrics['negation_missing'])} | "
            f"{_fmt(metrics['negation_extra'])} | {_fmt(rtf)} | "
            f"{_fmt(statistics.median(latencies) if latencies else None, 2)} | "
            f"{_fmt(_percentile(latencies, 95), 2)} | {_fmt(peak, 0)} | "
            f"{_fmt(cpu, 1)} | {_fmt(load, 1)} | {cost:.4f} |"
        )
    failed = [r for r in rows if r.get("error")]
    if failed:
        lines += ["", f"Failed rows: {len(failed)}", ""]
        for r in failed[:20]:
            lines.append(f"- {r['model_id']} / {r['audio_id']}: {r['error']}")
    return "\n".join(lines) + "\n"
