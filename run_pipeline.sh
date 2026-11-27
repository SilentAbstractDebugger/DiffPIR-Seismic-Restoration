#!/usr/bin/env bash
# =====================================================================
# Main orchestrator: submits every stage as a Slurm job with dependencies.
#
#   bash run_pipeline.sh <profile> [options]
#     profile : smoke_test | quick_experiment | full_experiment
#   options:
#     --stages "02 03 08"   only these stages (default: all stages of the profile)
#     --rerun               resubmit stages even if the progress manifest says completed
#     --no-original         skip the original-paper demo reproduction
#     --after-training      only submit the post-training stages (used by job 08)
#     --dependency DEP      make the first submitted job depend on DEP (e.g. afterok:12345)
#     --dry-run             print the sbatch commands without submitting
#
# Stages form a strict chain (afterok): only one job runs at a time -> never more than ONE GPU,
# and a failed stage stops everything after it.
# =====================================================================
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"
PROFILE="${1:-}"; shift || true
case "$PROFILE" in smoke_test|quick_experiment|full_experiment) ;; *)
  echo "usage: bash run_pipeline.sh smoke_test|quick_experiment|full_experiment [--stages ..] [--rerun] [--dry-run]"; exit 1;; esac
STAGES=""; RERUN=0; NO_ORIG=0; AFTER=0; DEP0=""; DRY=0
while [[ $# -gt 0 ]]; do case "$1" in
  --stages) STAGES="$2"; shift 2;; --rerun) RERUN=1; shift;; --no-original) NO_ORIG=1; shift;;
  --after-training) AFTER=1; shift;; --dependency) DEP0="$2"; shift 2;; --dry-run) DRY=1; shift;;
  *) echo "unknown option $1"; exit 1;; esac; done
[[ $AFTER -eq 1 ]] && RERUN=1
command -v sbatch >/dev/null 2>&1 || { echo "sbatch not found: run this on the cluster login node."; exit 1; }
mkdir -p logs/slurm
for f in slurm_jobs/*.sh; do [[ -x "$f" ]] || chmod +x "$f"; done
if grep -l $'\r' slurm_jobs/*.sh setup/*.sh >/dev/null 2>&1; then
  echo "Windows line endings detected - fixing"; python3 setup/fix_line_endings.py; fi

PART="${DIFFPIR_PARTITION:-$(python3 - <<'PY' 2>/dev/null || true
import re
t = open("configs/project.yaml").read()
m = re.search(r'^\s*partition:\s*"?([^"\n#]*)"?', t, re.M)
print((m.group(1).strip() if m else ""))
PY
)}"
EXTRA=""; [[ -n "$PART" ]] && EXTRA="--partition=$PART"
export DIFFPIR_SBATCH_EXTRA="$EXTRA"

# stage -> job script ; GPU flag
declare -A SCRIPT=( [00]=00_gpu_check [01]=01_environment_test [02]=02_download_data [03]=03_preprocess_data
  [04]=04_original_demo [06]=06_seismic_baseline [07]=07_training_smoke_test [08]=08_seismic_training
  [10]=10_seismic_inference [11]=11_evaluation [12]=12_generate_results )
declare -A MANIFEST_KEY=( [02]=download_datasets [03]=preprocess [04]=original_demo [06]=baselines
  [08]=train [10]=inference [11]=evaluate [12]=figures )

if [[ $AFTER -eq 1 ]]; then DEFAULT="10 11 12"
elif [[ "$PROFILE" == "smoke_test" ]]; then DEFAULT="00 01 02 03 07 11 12"
else DEFAULT="01 02 03 04 06 07 08"; fi
[[ $NO_ORIG -eq 1 ]] && DEFAULT="${DEFAULT/04 /}"
STAGES="${STAGES:-$DEFAULT}"

status_of() {  # completed/running/failed/partial/"" from logs/progress_manifest.json
  python3 - "$1" "$PROFILE" <<'PY' 2>/dev/null || true
import json, sys
try:
    d = json.load(open("logs/progress_manifest.json"))["stages"]
except Exception:
    sys.exit(0)
stage, prof = sys.argv[1], sys.argv[2]
key = f"original/{stage}" if stage.startswith("original") else f"{prof}/{stage}"
print(d.get(key, {}).get("status", ""))
PY
}

already_queued() { squeue -h -u "$USER" -n "$1" -o %i 2>/dev/null | head -1; }

# Strict linear chain: every stage waits for the previous one to finish SUCCESSFULLY (afterok).
# => at most one GPU job is ever running for you, and a failure stops all later stages.
PREV="$DEP0"; SUBMITTED=()
for s in $STAGES; do
  name="${SCRIPT[$s]:-}"; [[ -n "$name" ]] || { echo "unknown stage $s"; exit 1; }
  key="${MANIFEST_KEY[$s]:-}"
  if [[ $RERUN -eq 0 && -n "$key" && "$(status_of "$key")" == "completed" ]]; then
    echo "[skip] stage $s ($name) already completed for $PROFILE (use --rerun to repeat)"; continue; fi
  q="$(already_queued "dp_${name}" || true)"
  if [[ -n "$q" && $RERUN -eq 0 ]]; then
    echo "[skip] stage $s already queued/running as job $q"; PREV="afterok:$q"; continue; fi
  depopt=""; [[ -n "$PREV" ]] && depopt="--dependency=$PREV"
  envs="ALL,DIFFPIR_PROFILE=$PROFILE"; [[ "$s" == "08" ]] && envs="$envs,DIFFPIR_POST_TRAIN=1"
  cmd=(sbatch --parsable $EXTRA $depopt --export="$envs" "slurm_jobs/$name.sh")
  if [[ $DRY -eq 1 ]]; then echo "DRY: ${cmd[*]}"; id="DRY$s"; else
    id=$("${cmd[@]}") || { echo "sbatch failed for stage $s - see TROUBLESHOOTING.md 'Invalid Slurm resource requests'"; exit 1; }
    id="${id%%;*}"
    echo "[submitted] stage $s  $name  -> job $id  ${depopt}"; fi
  SUBMITTED+=("$s:$id")
  PREV="afterok:$id"
done
printf '%s\n' "${SUBMITTED[@]:-}" > "logs/slurm/last_submission_${PROFILE}.txt"
echo
echo "Submitted ${#SUBMITTED[@]} job(s) for profile $PROFILE. Monitor with:  bash check_progress.sh $PROFILE"
[[ " $STAGES " == *" 08 "* ]] && echo "Training (08) will resubmit itself until done, then submit stages 10-12 automatically."
exit 0
