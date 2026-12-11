import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "run_eval", Path(__file__).resolve().parents[1] / "eval" / "run_eval.py")
run_eval = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run_eval)


def _row(lh, lv, ph, pv):
    return {"label": {"workers": 3, "no_helmet": lh, "no_vest": lv, "outdoor": True},
            "pred": {"workers_visible": 3, "workers_without_helmet": ph,
                     "workers_without_vest": pv, "outdoor": True, "_latency_s": 2.0}}


def test_scoring():
    rows = [_row(1, 0, 1, 0), _row(0, 0, 1, 0), _row(1, 1, 0, 1), _row(0, 0, 0, 0)]
    s = run_eval.score(rows)
    assert s["helmet"]["tp"] == 1 and s["helmet"]["fp"] == 1 and s["helmet"]["fn"] == 1
    assert s["helmet"]["precision"] == 0.5 and s["helmet"]["recall"] == 0.5
    assert s["vest"]["precision"] == 1.0 and s["vest"]["recall"] == 1.0
    assert s["n_images"] == 4
