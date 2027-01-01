# Voice chat fast LLM (LIS-1140) — local baseline measured, hosted from public benchmarks

Date: 2027-01-01. Tool: `tools/measure-local-llm.py` (local branch only).
Hosted-provider keys (Groq/Cerebras/DeepSeek/OpenAI/Azure/Google) are absent
from this environment (variable names checked 2027-01-01, values not read);
own-environment hosted runs therefore remain a follow-up. Cloud benchmark
spend to date: $0 of the $5 ceiling (LIS-1142).

## Measured from our environment: local CPU baseline (streaming ON)

Model `Qwen/Qwen2.5-0.5B-Instruct`, fp32 CPU, 4 torch threads, host AMD
Ryzen 7 5825U (AVX2). Prompt: RU medical system prompt + 2-turn history +
dose question, 488 chars; greedy decoding; warm-up excluded. Load 46.3 s
(includes first download). n=5 answer runs, n=3 tool runs.

| Metric | p50 | p95 | n |
|---|---:|---:|---:|
| TTFT (first streamed token) | 0.71 s | 0.72 s | 5 |
| Time-to-first-complete-sentence | 2.97 s | 2.98 s | 5 |
| Total (120 output tokens cap) | 17.6 s | 17.7 s | 5 |
| Output speed (est., ~4 chars/token) | ≈4.3 tok/s | — | 5 |

- Tool-call sample: exact JSON `{"tool":"get_lab","args":{"trend":"hba1c","limit":3}}`
  in 3/3 runs (tool-run TTFT/total both ≈3.45 s — the short completion
  arrived in one streamed chunk; treat as observed, not decomposed).
- RU medical quality sample: **poor** — answer lists labs instead of
  addressing the dose question, nonsense word «Сверстание», hallucinated
  «тест на глюкокортизон». A 0.5B CPU model is a latency floor probe, not a
  medical-quality candidate; number/dose fidelity must not be trusted.
- Cancellation mid-stream: not exercised (no serving boundary yet, LIS-1141).

Interpretation: on CPU-only hosts, small-model generation speed (~4 tok/s)
makes spoken answers (150 tokens ≈ 35 s) impractical interactively; TTFT is
fine but sustained output is the bottleneck. Voice turns need hosted
acceleration or a much larger serving budget — this is the quantitative
reason the pilot cannot be pure-CPU LLM unless answers are capped to a few
sentences.

## Hosted shortlist from public benchmarks (labelled, not own measurements)

Critical metric distinction for voice: **TTFT** (first streamed token,
possibly reasoning/channel-opening) vs **time-to-first-answer-token**
(first user-visible answer content). Reasoning models can have sub-second
TTFT and multi-second first-answer times; headline TTFT hides thinking.

| Candidate (provider, Dec 2026) | TTFT | First answer | Output speed | Reasoning setting | Source/date |
|---|---|---|---|---|---|
| gpt-oss-120b @ Cerebras | 0.58 s (low) / 1.68 s (high) | ≈1.55–1.88 s | 1,635–1,685 tok/s | low/high both reported | Artificial Analysis via Dec 2026 roundups (read 2026-12-31) |
| gpt-oss-120b @ Groq | 1.00 s (low) / 4.24 s (high) | ≈3.7–4.1 s | 512–554 tok/s | low/high | Artificial Analysis, Dec 2026 |
| DeepSeek V4 Flash 0731 (median across providers) | — | 20.67 s median | provider-dependent (596–3,980 tok/s decode in one 9-provider run, Aug 2026) | thinking default | Artificial Analysis model page, 2026-07-31; provider run 2026-08-14 |
| DeepSeek V4.1 Flash (direct API) | 257 ms first streamed delta (AILatency probe, 2026-12-11) | not decomposed | — | supports non-thinking mode | AILatency snapshot 2026-12-11; DeepSeek pricing docs Dec 2026 |

All rows above are **vendor/benchmark claims with source+date+conditions**,
none measured from our region. Context sizes in those benchmarks are the
benchmarks' own; our realistic load (system prompt + history + retrieved
context, ≈2k input tokens/turn) will shift TTFT up, and reasoning effort
must be pinned explicitly (low/non-thinking) for voice.

## Cost per typical voice turn (computed, assumptions stated)

Assumptions: 2,000 input tokens/turn (system + history resend + retrieved
context), 150 output tokens (short spoken answer). Prices Dec 2026 from
provider pages/roundups above.

| Candidate | Input $/1M | Output $/1M | Cost/turn | Per 1,000 turns |
|---|---:|---:|---:|---:|
| gpt-oss-120b @ Cerebras | 0.35 | 0.75 | ≈$0.00081 | ≈$0.81 |
| gpt-oss-120b @ Groq | 0.33 | 0.71 | ≈$0.00077 | ≈$0.77 |
| DeepSeek V4.1 Flash via OpenRouter-class route | 0.09 | 0.18 | ≈$0.00021 | ≈$0.21 |
| DeepSeek Flash direct (peak) | 0.30 (0.006 cached) | 1.20 | ≈$0.00078 (cache hits on history cut input cost ~50×) | ≈$0.78 |

Economics are not the differentiator (sub-$1 per 1,000 turns at pilot
scale); first-answer latency, reasoning mode, data terms and tool
reliability are. History-resend cost is dominated by cache-hit pricing —
prompt-cache friendliness (stable prefix) matters more than list price.

## PHI / data-flow (feeds LIS-1142)

All hosted candidates above process prompt text (transcript + history +
retrieved context = PHI) outside our boundary: **excluded for PHI turns
until written DPA/BAA/ZDR confirmation (LIS-1142)**. Pilot options:
synthetic/deidentified turns only on hosted models, or self-hosted serving
(CPU ruled out interactively by the local baseline above; GPU host is
outside the pilot CPU-only constraint). This constraint, not price, is the
primary architecture input to LIS-1141.

## Tool reliability / RU medical quality (hosted)

**Not measured** (no keys): correct tool/args, premature calls, exact
number fidelity, RU medical quality per hosted candidate. Required own-run
protocol when keys exist: same prompts as `tools/measure-local-llm.py`
(system + history + dose question + JSON tool prompt), streaming ON,
reasoning=low/non-thinking pinned, n≥20, record TTFT/first-answer/
first-sentence p50/p95, tok/s, tool JSON exactness, dose-number fidelity.

## Split-model option (fast ack + stronger substance)

**Rejected for the pilot.** Reasons: (1) two-model handoff doubles the
serving/tool-calling surface before LIS-1141 fixes the boundary; (2) voice
turns are short — a single low-reasoning fast model with strict output caps
keeps consistency risk lower; (3) acknowledgement fillers are static
pre-synthesized phrases (LIS-1139 cache key), so perceived latency is
already covered without a second LLM. Revisit post-pilot if first-answer
latency on the chosen single model misses the pilot budget.

## Recommendation

**Insufficient evidence for a final selection** — hosted candidates were
not measured from our environment (no keys) and are PHI-excluded until
LIS-1142 clears data terms. Conditional shortlist for the own-run protocol
above, in order: (1) gpt-oss-120b @ Cerebras, reasoning=low (fastest first
answer among public Dec 2026 data); (2) gpt-oss-120b @ Groq, reasoning=low;
(3) DeepSeek V4.1 Flash, non-thinking mode only (thinking-mode first-answer
≈20 s median disqualifies it for voice). Local CPU serving is excluded for
interactive voice by measurement (≈4 tok/s). Decision gate: LIS-1141
transport/boundary choice + LIS-1142 data terms, then a ≤$5 own-run
benchmark on synthetic turns.
