# Results interpretation guide

Read the numbers in `results/metrics/<profile>/factual_summary.md` and `dataset_level_metrics.csv` with this guide. No findings are written here in advance — the experiments decide.

## Metrics
| Metric | Measures | Better | Valid when | Misleading when |
|---|---|---|---|---|
| SNR (dB) | energy of reference ÷ energy of error | higher; +3 dB = half the error energy | a reference exists | reference itself is noisy (field controlled tests): measures agreement with noisy data |
| SNR improvement | SNR(output) − SNR(input) | higher (> 0 = it helped) | comparing methods on the same input | inputs differ |
| PSNR (dB) | peak (data range 2) ÷ MSE | higher | same normalisation for all methods | comparing datasets with different amplitude distributions |
| SSIM | local structure/contrast similarity (0–1) | higher | structural comparison | low-amplitude regions dominate (water column); not designed for signed oscillatory data |
| RMSE / MAE | average error size (normalised units) | lower | same scale | — |
| relative error | ‖error‖/‖reference‖ | lower | — | near-zero reference |
| missing-trace SNR | quality only where data were missing | higher | trace reconstruction | — |
| residual-signal correlation (field) | does the removed part contain signal? | lower | genuine field denoising | coherent noise removed legitimately also correlates weakly |
| spectrum ratio (field) | output ÷ input energy per frequency band | ≈1 in the signal band, <1 where noise was | — | can hide phase/position errors |
| runtime, NFE | cost | lower | same hardware | — |

## Figures
* **`*_sections`**: top row reference, observed, each method; bottom row residuals (reference − output) on a common, tighter scale. Look for: reflectors visible in a residual = signal damage; random speckle in a residual = remaining noise; for missing traces, residual should be ~0 on observed traces (they are re-imposed) and small on missing ones.
* **`*_zoom`**: same methods on a small box. Look for continuity of reflectors across reconstructed traces, faults kept sharp, no invented events.
* **`*_trace`**: one trace (for missing-trace tasks, a missing one). Black = reference. Look for correct timing (phase) and amplitude of each wiggle; extra wiggles where the reference is flat = hallucinated events.
* **`*_spectrum`**: mean amplitude spectrum (dB) vs. frequency. A method that removes noise should lower the high-frequency floor without lowering the signal band (where the reference curve is high). A drop inside the signal band = over-smoothing.
* **summary bars** (`summary/<task>_snr_mean`): dataset on x, metric on y, one bar per method. Only compare bars within one dataset; differences across datasets reflect the data, not the method.
* **training curves**: x = step, y (left, log) = ε-MSE; train curve noisy, validation (EMA, fixed noise) smooth. Both decreasing = learning; validation flat while train keeps dropping = overfitting (rare for diffusion with many patches); both flat early and high = under-fitting (more steps / bigger model); spikes or NaN = instability (lower lr, amp none). Right: x0-PSNR at mid noise levels — should rise and saturate.
* **ablation plots**: SNR vs NFE (does quality saturate? cost trade-off), SNR vs λ (data-vs-prior balance).
* **field figures**: raw, output, removed part. The removed part should look like noise with no lateral continuity.
* **failure cases** (`results/failure_cases/<profile>/`): runs where DiffPIR is below the best conventional baseline — report them honestly.

## How to recognise
* **Artificial reflectors (hallucination)**: events in the output/zoom/trace plots with no counterpart in the reference or observed data; strongest risk in large gaps and with the zero-shot face prior.
* **Loss of reflector continuity**: dips/faults broken or smeared in the zoom; lateral stripes in the residual.
* **Excessive smoothing**: spectrum drops in the signal band; residual shows reflectors; SSIM high but SNR improvement small.
* **Successful noise removal**: residual looks like the added noise; spectrum floor drops; SNR improvement > baselines.
* **Successful trace reconstruction**: missing-trace SNR well above linear interpolation, especially for dipping/curved events (where linear interpolation fails).
* **Poor generalisation**: a dataset's results much worse than others with the same task — compare its geology/acquisition with the training mix.

## What you can and cannot conclude
Can: method A beats B on these test sections under these degradations with this training budget; differences larger than the spread over sections are meaningful. Cannot: general superiority on all seismic data; absolute accuracy on field data (no ground truth); conclusions from the smoke profile; equivalence to the paper from the 5-image demo.
