# STT Benchmark

[![tests](https://github.com/Lissa-Health/stt-benchmark/actions/workflows/tests.yml/badge.svg)](https://github.com/Lissa-Health/stt-benchmark/actions/workflows/tests.yml)

Воспроизводимый бенчмарк-харнесс для распознавания речи на русской медицинской речи.
Одна процедура, один формат результатов и один набор метрик для self-hosted моделей
и API-провайдеров.

Создан для работ этапа 1 по распознаванию речи в рамках НИОКР, поддержанного ФСИ
(см. [Финансирование и поддержка](#финансирование-и-поддержка)).

## Что измеряется

| Метрика | Зачем нужна |
|---|---|
| WER / CER | общая точность после консервативной русской нормализации |
| `critical_recall` / `critical_precision` | числа с единицами, дозировки, проценты — то, что клиницист не может потерять |
| `term_recall` | медицинские термины из референса должны сохраниться |
| `negation_missing` / `negation_extra` | «не повышена» не должно превратиться в «повышена» |
| latency, RTF, RAM | реализуемость на CPU; RAM и время загрузки берутся у локального сервиса |
| cost | `price_per_minute × duration` для API-моделей |

Сырой транскрипт всегда сохраняется рядом с метриками и никогда ими не заменяется.

## Архитектура

```
dataset/manifest.yaml ──► Runner ──► adapter (local HTTP | API | mock)
                             │                │
config/models.yaml ──────────┘                ▼
                                     TranscriptionResult
                                             │
                     ┌───────────────────────┼─────────────────────────┐
                     ▼                       ▼                         ▼
                 WER / CER          medical metrics          latency / RTF / RAM
                     └───────────────────────┼─────────────────────────┘
                                             ▼
                                    results/run.jsonl
                                             │
                                             ▼
                                    results/report.md
```

- **Один контракт адаптера.** Любая модель возвращает один и тот же `TranscriptionResult`.
- **Локальные модели** вызываются через HTTP API `stt-service` (`POST /transcribe`);
  веса и память принадлежат сервису, харнесс только измеряет.
- **API-модели** — тонкие REST-адаптеры (Deepgram, Azure Speech, OpenAI, Yandex SpeechKit,
  OpenRouter). Они включаются только при наличии ключа провайдера в окружении; ключи
  никогда не попадают в конфиги или результаты.
- **Возобновляемость.** Ключ строки — конфиг модели + хеш аудио + референс; повторный
  запуск пропускает завершённое и ретраит только ошибки.
- **PHI-гейт.** Записи манифеста с `consent`, отличным от `deidentified|synthetic|partner`,
  отклоняются до любого запроса.

## Установка и запуск

```bash
python3 -m pip install -r requirements.txt   # pyyaml, requests

python3 -m bench.cli list-models             # configured / not-configured
python3 -m bench.cli validate-dataset
python3 -m bench.cli run --model mock --out results/mock.jsonl
python3 -m bench.cli report --input results/mock.jsonl
python3 -m unittest discover -s tests        # 14 тестов, без сети и ключей
```

`list-models` помечает API-модели как `not-configured`, пока не выставлен их ключ.

## Как добавить модель

1. Добавьте запись в `config/models.yaml`:

```yaml
- id: my_model
  kind: local_http            # local_http | api | mock
  endpoint: ${STT_SERVICE_URL:-http://127.0.0.1:9090}
  model: my_model_name
  language: ru
```

Для нового провайдера реализуйте `Adapter.transcribe` в `bench/adapters/` и
зарегистрируйте его в `registry.py` (или в `api.py` для REST-провайдера).

## Датасет

`dataset/manifest.yaml` описывает аудио и референсы:

```yaml
audio_root: audio
items:
  - id: ultrasound-001
    file: ultrasound-001.m4a
    ref: refs/ultrasound-001.txt   # опционально, но нужно для WER
    domain: ultrasound
    consent: deidentified
    duration_s: 140.14
```

Аудио никогда не коммитится. Используйте деперсонализированные записи с согласием;
харнесс проверяет это гейтом. Протокол разметки и inter-annotator agreement относятся
к процессу исследования, а не к этому репозиторию.

## Отчёты

Материалы исследования на медицинском наборе (декабрь 2026):

- [Научно-популярный отчёт: бенчмарк STT на русской медицинской речи](reports/benchmark-report.md) — данные, легенда метрик, методика, результаты и рекомендации.
- [Технические таблицы всех прогонов](reports/results-tables.md) — локальные модели, облачные API, эксперименты.
- [Разметка эталонов, IAA и адъюдикация](reports/annotation-iaa.md).
- [Описание медицинского золотого набора](dataset/medical_gold/README.md).

Коротко: на 29 отрезках (58,24 мин) из 5 врачебных конференций лучший баланс качества и скорости на CPU показала **GigaAM v4 RNN-T** (WER 8,2 %, RTF 0,121, 3,0 ГБ RAM), лучшее качество — **GigaAM Multilingual v2 RNN-T** (WER 7,25 %, batch), лучший облачный API на 10 отрезках — **Microsoft MAI-Transcribe-2.5** (WER 8,6 %, ~$0,10/час).

### Источники и этика

Материал собран из пяти публичных записей врачебных конференций (RuTube): [УЗ-диагностика 2025, ч. 1](https://rutube.ru/video/a2df003fe1ae64a63fa733a0933fe895/), [ч. 2](https://rutube.ru/video/0644748adc598896ac47a81dbde7c55e/), [Кардиология-2025](https://rutube.ru/video/c7cbfc83c02797572cb1b27860677e66/), [Онкология-2024, 1-я сессия](https://rutube.ru/video/e4a9d92887106a8aa0235c2e0b75cef1/), [Педиатрия будущего](https://rutube.ru/video/f1fbb187fca4ad09ff493701d5f21119/). Аудио и полные расшифровки не публикуются и остаются локальными; имена дикторов обезличены. Удаление по запросу — [info@lissa-health.com](mailto:info@lissa-health.com). Подробнее — в [reports/README.md](reports/README.md#источники-и-этика).

## Результаты

`results/run.jsonl` — одна строка на модель × аудио: текст, референс, метрики,
латентность, RTF, метаданные, ошибка (если была) и стоимость. `bench.cli report`
собирает из этого Markdown-таблицу.

## Финансирование и поддержка

<img src="assets/fasie-logo.svg" alt="Фонд содействия инновациям" width="220">

Работа выполнена при поддержке Фонда содействия инновациям (ФСИ) в рамках
программы «Старт-ИИ-1». Логотип Фонда является товарным знаком Фонда,
используется в соответствии с договором о гранте и не покрывается лицензией
репозитория.

## Лицензия

Код распространяется по [Apache License 2.0](LICENSE). Документация и форматы
данных — по CC BY 4.0, если не указано иное. См. [NOTICE](NOTICE).
