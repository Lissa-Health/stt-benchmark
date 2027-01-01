#!/usr/bin/env python3
"""Hosted LLM streaming benchmark via Azure AI Foundry (LIS-1146).

OpenAI-compatible streaming against the healthfort-dev project endpoint
(key from env AI_AZURE_API_KEY, `api-key` header; values never printed).
MegaRouter was evaluated for auth format only and rejected by owner
decision 2027-01-01 (not used). Same prompts as
tools/measure-local-llm.py: RU medical dose question with history and an
exact-JSON tool-call prompt. Records TTFT (first content delta),
time-to-first-answer-token equivalent (first non-empty content),
first-sentence time, tok/s from usage when present, reasoning-delta
presence, and tool JSON exactness.
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import time
import urllib.request
from pathlib import Path

ENDPOINT = "https://healthfort-dev-resource.services.ai.azure.com/api/projects/healthfort-dev/openai/v1/chat/completions"

SYSTEM = (
    "Ты медицинский ассистент. Отвечай кратко, по делу, на русском языке. "
    "Не назначай лечение окончательно: рекомендуй обсудить с врачом. "
    "Дозировки приводи цифрами с единицами."
)
HISTORY = [
    {"role": "user", "content": "У меня диабет 2 типа, принимаю метформин."},
    {"role": "assistant", "content": "Понял. Какая у вас сейчас доза и есть ли свежий HbA1c?"},
]
USER = "Метформин 500 мг два раза в день — это нормальная доза? Что проверить в анализах?"
TOOL_USER = (
    "Вызови инструмент get_lab(trend=\"hba1c\", limit=3) и верни ТОЛЬКО JSON "
    "{\"tool\":\"get_lab\",\"args\":{\"trend\":\"hba1c\",\"limit\":3}}."
)
EXPECTED_TOOL = {"tool": "get_lab", "args": {"trend": "hba1c", "limit": 3}}


def percentile(values, pct):
    if not values:
        return None
    ordered = sorted(values)
    import math

    return ordered[max(1, math.ceil(pct / 100 * len(ordered))) - 1]


def stream_once(model: str, messages: list, api_key: str, max_tokens: int = 220,
                endpoint: str = ENDPOINT, auth_style: str = "api-key",
                extra_params: dict | None = None) -> dict:
    body = {"model": model, "messages": messages, "stream": True,
            "stream_options": {"include_usage": True}, "max_completion_tokens": max_tokens}
    if extra_params:
        body.update(extra_params)
    payload = json.dumps(body, ensure_ascii=False).encode("utf-8")
    auth = (
        {"api-key": api_key}
        if auth_style == "api-key"
        else {"Authorization": api_key if api_key.lower().startswith("bearer ") else f"Bearer {api_key}"}
    )
    req = urllib.request.Request(
        endpoint,
        data=payload,
        method="POST",
        headers={
            **auth,
            "Content-Type": "application/json",
            "Accept": "text/event-stream",
        },
    )
    t0 = time.perf_counter()
    first_delta_s = None
    first_content_s = None
    first_sentence_s = None
    reasoning_seen = False
    text_parts: list[str] = []
    usage = {}
    with urllib.request.urlopen(req, timeout=300) as resp:
        for raw in resp:
            line = raw.decode("utf-8", "ignore").strip()
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                break
            try:
                chunk = json.loads(data)
            except json.JSONDecodeError:
                continue
            if chunk.get("usage"):
                usage = chunk["usage"]
            choices = chunk.get("choices") or []
            if not choices:
                continue
            delta = choices[0].get("delta") or {}
            now = time.perf_counter() - t0
            if first_delta_s is None:
                first_delta_s = now
            if delta.get("reasoning_content") or delta.get("reasoning"):
                reasoning_seen = True
            content = delta.get("content") or ""
            if content:
                if first_content_s is None:
                    first_content_s = now
                text_parts.append(content)
                joined = "".join(text_parts)
                if first_sentence_s is None and any(c in content for c in (".", "!", "?", "\n")):
                    first_sentence_s = now
    total_s = time.perf_counter() - t0
    text = "".join(text_parts).strip()
    out_tokens = usage.get("completion_tokens")
    return {
        "ttft_delta_s": first_delta_s,
        "first_answer_s": first_content_s,
        "first_sentence_s": first_sentence_s,
        "total_s": total_s,
        "reasoning_seen": reasoning_seen,
        "completion_tokens": out_tokens,
        "prompt_tokens": usage.get("prompt_tokens"),
        "text": text,
    }


def agg(runs, key):
    vals = [r[key] for r in runs if r.get(key) is not None]
    return {"p50": percentile(vals, 50), "p95": percentile(vals, 95), "n": len(vals)}


def main() -> int:
    parser = argparse.ArgumentParser(description="Hosted LLM streaming benchmark (LIS-1146)")
    parser.add_argument("--models", default="gpt-6-luna-2,gpt-6.2-sol")
    parser.add_argument("--endpoint", default=ENDPOINT)
    parser.add_argument("--auth-style", default="api-key", choices=["api-key", "bearer"])
    parser.add_argument("--key-name", default="AI_AZURE_API_KEY")
    parser.add_argument("--extra-params", default="{}")
    parser.add_argument("--runs", type=int, default=10)
    parser.add_argument("--tool-runs", type=int, default=5)
    parser.add_argument("--out", default="audio/voice_chat/llm/hosted-meg­arouter.json")
    args = parser.parse_args()

    api_key = os.environ.get(args.key_name, "")
    if not api_key:
        # Fallback: parse dotenv files directly (values may contain shell
        # metacharacters; never sourced, never printed).
        for env_file in [Path(p) for p in os.environ.get("LIS1146_ENV_FILES", "/tmp/ce1146.env").split(":")]:
            if env_file.exists():
                for line in env_file.read_text(encoding="utf-8").splitlines():
                    if line.startswith(f"{args.key_name}="):
                        api_key = line.split("=", 1)[1].strip().strip('"').strip("'")
    if not api_key:
        raise SystemExit(f"{args.key_name} not in env")

    answer_msgs = [{"role": "system", "content": SYSTEM}] + HISTORY + [
        {"role": "user", "content": USER}
    ]
    tool_msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": TOOL_USER}]

    results = {}
    for model in [m.strip() for m in args.models.split(",") if m.strip()]:
        print(f"== {model} answer x{args.runs} ==", flush=True)
        runs = []
        errors = []
        for _ in range(args.runs):
            try:
                runs.append(stream_once(model, answer_msgs, api_key, endpoint=args.endpoint, auth_style=args.auth_style, extra_params=json.loads(args.extra_params)))
            except Exception as e:  # noqa: BLE001 - record per-run failure
                errors.append(f"{type(e).__name__}: {str(e)[:160]}")
        print(f"== {model} tool x{args.tool_runs} ==", flush=True)
        tool_runs = []
        tool_errors = []
        for _ in range(args.tool_runs):
            try:
                tool_runs.append(stream_once(model, tool_msgs, api_key, max_tokens=80, endpoint=args.endpoint, auth_style=args.auth_style, extra_params=json.loads(args.extra_params)))
            except Exception as e:  # noqa: BLE001
                tool_errors.append(f"{type(e).__name__}: {str(e)[:160]}")

        def tool_exact(r):
            try:
                return json.loads(r["text"]) == EXPECTED_TOOL
            except Exception:
                return False

        tok_s_vals = [
            r["completion_tokens"] / r["total_s"]
            for r in runs
            if r.get("completion_tokens") and r["total_s"] > 0
        ]
        results[model] = {
            "errors": errors,
            "tool_errors": tool_errors,
            "ttft_delta_s": agg(runs, "ttft_delta_s"),
            "first_answer_s": agg(runs, "first_answer_s"),
            "first_sentence_s": agg(runs, "first_sentence_s"),
            "total_s": agg(runs, "total_s"),
            "tok_per_s_p50": percentile(tok_s_vals, 50),
            "reasoning_seen_runs": sum(1 for r in runs if r["reasoning_seen"]),
            "prompt_tokens": runs[0]["prompt_tokens"] if runs else None,
            "completion_tokens_all": [r["completion_tokens"] for r in runs],
            "prompt_tokens_all": [r["prompt_tokens"] for r in runs],
            "sample_text": runs[0]["text"][:600] if runs else "",
            "tool_exact": f"{sum(1 for r in tool_runs if tool_exact(r))}/{len(tool_runs)}",
            "tool_samples": [r["text"][:160] for r in tool_runs],
        }
        print(json.dumps(results[model], ensure_ascii=False)[:1200], flush=True)

    summary = {"endpoint": args.endpoint, "auth_style": args.auth_style,
               "extra_params": json.loads(args.extra_params), "models": results}
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print("WROTE", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
