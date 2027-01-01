#!/usr/bin/env python3
"""Measure a named Silero TTS model+voice on a CPU host class (LIS-1139).

Loads the model via torch.hub (snakers4/silero-models), synthesizes every
text from dataset/voice_chat/tts_texts.yaml, and records per-phrase
synthesis latency, RTF and peak RSS. WAVs go to the gitignored audio/
tree; a JSON summary is printed/written next to them. Offline whole-
utterance synthesis only — streaming first-audio is NOT measured here
(apply_tts generates the full phrase before returning).
"""
from __future__ import annotations

import argparse
import json
import math
import resource
import statistics
import time
from pathlib import Path

import torch
import yaml


def percentile(values: list[float], pct: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    rank = max(1, math.ceil(pct / 100 * len(ordered)))
    return ordered[rank - 1]


def load_texts(path: Path) -> list[dict]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    items = []
    for category, texts in raw.items():
        for index, text in enumerate(texts or []):
            items.append({"category": category, "index": index, "text": text})
    return items


def main() -> int:
    parser = argparse.ArgumentParser(description="Silero TTS measurement (LIS-1139)")
    parser.add_argument("--model", default="v5_ru", help="model variant, e.g. v5_ru, v5_6_ru, cis_base")
    parser.add_argument("--speaker", default="kseniya")
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--texts", default="dataset/voice_chat/tts_texts.yaml")
    parser.add_argument("--out-dir", default="audio/voice_chat/tts")
    args = parser.parse_args()

    torch.set_num_threads(args.threads)
    texts = load_texts(Path(args.texts))
    out_dir = Path(args.out_dir) / f"silero_{args.model}_{args.speaker}"
    out_dir.mkdir(parents=True, exist_ok=True)

    rss_before_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    t0 = time.perf_counter()
    hub_result = torch.hub.load(
        repo_or_dir="snakers4/silero-models",
        model="silero_tts",
        language="ru",
        speaker=args.model,
        trust_repo=True,
    )
    model = hub_result[0]
    # silero-models hub returns (model, example_text); synthesis is a model method.
    apply_tts = model.apply_tts
    load_s = time.perf_counter() - t0
    model.to("cpu")
    sample_rate = int(getattr(model, "sample_rate", 48000))
    speakers = list(getattr(model, "speakers", []) or [])
    if args.speaker not in speakers:
        raise SystemExit(f"speaker {args.speaker!r} not in {speakers}")
    rss_loaded_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024

    # Warm-up pass excluded from timings (first-call JIT/model warm effects).
    apply_tts(text=texts[0]["text"], speaker=args.speaker, sample_rate=sample_rate)

    rows = []
    for item in texts:
        latencies = []
        audio_durations = []
        wav_name = f"{item['category']}-{item['index']:02d}.wav"
        for _repeat in range(args.repeats):
            start = time.perf_counter()
            audio = apply_tts(
                text=item["text"], speaker=args.speaker, sample_rate=sample_rate
            )
            elapsed = time.perf_counter() - start
            latencies.append(elapsed)
            audio_durations.append(len(audio) / sample_rate)
            if _repeat == 0:
                from scipy.io.wavfile import write as wav_write

                pcm16 = (audio.detach().cpu().numpy() * 32767).astype("int16")
                wav_write(str(out_dir / wav_name), sample_rate, pcm16)
        rows.append(
            {
                **item,
                "wav": wav_name,
                "latency_s_median": statistics.median(latencies),
                "latency_s_p95": percentile(latencies, 95),
                "audio_duration_s": audio_durations[0],
                "rtf_median": statistics.median(latencies) / audio_durations[0],
                "n": args.repeats,
            }
        )

    rss_peak_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    all_lat = [r["latency_s_median"] for r in rows]
    all_rtf = [r["rtf_median"] for r in rows]
    summary = {
        "model": args.model,
        "speaker": args.speaker,
        "speakers_available": speakers,
        "sample_rate": sample_rate,
        "threads": args.threads,
        "torch_version": torch.__version__,
        "load_s": load_s,
        "phrases": len(rows),
        "repeats": args.repeats,
        "synth_latency_s_p50": percentile(all_lat, 50),
        "synth_latency_s_p95": percentile(all_lat, 95),
        "rtf_p50": percentile(all_rtf, 50),
        "rtf_p95": percentile(all_rtf, 95),
        "rss_before_load_mb": rss_before_mb,
        "rss_after_load_mb": rss_loaded_mb,
        "rss_peak_mb": rss_peak_mb,
        "rows": rows,
    }
    (out_dir / "measurement.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    print(json.dumps({k: v for k, v in summary.items() if k != "rows"}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
