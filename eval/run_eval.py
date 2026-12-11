"""SiteGuard evaluation: AI PPE check vs hand labels (and vs the manual checklist baseline).

    uv run python eval/run_eval.py                 # all images in data/eval/labels.csv
    uv run python eval/run_eval.py --limit 5       # quick check
    uv run python eval/run_eval.py --no-foundry    # skip uploading to Foundry

For each labelled image: privacy filter -> Foundry vision model (same prompt as the app) ->
compare. Metrics are per image ("does this photo contain at least one worker without a
helmet / vest?"), which is what triggers an incident in SiteGuard, plus count error.

Outputs eval/results/results.md, predictions.jsonl, summary.json. Unless --no-foundry, the
predictions are also uploaded to the Foundry project as a dataset and as an evaluation run
(Foundry portal > Evaluations), so the team can show them in the project.
"""

from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.config import get_settings  # noqa: E402
from app.privacy import filter_photo  # noqa: E402

LABELS = ROOT / "data" / "eval" / "labels.csv"
IMAGES = ROOT / "data" / "eval" / "images"
BASELINE = ROOT / "data" / "eval" / "manual_baseline.csv"
OUT = ROOT / "eval" / "results"


def prf(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "precision": round(p, 3), "recall": round(r, 3),
            "f1": round(f, 3)}


def score(rows: list[dict]) -> dict:
    out = {}
    for key, label_col, pred_col in (("helmet", "no_helmet", "workers_without_helmet"),
                                     ("vest", "no_vest", "workers_without_vest")):
        tp = sum(1 for r in rows if r["label"][label_col] > 0 and r["pred"][pred_col] > 0)
        fp = sum(1 for r in rows if r["label"][label_col] == 0 and r["pred"][pred_col] > 0)
        fn = sum(1 for r in rows if r["label"][label_col] > 0 and r["pred"][pred_col] == 0)
        tn = len(rows) - tp - fp - fn
        out[key] = {**prf(tp, fp, fn), "tn": tn,
                    "count_mae": round(statistics.mean(
                        abs(r["label"][label_col] - r["pred"][pred_col]) for r in rows), 2)}
    out["workers_count_mae"] = round(statistics.mean(
        abs(r["label"]["workers"] - r["pred"]["workers_visible"]) for r in rows), 2)
    labelled = [r for r in rows if r["label"]["outdoor"] is not None]
    out["outdoor_accuracy"] = round(statistics.mean(
        float(r["label"]["outdoor"] == r["pred"]["outdoor"]) for r in labelled), 3) if labelled else None
    lat = sorted(r["pred"].get("_latency_s", 0) for r in rows)
    out["latency_mean_s"] = round(statistics.mean(lat), 2)
    out["latency_p95_s"] = lat[min(len(lat) - 1, int(0.95 * len(lat)))]
    tok = [r["pred"].get("_tokens") or 0 for r in rows]
    out["tokens_mean"] = round(statistics.mean(tok)) if any(tok) else None
    out["n_images"] = len(rows)
    return out


def summarise(rows: list[dict]) -> dict:
    """Headline metrics on workplace photos; the full labelled set is reported alongside."""
    work = [r for r in rows if not r["label"].get("scope", "workplace").startswith("off_domain")]
    out = score(work)
    out["all_labelled"] = score(rows)
    out["excluded"] = [{"photo": r["filename"], "reason": r["label"]["scope"]} for r in rows
                       if r not in work]
    return out


def load_labels(limit: int | None) -> list[dict]:
    rows = []
    with LABELS.open() as fh:
        for r in csv.DictReader(fh):
            if not r.get("filename") or r["filename"].startswith("#"):
                continue
            rows.append({"filename": r["filename"], "workers": int(r["workers"]),
                         "scope": (r.get("scope") or "workplace").strip(),
                         "no_helmet": int(r["no_helmet"]), "no_vest": int(r["no_vest"]),
                         # blank = not labelled (the metric is then skipped)
                         "outdoor": None if not r["outdoor"].strip()
                         else r["outdoor"].strip().lower() in ("1", "true", "yes", "y")})
    return rows[:limit] if limit else rows


def baseline_table() -> list[str]:
    if not BASELINE.exists():
        return ["_No manual baseline yet: fill data/eval/manual_baseline.csv "
                "(see docs/baseline_protocol.md)._"]
    with BASELINE.open() as fh:
        rows = [r for r in csv.DictReader(fh) if r.get("method")]
    if not rows:
        return ["_manual_baseline.csv is empty._"]
    by: dict[str, list] = {}
    for r in rows:
        by.setdefault(r["method"], []).append(r)
    lines = ["| Method | Sites | Minutes per site audit (mean) | Minutes per incident report (mean) |",
             "|---|---|---|---|"]
    for m, rs in by.items():
        a = statistics.mean(float(r["minutes_audit"]) for r in rs)
        b = statistics.mean(float(r["minutes_report"]) for r in rs)
        lines.append(f"| {m} | {len(rs)} | {a:.1f} | {b:.1f} |")
    return lines


def write_markdown(summary: dict, rows: list[dict], model: str) -> None:
    misses = [r for r in rows if (r["label"]["no_helmet"] > 0) != (r["pred"]["workers_without_helmet"] > 0)
              or (r["label"]["no_vest"] > 0) != (r["pred"]["workers_without_vest"] > 0)]
    h, v = summary["helmet"], summary["vest"]
    md = [
        f"# SiteGuard evaluation results",
        "",
        f"- Run: {datetime.now():%Y-%m-%d %H:%M} · model deployment `{model}` (Microsoft Foundry)",
        f"- Images: {summary['n_images']} labelled public construction photos (data/eval/labels.csv)",
        "- Unit: per photo, \"at least one worker without helmet / vest\"",
        "",
        "## PPE detection",
        "",
        "| Check | Precision | Recall | F1 | TP | FP | FN | TN | Count MAE |",
        "|---|---|---|---|---|---|---|---|---|",
        f"| Missing helmet | {h['precision']} | {h['recall']} | {h['f1']} | {h['tp']} | {h['fp']} | {h['fn']} | {h['tn']} | {h['count_mae']} |",
        f"| Missing vest | {v['precision']} | {v['recall']} | {v['f1']} | {v['tp']} | {v['fp']} | {v['fn']} | {v['tn']} | {v['count_mae']} |",
        "",
        *( [f"- Excluded from the headline (shown below): " + "; ".join(f"{e['photo']} ({e['reason']})" for e in summary.get("excluded", []))]
           if summary.get("excluded") else []),
        *( [f"- On all {summary['all_labelled']['n_images']} labelled photos: missing helmet P {summary['all_labelled']['helmet']['precision']} / R {summary['all_labelled']['helmet']['recall']}, missing vest P {summary['all_labelled']['vest']['precision']} / R {summary['all_labelled']['vest']['recall']}"]
           if summary.get("all_labelled") else []),
        f"- Worker count MAE: {summary['workers_count_mae']}"
        + (f" · outdoor/indoor accuracy: {summary['outdoor_accuracy']}" if summary.get("outdoor_accuracy") is not None else ""),
        f"- Latency per photo: mean {summary['latency_mean_s']} s, p95 {summary['latency_p95_s']} s"
        + (f" · mean tokens {summary['tokens_mean']}" if summary.get("tokens_mean") else ""),
        "",
        "## Time: AI-assisted vs manual checklist",
        "",
        *baseline_table(),
        "",
        f"## Disagreements ({len(misses)})",
        "",
        "| Photo | Label (workers / no helmet / no vest) | AI (workers / no helmet / no vest / unclear) |",
        "|---|---|---|",
        *[f"| {r['filename']} | {r['label']['workers']} / {r['label']['no_helmet']} / {r['label']['no_vest']} | "
          f"{r['pred']['workers_visible']} / {r['pred']['workers_without_helmet']} / "
          f"{r['pred']['workers_without_vest']} / {r['pred'].get('workers_unclear', 0)} |" for r in misses],
    ]
    (OUT / "results.md").write_text("\n".join(md) + "\n")


def save_to_app(summary: dict, model: str, dataset: str) -> None:
    """Store the run so SiteGuard's "AI accuracy" page shows the measured numbers."""
    from app.db import session_factory
    from app.models import EvalRun

    baseline = {}
    if BASELINE.exists():
        with BASELINE.open() as fh:
            for r in csv.DictReader(fh):
                if r.get("method"):
                    b = baseline.setdefault(r["method"], {"sites": 0, "audit": 0.0, "report": 0.0})
                    b["sites"] += 1
                    b["audit"] += float(r["minutes_audit"])
                    b["report"] += float(r["minutes_report"])
        baseline = {m: {"sites": b["sites"], "minutes_audit": round(b["audit"] / b["sites"], 1),
                        "minutes_report": round(b["report"] / b["sites"], 1)} for m, b in baseline.items()}
    try:
        with session_factory()() as db:
            db.add(EvalRun(model=model, dataset=dataset, n_images=summary["n_images"],
                           metrics={**summary, "time_baseline": baseline}))
            db.commit()
        print("Saved to the SiteGuard database (AI accuracy page).")
    except Exception as exc:  # noqa: BLE001
        print(f"[warn] could not save the run to the app database: {exc}")


def upload_to_foundry(rows: list[dict], summary: dict) -> None:
    """Dataset + evaluation run in the Foundry project (best effort)."""
    from app.foundry import openai_client, project_client

    version = datetime.now().strftime("%Y%m%d%H%M%S")
    try:
        ds = project_client().datasets.upload_file(
            name="siteguard-eval-predictions", version=version,
            file_path=str(OUT / "predictions.jsonl"))
        print(f"Foundry dataset: {ds.name} v{ds.version}")
    except Exception as exc:  # noqa: BLE001
        print(f"[warn] dataset upload failed: {exc}")

    items = [{"item": {
        "photo": r["filename"],
        "label_no_helmet": str(r["label"]["no_helmet"] > 0).lower(),
        "pred_no_helmet": str(r["pred"]["workers_without_helmet"] > 0).lower(),
        "label_no_vest": str(r["label"]["no_vest"] > 0).lower(),
        "pred_no_vest": str(r["pred"]["workers_without_vest"] > 0).lower(),
    }} for r in rows]
    props = {k: {"type": "string"} for k in items[0]["item"]}
    try:
        oc = openai_client()
        ev = oc.evals.create(
            name="SiteGuard PPE detection",
            data_source_config={"type": "custom", "item_schema": {
                "type": "object", "properties": props, "required": list(props)},
                "include_sample_schema": False},
            testing_criteria=[
                {"type": "string_check", "name": "helmet_correct", "operation": "eq",
                 "input": "{{item.pred_no_helmet}}", "reference": "{{item.label_no_helmet}}"},
                {"type": "string_check", "name": "vest_correct", "operation": "eq",
                 "input": "{{item.pred_no_vest}}", "reference": "{{item.label_no_vest}}"},
            ],
        )
        run = oc.evals.runs.create(
            ev.id, name=f"run-{version}",
            metadata={"helmet_f1": str(summary["helmet"]["f1"]), "vest_f1": str(summary["vest"]["f1"])},
            data_source={"type": "jsonl", "source": {"type": "file_content", "content": items}})
        print(f"Foundry evaluation: {ev.id} run {run.id} (see Foundry portal > Evaluations)")
    except Exception as exc:  # noqa: BLE001
        print(f"[warn] Foundry evaluation upload failed: {exc}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int)
    ap.add_argument("--no-foundry", action="store_true")
    ap.add_argument("--workers", type=int, default=6, help="photos analysed in parallel")
    ap.add_argument("--rescore", action="store_true",
                    help="recompute metrics from eval/results/predictions.jsonl (no model calls)")
    ap.add_argument("--dataset", default="Labelled public construction photos (data/eval/labels.csv)")
    args = ap.parse_args()

    s = get_settings()
    if not s.foundry_project_endpoint:
        raise SystemExit("Evaluation needs Microsoft Foundry: run ./infra/deploy.sh core first.")
    from app.tools.analyze_image import analyze_jpeg

    labels = load_labels(args.limit)
    if args.rescore:
        preds = {json.loads(line)["filename"]: json.loads(line)["pred"]
                 for line in (OUT / "predictions.jsonl").read_text().splitlines() if line.strip()}
        rows = [{"filename": lab["filename"], "label": lab, "pred": preds[lab["filename"]]}
                for lab in labels if lab["filename"] in preds]
        summary = summarise(rows)
        (OUT / "summary.json").write_text(json.dumps(summary, indent=2))
        write_markdown(summary, rows, s.model_deployment)
        save_to_app(summary, s.model_deployment, args.dataset)
        print(json.dumps({k: summary[k] for k in ("helmet", "vest", "n_images")}, indent=1))
        return
    if not labels:
        raise SystemExit(f"No labels in {LABELS}. See data/eval/README.md.")
    OUT.mkdir(parents=True, exist_ok=True)
    from concurrent.futures import ThreadPoolExecutor

    def one(lab):
        path = IMAGES / lab["filename"]
        if not path.exists():
            print(f"[skip] missing {path.name}")
            return None
        jpeg = filter_photo(path.read_bytes()).jpeg  # same privacy filter as the app
        for attempt in range(4):
            try:
                pred = analyze_jpeg(jpeg)
                print(f"{lab['filename']}: label helmet/vest {lab['no_helmet']}/{lab['no_vest']} · "
                      f"AI {pred['workers_without_helmet']}/{pred['workers_without_vest']} "
                      f"({pred['_latency_s']} s)", flush=True)
                return {"filename": lab["filename"], "label": lab, "pred": pred}
            except Exception as exc:  # noqa: BLE001 - rate limits on low quota
                print(f"  retry {path.name}: {str(exc)[:120]}", flush=True)
                time.sleep(10 * (attempt + 1))
        return None

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        rows = [r for r in pool.map(one, labels) if r]
    if not rows:
        raise SystemExit("No images evaluated.")
    summary = summarise(rows)
    with (OUT / "predictions.jsonl").open("w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2))
    write_markdown(summary, rows, s.model_deployment)
    print(json.dumps(summary, indent=2))
    print(f"Wrote {OUT / 'results.md'}")
    save_to_app(summary, s.model_deployment, args.dataset)
    if not args.no_foundry:
        upload_to_foundry(rows, summary)


if __name__ == "__main__":
    main()
