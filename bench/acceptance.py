"""Stage 0 acceptance checker: runner JSONL rows vs config/voice_acceptance.yaml.

Hard gates are evaluated per model over successful rows only:
critical recall/precision must be 1.0 where defined, negation mismatches
must be 0, and mean WER / RTF p95 / latency p50+p95 must stay within the
thresholds. Rows whose reference carries no critical tokens report
critical_recall=None and are skipped for that metric (not counted as pass
evidence for the hard gate).
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
from pathlib import Path
from typing import Any


def percentile(values: list[float], pct: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    rank = max(1, math.ceil(pct / 100 * len(ordered)))
    return ordered[rank - 1]


def _rows_by_model(rows: list[dict]) -> dict[str, list[dict]]:
    by_model: dict[str, list[dict]] = {}
    for row in rows:
        if not row.get("error"):
            by_model.setdefault(row["model_id"], []).append(row)
    return by_model


def check_rows(rows: list[dict], thresholds: dict[str, Any]) -> dict[str, Any]:
    """Return {model: {"pass": bool, "violations": [...], "stats": {...}}}."""
    stt = thresholds.get("stt", {})
    result: dict[str, Any] = {}
    for model, model_rows in sorted(_rows_by_model(rows).items()):
        violations: list[str] = []
        wers = [r["metrics"]["wer"] for r in model_rows if r.get("metrics", {}).get("wer") is not None]
        crit_recall = [r["metrics"]["critical_recall"] for r in model_rows
                       if r.get("metrics", {}).get("critical_recall") is not None]
        crit_precision = [r["metrics"]["critical_precision"] for r in model_rows
                          if r.get("metrics", {}).get("critical_precision") is not None]
        neg_missing = sum(r["metrics"].get("negation_missing") or 0 for r in model_rows)
        neg_extra = sum(r["metrics"].get("negation_extra") or 0 for r in model_rows)
        rtfs = [r["rtf"] for r in model_rows if r.get("rtf") is not None]
        latencies = [r["latency_s"] for r in model_rows if r.get("latency_s") is not None]
        stats = {
            "n": len(model_rows),
            "wer_mean": statistics.fmean(wers) if wers else None,
            "critical_recall_min": min(crit_recall) if crit_recall else None,
            "critical_precision_min": min(crit_precision) if crit_precision else None,
            "negation_missing": neg_missing,
            "negation_extra": neg_extra,
            "rtf_p95": percentile(rtfs, 95),
            "latency_p50_s": percentile(latencies, 50),
            "latency_p95_s": percentile(latencies, 95),
        }
        if stats["wer_mean"] is not None and "max_wer_mean" in stt and stats["wer_mean"] > stt["max_wer_mean"]:
            violations.append(f"wer_mean {stats['wer_mean']:.3f} > {stt['max_wer_mean']}")
        if crit_recall and "critical_recall_min" in stt and stats["critical_recall_min"] < stt["critical_recall_min"]:
            violations.append(f"critical_recall_min {stats['critical_recall_min']} < {stt['critical_recall_min']} (hard gate)")
        if crit_precision and "critical_precision_min" in stt and stats["critical_precision_min"] < stt["critical_precision_min"]:
            violations.append(f"critical_precision_min {stats['critical_precision_min']} < {stt['critical_precision_min']} (hard gate)")
        if "negation_missing_max" in stt and neg_missing > stt["negation_missing_max"]:
            violations.append(f"negation_missing {neg_missing:g} > {stt['negation_missing_max']} (hard gate)")
        if "negation_extra_max" in stt and neg_extra > stt["negation_extra_max"]:
            violations.append(f"negation_extra {neg_extra:g} > {stt['negation_extra_max']} (hard gate)")
        if stats["rtf_p95"] is not None and "rtf_p95_max" in stt and stats["rtf_p95"] > stt["rtf_p95_max"]:
            violations.append(f"rtf_p95 {stats['rtf_p95']:.3f} > {stt['rtf_p95_max']}")
        if stats["latency_p50_s"] is not None and "latency_p50_s_max" in stt and stats["latency_p50_s"] > stt["latency_p50_s_max"]:
            violations.append(f"latency_p50_s {stats['latency_p50_s']:.2f} > {stt['latency_p50_s_max']}")
        if stats["latency_p95_s"] is not None and "latency_p95_s_max" in stt and stats["latency_p95_s"] > stt["latency_p95_s_max"]:
            violations.append(f"latency_p95_s {stats['latency_p95_s']:.2f} > {stt['latency_p95_s_max']}")
        result[model] = {"pass": not violations, "violations": violations, "stats": stats}
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="voice-acceptance")
    parser.add_argument("--input", required=True, help="runner JSONL results file")
    parser.add_argument("--thresholds", default="config/voice_acceptance.yaml")
    args = parser.parse_args(argv)

    import yaml

    thresholds = yaml.safe_load(Path(args.thresholds).read_text(encoding="utf-8")) or {}
    rows = [json.loads(line) for line in Path(args.input).read_text(encoding="utf-8").splitlines() if line.strip()]
    result = check_rows(rows, thresholds)
    failed = 0
    for model, verdict in result.items():
        status = "PASS" if verdict["pass"] else "FAIL"
        failed += 0 if verdict["pass"] else 1
        print(f"{model}: {status} n={verdict['stats']['n']}")
        for violation in verdict["violations"]:
            print(f"  - {violation}")
    if not result:
        print("no successful rows in input")
        return 1
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
