#!/usr/bin/env python
"""Human-readable view of logs/progress_manifest.json with the suggested next action.
(Runs with the system python3 too - standard library only.)"""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ORDER = ["download_datasets", "download_checkpoints", "preprocess", "original_demo", "original_benchmark",
         "baselines", "train", "inference", "evaluate", "figures", "tables", "package_submission"]
NEXT = {
    None: "Start: bash run_smoke_test.sh  (then bash run_quick_experiment.sh)",
    "download_datasets": "sbatch slurm_jobs/02_download_data.sh (it resumes)",
    "preprocess": "bash run_pipeline.sh {p} --stages \"03\"",
    "train": "bash resume_pipeline.sh {p}   (training resumes from its last checkpoint)",
    "inference": "bash run_pipeline.sh {p} --stages \"10 11 12\"",
    "evaluate": "bash run_pipeline.sh {p} --stages \"11 12\"",
    "figures": "bash run_pipeline.sh {p} --stages \"12\"",
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", default=None)
    a = ap.parse_args()
    mf = ROOT / "logs" / "progress_manifest.json"
    print("=================== pipeline progress (logs/progress_manifest.json) ===================")
    if not mf.exists():
        print("No stage has run yet.\nNEXT:", NEXT[None]); return
    st = json.loads(mf.read_text())["stages"]
    profiles = sorted({k.split("/")[0] for k in st})
    for p in profiles:
        if a.profile and p not in (a.profile, "original"):
            continue
        print(f"\n[{p}]")
        items = sorted(((k.split("/", 1)[1], v) for k, v in st.items() if k.startswith(p + "/")),
                       key=lambda kv: ORDER.index(kv[0]) if kv[0] in ORDER else 99)
        for name, v in items:
            extra = ""
            if v.get("status") == "failed":
                extra = "  ERROR: " + v.get("error", "").strip().splitlines()[-1][:150] if v.get("error") else ""
            if v.get("info", {}).get("skipped"):
                extra += f"  (skipped: {[s['method'] for s in v['info']['skipped']]})"
            if v.get("info", {}).get("errors"):
                extra += f"  (errors: {v['info']['errors']})"
            print(f"  {name:22s} {v.get('status', '?'):10s} {v.get('finished', v.get('started', '')):20s} job {v.get('slurm_job_id')}{extra}")
        bad = [n for n, v in items if v.get("status") in ("failed", "partial")]
        if bad and p != "original":
            first = bad[0]
            print("  NEXT:", NEXT.get(first, "see TROUBLESHOOTING.md").format(p=p), f"  (first unfinished: {first})")
    ts = ROOT / "logs"
    for p in profiles:
        f = ts / p / "train_status.json"
        if f.exists():
            s = json.loads(f.read_text())
            print(f"\ntraining [{p}]: step {s['step']}/{s['max_steps']}  finished={s['finished']}  best val loss {s['best_val_loss']:.5f}")


if __name__ == "__main__":
    main()
