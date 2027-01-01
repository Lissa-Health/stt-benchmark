#!/usr/bin/env python3
"""Azure Speech bench (LIS-1146 follow-up): TTS synth latency + STT round-trip.

TTS: REST POST /cognitiveservices/v1 SSML ru-RU-SvetlanaNeural for the 9
Stage-0 phrases. STT: Speech SDK realtime (key+region) over v5_ru WAVs,
cis_base WAVs and the synthesized Azure TTS audio (mp3 transcoded to wav
SDK accepts wav/mp3 files).
Prints latencies and transcripts only; key read from /tmp/azure-speech-key.txt.
"""
import json
import statistics
import time
import urllib.request
import urllib.error
from pathlib import Path

import os
KEY = os.environ.get("AZURE_SPEECH_KEY") or Path("/tmp/azure-speech-key.txt").read_text().strip()
REGION = "swedencentral"
HOST = f"{REGION}.tts.speech.microsoft.com"
REPO = Path("/src/lissa-health/stt-benchmark")

import yaml

texts = yaml.safe_load((REPO / "dataset/voice_chat/tts_texts.yaml").read_text(encoding="utf-8"))
items = []
for cat, arr in texts.items():
    for i, t in enumerate(arr):
        items.append({"category": cat, "index": i, "text": t})

out_tts = REPO / "audio/voice_chat/tts/azure_svetlana"
out_tts.mkdir(parents=True, exist_ok=True)

def synth(text, voice="ru-RU-SvetlanaNeural"):
    import azure.cognitiveservices.speech as speechsdk

    cfg = speechsdk.SpeechConfig(subscription=KEY, region=REGION)
    cfg.speech_synthesis_voice_name = voice
    cfg.set_speech_synthesis_output_format(
        speechsdk.SpeechSynthesisOutputFormat.Riff16Khz16BitMonoPcm
    )
    synth = speechsdk.SpeechSynthesizer(speech_config=cfg, audio_config=None)
    t0 = time.perf_counter()
    res = synth.speak_text_async(text).get()
    elapsed = time.perf_counter() - t0
    if res.reason != speechsdk.ResultReason.SynthesizingAudioCompleted:
        raise RuntimeError(f"Azure TTS failed: {res.reason} {res.error_details[:200]}")
    return res.audio_data, elapsed

tts_rows = []
for it in items:
    lat = []
    for rep in range(3):
        audio, el = synth(it["text"])
        lat.append(el)
        if rep == 0:
            (out_tts / f"{it['category']}-{it['index']:02d}.wav").write_bytes(audio)
    tts_rows.append({**it, "latency_s_median": statistics.median(lat), "latencies_s": lat})
    print("TTS", it["category"], it["index"], f"{statistics.median(lat):.3f}s")

def stt_file(path: Path) -> str:
    import azure.cognitiveservices.speech as speechsdk
    cfg = speechsdk.SpeechConfig(subscription=KEY, region=REGION)
    cfg.speech_recognition_language = "ru-RU"
    audio_cfg = speechsdk.audio.AudioConfig(filename=str(path))
    reco = speechsdk.SpeechRecognizer(speech_config=cfg, audio_config=audio_cfg)
    result = reco.recognize_once_async().get()
    if result.reason == speechsdk.ResultReason.RecognizedSpeech:
        return result.text.strip()
    return f"<{result.reason}: {result.error_details or ''}>".strip()

for label, d in [("v5_ru", REPO / "audio/voice_chat/tts/silero_v5_ru_kseniya"),
                 ("cis_base", REPO / "audio/voice_chat/tts/silero_v5_cis_base_nostress_ru_ekaterina"),
                 ("azure_tts", out_tts)]:
    print(f"\n=== STT round-trip: {label} ===")
    if not d.exists():
        print("missing dir", d); continue
    for it in items:
        for ext in (".wav", ".mp3"):
            p = d / f"{it['category']}-{it['index']:02d}{ext}"
            if p.exists():
                print(p.name, "=>", stt_file(p))
                break

all_lat = [r["latency_s_median"] for r in tts_rows]
summary = {"azure_tts_latency_p50_s": statistics.median(all_lat),
           "azure_tts_latency_max_s": max(all_lat), "rows": tts_rows}
(out_tts / "measurement.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
print("\nAzure TTS latency p50", summary["azure_tts_latency_p50_s"], "max", summary["azure_tts_latency_max_s"])
