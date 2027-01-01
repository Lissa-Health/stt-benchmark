# Voice pilot (LIS-1143) — implementation and measured evidence

Task: LIS-1143 (project `voice-medical-assistant`, parent LIS-1136).
Date: 2027-01-01. Pilot scope per LIS-1141 decision (option A + D1, minimal
slice) and the LIS-1142 PHI/cost gate: RU-only, push-to-talk only, CPU-only
host, synthetic/dev data only, voice write-actions forbidden — the transcript
always lands in the composer draft for text review and is never auto-sent.

## What was built

Backend (`backend`, lane commits `c3d3f63`, `4fc8e71`):

- New host-executed operations kind `voice.synthesizeSpeech` (prefix `tts`),
  following the `documentExport.export` pattern: admission validates one
  utterance (text 1–300 chars, locale resolved via `LocaleService`) and
  enqueues one `operations.execute` job; no new JSON-RPC method, no OpenRPC
  contracts rebuild.
- New internal port `VoiceChat\TextToSpeechPort` with Azure Speech REST
  adapter (`AzureTextToSpeechAdapter`, SSML, mp3 24 kHz, voices
  `ru-RU-SvetlanaNeural` / `en-US-AvaNeural`, region from
  `AZURE_SPEECH_REGION`, key from `AZURE_SPEECH_KEY`). Missing key or Azure
  credential rejection → terminal typed `TTS_UNAVAILABLE` (no user text or
  secrets in the error context); the frontend degrades to text-only.
  Hosted synthesis is default-deny: it runs only with the host opt-in
  `VOICE_TTS_PILOT_ENABLED`, enforced at admission and again at worker
  egress; the region is allowlist-validated and redirects are never
  followed with the subscription key (round-1 review fixes, `48a3904`).
- Execution branch in `OperationExecutionJobHandler`, registration in
  `OperationsModuleProvider` (extracted `registerVoiceChat()`).
- Unit tests: handler prepare/dispatch/result (7 tests) + adapter SSML
  escaping, credential mapping, locale voices, pilot gate, region allowlist
  and permanent-error mapping (8 tests). 17/17 pass after review fixes.

Frontend (`frontend`, lane commits `fa49575`, `dcab8da`, post-fix `c7cd0b06`):

- `src/app/services/api/voice.ts` — `api.voice.synthesizeSpeech` over the
  durable `operations.run` contract.
- `src/chat/utils/splitSentences.ts` — RU-safe sentence splitter: decimal
  commas/dots in doses stay inside their sentence, abbreviations/initials
  (`т. е.`, `г.`) do not split, trailing fragments are kept.
- `src/chat/composables/useChatVoice.ts` — push-to-talk capture via the
  LIS-1144 audio module (`createPushToTalkRecorder`) →
  `smartInput.transcribeAudio` → transcript callback appends to the session
  draft (never auto-send); sentence-level TTS playback queue for assistant
  answers; speak toggle default OFF (persisted preference); filler armed
  1200 ms after send, played once, cancelled when the answer arrives or on
  error; barge-in (new recording stops playback/filler); stop button.
- `ChatInput` voice buttons (mic / speak / stop) behind an optional `voice`
  prop, forwarded by `ChatController` and exported through `@/chat/public`
  (module facade). Only `MedicalAssistantView` passes `:voice`; dock and
  questionnaire surfaces are unchanged and text-only.
- i18n keys `chat.voice.*` in all 8 locales (sources + regenerated bundles);
  parity, strict coverage and bundle-freshness checks pass.
- Unit tests: splitter (9) + composable incl. filler guards, ordered
  playback and TTS/STT fallbacks (11). 20/20 pass after review fixes.

## Latency evidence — composed stage observations (NOT an end-to-end measurement)

The DoD requires a measured end-to-end p50/p95 (last user word → first
audio) against the Stage 0 thresholds (`config/voice_acceptance.yaml`: LLM
time-to-first-sentence p95 ≤ 2.0 s; end-to-end first-audio p95 ≤ 3.5 s; TTS
warm first-audio p95 ≤ 0.5 s). **That measurement was not run in this task,
and this section does not claim it.** The corresponding DoD checkbox stays
open. What exists is only the following stage-level observations, listed
without any threshold-pass conclusion:

| Stage | Evidence | Observed value |
|---|---|---|
| STT (existing `transcribeAudio` path) | not measured in this task (LIS-1138 gold-set data reused qualitatively) | no measurement |
| LLM first answer (Azure `gpt-6.1-terra`, `reasoning_effort: none`) | LIS-1146 addendum 2, n=20 | p50 0.59 s / p95 0.70 s (that task's measurement, not re-run here) |
| TTS synthesis (Azure Speech via new PHP adapter, live smoke) | this task, n=3 synthetic RU phrases | raw observations only: 453 ms, 569 ms, 590 ms — n=3 is not a percentile estimate |
| Filler | armed at 1200 ms when no answer yet | design constant, not a measurement |

Live Azure TTS smoke through the production adapter (2027-01-01, synthetic
phrases incl. dose/labs text): all 3 runs OK, mp3 bodies 24–45 KB,
`ru-RU-SvetlanaNeural`. No end-to-end budget conclusion is drawn from these
numbers: filler arming (1.2 s) plus one synthesis (~0.5–0.6 s raw) describes
the intended slow-LLM path shape only. A full-browser end-to-end p50/p95
measurement (real microphone, local stack, medical corpus) remains to be
run; until then the threshold comparison is open, not passed.

## Negative cases

| Case | Handling | Evidence |
|---|---|---|
| Dose/drug/number split by sentence boundary | splitter keeps decimals and dosing phrases intact; one operation per sentence | splitter tests (9) |
| Wrong stress/pronunciation of drug | **open limitation** — Azure neural voice reads the sentence as-is (no pronunciation measurement on a pilot corpus in this task); Silero `v5_cis_base` documented fallback fails the digit gate (LIS-1139); text stays authoritative | LIS-1139 round-trip |
| User interrupts mid-dose / barge-in | starting a recording stops playback and cancels filler (generation guard) | composable tests |
| Background TV / second speaker | **open limitation** — excluded from pilot scope by design; transcript goes to draft for review, never auto-sent; no measurement in this task | design decision, owner acceptance pending |
| Red-flag symptom while playing | stop button + barge-in stop audio; text answer remains on screen | ChatInput stop control |
| Stop command/button | `stopPlayback()` cancels queue + filler, generation bumped | composable tests |
| Filler after answer / double filler | timer cancelled on answer arrival and on error; re-arm replaces timer; played once | composable tests (fake timers) |
| Low STT confidence on drug/dose | **open limitation** — STT result carries **no confidence field**, so no confidence-based clarification trigger exists; mitigation is draft review before send; a text-clarification flow keyed on confidence is not implemented | LIS-1138 handler shape |
| Network drop mid-session | STT/TTS failures set a localized error key and degrade to text; conversation state untouched | composable tests |
| No microphone / STT failure / TTS failure | same localized text fallback (`chat.voice.transcribeError` / `chat.voice.ttsUnavailable`) | unit tests |

Critical-token errors: **not measured on a pilot corpus in this task** — the
DoD "0 critical dose/drug/negation errors" checkbox stays open. The only
supporting observations are indirect: the splitter unit tests show doses
are not cut at sentence boundaries (construction), and the LIS-1139 Azure
round-trip kept critical tokens where Silero lost digits. Recognition-side
critical recall follows LIS-1138: no local model reached recall 1.0, hence
mandatory text confirmation. A pilot-corpus count (recognition +
pronunciation) is still required to close this DoD item.

## Known limitations (owner decision pending — not silent passes)

1. Full-browser end-to-end p50/p95 (last user word → first audio) not
   measured — needs the local stack plus a real microphone/browser session.
   The composed stage observations above are **not** a substitute and make
   no threshold claim. Owner decision requested: accept the composed
   evidence for the pilot gate, or schedule the full-browser run.
2. STT confidence is absent from `smartInput.transcribeAudio` results; the
   draft-review mitigation stands until the contract exposes confidence.
3. `AZURE_SPEECH_KEY` for the **backend** host is not yet in the backend
   SOPS bundle (it exists in the clinical-engine bundle, `ec15b20` in
   `services`); without it the adapter fails terminally with
   `TTS_UNAVAILABLE` and the UI falls back to text. Ops write pending owner
   go-ahead.
4. GigaAM container extraction for STT remains a follow-up (transformers/
   torch meta-tensor incompatibility, LIS-1139); pilot STT reuses the
   existing transcribe path.
5. Hosted data boundary unchanged: Azure TTS/STT/LLM remain excluded for
   PHI until written DPA/BAA/ZDR (LIS-1142).

## Verification

In this repository: `python3 -m pytest -q` — 23 passed (lane HEAD
`86e2101`, before the review-fix amend).

Cross-repo claims (evidenced in the backend/frontend review packs, not in
this pack — no pass is implied by this document alone):

- Backend gate: 20/20 pass (`--gate backend --base main`, lane HEAD
  `48a3904` after review fixes); PHPUnit voice tests 17/17; phpstan clean
  on touched files.
- Frontend gate: 28/28 pass at round-1 head `dcab8da` (re-run at the
  post-fix head `c7cd0b06` for the round-2 pack); vitest voice tests 20/20;
  type-check clean.
- Live Azure TTS adapter smoke: 3/3 OK, raw timings 453/569/590 ms.
