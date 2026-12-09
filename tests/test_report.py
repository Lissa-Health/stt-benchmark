"""Report aggregation tests."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from bench.report import build_report


def _row(model: str, error: str | None, wer: float | None = 0.1) -> dict:
    return {
        "model_id": model,
        "audio_id": "a",
        "key": "same-key",
        "error": error,
        "latency_s": 1.0,
        "rtf": 0.1,
        "metrics": {"wer": wer, "cer": None, "term_recall": None, "critical_recall": None},
    }


class ReportTest(unittest.TestCase):
    def test_retry_success_replaces_earlier_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.jsonl"
            rows = [_row("m", "HTTPError: 400"), _row("m", None, 0.05)]
            path.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
            report = build_report(path)
        self.assertNotIn("Failed rows", report)
        self.assertIn("0.050", report)


if __name__ == "__main__":
    unittest.main()
