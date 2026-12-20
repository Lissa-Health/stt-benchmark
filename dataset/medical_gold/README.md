# Medical golden set (conferences)

Segments cut from public conference recordings on RuTube, prepared for
doctor annotation. Sources, timecodes and deep links are in `manifest.yaml`
and in `meta.json` next to every segment.

| Source (RuTube id) | Conference | Segments |
|---|---|---|
| `a2df003fe1ae64a63fa733a0933fe895` | УЗ-диагностика 2025, часть 1 | 8 |
| `0644748adc598896ac47a81dbde7c55e` | УЗ-диагностика 2025, часть 2 | 9 |
| `e4a9d92887106a8aa0235c2e0b75cef1` | Онкология, II Московская конференция, 1-я сессия | 7 |
| `c7cbfc83c02797572cb1b27860677e66` | Кардиология-2025 | 6 |
| `f1fbb187fca4ad09ff493701d5f21119` | Педиатрия будущего | 8 |
| `44a0d87f5f2d1bdd7559150f1014322f` | Онкология, МВК 2025 (ветеринария) | 6 |

Each segment directory under `audio/medical/rutube/<id>/kit/<seg_id>/` holds:

- `audio.wav` — 16 kHz mono cut;
- `draft.txt` / `ref.txt` — ASR draft and the editable reference;
- `words.json` — word timestamps, absolute and relative to the segment;
- `terms.tsv` — candidate terms, numbers and negations;
- `meta.json` — source URL, absolute offsets, deep link, provisional speaker.

`review.html` and `review.tsv` in each kit are the annotation front end;
`README.md` there is the annotation protocol (Russian).

## Status

- 30 segments were doctor-annotated in the web annotator (2026-12-18..20);
  each `ref.txt` in the kits is the accepted revision (IAA segments adjudicated).
- The manifest lists the **29 accepted** segments. Excluded from the set:
  - `cardio-05` — `status=reject` (Ruslan, 2026-12-20): «очень много шума и
    плохо слышно»; first listener Мелисса М marked `needs_second_listener`
    («Неразборчивая речь [нрзб] - на 1:05-1:09»).
  - `uzd-2025-p1-t07`, `uzd-2025-p1-t08`, `uzd-2025-p2-t05`,
    `uzd-2025-p2-t06`, `uzd-2025-p2-t07`, `onco-s1-07`, `pediatriya-07`,
    `pediatriya-08` — never annotated (not part of the 30 reviewed segments).
- Drafts were machine transcripts (`faster-whisper small`, ru); `draft.txt` is
  kept for history, `ref.txt` is the reviewed reference.
- Speakers are provisional (`spk_XX`); the annotator confirms them.
- Segments flagged with identifiers must be rejected (protocol rule 7).

## Rights and storage

Public conference recordings. Audio and reference texts stay local under
`audio/` (gitignored); only this manifest and metadata are versioned.
`consent: public` is opt-in, so loading requires `--allow-consent public`.

```bash
python3 -m bench.cli validate-dataset --manifest dataset/medical_gold/manifest.yaml --allow-consent public
```
