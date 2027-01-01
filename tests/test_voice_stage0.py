"""Stage 0 (LIS-1137) tests: latency p95 in report + acceptance checker."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from bench.acceptance import check_rows, percentile
from bench.report import build_report

THRESHOLDS = {
    "stt": {
        "max_wer_mean": 0.15,
        "critical_recall_min": 1.0,
        "critical_precision_min": 1.0,
        "negation_missing_max": 0,
        "negation_extra_max": 0,
        "rtf_p95_max": 0.5,
        "latency_p50_s_max": 2.0,
        "latency_p95_s_max": 5.0,
    }
}


def _row(model: str, audio: str, latency: float, **metrics) -> dict:
    base = {"wer": 0.05, "critical_recall": 1.0, "critical_precision": 1.0,
            "negation_missing": 0.0, "negation_extra": 0.0}
    base.update(metrics)
    return {"model_id": model, "audio_id": audio, "error": None,
            "latency_s": latency, "rtf": latency / 10, "metrics": base}


class PercentileTest(unittest.TestCase):
    def test_nearest_rank(self) -> None:
        self.assertEqual(percentile([1.0], 95), 1.0)
        self.assertEqual(percentile(list(range(1, 21)), 95), 19)
        self.assertIsNone(percentile([], 95))

    def test_report_has_p95_column(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.jsonl"
            rows = [_row("m", f"a{i}", float(i)) for i in range(1, 21)]
            path.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
            report = build_report(path)
        self.assertIn("latency p95, s", report)
        self.assertIn("19.00", report)


class AcceptanceTest(unittest.TestCase):
    def test_clean_rows_pass(self) -> None:
        result = check_rows([_row("m", "a", 1.0), _row("m", "b", 1.2)], THRESHOLDS)
        self.assertTrue(result["m"]["pass"])

    def test_critical_dose_loss_fails_hard_gate(self) -> None:
        result = check_rows([_row("m", "a", 1.0, critical_recall=0.0)], THRESHOLDS)
        self.assertFalse(result["m"]["pass"])
        self.assertTrue(any("hard gate" in v for v in result["m"]["violations"]))

    def test_negation_flip_fails_hard_gate(self) -> None:
        result = check_rows([_row("m", "a", 1.0, negation_missing=1.0)], THRESHOLDS)
        self.assertFalse(result["m"]["pass"])

    def test_error_rows_excluded(self) -> None:
        row = _row("m", "a", 1.0)
        row["error"] = "HTTPError: 500"
        self.assertEqual(check_rows([row], THRESHOLDS), {})


if __name__ == "__main__":
    unittest.main()
