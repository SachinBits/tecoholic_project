# SiteGuard evaluation results

- Run: 2026-12-12 00:53 · model deployment `gpt-5.2` (Microsoft Foundry)
- Images: 48 labelled public construction photos (data/eval/labels.csv)
- Unit: per photo, "at least one worker without helmet / vest"

## PPE detection

| Check | Precision | Recall | F1 | TP | FP | FN | TN | Count MAE |
|---|---|---|---|---|---|---|---|---|
| Missing helmet | 0.615 | 0.533 | 0.571 | 8 | 5 | 7 | 28 | 0.38 |
| Missing vest | 0.857 | 0.75 | 0.8 | 18 | 3 | 6 | 21 | 0.35 |

- Excluded from the headline (shown below): rf100_06.jpg (off_domain: school classroom, not a workplace); rf100_16.jpg (off_domain: school classroom, not a workplace)
- On all 50 labelled photos: missing helmet P 0.615 / R 0.471, missing vest P 0.857 / R 0.75
- Worker count MAE: 0.4
- Latency per photo: mean 6.26 s, p95 10.46 s · mean tokens 1024

## Time: AI-assisted vs manual checklist

_manual_baseline.csv is empty._

## Disagreements (20)

| Photo | Label (workers / no helmet / no vest) | AI (workers / no helmet / no vest / unclear) |
|---|---|---|
| rf100_01.jpg | 3 / 1 / 1 | 3 / 0 / 0 / 0 |
| rf100_03.jpg | 3 / 1 / 1 | 2 / 1 / 0 / 0 |
| rf100_06.jpg | 5 / 5 / 0 | 0 / 0 / 0 / 0 |
| rf100_08.jpg | 3 / 1 / 2 | 2 / 0 / 1 / 0 |
| rf100_10.jpg | 2 / 1 / 0 | 0 / 0 / 0 / 0 |
| rf100_11.jpg | 19 / 1 / 0 | 18 / 0 / 0 / 0 |
| rf100_12.jpg | 2 / 1 / 1 | 1 / 0 / 0 / 0 |
| rf100_15.jpg | 4 / 1 / 0 | 4 / 0 / 0 / 0 |
| rf100_16.jpg | 3 / 3 / 0 | 0 / 0 / 0 / 0 |
| rf100_17.jpg | 12 / 3 / 0 | 6 / 0 / 4 / 0 |
| rf100_19.jpg | 2 / 0 / 1 | 2 / 1 / 2 / 0 |
| rf100_24.jpg | 2 / 0 / 1 | 1 / 0 / 0 / 0 |
| rf100_26.jpg | 1 / 0 / 1 | 0 / 0 / 0 / 0 |
| rf100_28.jpg | 1 / 0 / 1 | 1 / 1 / 1 / 0 |
| rf100_30.jpg | 1 / 0 / 1 | 0 / 0 / 0 / 0 |
| rf100_36.jpg | 3 / 0 / 0 | 2 / 0 / 2 / 0 |
| rf100_39.jpg | 2 / 0 / 0 | 2 / 2 / 0 / 0 |
| rf100_44.jpg | 2 / 0 / 0 | 2 / 0 / 1 / 0 |
| rf100_47.jpg | 2 / 0 / 0 | 2 / 2 / 0 / 0 |
| rf100_50.jpg | 1 / 0 / 0 | 1 / 1 / 0 / 0 |
