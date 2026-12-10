"""Unit tests for the STT benchmark harness (stdlib unittest)."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import yaml

from bench.metrics.medical import medical_metrics
from bench.metrics.normalize import normalize
from bench.metrics.wer import align, cer, wer
from bench.runner import Runner


class NormalizeTest(unittest.TestCase):
    def test_basic_rules(self) -> None:
        self.assertEqual(normalize("Ёлка, 12,5 мм!"), "елка 12.5 мм")
        self.assertEqual(normalize("«Да»  —  нет"), "да нет")


class WerTest(unittest.TestCase):
    def test_identical(self) -> None:
        self.assertEqual(wer("частота 158 уд/мин", "частота 158 уд/мин"), 0.0)

    def test_substitution(self) -> None:
        counts = align(["а", "б", "в"], ["а", "х", "в"])
        self.assertEqual((counts.substitutions, counts.deletions, counts.insertions), (1, 0, 0))
        self.assertAlmostEqual(counts.rate or 0, 1 / 3)

    def test_insertion(self) -> None:
        counts = align(["а", "б"], ["а", "лишнее", "б"])
        self.assertEqual((counts.substitutions, counts.deletions, counts.insertions), (0, 0, 1))

    def test_cer(self) -> None:
        self.assertGreater(cer("фетометрия", "фетомерия") or 0, 0)


class MedicalTest(unittest.TestCase):
    def test_critical_numbers_kept(self) -> None:
        m = medical_metrics("ЧСС 158 уд/мин, ПИ 1.2", "ЧСС 158 уд/мин, ПИ 1.2")
        self.assertEqual(m["critical_recall"], 1.0)

    def test_critical_number_lost(self) -> None:
        m = medical_metrics("ЧСС 158 уд/мин", "ЧСС уд/мин")
        self.assertEqual(m["critical_recall"], 0.0)

    def test_negation_flip(self) -> None:
        m = medical_metrics("не повышена", "повышена")
        self.assertGreater(m["negation_missing"] or 0, 0)

    def test_term_recall(self) -> None:
        glossary = [["фетометрия"], ["пуповина", "пуповины"]]
        m = medical_metrics("фетометрия и пуповина", "фетометрия", glossary)
        self.assertAlmostEqual(m["term_recall"] or 0, 0.5)


class DatasetConsentTest(unittest.TestCase):
    def test_public_consent_is_opt_in(self) -> None:
        from bench.config import load_dataset

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "audio").mkdir()
            (root / "audio" / "a.wav").write_bytes(b"fake-audio")
            manifest = {
                "audio_root": "audio",
                "items": [{"id": "a", "file": "a.wav", "domain": "test", "consent": "public"}],
            }
            (root / "manifest.yaml").write_text(yaml.safe_dump(manifest), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_dataset(root / "manifest.yaml")
            items = load_dataset(root / "manifest.yaml", allow_consent=("public",))
            self.assertEqual([i.id for i in items], ["a"])


class RunnerMockTest(unittest.TestCase):
    def test_run_and_resume(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "audio").mkdir()
            (root / "audio" / "a.wav").write_bytes(b"fake-audio")
            (root / "ref.txt").write_text("один два три", encoding="utf-8")
            manifest = {
                "audio_root": "audio",
                "items": [{"id": "a", "file": "a.wav", "ref": "ref.txt", "domain": "test", "consent": "synthetic"}],
            }
            (root / "manifest.yaml").write_text(yaml.safe_dump(manifest), encoding="utf-8")
            models = {
                "models": [
                    {"id": "mock", "kind": "mock", "model": "mock", "noise": 0.0},
                    {"id": "mock-noisy", "kind": "mock", "model": "mock", "noise": 0.5},
                ]
            }
            (root / "models.yaml").write_text(yaml.safe_dump(models), encoding="utf-8")
            out = root / "results" / "run.jsonl"

            from bench.config import load_dataset, load_models

            runner = Runner(load_models(root / "models.yaml"), load_dataset(root / "manifest.yaml"), out)
            stats = runner.run()
            self.assertEqual(stats["ran"], 2)
            rows = [json.loads(line) for line in out.read_text().splitlines()]
            clean = next(r for r in rows if r["model_id"] == "mock")
            self.assertEqual(clean["metrics"]["wer"], 0.0)

            stats2 = runner.run()
            self.assertEqual(stats2["ran"], 0)
            self.assertEqual(stats2["skipped"], 2)


if __name__ == "__main__":
    unittest.main()
