# Voice chat Stage 0 — snapshot, glossary, corpus, acceptance thresholds

Task: LIS-1137 (project `voice-medical-assistant`, parent LIS-1136).
Date: 2027-01-01. Owner decisions recorded 2027-01-01: pilot RU-only,
push-to-talk only, CPU-only (no GPU), STT measured with this repository,
no voice write-actions in the pilot (text confirmation only).

## Repo-context snapshot (verified 2027-01-01)

| Repo | HEAD | Fact |
|---|---|---|
| stt-benchmark | `6b7001e` | This harness: resumable JSONL runner (`bench/runner.py`), medical metrics (`bench/metrics/medical.py`), gold set 29 segments / 58.24 min (`dataset/medical_gold/`), candidates in `config/models.yaml` |
| backend | `077d468c0` | Chunked ambient-scribe transcription (init/submit/poll/finalize) |
| frontend | `8fd25118` | Silero VAD client-side optional (`frontend/src/widgets/audio-recorder/composables/useVoiceActivityDetection.ts`); segmented recording (`useAudioRecorder.ts`) |
| services | `81632ad` | One-shot STT: `smartInput.transcribeAudio` → clinical-engine `POST /smart-input/transcribe-audio` (`services/clinical-engine/src/Workers/SmartInputJobHandler.php:456`) |
| host | — | AMD Ryzen 7 5825U, 16 threads, 15 GB RAM, Python 3.12.3 (dev host; production host class must be recorded in LIS-1138 runs) |

Chat streaming/cancellation: no `ReadableStream`/`EventSource`/
`text/event-stream` found under `frontend/src/chat` on 2027-01-01 — treat
streaming capability as **unconfirmed**; LIS-1140 first measures the current
text chat baseline (context/tools/reasoning/first-token/first-sentence
breakdown) before any model blame. Silero TTS is not integrated (no server
TTS in repo, per LIS-1136 verification).

## Reuse map (what existed → what Stage 0 added)

Existing harness already covers STT measurement end-to-end: dataset
manifest + PHI consent gate (`deidentified|synthetic|partner` only),
local/cloud adapters, WER/CER, `critical_recall/precision`,
`negation_missing/extra`, `term_recall`, latency, RTF, RAM, cost.
Stage 0 adds, without forking that machinery:

- `dataset/voice_chat/` — 18 synthetic RU push-to-talk utterances
  (doses, labs, vitals, negations, Latin drug names, word-numbers,
  red-flag, chunk-boundary adversarial) with committed `refs/*.txt`;
  audio is recorded locally into gitignored `audio/voice_chat/`
  (recording protocol below). `prompts.yaml` (LIS-1140) and
  `tts_texts.yaml` (LIS-1139) fixtures reuse the same sentences.
- `bench/report.py` — latency **p95** column next to p50 (nearest-rank).
- `bench/acceptance.py` + `config/voice_acceptance.yaml` — machine
  checker of runner JSONL against the thresholds below.
- This report as the glossary/unverified-register/threshold record.

## Metrics glossary

- **TTFT** — time to first token (any token, incl. silent reasoning tokens).
- **Time-to-first-answer-token** — first user-visible answer token.
- **Time-to-first-sentence** — first complete sentence ready for TTS.
- **TTS TTFA** — synthesis start → first *playable* audio chunk (warm process).
- **End-to-end** — push-to-talk release → first audible audio at the client.
- **RTF** — latency_s / audio_duration_s. RTF 0.1–0.5 means 2–10× realtime,
  **not** "tens to ~100× realtime" — that LIS-1136 wording is corrected here.
- **WER/CER**, **critical recall/precision** (dose/number tokens),
  **negation_missing/extra** — as implemented in `bench/metrics/medical.py`.
- **Endpointing** — deciding the user finished speaking (push-to-talk makes
  this explicit in the pilot instead of VAD-based turn detection).

## Unverified figures register (vendor-claim, do not use for decisions)

| Figure | Status |
|---|---|
| Silero TTS "tens to ~100× realtime" / RTF 0.1–0.5 | Contradictory + unsourced in LIS-1136; re-measure named model+voice in LIS-1139 |
| Cloud TTS first-audio ~75–100 ms claims (Cartesia/ElevenLabs/Deepgram classes) | Vendor-claimed, network excluded; measure from our region in LIS-1139 |
| Fast-LLM TTFT headlines (~0.2 s class) | Short-prompt vendor numbers; measure TTFT + first-sentence on LIS-1140 prompts |
| Prices in `config/models.yaml` | Working config values (2027-01-01 snapshot), re-check at contract time in LIS-1142 |

## Acceptance thresholds (set before any new runs, 2027-01-01)

Enforced for STT by `bench/acceptance.py` against `config/voice_acceptance.yaml`
(threshold owner: project owner; revision only by owner decision):

| Metric | Method | N | Threshold |
|---|---|---|---|
| Critical dose/drug/number recall & precision | medical metrics on voice_chat + medical_gold | ≥18 utterances | **1.0 / 1.0 (hard gate, 0 errors)** |
| Negation missing / extra | medical metrics | same | **0 / 0 (hard gate)** |
| WER mean | runner report | same | ≤ 0.15 |
| STT RTF p95 (CPU host class) | runner JSONL | same | ≤ 0.5 |
| STT latency p50 / p95 per utterance | runner JSONL | same | ≤ 2.0 s / ≤ 5.0 s |
| TTS warm first-audio p95 | LIS-1139 harness (contract) | ≥30 syntheses | ≤ 0.5 s, RTF p95 ≤ 0.5 |
| TTS critical pronunciation errors | intelligibility method below | dose/drug set | **0 (hard gate)** |
| LLM time-to-first-sentence p95 | LIS-1140 harness (contract) | prompts.yaml × repeats | ≤ 2.0 s |
| End-to-end first audio p95 | pilot measurement | pilot turns | ≤ 3.5 s |

Mock-adapter smoke (2027-01-01, placeholder silent wavs, removed after):
18 items ran, acceptance PASS, raw rows in local `results/voice_chat_mock.jsonl`
(gitignored). This proves the harness path, **not** any model quality.

## TTS intelligibility method (for LIS-1139)

1. Human transcription: ≥2 listeners transcribe TTS output of the
   dose/drug/number texts blind (no source text shown); word intelligibility
   ≥95% and **0 critical dose/drug/number errors** required.
2. ASR round-trip: the best local STT from LIS-1138 re-recognizes the TTS
   audio; same 0-critical-error gate (secondary signal, not a substitute
   for human transcription).
3. Blind A/B preference between candidate voices is recorded but never
   overrides the critical-error gate — intelligibility over pleasantness.

## Source of STT measurements (owner clarification 2027-01-01)

STT quality/latency evidence is **taken from the already completed
measurements in this repository** (`reports/benchmark-report.md`,
`reports/results-tables.md`, gold set `dataset/medical_gold/` — e.g.
GigaAM-family WER/RTF/RAM on 29 segments). LIS-1138 must not re-run
benchmarks of already measured models. The `voice_chat/` fixtures
(18 short push-to-talk refs) exist only for utterance-shaped checks
that conference-length gold segments do not cover (short-utterance
endpoint latency, chunk-boundary dose split) and are used only if a
gap shows up; the Stage 0 smoke run used the deterministic mock
adapter, no model or paid API was measured. Cloud benchmark spend
ceiling across the project: $5 total (owner decision, see LIS-1142).

## Recording protocol for voice_chat audio (only if a gap is proven, LIS-1138)

RU speakers (≥3, mixed), quiet room, 16 kHz mono wav, one file per ref in
`audio/voice_chat/<id>.wav`, read naturally at push-to-talk pace; record
`duration_s` into the manifest afterwards. Synthetic texts only — no PHI,
no patient data, audio never committed.
