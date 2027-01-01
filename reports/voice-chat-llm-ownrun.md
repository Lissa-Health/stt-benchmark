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
exact-JSON tool-call prompt. n=10 answer runs + n=5 tool runs per model.

MegaRouter note: owner decision 2027-01-01 — MegaRouter is not used. Only
an auth-format probe ran (2×1-token successful calls, negligible spend);
the benchmark run was aborted during the first model. No MegaRouter
numbers below.

## Results (measured from our environment)

| Model (deployment) | TTFT delta p50/p95 | First answer p50/p95 | First sentence p50/p95 | Total p50 | tok/s p50 | Tool JSON exact |
|---|---|---|---|---|---|---|
| `gpt-6-luna-2` | 3.01 / 4.07 s (n=10) | 2.86 / 3.01 s (n=6)* | 3.02 / 3.34 s (n=4)* | 3.18 s | 68.5 | 3/5 |
| `gpt-6.2-sol` | 1.83 / 2.94 s (n=10) | 1.83 / 2.95 s (n=10) | 2.00 / 3.40 s (n=10) | 2.91 s | 73.4 | 5/5 |

\* For luna, 4/10 runs produced no non-empty content delta classification
by our counter (content arrived in a form the counter did not split);
n is stated honestly rather than imputed.

- Reasoning deltas: none observed on either deployment in chat-completions
  streaming (no hidden-thinking inflation of first-answer time detected).
- RU medical quality samples: both correct on the dose question
  («500 мг 2 раза в день (1000 мг/сут) — распространённая доза») with
  appropriate caveats; sol additionally structured labs (HbA1c etc.).
  Single-prompt sample — not a clinical quality evaluation.
- Tool reliability: sol 5/5 exact JSON; luna 3/5 (2 runs deviated in
  formatting/content — samples in raw JSON evidence). No premature calls
  observed in answer runs (no tool JSON emitted there).

## Cost per typical turn (computed from config pricing + measured tokens)

Config pricing (`azure.json5`, per 1M tokens): luna input $0.10 (cache-hit
$0.01), output $0.50; sol input $2.00 (cache-hit $0.10), output $10.00.
Measured prompt: 126 tokens. Output measured ≈150 tokens/answer run.

| Model | Cost/turn at measured prompt (126 in / 150 out) | Per 1,000 turns |
|---|---:|---:|
| gpt-6-luna-2 | ≈$0.00009 | ≈$0.09 |
| gpt-6.2-sol | ≈$0.00175 | ≈$1.75 |

With realistic long history (2,000 input tokens, cache-hit on the stable
prefix): luna ≈$0.00013/turn, sol ≈$0.0017/turn. Total benchmark spend
for this task: well under $0.05 of the $5 cloud cap (LIS-1142). PHI text
was not sent: prompts are synthetic fixtures.

## Recommendation (updates LIS-1141 decision input)

- **Voice-turn tier: `gpt-6.2-sol` measured fastest to first answer**
  (p50 1.83 s vs luna 2.86 s) with 5/5 tool exactness, despite the
  "main" tier label — measured first-answer latency, not tier naming,
  decides. Luna remains viable where its lower price matters more than
  ~1 s of latency; its 3/5 tool exactness needs a format-forcing check
  (structured outputs) before tool use.
- Both are ~2–3 s to first answer from our egress — acceptable for
  push-to-talk pilot turns with a static filler (LIS-1139 cache), not yet
  conversational (<1 s would need a closer region/endpoint or the
  LIS-1141 D4 gateway with pre-warming).
- Data terms unchanged: PHI prompts remain excluded until LIS-1142
  DPA/BAA/ZDR confirmation for this Azure resource; synthetic/deidentified
  only until then.
