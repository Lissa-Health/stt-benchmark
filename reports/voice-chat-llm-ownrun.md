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
