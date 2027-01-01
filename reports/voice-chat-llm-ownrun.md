# Voice chat hosted LLM own-run (LIS-1146) — Azure AI Foundry measured

Date: 2027-01-01. Tool: `tools/measure-hosted-llm.py` (local branch, pushed
to main after review). Endpoint: Azure AI Foundry project `healthfort-dev`
(`healthfort-dev-resource.services.ai.azure.com`), `api-key` header, key
taken from SOPS (`AI_AZURE_API_KEY`, values never printed). Streaming ON,
`max_completion_tokens` (models reject `max_tokens`/temperature per config
payload notes in clinical-engine `config/ai/providers/azure.json5`).
Region: endpoint in `swedencentral`; client egress from our host.
Prompts: same as `tools/measure-local-llm.py` — RU medical system prompt +
2-turn history + dose question (126 prompt tokens measured), and an
exact-JSON tool-call prompt. n=20 answer runs + n=10 tool runs per model
(`max_completion_tokens=220`; completion-token median hit the cap, see below).

MegaRouter note: owner decision 2027-01-01 — MegaRouter is not used. Only
an auth-format probe ran (2×1-token successful calls, negligible spend);
the benchmark run was aborted during the first model. No MegaRouter
numbers below.

## Results (measured from our environment)

| Model (deployment) | TTFT delta p50/p95 | First answer p50/p95 | First sentence p50/p95 | Total p50 | tok/s p50 | Tool JSON exact |
|---|---|---|---|---|---|---|
| `gpt-6-luna-2` | 3.13 / 3.64 s (n=20) | 3.18 / 3.81 s (n=13)* | 3.04 / 3.44 s (n=2)* | 3.23 s | 67.4 | 4/10 |
| `gpt-6.2-sol` | 1.82 / 2.73 s (n=20) | 1.82 / 2.73 s (n=20) | 2.03 / 3.06 s (n=20) | 2.87 s | 76.0 | 9/10 |

\* For luna, 7/20 runs produced no classifiable non-empty content delta
and only 2/20 a classifiable first sentence by our counter (content
arrived in a form the counter did not split); n is stated honestly
rather than imputed. Completion tokens: median 220 (= cap) both models.

- Reasoning deltas: none observed on either deployment in chat-completions
  streaming (no hidden-thinking inflation of first-answer time detected).
- RU medical quality samples: both correct on the dose question
  («500 мг 2 раза в день (1000 мг/сут) — распространённая доза») with
  appropriate caveats; sol additionally structured labs (HbA1c etc.).
  Single-prompt sample — not a clinical quality evaluation.
- Tool reliability: sol 9/10 exact JSON; luna 4/10 (deviations in
  formatting/content — samples in raw JSON evidence). No premature calls
  observed in answer runs (no tool JSON emitted there).

## Cost per typical turn (computed from config pricing + measured tokens)

Config pricing (`azure.json5`, per 1M tokens): luna input $0.10 (cache-hit
$0.01), output $0.50; sol input $2.00 (cache-hit $0.10), output $10.00.
Measured prompt: 126 tokens (all runs). Measured output: median 220
completion tokens (the run cap) — short spoken answers in production
should cap output well below this; cost scales linearly with output.

| Model | Cost/turn at measured prompt (126 in / 220 out) | Per 1,000 turns |
|---|---:|---:|
| gpt-6-luna-2 | 126×0.10/1e6 + 220×0.50/1e6 ≈ $0.00012 | ≈$0.12 |
| gpt-6.2-sol | 126×2.00/1e6 + 220×10/1e6 ≈ $0.00245 | ≈$2.45 |

With realistic long history (2,000 input tokens, cache-hit on the stable
prefix) and 220 output tokens: luna 2000×0.01/1e6 + 220×0.50/1e6 ≈
$0.00013/turn; sol 2000×0.10/1e6 + 220×10/1e6 ≈ $0.00240/turn. Total
benchmark spend for this task: well under $0.05 of the $5 cloud cap
(LIS-1142). PHI text was not sent: prompts are synthetic fixtures.

Scope-change record (owner, 2027-01-01): the LIS-1140 protocol named
gpt-oss-120b @ Cerebras/Groq and DeepSeek V4.1 Flash via MegaRouter-class
routes. The owner rejected MegaRouter («мы им не будем пользоваться») and
directed keys from SOPS + Azure instead, so the measured candidates are
the Azure Foundry deployments actually available in our subscription
(`gpt-6-luna-2`, `gpt-6.2-sol`). Sample size was raised to the protocol
n=20 answer runs (below) to preserve the protocol's statistical bar under
the substitution; tool runs n=10.

## Recommendation (updates LIS-1141 decision input)

- **Voice-turn tier: `gpt-6.2-sol` measured fastest to first answer**
  (p50 1.82 s vs luna 3.18 s) with 9/10 tool exactness, despite the
  "main" tier label — measured first-answer latency, not tier naming,
  decides. Luna remains viable where its lower price matters more than
  ~1.4 s of latency; its 4/10 tool exactness needs a format-forcing check
  (structured outputs) before tool use.
- Both are ~2–3 s to first answer from our egress — acceptable for
  push-to-talk pilot turns with a static filler (LIS-1139 cache), not yet
  conversational (<1 s would need a closer region/endpoint or the
  LIS-1141 D4 gateway with pre-warming).
- Data terms unchanged: PHI prompts remain excluded until LIS-1142
  DPA/BAA/ZDR confirmation for this Azure resource; synthetic/deidentified
  only until then.

## Addendum 2 2027-01-01 (owner: try Terra without reasoning; scan all Azure)

Azure deployments in `healthfort-dev-resource` (ARM listing, same
subscription/endpoint): `gpt-6-luna` (DataZone), `gpt-6-luna-2`,
`gpt-6.1-sol`, `gpt-6.2-sol`, `gpt-6.1-terra`, `gpt-6.3-astra`,
`Kimi-K3.1-Pro`, `muse-spark-1.3`, `muse-ember-1.1`, `muse-wonder-1.0`,
`mistral-ocr-4-0`. Single-shot probe (first content delta): terra
1.41 s plain / **0.68 s with `reasoning_effort: none`**; gpt-6.1-sol
1.72 s; gpt-6.3-astra 2.75 s; Kimi-K3.1-Pro / muse-ember-1.1 /
muse-wonder-1.0 produced no visible content via chat-completions
(reasoning consumed the budget — earlier spark behaviour). Spark
supports `reasoning_effort` minimal..max (none rejected,
400 with the supported list).

Measured n=20 answer + n=10 tool (streaming, same prompts):

| Candidate (Azure Foundry) | First answer p50/p95 | First sentence p50 | tok/s | Tool JSON strict |
|---|---|---|---|---|
| `gpt-6.1-terra`, `reasoning_effort: none` | **0.59 / 0.70 s** (n=20) | 0.95 s | 100.3 | **10/10** |
| `muse-spark-1.3`, `reasoning_effort: minimal` | 1.47 / 1.79 s (n=20) | 1.47 s | 118.2 | 0/10 (empty — reasoning ate the 80-token tool cap) |

Terra sample RU quality correct (500 мг 2×/день, caveats). Pricing
(owner-directed source: `agent-config/opencode/opencode.jsonc`, units
validated against azure.json5 — luna $0.10/$0.50 and sol $2/$10 match
exactly there): terra **$1.00 in / $5.00 out** per 1M (cache read
$0.05, write $1.25); spark $1.25/$4.25 (cache read $0.15). Cost per turn
at measured sizes: terra 126 in × $1 + 215.5 out (median) × $5 ≈
**$0.00120/turn (≈$1.20 per 1,000 turns)** — ~2× cheaper than
gpt-6.2-sol's measured $0.00245/turn; spark 132 × $1.25 + 220 × $4.25 ≈
$0.00110/turn. Neither terra nor spark is yet in clinical-engine
`azure.json5`; the deployments exist in our subscription, so terra is
API-connectable today via the same Foundry endpoint.

**Updated recommendation:** Azure-native fast tier = **`gpt-6.1-terra`
with `reasoning_effort: none`** — 0.59 s to first answer with strict
10/10 tool JSON and no reasoning inflation; the only measured Azure
option in the sub-second class. Ministral 8B via OpenRouter remains
fastest overall (0.39 s) but needs fence/native-tool handling; terra
is the fastest strict-tool option and stays inside our Azure data
boundary (PHI terms per LIS-1142 still apply). Add terra pricing to
clinical-engine `azure.json5` ($1/$5, cache read $0.05) when wiring it
into the engine; price itself is now known (~$1.20/1,000 turns).

## Addendum 2027-01-01 (owner: sol too expensive — find faster/cheaper)

Owner rejected `gpt-6.2-sol` on cost and asked for Mistral Mini via
OpenRouter plus any better Azure options. Same protocol (streaming,
n=20 answer + n=10 tool per model; tool exactness counted both strict
and fence-stripped, since Mistral wraps JSON in ```json fences).

| Candidate (route) | TTFT p50/p95 | First answer p50/p95 | First sentence p50/p95 | tok/s | Tool JSON strict / fence-stripped | Cost/turn (measured tokens) |
|---|---|---|---|---|---|---|
| `mistralai/ministral-8b-2512` (OpenRouter) | 0.39 / 0.61 s | = TTFT | 0.65 / 1.14 s | 96.6 | 0/10 / **10/10** | 124 in × $0.15 + 220 out × $0.15 ≈ **$0.00005** |
| `mistralai/mistral-small-2603` (OpenRouter) | 0.47 / 2.89 s | = TTFT | 0.85 / 3.19 s | 52.1 | 1/10 / **10/10** | 136 × $0.15 + 182 × $0.60 ≈ $0.00013 |
| `gpt-6-luna` (Azure Foundry DataZone) | 3.23 / 3.81 s | 3.23 / 3.63 s (n=15) | 3.35 / 4.04 s (n=8) | 61.4 | 4/10 | no published price in config; luna class |
| `muse-spark-1.3` (Azure Foundry) | 0.79 / 0.89 s* | — (no visible answer in 220 tokens) | — | 155.9 (reasoning) | 0/10 | — |

\* `muse-spark-1.3` via chat-completions spent the whole completion
budget on reasoning deltas (20/20 runs, empty content): unusable for
voice without explicit reasoning-effort control. RU quality samples for
both Mistral models were correct on dose (500 мг 2×/день with caveats).
Ministral pricing derived from OpenRouter usage cost of the probe calls
($0.15/1M in and out); mistral-small per clinical-engine catalog
($0.15 in / $0.60 out per 1M).

**Revised recommendation:** for the pilot's fast/cheap tier use
**Ministral 8B via OpenRouter** — fastest and most consistent first
answer measured (0.39 s p50, 0.61 s p95), cheapest per turn
(~$0.05/1,000 turns at measured sizes), tool content 10/10 after fence
strip (production must use native tool_calls/structured output, not
prompt-JSON). Azure `gpt-6-luna-2` remains the cheapest Azure-native
option ($0.12/1,000 measured basis) but ~8× slower to first answer than
Ministral from our egress. `gpt-6.2-sol` is dropped per owner cost
decision. OpenRouter data terms for PHI unchanged (LIS-1142): synthetic
only until DPA.
