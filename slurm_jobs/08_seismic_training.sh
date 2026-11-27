#!/usr/bin/env bash
#SBATCH --job-name=dp_08_train
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=23:30:00
#SBATCH --signal=B:USR1@900
#SBATCH --output=logs/slurm/%x_%j.out
# Seismic prior training. Survives the 24 h limit:
#  * Slurm sends USR1 15 min before the time limit -> forwarded to Python -> checkpoint + exit code 3
#  * the trainer also stops by itself after training.time_budget_hours
#  * exit code 3 -> this script resubmits itself (after this job ends, so only ONE GPU job runs)
#  * when training is finished it submits the post-training stages (inference, evaluation, figures)
source slurm_jobs/_common.sh
MAX_RESUBMIT="${DIFFPIR_MAX_RESUBMIT:-12}"
COUNT="${DIFFPIR_RESUBMIT_COUNT:-0}"
"$PYBIN" scripts/train_seismic.py --profile "$PROFILE" ${DIFFPIR_TRAIN_ARGS:-} &
PID=$!
trap 'echo "[job] USR1 received - asking trainer to checkpoint"; kill -USR1 $PID 2>/dev/null || true' USR1
trap - ERR
set +e
wait $PID; rc=$?
while kill -0 $PID 2>/dev/null; do wait $PID; rc=$?; done   # wait again if interrupted by the signal
set -e
echo "[job] trainer exit code: $rc"
if [[ $rc -eq 3 ]]; then
  if [[ $COUNT -lt $MAX_RESUBMIT ]]; then
    NEXT=$(sbatch --parsable --dependency=afterany:${SLURM_JOB_ID} \
      --export=ALL,DIFFPIR_PROFILE=$PROFILE,DIFFPIR_RESUBMIT_COUNT=$((COUNT+1)),DIFFPIR_POST_TRAIN=${DIFFPIR_POST_TRAIN:-0} \
      ${DIFFPIR_SBATCH_EXTRA:-} slurm_jobs/08_seismic_training.sh)
    echo "[job] training continues in job $NEXT (resubmission $((COUNT+1))/$MAX_RESUBMIT)"
    echo "$NEXT" > logs/slurm/latest_training_job.txt
  else
    echo "[job] reached DIFFPIR_MAX_RESUBMIT=$MAX_RESUBMIT; resume manually: bash resume_pipeline.sh $PROFILE"
  fi
  exit 0
elif [[ $rc -ne 0 ]]; then
  echo "[job] training FAILED (exit $rc). Fix the cause (TROUBLESHOOTING.md) then: bash resume_pipeline.sh $PROFILE"
  exit $rc
fi
if [[ "${DIFFPIR_POST_TRAIN:-0}" == "1" ]]; then
  echo "[job] training finished - submitting inference/evaluation/figures"
  bash run_pipeline.sh "$PROFILE" --after-training --dependency "afterok:${SLURM_JOB_ID}"
fi
job_done
