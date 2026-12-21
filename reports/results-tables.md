# STT benchmark: итоги прогонов и экспериментов (2026-12-20)

**Report time:** 2026-12-20 23:55 UTC+3
## Условия

- Золотой набор: 29 принятых отрезков (30 размечено, `cardio-05` reject; 8 отрезков не размечались). Разметка/IAA/адъюдикация — [reports/annotation-iaa.md](annotation-iaa.md).
- Self-hosted модели: все 29 отрезков, 58.25 мин аудио, VM `stt-bench` (`Standard_D4as_v5`, 4 vCPU, 16 GB), `stt-service` перезапускался перед каждой моделью (RAM/cold load per-model).
- Платные API (по указанию владельца): **10 отрезков** (исходные 3: `uzd-2025-p2-d01`, `cardio-01`, `onco-s1-01` + 7 дополнительных: `uzd-2025-p2-d02`, `uzd-2025-p1-t01`, `cardio-02`, `onco-s1-02`, `pediatriya-01`, `pediatriya-02`, `pediatriya-03`; всего 19.69 мин). Исключение по указанию владельца — `openrouter_chirp3` остался на 3 отрезках (6.13 мин). С 29-сегментными self-hosted моделями напрямую не сравнивать (разные выборки).
- Метрики: WER/CER, term recall (глоссарий `config/medical_terms.yaml`), critical recall/precision, negation missing/extra; latency p50, RTF; peak RAM = VmHWM процесса на модель; CPU avg = процессорное время всех потоков / wall-clock (100 % = 1 ядро, максимум ~400 % на 4 vCPU); cold load; cost.
- Ключи API использовались только через временное окружение, удалены; в конфиги/результаты не записаны.
- Новые модели добавлены после основного прогона: GigaAM v4 (RNN-T/CTC, MIT), Deepgram Nova-3 Medical Multilingual, Cohere Transcribe 2 (не поддерживает русский), вариант Deepgram без diarize/punctuate/smart_format (2026-12-20); Yandex SpeechKit v3 `deferred-general` (2026-12-21).

## Сводная таблица

| model | n | WER | CER | term recall | critical recall | critical precision | neg missing | neg extra | RTF | latency p50, s | peak RAM, MB | CPU avg, % | load s | cost USD |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| azure_fast_transcription | 10 | 0.116 | 0.057 | 1.000 | 0.552 | 0.438 | 0.400 | 0.100 | 0.024 | 2.74 | — | — | — | 0.3288 |
| deepgram_nova3 | 10 | 0.096 | 0.042 | 1.000 | 0.506 | 0.625 | 0.100 | 0.100 | 0.023 | 2.65 | — | — | — | 0.1516 |
| deepgram_nova3_medical | 10 | 0.137 | 0.077 | 1.000 | 0.406 | 0.375 | 0.200 | 0.000 | 0.022 | 2.63 | — | — | — | 0.1811 |
| deepgram_nova3_plain | 10 | 0.113 | 0.074 | 1.000 | 0.000 | 0.000 | 0.200 | 0.200 | 0.021 | 2.30 | — | — | — | 0.1516 |
| gigaam_multilingual_v2_rnnt | 29 | 0.073 | 0.030 | 1.000 | 0.847 | 1.006 | 0.069 | 0.069 | 0.419 | 44.30 | 6670 | 198.0 | 6.0 | 0.0000 |
| gigaam_v3_e2e_ctc | 29 | 0.130 | 0.051 | 0.949 | 0.771 | 0.874 | 0.310 | 0.172 | 0.083 | 9.74 | 2026 | 188.5 | 6.3 | 0.0000 |
| gigaam_v3_e2e_rnnt | 29 | 0.110 | 0.047 | 0.949 | 0.722 | 0.877 | 0.276 | 0.172 | 0.097 | 10.60 | 2038 | 187.7 | 21.6 | 0.0000 |
| gigaam_v4_ctc | 29 | 0.085 | 0.030 | 0.962 | 0.840 | 1.010 | 0.172 | 0.103 | 0.119 | 12.64 | 3104 | 195.6 | 10.1 | 0.0000 |
| gigaam_v4_rnnt | 29 | 0.082 | 0.033 | 0.981 | 0.847 | 1.000 | 0.103 | 0.034 | 0.121 | 13.11 | 3006 | 196.3 | 5.4 | 0.0000 |
| microsoft_mai_transcribe_2_5 | 10 | 0.086 | 0.031 | 1.000 | 0.750 | 0.808 | 0.300 | 0.200 | 0.035 | 3.86 | — | — | — | 0.0329 |
| openai_gpt4o_transcribe | 10 | 0.108 | 0.043 | 1.000 | 1.000 | 1.052 | 0.200 | 0.100 | 0.053 | 6.26 | — | — | — | 0.1181 |
| openrouter_chirp3 | 3 | 0.110 | 0.032 | 1.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.263 | 32.06 | — | — | — | 0.0984 |
| openrouter_gpt4o_transcribe | 10 | 0.106 | 0.051 | 1.000 | 0.750 | 0.802 | 0.300 | 0.000 | 0.069 | 8.63 | — | — | — | 0.0688 |
| openrouter_scribe_v2 | 10 | 0.127 | 0.091 | 1.000 | 0.125 | 0.062 | 0.300 | 0.100 | 0.052 | 5.71 | — | — | — | 0.0722 |
| parakeet_v3 | 29 | 0.203 | 0.099 | 0.853 | 0.613 | 0.684 | 0.552 | 0.379 | 0.128 | 14.56 | 3592 | 379.1 | 6.0 | 0.0000 |
| t_one | 29 | 0.245 | 0.123 | 0.910 | 0.000 | 0.000 | 0.448 | 0.793 | 0.081 | 8.70 | 5367 | 370.5 | 33.9 | 0.0000 |
| vosk_small | 29 | 0.381 | 0.187 | 0.936 | 0.000 | 0.000 | 0.897 | 1.207 | 0.063 | 6.94 | 463 | 98.8 | 0.6 | 0.0000 |
| whisper_coriollon | 29 | 0.148 | 0.091 | 0.981 | 0.045 | 0.125 | 0.310 | 0.207 | 0.517 | 60.88 | 1720 | 362.4 | 6.0 | 0.0000 |
| whisper_podlodka | 29 | 0.127 | 0.066 | 0.981 | 0.608 | 0.686 | 0.414 | 0.207 | 0.503 | 61.35 | 1716 | 364.1 | 0.8 | 0.0000 |
| whisper_turbo | 29 | 0.148 | 0.093 | 0.942 | 0.861 | 0.889 | 0.276 | 0.172 | 0.637 | 74.27 | 2084 | 368.0 | 3.2 | 0.0000 |
| yandex_speechkit | 10 | 0.113 | 0.045 | 0.963 | 0.625 | 0.469 | 0.100 | 0.100 | 0.085 | 9.62 | — | — | — | 0.0492 |
| yandex_speechkit_v3 | 10 | 0.107 | 0.041 | 0.963 | 0.625 | 0.469 | 0.000 | 0.100 | 0.070 | 8.16 | — | — | — | 0.0492 |


Примечание: API-модели прогнаны на 10 отрезках (3 исходных + 7 дополнительных, 19.69 мин), кроме `openrouter_chirp3` (остался n=3 по указанию владельца; 6.13 мин). Стоимость указана за фактическую выборку (10 отрезков); за час: Deepgram $0.46, OpenAI $0.36, Scribe $0.22, OpenRouter GPT-4o $0.21, Yandex $0.15, Chirp-3 $0.96, Azure $1.00, Deepgram Medical ~$0.55, MAI-Transcribe-2.5 ~$0.10. На 10 отрезках `deepgram_nova3_plain` оказался хуже базового `deepgram_nova3` (0.113 vs 0.096), а `critical recall = 0` у plain связан с форматом чисел/единиц без пунктуации.

## Новые модели и варианты параметров (2026-12-20)

- **`gigaam_v4_rnnt`** (29 отрезков, transformers `ai-sage/GigaAM-v4` revision=rnnt, CPU fp32): **WER 0.082**, CER 0.033, term recall 0.981, critical recall 0.847, critical precision 1.000, negation missing 0.103, RTF 0.121, latency p50 13.11 s, peak RAM 3006 MB, CPU 196 %, cold load 5.4 s; MIT. Лучший результат по всем основным метрикам.
- **`gigaam_v4_ctc`** (29): WER 0.085, CER 0.030, term recall 0.962, critical recall 0.840, RTF 0.119, latency p50 12.64 s, peak RAM 3104 MB, CPU 196 %, cold load 10.1 s; MIT.
- **`deepgram_nova3_medical`** (10): WER 0.137, CER 0.077, term recall 1.000, critical recall 0.406, RTF 0.022, p50 2.63 с; на 3 исходных отрезках было WER 0.174 (усечение на `onco-s1-01`), на 7 новых — 0.121; обычный `deepgram_nova3` на тех же 10 — WER 0.096.
- **`deepgram_nova3` без diarization/punctuation/smart_format** (`deepgram_nova3_plain`, 10): WER **0.113** против 0.096 у базового `deepgram_nova3`, CER 0.074 против 0.042, critical recall 0.000 против 0.506; на 3 исходных отрезках было 0.041 против 0.053. На расширенной выборке plain хуже — улучшение на 3 отрезках оказалось особенностью выборки; оставлять дефолтный режим (diarize/punctuate/smart_format).
- **`cohere_transcribe_v2`** (`cohere/transcribe-2` через OpenRouter): **не поддерживает русский** — `400 Unsupported language: 'ru'` (14 языков без русского); проба без `language` (auto) вернула транслитерированную бессмыслицу. В сравнение WER не включена.

## Yandex SpeechKit v3 (2026-12-21)

- **`yandex_speechkit_v3`** (10 отрезков, gRPC v3 `AsyncRecognizer.RecognizeFile`, модель `deferred-general`, API-ключ сервисного аккаунта `stt-benchmark` с ролью `ai.speechkit-stt.user`): WER **0.107**, CER 0.041, term recall 0.963, critical recall 0.625, critical precision 0.469, negation missing 0.000, negation extra 0.100, RTF 0.070, p50 8.16 с, стоимость $0.0492 (~$0.15/час).
- Для сравнения `yandex_speechkit` (v1, sync recognize) на тех же 10 отрезках: WER 0.113, CER 0.045, term recall 0.963, critical recall 0.625, RTF 0.085, p50 9.62 с. v3 немного точнее и быстрее при той же цене.
- Стриминг `Recognizer.RecognizeStreaming`: теги `general` и `general:rc` вернули одинаковый текст (сейчас это одна и та же модель).
- Учитывали `final_refinement.normalized_text`: при включённой нормализации v3 отдаёт числа в числовом виде только в этом событии; если брать сырые `final`, WER и critical recall занижаются (числа приходят словами).

## Дополнение: GigaAM Multilingual v2, whisper coriollon, MAI-Transcribe-2.5

- **`gigaam_multilingual_v2_rnnt`** (29 отрезков, transformers `ai-sage/GigaAM-Multilingual-v2`, revision=rnnt, CPU fp32, язык ru): **WER 0.0725** (лучший), CER 0.0305, term recall 1.000, critical recall 0.847, critical precision ~1.0, negation missing 0.069, RTF 0.419, p50 44.3 с, peak RAM 6670 MB, CPU 198 %, load 6.0 с; MIT. Качество лучше, но RTF 0.419 > 0.3 и память ближе к лимиту — подходит для batch-режима, не для финального realtime-критерия.
- **`whisper_coriollon`** (`whisper-coriollon-ct2-int8`, 29): WER 0.148, CER 0.091, term recall 0.981, critical recall 0.045, critical precision 0.125, negation missing 0.310, RTF 0.517, p50 60.9 с, peak RAM 1720 MB, CPU 362 %, load 6.0 с. На нашем медицинском наборе уступил `whisper_podlodka` по WER (.127) и резко просел по critical-числам (вероятно формат чисел/единиц).
- **`microsoft_mai_transcribe_2_5`** (10 отрезков, OpenRouter): WER **0.086** (лучший среди API на 10 отрезках), CER 0.031, term recall 1.000, critical recall 0.750, negation missing 0.300, RTF 0.035, p50 3.86 с, стоимость $0.0329; на 3 исходных было 0.091.
- **`elevenlabs/scribe-v3-live`**: на OpenRouter отсутствует — `400 Model elevenlabs/scribe-v3-live does not exist`; в каталоге OpenRouter есть только `elevenlabs/scribe-v2` и `elevenlabs/scribe-v2-medical`. Live-вариант к тому же потоковый и в публичном RU-лидерборде слабее batch (3.8 % vs 2.4 %); для batch нужен `scribe-v3` с прямым ключом ElevenLabs либо `scribe-v2-medical` через OpenRouter.
- **Parakeet Ultra** — опционально, не прогонялась (модель не установлена на VM).

## Вердикты по моделям

- **`gigaam_v4_rnnt` — primary-кандидат:** лучший WER 0.082, CER 0.033, term recall 0.981, critical recall 0.847, critical precision 1.000, RTF 0.121 (<0.3), peak RAM 3006 MB (<7.6 GB), CPU 196 %, cold load 5.4 с; MIT.
- **`gigaam_v4_ctc` — fallback-кандидат:** WER 0.085, CER 0.030, term recall 0.962, critical recall 0.840, RTF 0.119, peak RAM 3104 MB, cold load 10.1 с; MIT.
- **`gigaam_v3_e2e_rnnt`:** WER 0.110, CER 0.047, term recall 0.949, critical recall 0.722, RTF 0.097, peak RAM 2038 MB — уступает v4 по качеству; оставить как проверенный резерв/для сравнения.
- **`gigaam_v3_e2e_ctc`:** WER 0.130, RTF 0.083, peak RAM 2026 MB, critical recall 0.771; MIT.
- `whisper_podlodka`: WER 0.127, term recall 0.981 (лучший у v3), critical recall 0.608, negation missing 0.414, RTF 0.503 (>0.3), peak RAM 1716 MB, CPU 364 % — не проходит по RTF для финальной модели.
- `whisper_turbo`: WER 0.148, лучшая critical recall 0.861, RTF 0.637 (>0.3), peak RAM 2084 MB, CPU 368 % — слишком медленная для финального CPU-пайплайна.
- `parakeet_v3`: WER 0.203, CER 0.099, critical recall 0.613, RTF 0.128, peak RAM 3592 MB — уступает GigaAM.
- `t_one`: WER 0.245, CER 0.123, critical recall 0, RTF 0.081, peak RAM 5367 MB — не рекомендован.
- `vosk_small`: WER 0.381, RTF 0.063, peak RAM 463 MB, critical recall 0 — только ультра-лёгкий baseline.
- API (n=10): MAI-Transcribe-2.5 0.086 (лучший), Deepgram base 0.096, OpenRouter GPT-4o 0.106, OpenAI GPT-4o 0.108, Deepgram plain 0.113, Yandex 0.113, Azure 0.116, Scribe v2 0.127, Deepgram Medical 0.137; `openrouter_chirp3` (n=3) 0.110. Deepgram/Azure/MAI — облачные кандидаты при допустимости 152-ФЗ/PHI; для self-hosted primary не выбираются.

## Эксперименты по улучшению (одно изменение на прогон)

| эксперимент | base | изменение | WER | CER | term recall | critical recall / precision | RTF | latency p50, с | вывод |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| Hotwords + initial_prompt | `whisper_podlodka` (29) | глоссарий `medical_terms.yaml` + prompt | 0.127 → **1.000** | 0.066 → 1.000 | 0.981 → 0.000 | 0.608/0.686 → 0/0 | 0.503 → 0.442 | 61.35 → 49.55 | 17/29 пустых, остальные только пунктуация; не использовать |
| Two-pass | `whisper_podlodka` (29) | draft GigaAM RNNT → Whisper с draft в initial_prompt | 0.127 → **0.354** | 0.066 → 0.314 | 0.981 → 0.724 | 0.608/0.686 → 0.505/0.618 | 0.503 → 0.587 | 61.35 → 72.95 (вкл. draft) | WER +22.7 п.п., 3 новых critical-токена; не использовать |
| Chunking 30 с / overlap 3 с | `gigaam_v3_e2e_rnnt` (29) | клиентские чанки 30 с/3 с | 0.110 → **0.135** | 0.047 → 0.072 | 0.949 → 0.987 | 0.722/0.877 → 0.596/0.771 | 0.097 → 0.105 | 10.60 → 12.25 | WER +2.5 п.п., critical recall −12.6 п.п.; оставить внутренний режим сервиса |
| LLM-коррекция | `gigaam_v3_e2e_rnnt` (29) | production `TranscriptionCorrector` | 0.110 → **0.094** | 0.047 → 0.042 | 0.949 → 0.962 | 0.722/0.877 → 0.722/0.877 | 0.097 → 0.157 | 10.60 → 17.68 | WER −1.6 п.п., CER лучше; 28/29 изменены, 0 новых critical-токенов, нет раздутых ответов; опционально |
| Параметры Deepgram | `deepgram_nova3` (10) | выкл. diarize/punctuate/smart_format | 0.096 → **0.113** | 0.042 → 0.074 | 1.000 → 1.000 | 0.506/0.625 → 0/0 | 0.023 → 0.021 | 2.65 → 2.30 | на 10 отрезках plain хуже (было 0.041 vs 0.053 на 3); оставить дефолты |
| Диаризация «Врач/Пациент» | — | 10 диалогов | — | — | — | — | — | — | не выполнена: в наборе 29 монологов, нет 10 диалогов |

## Адаптация моделей (шум, диалоги, термины)

- **Открытые веса, дообучение на аудио+тексте:** GigaAM v4 RNN-T/CTC и Multilingual v2 (MIT; рецепты CTC/RNN-T/SSL на PyTorch Lightning в `salute-developers/GigaAM`), Whisper (MIT; Hugging Face/LoRA, CT2), Parakeet v3 (CC-BY-4.0; NeMo), T-One (Apache-2.0; открытая архитектура, меньше готовых рецептов), Vosk (Kaldi-рецепты, практически нецелесообразно).
- **Только текстовая адаптация без дообучения весов:** Whisper `initial_prompt` (осторожно: на Podlodka prompt с hotwords дал 17/29 пустых ответов), LLM-пост-коррекция (WER 0,110 → 0,094 на GigaAM v3 RNN-T), keyterms/phrase list: Deepgram Nova-3 (~100 терминов), ElevenLabs Scribe v2 (до 1000 batch), Azure/MAI-Transcribe-2.5 phrase list (MAI в Azure — до 10 000 слов), OpenAI `prompt`/`keywords` (~224 токена), Yandex SpeechKit — расширение модели по запросу провайдера.
- **Диаризация для будущих диалогов:** Deepgram (`diarize=true`), ElevenLabs, Azure — в API; для self-hosted — внешний модуль (pyannote.audio/NeMo) к GigaAM/Whisper.
- **Приоритет для дообучения:** GigaAM v4/Multilingual v2 (основной, MIT, русскоязычный), Whisper (второй, GPU); Parakeet v3 — альтернатива; облачные API — fallback и keyterms. Для шумного среза и диалогов нужны отдельные данные с согласиями, отложенная выборка и контроль critical recall/negation.

## Рекомендация по выбору модели

- **Primary (realtime/CPU-бюджет RTF<0.3):** `gigaam_v4_rnnt` — WER 0.082, RTF 0.121, peak RAM 3006 MB.
- **Batch-вариант с лучшим WER:** `gigaam_multilingual_v2_rnnt` — WER 0.0725, term recall 1.000, но RTF 0.419 и peak RAM 6670 MB; использовать, если допустим batch и можно ускорить (ONNX int8) — это отдельная проверка.
- **Fallback:** `gigaam_v4_ctc` (self-hosted); облачный fallback при допустимости 152-ФЗ/PHI — `microsoft_mai_transcribe_2_5` (WER 0.086 на 10 отрезках, $0.10/ч) или `deepgram_nova3` (WER 0.096 на 10 отрезках, дефолтный режим).
- **Post-processing:** LLM-коррекцию можно включать опционально (по замеру на v3 RNNT WER 0.110→0.094), с контролем latency/стоимости и галлюцинаций; проверить на v4.
- Ограничения: у v4 остаются negation errors (missing 0.103); глоссарий 9 терминов ограничен — критерий «WER медтерминов ≤12 %» нужно подтвердить на расширенном глоссарии/датасете. Решение в RFC и `models.stt` не зафиксировано — ждёт подтверждения владельца.

## Артефакты и воспроизводимость

- Исходные JSONL/MD-результаты по моделям и экспериментам — в каталоге `results/` (не коммитится, генерируется харнессом).
- Эксперименты: `bench.cli` + скрипты `run_experiment.py` / LLM-коррекция; сводки — в таблицах выше.
- IAA и адъюдикация: [reports/annotation-iaa.md](annotation-iaa.md).
- Манифест набора: [dataset/medical_gold/manifest.yaml](../dataset/medical_gold/manifest.yaml).

## Источники и этика

- **Источники.** Материал собран из пяти публичных записей врачебных конференций на RuTube:
  - [УЗ-диагностика 2025, часть 1](https://rutube.ru/video/a2df003fe1ae64a63fa733a0933fe895/)
  - [УЗ-диагностика 2025, часть 2](https://rutube.ru/video/0644748adc598896ac47a81dbde7c55e/)
  - [Кардиология-2025](https://rutube.ru/video/c7cbfc83c02797572cb1b27860677e66/)
  - [II Московская онкологическая конференция, 1-я сессия (2024)](https://rutube.ru/video/e4a9d92887106a8aa0235c2e0b75cef1/)
  - [Педиатрия будущего](https://rutube.ru/video/f1fbb187fca4ad09ff493701d5f21119/)
- **Использование.** Короткие фрагменты (1,5–3 минуты) используются только для исследовательской оценки качества распознавания речи; источник и таймкоды указаны в `dataset/medical_gold/manifest.yaml`.
- **Что не публикуется.** Аудиозаписи и полные эталонные расшифровки остаются локальными и не распространяются; в репозитории публикуются только метаданные, код, агрегированные метрики и короткие иллюстративные цитаты. Имена и голоса дикторов обезличены; идентификация личности не проводится.
- **Удаление по запросу.** Если вы являетесь правообладателем записи или диктором и хотите удалить фрагмент либо исправить данные, напишите на [info@lissa-health.com](mailto:info@lissa-health.com) — соответствующие материалы будут удалены или скорректированы.
- **Коммерческое использование.** Для использования расшифровок или аудио за пределами исследовательской оценки требуется отдельное согласие правообладателя.

