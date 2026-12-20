# Отчёты бенчмарка STT на медицинской речи

Материалы исследования по распознаванию русской медицинской речи (декабрь 2026).
Код харнесса, конфиги и метаданные набора — в этом репозитории; аудио и эталонные
расшифровки остаются локальными и не публикуются.

| Документ | О чём |
|---|---|
| [benchmark-report.md](benchmark-report.md) | Полный отчёт в научно-популярной форме: данные, метрики с легендой, методика, результаты, выводы и ограничения |
| [results-tables.md](results-tables.md) | Технические таблицы всех прогонов: локальные модели, API, эксперименты, рекомендации |
| [annotation-iaa.md](annotation-iaa.md) | Разметка эталонов, межэкспертное согласие (IAA) и адъюдикация расхождений |

## Коротко

- Набор: 29 фрагментов (58,24 мин, 6 419 слов) из 5 врачебных конференций.
- 11 локальных моделей на CPU и 10 облачных API.
- Лучший баланс качества и скорости для self-hosted — **GigaAM v4 RNN-T** (WER 8,2 %, RTF 0,121, 3,0 ГБ RAM).
- Лучшее качество — **GigaAM Multilingual v2 RNN-T** (WER 7,25 %, но RTF 0,419 и 6,7 ГБ — batch-вариант).
- Лучший облачный API на 10 отрезках — **Microsoft MAI-Transcribe-2.5** (WER 8,6 %, ~$0,10/час).

## Воспроизведение

```bash
python3 -m pip install -r requirements.txt
python3 -m bench.cli validate-dataset --manifest dataset/medical_gold/manifest.yaml --allow-consent public
python3 -m bench.cli run --manifest dataset/medical_gold/manifest.yaml --allow-consent public --model gigaam_v4_rnnt --out results/run.jsonl
python3 -m bench.cli report --input results/run.jsonl --out results/report.md
```
