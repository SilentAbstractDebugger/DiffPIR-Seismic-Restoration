#!/usr/bin/env python
"""Check which experiment outputs exist for a profile, verify the original code is unmodified,
and refuse to call incomplete work complete.
  python scripts/validate_outputs.py --profile quick_experiment
  python scripts/validate_outputs.py --check-original
Exit code 0 = everything required for the profile is present."""
import _bootstrap  # noqa: F401
import hashlib
import json
import sys

from src.utils.config import ROOT, common_argparser, config_from_args, path
from src.utils.misc import save_json


def check_original():
    orig = ROOT / "original_diffpir"
    bad = []
    for line in (orig / "ORIGINAL_SHA256SUMS.txt").read_text().splitlines():
        h, f = line.split(maxsplit=1)
        p = orig / f
        if not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest() != h:
            bad.append(f)
    print("original_diffpir unmodified: " + ("YES" if not bad else f"NO - changed/missing: {bad}"))
    return bad


def main():
    ap = common_argparser(__doc__)
    ap.add_argument("--check-original", action="store_true")
    args = ap.parse_args()
    if args.check_original:
        return 1 if check_original() else 0
    cfg = config_from_args(args)
    prof = cfg["profile"]
    res = path(cfg, "results")
    report = {"profile": prof, "checks": [], "missing": []}

    def chk(name, ok, detail=""):
        report["checks"].append({"check": name, "ok": bool(ok), "detail": detail})
        if not ok:
            report["missing"].append(name)
        print(f"[{'OK' if ok else '--'}] {name} {detail}")

    chk("original code unmodified", not check_original())
    for k in cfg["data"]["datasets"]:
        chk(f"processed dataset {k}", (path(cfg, "processed") / k / "sections.npy").exists())
    ck = path(cfg, "checkpoints") / "seismic" / prof
    chk("trained seismic checkpoint", (ck / "ema_best.pt").exists() or (ck / "ema_last.pt").exists(), str(ck))
    st = path(cfg, "logs") / prof / "train_status.json"
    if st.exists():
        s = json.loads(st.read_text())
        chk("training reached max_steps", s.get("finished"), f"step {s.get('step')}/{s.get('max_steps')}")
    else:
        chk("training reached max_steps", False, "no train_status.json")
    cats = {k: cfg["datasets"][k]["category"] for k in cfg["data"]["datasets"]}
    for k, cat in cats.items():
        for task in cfg["experiments"]["task_list"]:
            runs = list((res / cat / prof / k / task).glob("sec*/metrics.json"))
            want = cfg["experiments"]["test_sections_per_dataset"]
            ok = len(runs) >= want
            if ok:
                m = json.loads(runs[0].read_text())
                missing_m = [mm for mm in ("diffpir_seismic",) if mm in cfg["experiments"]["methods"] and mm not in m["metrics"]]
                ok = not missing_m
            chk(f"results {k}/{task}", ok, f"{len(runs)}/{want} sections")
    chk("evaluation tables", (res / "metrics" / prof / "dataset_level_metrics.csv").exists())
    chk("figures", (res / "figures" / prof / "figure_index.json").exists())
    chk("original demo reproduction", (res / "original_paper" / "demo" / "reproduction_summary.json").exists())
    report["complete"] = not report["missing"]
    save_json(report, path(cfg, "logs") / prof / "validation_report.json")
    print("\nCOMPLETE" if report["complete"] else f"\nINCOMPLETE: {len(report['missing'])} item(s) missing")
    return 0 if report["complete"] else 1


if __name__ == "__main__":
    sys.exit(main())
