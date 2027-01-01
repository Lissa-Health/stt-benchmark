# Voice chat STT options (LIS-1138) — from existing gold-set measurements

Date: 2027-01-01. Sources: `reports/results-tables.md` + `reports/benchmark-report.md`
(measurements 2026-12-20/21), `dataset/voice_chat/critical_tokens.yaml` (Stage 0,
LIS-1137). No new model runs were performed for this task (owner decision: reuse
existing measurements; cloud benchmark budget ≤ $5 total, LIS-1142).

Measurement conditions (existing): local models on Azure `Standard_D4as_v5`
(4 vCPU, 16 GB RAM, CPU fp32), n=29 conference segments / 58.25 min audio
(1.5–3 min segments); cloud APIs n=10 segments / 19.69 min — direct
local-vs-cloud comparison is therefore only indicative.

## Existing production paths — latency breakdown

| Path | Shape | Latency contributors (measured where available) |
|---|---|---|
| One-shot `smartInput.transcribeAudio` → clinical-engine `POST /smart-input/transcribe-audio` | whole blob, single request; body cap 25 MiB, timeout 120 s, max 2 concurrent (`SmartInputController.php:50-55`) | upload + STT processing ≈ RTF × duration (RTF measured per model below) + network. No polling, no partials, no endpointing — result only after full upload+processing |
| Ambient-scribe chunked | segmented recorder → `submitChunk` per chunk → poll `getSessionStatus` → finalize | first partial waits for the first full chunk (dictaphone profile 60 s, `useAudioRecorderCore.ts`) + per-chunk STT (≈RTF × 60 s) + poll-loop granularity (latencies recorded by `useIncrementalTranscription` poll tracking) + finalize. Client-side 30 s chunking experiment worsened WER 0.110→0.135 and critical recall −12.6 pp — keep service-internal chunking (`results-tables.md:86`) |

For a push-to-talk pilot (≤15 s turns) the dictaphone 60 s chunk profile is
wrong; LIS-1144 added a separate voice-chat profile (5 s chunks). One-shot
remains the simplest pilot shape: full utterance → transcript → chat.

## Candidates on the Stage 0 gold corpus (existing measurements)

| Model | n | WER | Critical R/P | Neg. miss/extra | RTF | Latency p50 (seg ~2 min) | RAM | License |
|---|---:|---:|---|---:|---:|---:|---:|---|
| gigaam_v4_rnnt | 29 | 0.082 | 0.847 / 1.000 | 0.103 / 0.034 | 0.121 | 13.11 s | 3.0 GB | MIT |
| gigaam_v4_ctc | 29 | 0.085 | 0.840 / 1.010 | 0.172 / 0.103 | 0.119 | 12.64 s | 3.1 GB | MIT |
| gigaam_multilingual_v2_rnnt | 29 | 0.073 | 0.847 / ~1.0 | 0.069 / 0.069 | 0.419 | 44.30 s | 6.7 GB | MIT |
| gigaam_v3_e2e_rnnt | 29 | 0.110 | 0.722 / 0.877 | 0.276 / 0.172 | 0.097 | 10.60 s | 2.0 GB | MIT |
| whisper_turbo | 29 | 0.148 | 0.861 / 0.889 | 0.276 / 0.172 | 0.637 | 74.27 s | 2.1 GB | MIT (weights per upstream) |
| whisper_podlodka | 29 | 0.127 | 0.608 / 0.686 | 0.414 / 0.207 | 0.503 | 61.35 s | 1.7 GB | MIT |
| parakeet_v3 | 29 | 0.203 | 0.613 / 0.684 | 0.552 / 0.379 | 0.128 | 14.56 s | 3.6 GB | CC-BY-4.0 |
| t_one | 29 | 0.245 | 0.000 / 0.000 | 0.448 / 0.793 | 0.081 | 8.70 s | 5.4 GB | Apache-2.0 |
| vosk_small | 29 | 0.381 | 0.000 / 0.000 | 0.897 / 1.207 | 0.063 | 6.94 s | 0.5 GB | see upstream recipes |
| microsoft_mai_transcribe_2_5 (cloud) | 10 | 0.086 | 0.750 / 0.808 | 0.300 / 0.200 | 0.035 | 3.86 s | — | cloud, PHI-excluded (LIS-1142) |
| deepgram_nova3 (cloud) | 10 | 0.096 | 0.506 / 0.625 | 0.100 / 0.100 | 0.023 | 2.65 s | — | cloud, PHI-excluded |
| openai_gpt4o_transcribe (cloud) | 10 | 0.108 | 1.000 / 1.052 | 0.200 / 0.100 | 0.053 | 6.26 s | — | cloud, PHI-excluded |

Derived short-utterance STT latency (RTF × duration, **derived, not measured**
on short utterances): a 10 s push-to-talk turn takes ≈1.2 s on
`gigaam_v4_rnnt`, ≈0.8 s on `gigaam_v3_e2e_rnnt`, ≈4.2 s on
`gigaam_multilingual_v2_rnnt`, ≈6.4 s on `whisper_turbo` (CPU host class
D4as_v5; re-measure on target host in pilot).

## Critical-entity findings (Stage 0 hard gate)

- **No local model reaches critical recall 1.0** on the gold corpus
  (best local: whisper_turbo 0.861 by recall but RTF 0.637 too slow for
  interactive CPU; gigaam_v4_rnnt 0.847 with precision 1.000).
- Negation errors persist everywhere (best: multilingual_v2 0.069 missed per
  segment on average). Word-form numbers and formatting (Deepgram plain mode
  critical recall 0.000 without smart_format) show ITN/number formatting is
  a first-order risk, addressed in the voice_chat fixture expectations
  (`critical_tokens.yaml`, incl. extractor limits).
- Consequence for the pilot: authoritative text + confirmation is mandatory;
  low-confidence or critical-token ambiguity must fall back to text
  clarification and never silently act on a guessed dose/drug (LIS-1143).

## Streaming vs one-shot

- Measured: all local candidates are one-shot batch via `stt-service`
  HTTP (`POST /transcribe`); Yandex streaming mode returned text identical to
  batch (same model) in existing experiments; ElevenLabs `scribe-v3-live`
  was not available via OpenRouter (HTTP 400, vendor-side fact 2026-12).
- **Not measured:** partial-transcript latency and endpointing for any
  streaming candidate (Deepgram streaming, Azure realtime, Vosk streaming
  mode) — vendor claims remain `unverified`. For push-to-talk, endpointing
  is user-controlled (button), so one-shot is sufficient for the pilot;
  streaming partials only matter for hands-free dialogue (post-pilot scope).

## PHI / license summary (feeds LIS-1142)

- Self-hosted GigaAM/Whisper: MIT (per existing report); data stays in our
  infra — PHI flow PASS under LIS-1142 consent/retention design.
- Parakeet v3 CC-BY-4.0 and T-One Apache-2.0: usable but quality/critical
  metrics exclude them from the pilot shortlist anyway.
- All cloud candidates: EXCLUDED for PHI audio until written DPA/BAA/ZDR
  confirmation (LIS-1142); usable only on synthetic/deidentified corpora
  within the $5 total budget.

## Recommendation (input to LIS-667 primary/fallback decision)

- **Pilot primary candidate: `gigaam_v4_rnnt`** — best local balance for
  interactive CPU use (critical R/P 0.847/1.000, negation miss 0.103,
  RTF 0.121, 3.0 GB RAM, MIT, cold load 5.4 s warm-service).
- **Fallback candidate: `gigaam_v4_ctc`** (similar profile, serialization
  diversity) or multilanguage v2 for offline/batch quality where its
  RTF 0.419 / 6.7 GB fits.
- Optional LLM post-correction: measured WER gain on v3 (0.110→0.094, no new
  critical tokens) at +67% latency — evaluate on v4 only if pilot WER needs it.
- Final primary/fallback selection remains with LIS-667 (already In Progress
  in the grant project); this task supplies the voice-chat-specific view.

## Pilot-blocking gaps

1. `voice_chat/` audio not recorded yet — WER/critical metrics on short
   push-to-talk utterances (incl. chunk-boundary dose split) are unmeasured;
   only fixture expectations exist (`critical_tokens.yaml`).
2. Streaming partials / endpointing p50/p95 unmeasured for every candidate.
3. Negation-miss > 0 for all candidates — mitigation is product-side
   (authoritative text, clarification fallback), not model choice alone.
4. No confidence-score behaviour data per candidate in existing tables.
5. Noisy-environment and dialogue data pending (wave 2, LIS-850).
6. Latency figures are from D4as_v5 (4 vCPU); target host class must be
   recorded and re-measured in the pilot (LIS-1143).
