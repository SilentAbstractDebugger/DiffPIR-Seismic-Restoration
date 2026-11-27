# Google Colab guide

**Recommendation:** use the department GPU for the real experiments and Colab only for the smoke test / the official 5-image demo.

| | MFS GPU (RTX 6000 Ada, 48 GB) | Colab (free T4 16 GB, or paid) |
|---|---|---|
| Session | batch jobs up to 24 h, run while you are offline, auto-resume | interactive, disconnects after idle time / a few hours, no background jobs |
| Storage | 220 GB persistent | temporary disk, wiped at disconnect (Drive is slow and limited) |
| Training (30k–200k steps) | feasible, checkpointed across jobs | impractical (would need repeated manual restarts) |
| DiffPIR inference (100 NFE) | fast | fine for a few sections |
| Original demo (FFHQ 256×256 model) | yes | yes (fits in a T4) |
| Reproducibility | fixed environment (`.venv`) | Colab's preinstalled versions change over time |

Both use **the same code**: `notebooks/DiffPIR_Colab_Smoke_Test.ipynb` uploads this ZIP, installs the few missing packages, runs the tests, `bash run_smoke_test.sh --here`, and optionally the official demo.

Steps
1. Go to https://colab.research.google.com → **File → Upload notebook** → choose `notebooks/DiffPIR_Colab_Smoke_Test.ipynb` from the extracted project.
2. **Runtime → Change runtime type → T4 GPU → Save.**
3. Run the cells one by one (**Shift+Enter**). In cell 1 click **Choose Files** and select `DiffPIR_Seismic_Project_READY_TO_RUN.zip`.
4. The last cell downloads `colab_results.zip` to your laptop. Everything else is deleted when the session ends.

Colab packages are newer than the pinned server versions; small numerical differences are expected. Colab results are pipeline checks, not the reported experiments.
