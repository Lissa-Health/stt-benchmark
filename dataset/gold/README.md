# Golden literary audio set

Audiobook excerpts from `/src/lissa-health/stt-benchmark/audio` aligned with the
published book text. Each item is a cut segment (16 kHz mono WAV) plus the exact
reference text of the fragment (`ref.txt`).

## Items

| id | book | reader | segment |
|---|---|---|---|
| `musashi-kniga-pyati-kolets-08` | Миямото Мусаси. Книга пяти колец | Александр Ф. Скляр | 106.6 s, «Достоинства стратегии длинного меча» |
| `abramov-grani-1961-05` | Борис Абрамов. Грани Агни-Йоги. 1961 | BIGBAG | 280.6 s, трек 005 |
| `pelevin-vozvrashchenie-siney-borody-04` | Виктор Пелевин. Возвращение Синей Бороды | К. Собчак, К. Радциг, М. Лебедев | 255.5 s, трек 04 |
| `pelevin-iskusstvo-legkih-kasaniy-008` | Виктор Пелевин. Искусство лёгких касаний | Сергей Чонишвили | 292.2 s, трек 008 |
| `agni-yoga-ozarenie-1` | Агни Йога. Листы сада Мории. Озарение | аудиокнига | 605.7 s, часть 1 |

Text sources per item are recorded in `manifest.yaml` and in each `meta.json`.

## How it was built

1. Book texts were taken from the sources listed above.
2. The audio was transcribed with `faster-whisper` (small, ru) and the transcript
   was fuzzy-matched against the book text to locate the fragment.
3. The segment boundaries were snapped to sentence boundaries of the book text
   and cut in the middle of the surrounding pauses.
4. Each segment was checked by re-aligning the ASR words of the cut against
   `ref.txt`; no unexplained gaps remained (`meta.json` → `alignment`).

`ref_vs_asr_ratio` is the agreement between the reference and the ASR transcript;
it is limited by ASR errors and by a few places where the book uses digits or
roman numerals that the reader voices as words.

## Rights

The audio and the reference texts are copyrighted. `audio.wav` and `ref.txt` are
gitignored and stay local; only metadata (`manifest.yaml`, `meta.json`) is
versioned.

## Running against it

```bash
python3 -m bench.cli validate-dataset --manifest dataset/gold/manifest.yaml --allow-consent public
python3 -m bench.cli run --manifest dataset/gold/manifest.yaml --allow-consent public --out results/gold.jsonl
```

`public` consent is opt-in: the default loader still accepts only
`deidentified|synthetic|partner`.
