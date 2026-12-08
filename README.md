# STT Benchmark

[![tests](https://github.com/Lissa-Health/stt-benchmark/actions/workflows/tests.yml/badge.svg)](https://github.com/Lissa-Health/stt-benchmark/actions/workflows/tests.yml)

Reproducible benchmark harness for speech-to-text on Russian medical speech.
One procedure, one output format and one metric set for self-hosted models and
API-only providers.

Built for the stage-1 speech-recognition work of a FASIE-funded R&D project
(see [Funding and support](#funding-and-support)).

## What it measures

| Metric | Why it matters |
|---|---|
| WER / CER | overall accuracy after conservative Russian normalization |
| `critical_recall` / `critical_precision` | numbers with units, dosages, percentages — values a clinician cannot lose |
| `term_recall` | medical glossary terms present in the reference must survive |
| `negation_missing` / `negation_extra` | "не повышена" must not become "повышена" |
| latency, RTF, RAM | feasibility on CPU; RAM/load time come from the local service |
| cost | `price_per_minute × duration` for API models |

The raw transcript is always stored next to the metrics, never replaced by them.

## Architecture

```
dataset/manifest.yaml ──► Runner ──► adapter (local HTTP | API | mock)
                             │                │
config/models.yaml ──────────┘                ▼
                                     TranscriptionResult
                                             │
                     ┌───────────────────────┼─────────────────────────┐
                     ▼                       ▼                         ▼
                 WER / CER          medical metrics          latency / RTF / RAM
                     └───────────────────────┼─────────────────────────┘
                                             ▼
                                    results/run.jsonl
                                             │
                                             ▼
                                    results/report.md
```

- **One adapter contract.** Every model returns the same `TranscriptionResult`.
- **Local models** are called over the `stt-service` HTTP API (`POST /transcribe`);
  the service owns weights and memory, the harness only measures.
- **API-only models** are thin REST adapters (Deepgram, Azure Speech, OpenAI,
  Yandex SpeechKit). They are enabled only when the provider key is present in
  the environment; keys never live in configs or results.
- **Resumable.** Rows are keyed by model config + audio hash + reference; a re-run
  skips completed rows and retries only failures.
- **PHI gate.** Manifest entries whose `consent` is not
  `deidentified|synthetic|partner` are rejected before any request is made.

## Install and run

```bash
python3 -m pip install -r requirements.txt   # pyyaml, requests

python3 -m bench.cli list-models             # shows configured / not-configured
python3 -m bench.cli validate-dataset
python3 -m bench.cli run --model mock --out results/mock.jsonl
python3 -m bench.cli report --input results/mock.jsonl
python3 -m unittest discover -s tests        # 14 tests, no network, no keys
```

`list-models` marks API models `not-configured` until their key is exported.

## Adding a model

1. Add an entry to `config/models.yaml`:

```yaml
- id: my_model
  kind: local_http            # local_http | api | mock
  endpoint: ${STT_SERVICE_URL:-http://127.0.0.1:9090}
  model: my_model_name
  language: ru
```

For a new provider, implement `Adapter.transcribe` in `bench/adapters/` and
register it in `registry.py` (or `api.py` for a REST provider).

## Dataset

`dataset/manifest.yaml` describes audio and references:

```yaml
audio_root: audio
items:
  - id: ultrasound-001
    file: ultrasound-001.m4a
    ref: refs/ultrasound-001.txt   # optional, but required for WER
    domain: ultrasound
    consent: deidentified
    duration_s: 140.14
```

Audio is never committed. Use deidentified recordings with consent; the harness
enforces the consent gate. Annotation protocol and inter-annotator agreement are
part of the surrounding research process, not of this repository.

## Output

`results/run.jsonl` — one row per model × audio with text, reference, metrics,
latency, RTF, metadata, error (if any) and cost. `bench.cli report` aggregates it
into a Markdown table.

## Funding and support

<img src="assets/fasie-logo.svg" alt="Фонд содействия инновациям" width="220">

The work was supported by the Foundation for Assistance to Small Innovative
Enterprises (FASIE, Фонд содействия инновациям) under the «Старт-ИИ-1» programme.
The FASIE logo is a trademark of the Foundation, used in accordance with the grant
agreement, and is not covered by the repository license.

## License

Code is licensed under the [Apache License 2.0](LICENSE). Documentation and data
formats are licensed under CC BY 4.0 unless stated otherwise. See [NOTICE](NOTICE).
