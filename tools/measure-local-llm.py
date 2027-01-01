#!/usr/bin/env python3
"""Measure local-CPU LLM streaming latency baseline (LIS-1140).

Loads a small instruct model (default Qwen/Qwen2.5-0.5B-Instruct, fp32,
CPU, 4 threads), runs a realistic RU medical voice-turn prompt with chat
history and a tool-call JSON prompt, and records TTFT, time-to-first-
sentence, output tok/s and completion text. This is a LOCAL baseline for
the CPU host class, not a hosted-provider measurement.
"""
from __future__ import annotations

import argparse
import json
import statistics
import threading
import time
from pathlib import Path

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, TextIteratorStreamer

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


def percentile(values, pct):
    if not values:
        return None
    ordered = sorted(values)
    import math

    return ordered[max(1, math.ceil(pct / 100 * len(ordered))) - 1]


def run_stream(model, tokenizer, messages, max_new_tokens=120):
    prompt = tokenizer.apply_chat_template(
        messages, tokenize=False, add_generation_prompt=True
    )
    inputs = tokenizer(prompt, return_tensors="pt")
    streamer = TextIteratorStreamer(
        tokenizer, skip_prompt=True, skip_special_tokens=True
    )
    kwargs = dict(
        **inputs,
        max_new_tokens=max_new_tokens,
        do_sample=False,
        streamer=streamer,
        pad_token_id=tokenizer.eos_token_id,
    )
    thread = threading.Thread(target=lambda: model.generate(**kwargs), daemon=True)
    t0 = time.perf_counter()
    thread.start()
    first_token_s = None
    first_sentence_s = None
    text = ""
    last_was_sentence_end = False
    for chunk in streamer:
        now = time.perf_counter() - t0
        if first_token_s is None and chunk.strip():
            first_token_s = now
        text += chunk
        if first_sentence_s is None and any(
            c in chunk for c in (".", "!", "?", "\n")
        ) and not last_was_sentence_end:
            first_sentence_s = now
        last_was_sentence_end = text.rstrip().endswith((".", "!", "?"))
    thread.join(timeout=600)
    total_s = time.perf_counter() - t0
    return {
        "ttft_s": first_token_s,
        "first_sentence_s": first_sentence_s,
        "total_s": total_s,
        "chars": len(text),
        "text": text.strip(),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Local LLM streaming baseline (LIS-1140)")
    parser.add_argument("--model", default="Qwen/Qwen2.5-0.5B-Instruct")
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--out", default="audio/voice_chat/llm/local-baseline.json")
    args = parser.parse_args()

    torch.set_num_threads(args.threads)
    t_load = time.perf_counter()
    tokenizer = AutoTokenizer.from_pretrained(args.model)
    model = AutoModelForCausalLM.from_pretrained(args.model, torch_dtype=torch.float32)
    model.eval()
    load_s = time.perf_counter() - t_load

    messages = [{"role": "system", "content": SYSTEM}] + HISTORY + [
        {"role": "user", "content": USER}
    ]
    tool_messages = [{"role": "system", "content": SYSTEM}] + [
        {"role": "user", "content": TOOL_USER}
    ]

    # Warm-up excluded from timings.
    run_stream(model, tokenizer, messages, max_new_tokens=16)

    answer_runs = [run_stream(model, tokenizer, messages) for _ in range(args.runs)]
    tool_runs = [run_stream(model, tokenizer, tool_messages, max_new_tokens=40) for _ in range(3)]

    def agg(runs, key):
        vals = [r[key] for r in runs if r[key] is not None]
        return {
            "p50": percentile(vals, 50),
            "p95": percentile(vals, 95),
            "n": len(vals),
            "median": statistics.median(vals) if vals else None,
        }

    def tok_per_s(runs):
        vals = [
            (r["chars"] / 4) / r["total_s"]  # ~4 chars/token RU rough estimate
            for r in runs
            if r["total_s"] > 0
        ]
        return percentile(vals, 50)

    summary = {
        "model": args.model,
        "dtype": "fp32",
        "threads": args.threads,
        "load_s": load_s,
        "prompt_chars": len(
            tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        ),
        "answer": {
            "ttft_s": agg(answer_runs, "ttft_s"),
            "first_sentence_s": agg(answer_runs, "first_sentence_s"),
            "total_s": agg(answer_runs, "total_s"),
            "tok_per_s_p50_est": tok_per_s(answer_runs),
            "sample_text": answer_runs[0]["text"][:500],
        },
        "tool_call": {
            "ttft_s": agg(tool_runs, "ttft_s"),
            "total_s": agg(tool_runs, "total_s"),
            "samples": [r["text"][:200] for r in tool_runs],
        },
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1)[:4000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
