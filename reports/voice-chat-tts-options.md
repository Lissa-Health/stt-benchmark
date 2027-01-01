# Voice chat TTS options (LIS-1139) — Silero measured, cloud from public sources

Date: 2027-01-01. Fixtures: `dataset/voice_chat/tts_texts.yaml` (9 phrases,
Stage 0, LIS-1137). Measurement tool: `tools/measure-silero-tts.py`
(local branch only, not pushed).

## Silero named model+voice measured on a CPU host class

- Model+voice: `v5_ru` / `kseniya` (snakers4/silero-models, torch.hub),
  48 kHz, torch 2.16.0+cpu, `torch.set_num_threads(4)`.
- Host: AMD Ryzen 7 5825U (AVX2 present), 16 threads available, 15 GB RAM.
  **Not** the D4as_v5 VM class used for the STT gold measurements (LIS-1138) —
  numbers below are for this host class and must be re-measured on the pilot
  target host.
- Model file size: `v5_ru.pt` 145,382,211 bytes (~139 MB). Load (hub cache
  warm): 1.68 s; RSS after load 499 MB, peak during synthesis 721 MB.
- Warm synthesis (3 repeats/phrase, first repeat saved to WAV, n=27 runs):
  latency p50 0.125 s / p95 0.158 s across phrases (audio 1.74–3.73 s),
  RTF p50 0.043 / p95 0.048. Per-phrase RTF is flat 0.042–0.048.
- RTF wording corrected: RTF 0.043 means synthesis runs ≈23× faster than
  realtime (1/0.043). Earlier draft ranges "RTF 0.1–0.5" equal 2–10×
  realtime, not "tens to ~100×".
- Scope of the number: offline whole-phrase synthesis (`apply_tts` returns
  the full phrase). TTFA in the streaming sense (first audio chunk while
  generating) is therefore **not** this number; for short pilot phrases
  (≤4 s audio) whole-phrase latency ≈ TTFA + phrase duration is dominated
  by playback, and synthesis adds only ~0.1 s.
- Concurrency: **not measured** (single-process sequential runs; 4 torch
  threads already saturate the budget). Concurrent streams on the same
  host class will contend for CPU; measure in the pilot (LIS-1143).

## License verdicts (exact model/voice terms, checked 2027-01-01)

| Candidate | Exact terms | Commercial use |
|---|---|---|
| Silero `v5_ru` / `kseniya` (measured) | Main repo license, CC BY-NC 4.0 (`LICENSE` in snakers4/silero-models; README: "All of the below models are published under `MIT`" refers to the CIS-base table, while the Licence section states all models are CC-NC-BY except base cis-tts) | **No** — non-commercial only; commercial path requires a separate written license from Silero (open gate, LIS-1142) |
| Silero `v5_cis_base` / `v5_cis_base_nostress` | MIT (`LICENSE_CIS`, Copyright Silero Team) | **Yes**, but text must carry per-word stress marks (`v5_cis_base`) or Slavic-only stress (`_nostress`); not measured here |
| Silero VAD (already used client-side) | MIT (separate artifact) | Unrelated to TTS model terms; VAD license implies nothing for TTS |
| Piper (self-hosted alt) | Code MIT; each voice carries its own license (per-voice check required) | Conditional, per voice |
| Kokoro (self-hosted alt) | Apache-2.0 claimed for Kokoro-82M weights; RU support in newer checkpoints — **unverified** in this task | Conditional, verify checkpoint |
| XTTS v2 (Coqui) | Weights under Coqui Public Model License (non-commercial) | **No** for commercial pilot |
| F5-TTS / Qwen3-TTS / Chatterbox / CosyVoice class | Mixed code/weights terms; RU quality and exact weight license **unverified** in this task | Not assessed |

## Cloud TTS compared from public sources (not measured: no API keys in env)

Checked 2027-01-01: no ElevenLabs/Cartesia/Deepgram/Azure/OpenAI/Google TTS
keys in the environment; cloud PHI audio is excluded for the pilot anyway
(LIS-1142), budget for synthetic-corpus checks ≤ $5 total.

| Vendor/model | RU voices | First-audio latency (source, date, conditions) | Cost |
|---|---|---|---|
| ElevenLabs Flash v2.5 | Yes (multilingual model incl. `ru`) | Vendor: median ~100 ms first audio excl. app/network (docs, Dec 2026). Independent Fineguide RU benchmark 2026-12-30: first-audio p50 136 ms, total p50 222 ms, round-trip WER vs Deepgram Nova-3 0.0% that day (n=1), 1.8% over 20 days | $0.04 / 1K chars ≈ $2.40 per hour of speech (pricing page, Dec 2026) |
| Cartesia Sonic 3.6 | Yes (`ru` in 44-language list) | Vendor: first audio <90 ms measured at model (Dec 2026). Independent Coval benchmark (30 days to 2027-01-01): TTFA p50 297 ms incl. network from their client, WER 1.3% | ~1 credit/char; ≈ $0.028–0.0375 per minute depending on plan (Dec 2026) |

Cost translation for planning: at an assumed pilot volume of 1,000 sessions
× 2 min spoken answers ≈ 33 audio-hours, cloud TTS would cost roughly
$60–80/month; self-hosted marginal cost is CPU time on an existing host
(measured RTF 0.043 ⇒ ≈2.6 CPU-min per audio-hour at 4 threads, before
host overhead). These are planning estimates, not quotes.

## Intelligibility check (ASR round-trip) — hard gate NOT passed on this chain

Method: Silero `v5_ru/kseniya` WAVs (9 phrases) transcribed by
faster-whisper `small` (int8, 4 threads, `language=ru`, beam 1) — a weaker
ASR than the pilot candidate `gigaam_v4_rnnt` (LIS-1138). The GigaAM
round-trip itself was attempted and blocked: `ai-sage/GigaAM-v4` remote
code fails under transformers 5.27.1 / torch 2.16.0+cpu
(`RuntimeError: Tensor on device cpu is not on the expected device meta!`)
on both `model.transcribe` and processor paths — recorded, not retried
further per retry cap.

Result (frozen in the task evidence pack): static fillers and the question
round-trip cleanly; **every numeric/dose phrase lost its critical tokens**
under whisper-small recognition (500 мг, 12 единиц, amlodipine 5 мг, 98 /
5,4, 158 and 120/80 all dropped or garbled; drug names approximated as
«медформинг», «метатриксад»). Attribution is ambiguous between Silero
digit/drug pronunciation and whisper-small's ceiling on clean synthetic
speech, so the 0-critical-error gate is **not proven** by this run — neither
passed nor cleanly failed for the TTS alone. Pilot-blocking: re-run the
round-trip with `gigaam_v4_rnnt` on a compatible transformers/torch stack
plus human listening, using the word-form fixtures in
`dataset/voice_chat/pronunciation_dictionary.yaml`.

## Streaming / interruption

- Sentence-chunk streaming from Silero: **not measured**. `apply_tts`
  synthesizes whole phrases; a streaming wrapper must chunk text into
  sentences and synthesize incrementally (feasible: ~0.1 s per short
  sentence at measured RTF, but unproven).
- Cancellation on interrupt (barge-in): frontend playback queue with
  stop/cancel exists (LIS-1144); TTS-side generation cancellation was not
  exercised in this task. **Not measured + why:** no TTS service boundary
  exists yet (LIS-1141 decides it).

## Static/pre-synthesized phrases

Cache key for greetings/fillers: `sha256(text + "|" + voice + "|" +
model_version + "|" + sample_rate + "|" + dictionary_version)`. Static
fillers must never promise a completed action (Stage 0 fixture constraint);
invalidation = bump model/dictionary version in the key.

## Recommendation and pilot-blocking gaps

1. **License blocks the measured model**: `v5_ru` is CC BY-NC 4.0 — not
   usable commercially without Silero's written commercial terms. Options:
   (a) obtain commercial license, (b) switch to MIT `v5_cis_base*` with a
   stress-marking text pipeline, (c) another self-hosted voice after
   per-voice license check, (d) cloud TTS on synthetic/deidentified text
   only (PHI gate LIS-1142) — product decision for LIS-1141/LIS-1143.
2. **Critical-token pronunciation unproven**: whisper-small round-trip
   dropped all doses/numbers; dictionary word-forms + GigaAM round-trip +
   human listening required before any spoken dose/drug in the pilot.
3. Streaming sentence-chunking and generation cancellation unmeasured.
4. Concurrency on target host class unmeasured; this host (Ryzen 5825U,
   4 threads) is not the D4as_v5 class — re-measure in the pilot.
5. Cloud comparison is from public vendor/independent sources only
   (labelled above with source/date/conditions); no keys, no spend.

## Addendum 2027-01-01 (owner follow-up): cis_base measured + Azure Speech round-trip

Owner chose the MIT `cis_base` path with a stress pipeline, and Azure
Speech was provisioned for measurement (`healthfort-speech`,
swedencentral, S0; TTS `ru-RU-SvetlanaNeural`, STT ru-RU via SDK).

- **Silero `v5_cis_base_nostress` / `ru_ekaterina` measured** on the same
  host/threads with stress-marked texts
  (`dataset/voice_chat/tts_texts_stressed.yaml`, '+' before stressed
  vowel): synth latency p50 0.065 s / p95 0.081 s (n=27), RTF p50 0.021 —
  ~2× faster than `v5_ru`, RSS peak 494 MB, model 87 MB. MIT terms apply
  (LICENSE_CIS). Production stress marking needs an automated stress
  dictionary; the stressed fixture + `pronunciation_dictionary.yaml` are
  the seed artefact.
- **Azure STT round-trip (decisive attribution):** Azure Speech STT
  transcribed the Azure-TTS WAVs with numbers intact (500 мг, 12 единиц,
  98, 5,4, 158, 120 на 80 all recognized) but dropped the same numbers
  from **both** Silero WAV sets (`v5_ru` and `cis_base`: «2 раза» instead
  of 500 мг, bare units without values). Conclusion: the number loss is a
  Silero digit-normalization/pronunciation property, not an ASR ceiling —
  the whisper-small result is corroborated by a stronger independent ASR.
  Latin `amlodipine` was garbled by every chain (Azure TTS included:
  «Принимая много им 5 мг»); transliteration/SSML phoneme entries in the
  pronunciation dictionary are mandatory for drug names in any engine.
- **Azure TTS latency (own measurement):** whole-phrase synth median
  0.62 s / max 0.80 s — statistic is median/max over 9 per-phrase medians
  (9 phrases × 3 reps, swedencentral), not pooled over 27 timings.
  Slower than local
  Silero (~0.07–0.13 s) but numbers/doses survive round-trip.
- **Updated recommendation:** pilot spoken answers should use Azure
  Speech TTS (numbers verified) or cis_base only after its digit
  normalization is fixed/verified with word-form doses
  (`pronunciation_dictionary.yaml` rules) and re-measured by Azure STT.
  The 0-critical-error gate remains **not passed for Silero** in either
  variant; for Azure TTS it passes on numbers, with drug-name
  transliteration as the remaining required artefact.
