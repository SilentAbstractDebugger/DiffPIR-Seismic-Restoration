#!/usr/bin/env python
"""Build DiffPIR_Seismic_Project_FINAL_SUBMISSION.zip after the experiments have run.

Checks before packaging
  1. Your independently written manuscript is present in report/manuscript/
     (a PDF plus its source .tex or .docx) and is not the empty template.
  2. report/manuscript/DECLARATION.txt exists (your own statement about authorship - the
     professor does not allow AI-written manuscripts).
  3. scripts/validate_outputs.py reports the profile complete. With --allow-incomplete the ZIP
     is still built but contains INCOMPLETE_STATUS.md listing what is missing.
Dataset redistribution: only datasets whose licence allows it are included (see LICENSES.md);
the others are represented by provenance + download instructions.

  python scripts/package_submission.py --profile quick_experiment
"""
import _bootstrap  # noqa: F401
import fnmatch
import os
import json
import subprocess
import sys
import time
import zipfile
from pathlib import Path

from src.datasets.download import file_hash
from src.utils.config import ROOT, common_argparser, config_from_args, path
from src.utils.progress import Progress, tracked_stage

ZIP_NAME = "DiffPIR_Seismic_Project_FINAL_SUBMISSION.zip"
REDISTRIBUTABLE = {"marmousi2", "bp2004", "alaska_31_81", "teapot_dome", "f3_netherlands"}
CODE_DIRS = ["src", "scripts", "configs", "setup", "slurm_jobs", "notebooks", "tests", "documentation",
             "presentation", "report"]
EXCLUDE = ["*/__pycache__/*", "*.pyc", "*/.ipynb_checkpoints/*", "*.part", "*.lock", "*/.mplconfig/*",
           "original_diffpir/model_zoo/*.pt", "original_diffpir/motionblur/*", "original_diffpir/results/*"]


def manuscript_ok(d: Path):
    problems = []
    pdfs = list(d.glob("*.pdf"))
    srcs = list(d.glob("*.tex")) + list(d.glob("*.docx"))
    if not pdfs:
        problems.append("no PDF of your manuscript in report/manuscript/")
    if not srcs:
        problems.append("no manuscript source (.tex or .docx) in report/manuscript/")
    for t in d.glob("*.tex"):
        txt = t.read_text(errors="ignore")
        if "TEMPLATE-UNFILLED" in txt:
            problems.append(f"{t.name} is still the unfilled template (remove the TEMPLATE-UNFILLED marker once written)")
    if not (d / "DECLARATION.txt").exists():
        problems.append("report/manuscript/DECLARATION.txt missing (see report/report_writing_checklist.md)")
    return problems


def relposix(p: Path) -> str:
    """Path inside the ZIP. Data kept outside the project (DIFFPIR_DATA_DIR) is stored under datasets/."""
    try:
        return p.resolve().relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        ext = Path(os.environ.get("DIFFPIR_DATA_DIR", p.anchor)).resolve()
        return "datasets/" + p.resolve().relative_to(ext).as_posix()


def add(zf, p: Path, arc: str, listing):
    rel = relposix(p)
    if any(fnmatch.fnmatch(rel, pat) for pat in EXCLUDE):
        return
    zf.write(p, arc)
    listing.append({"path": arc, "bytes": p.stat().st_size})


def add_tree(zf, base: Path, listing, top="DiffPIR_Seismic_Project"):
    if base.is_file():
        add(zf, base, f"{top}/{relposix(base)}", listing); return
    for p in sorted(base.rglob("*")):
        if p.is_file() and not p.is_symlink():
            add(zf, p, f"{top}/{relposix(p)}", listing)


def main():
    ap = common_argparser(__doc__)
    ap.add_argument("--allow-incomplete", action="store_true")
    ap.add_argument("--include-unconfirmed-licence", action="store_true",
                    help="also include processed Viking Graben sections (only with supervisor approval)")
    ap.add_argument("--include-raw", action="store_true", help="include raw downloads of redistributable datasets")
    ap.add_argument("--output-dir", type=Path, default=ROOT)
    args = ap.parse_args()
    cfg = config_from_args(args)
    prof = cfg["profile"]
    probs = manuscript_ok(ROOT / "report" / "manuscript")
    if probs:
        print("Cannot package yet:\n  - " + "\n  - ".join(probs))
        return 2
    val = subprocess.run([sys.executable, str(ROOT / "scripts" / "validate_outputs.py"), "--profile", prof],
                         capture_output=True, text=True)
    print(val.stdout)
    complete = val.returncode == 0
    if not complete and not args.allow_incomplete:
        print("Experiments are incomplete (see above). Finish them, or rerun with --allow-incomplete to build a\n"
              "ZIP that is clearly labelled incomplete.")
        return 3
    out = args.output_dir / ZIP_NAME
    prog = Progress(path(cfg, "progress_manifest"))
    with tracked_stage(prog, "package_submission", prof) as rec:
        listing = []
        tmp = out.with_suffix(".zip.tmp")
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
            for f in ROOT.glob("*.md"):
                add_tree(zf, f, listing)
            for f in ["requirements.txt", "environment.yml", ".gitignore", ".gitattributes"] + \
                     [p.name for p in ROOT.glob("*.sh")]:
                if (ROOT / f).exists():
                    add_tree(zf, ROOT / f, listing)
            for d in CODE_DIRS + ["original_diffpir"]:
                add_tree(zf, ROOT / d, listing)
            for d in [path(cfg, "results")]:
                add_tree(zf, d, listing)
            add_tree(zf, path(cfg, "logs") / prof, listing)
            if path(cfg, "progress_manifest").exists():
                add_tree(zf, path(cfg, "progress_manifest"), listing)
            for f in ["environment_manifest.txt", "environment_manifest.json"]:
                if (path(cfg, "logs") / f).exists():
                    add_tree(zf, path(cfg, "logs") / f, listing)
            ck = path(cfg, "checkpoints")
            for f in [ck / "checkpoint_manifest.json", ck / "README.md", ck / "seismic" / prof / "ema_best.pt"]:
                if f.exists():
                    add_tree(zf, f, listing)
            ds = path(cfg, "datasets")
            for f in ["README.md", "dataset_manifest.json", "inspection_report.json"]:
                if (ds / f).exists():
                    add_tree(zf, ds / f, listing)
            add_tree(zf, path(cfg, "splits"), listing)
            allowed = REDISTRIBUTABLE | ({"viking_graben"} if args.include_unconfirmed_licence else set())
            excluded, not_processed = [], []
            for k in cfg["data"]["datasets"]:
                pdir = path(cfg, "processed") / k
                if k not in allowed:
                    excluded.append(k)
                elif not pdir.exists():
                    not_processed.append(k)
                else:
                    add_tree(zf, pdir, listing)
                    if args.include_raw:
                        add_tree(zf, ds / cfg["datasets"][k]["folder"], listing)
            status = {"built": time.strftime("%Y-%m-%d %H:%M:%S"), "profile": prof, "complete": complete,
                      "datasets_not_included_for_licence_reasons": excluded,
                      "datasets_not_processed_so_not_included": not_processed,
                      "how_to_obtain_excluded": "python scripts/download_datasets.py --datasets " + " ".join(excluded + not_processed)}
            zf.writestr("DiffPIR_Seismic_Project/SUBMISSION_STATUS.json", json.dumps(status, indent=2))
            if not complete:
                zf.writestr("DiffPIR_Seismic_Project/INCOMPLETE_STATUS.md",
                            "# THIS SUBMISSION IS INCOMPLETE\n\nValidation output:\n\n```\n" + val.stdout + "\n```\n")
            zf.writestr("DiffPIR_Seismic_Project/SUBMISSION_FILE_LIST.json", json.dumps(listing, indent=1))
        with zipfile.ZipFile(tmp) as zf:
            bad = zf.testzip()
            if bad:
                raise RuntimeError(f"ZIP integrity check failed at {bad}")
        tmp.replace(out)
        sha = file_hash(out)
        (out.with_suffix(".zip.sha256")).write_text(f"{sha}  {out.name}\n")
        rec["outputs"] = [str(out)]
    print(f"\nWrote {out} ({out.stat().st_size / 1e6:.1f} MB), SHA256 {sha}")
    print("Datasets left out for licence reasons:", excluded or "none")
    if not_processed:
        print("Datasets not processed (so not included):", not_processed)
    if not complete:
        print("WARNING: labelled INCOMPLETE inside the ZIP (INCOMPLETE_STATUS.md).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
