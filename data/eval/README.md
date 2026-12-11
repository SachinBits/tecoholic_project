# Evaluation set (owner: Member 3)

Goal: 40–50 public construction photos with hand labels, to measure SiteGuard against a manual
checklist.

## 1. Get photos
Use openly licensed sets and keep the licence and source in `labels.csv`:
- Roboflow Universe: "Construction Site Safety" and "Hard Hat Workers" (CC BY 4.0). Download in any
  format; you only need the images.
- Wikimedia Commons, category "Construction workers" (check each file's licence).

Pick a balanced mix: about 1/3 fully compliant, 1/3 missing helmets, 1/3 missing vests, with some
indoor and some outdoor scenes, and some crowded or distant shots (the hard cases). Save the files in
`data/eval/images/` (git-ignored; share them through the team drive).

## 2. Label
For each photo, two members count independently and agree on one row in `labels.csv`:
`workers` (all workers visible), `no_helmet` and `no_vest` (how many are missing each), `outdoor`
(true/false). If you cannot tell whether a person has a helmet, leave them out of `no_helmet`.

## 3. Run
`uv run python eval/run_eval.py` writes `eval/results/results.md` and uploads the run to Foundry.

## 4. Time baseline
Follow `docs/baseline_protocol.md` and fill `manual_baseline.csv`, one row per site and method
(`manual_checklist` or `siteguard`).
