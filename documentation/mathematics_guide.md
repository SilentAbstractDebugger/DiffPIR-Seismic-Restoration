# Mathematics guide — every equation and where it is in the code

Notation: `x_0` clean section, `y` observation, `H` forward operator, `n ~ N(0, σ_n² I)`, `t ∈ {0,…,T−1}`, `T = 1000`.
"Official" = `original_diffpir/main_ddpir.py` (commit 2a98981). "Ours" = `src/…`.

## 1. Observation model
`y = H(x_0) + n`

| Task | H | Implementation |
|---|---|---|
| denoising (seismic, new) | identity | `src/degradation/operators.py::Denoise` |
| missing traces (seismic, new use of official inpainting) | `M ⊙ x`, M = 1 on observed traces, 0 on missing (whole columns) | `TraceMask`, masks from `trace_mask()` |
| vertical blur (seismic, optional) | circular convolution along time with kernel `k` | `VerticalBlur` |
| official deblur / SR / inpaint | Gaussian/motion blur, bicubic-blur ×4 downsampling, box/random pixel masks | official `main_ddpir.py`, `utils/utils_sisr.py`, `utils/utils_inpaint.py` |

Noise generation (seeded, reproducible): `degrade()` – white Gaussian (`σ`), band-limited Gaussian (Butterworth band-pass along time, rescaled to `σ`), erratic bursts.

## 2. Diffusion schedule (identical to the official code)
`β_t = linspace(1e-4, 0.02, 1000)` (float32), `α_t = 1 − β_t`, `ᾱ_t = ∏_{s≤t} α_s` (float32 cumulative product),
`σ̄_t = √(1−ᾱ_t) / √ᾱ_t` (official name `reduced_alpha_cumprod`).
→ `src/diffusion/schedule.py::Schedule` (unit test: exact equality with the official arithmetic).

Forward diffusion (DDPM eq. 4): `x_t = √ᾱ_t x_0 + √(1−ᾱ_t) ε` → `Schedule.q_sample`.
Interpretation: `x_t / √ᾱ_t = x_0 + σ̄_t ε`, i.e. `x_t` is a scaled noisy image of `x_0` with noise level `σ̄_t`. This is why a diffusion model is a denoiser for every noise level `σ̄_t`.

## 3. Training objective (DDPM `L_simple`, Ho et al. 2020 eq. 14)
`L(θ) = E_{x_0, t~U, ε~N(0,I)} ‖ ε − ε_θ(√ᾱ_t x_0 + √(1−ᾱ_t) ε, t) ‖²`
→ `src/training/trainer.py::train` (lines computing `xt = sched.q_sample(...)`, `loss = mean((pred - noise)**2)`).
Plus: AdamW, linear warm-up, gradient clipping, EMA of weights (`EMA`, decay 0.9999 with warm-up `min(d, (1+s)/(10+s))`), bf16 autocast on GPU.
Validation: same loss with **fixed** noise and a fixed grid of `t` (deterministic) + PSNR of the `x̂_0` prediction for `t ∈ (100, 400)`.

## 4. Denoiser = clean-image prediction
`x̂_0(x_t, t) = clip( (x_t − √(1−ᾱ_t) ε_θ(x_t,t)) / √ᾱ_t , −1, 1 )`
→ `src/restoration/diffpir.py::make_denoiser` = official `utils_model.model_fn(..., model_out_type='pred_xstart')`, which calls guided-diffusion `p_sample(..., clip_denoised=True)["pred_xstart"]`. Unit test `tests/test_diffusion.py::test_denoiser_equals_official_p_sample_pred_xstart` shows they agree to 1e-5 (measured max difference 6e-8).
For models with learned variance (`learn_sigma=True`, the official pretrained models) the network outputs 2C channels; the first C are `ε`.

## 5. Plug-and-play objective and half-quadratic splitting
MAP problem: `x̂ = argmin_x  (1/2σ_n²) ‖y − H(x)‖² + λ P(x)`.
HQS with auxiliary `z` and penalty `μ` alternates
* prior: `z_k = argmin_z (1/(2 (√(λ/μ))²)) ‖z − x_k‖² + P(z)` → a Gaussian denoising problem with noise level `√(λ/μ)`,
* data: `x_{k−1} = argmin_x ‖y − H(x)‖² + μ σ_n² ‖x − z_k‖²`.

DiffPIR replaces the HQS schedule by the diffusion noise schedule (official README):
* prior: `x_0^(t) = argmin_z (1/(2σ̄_t²)) ‖z − x_t/√ᾱ_t‖² + P(z)` ≈ `x̂_0(x_t, t)` (the diffusion denoiser),
* data: `x̂_0^(t) = argmin_x ‖y − H(x)‖² + ρ_t ‖x − x_0^(t)‖²`,  with `ρ_t = λ σ_n² / σ̄_t²`.

## 6. Closed-form data steps
Setting the gradient to zero, `(HᵀH + ρ I) x = Hᵀ y + ρ x_0`:
* `H = I`: `x̂_0 = (y + ρ x_0) / (1 + ρ)` → `Denoise.data_step`
* `H = M` (diagonal 0/1): `x̂_0 = (M y + ρ x_0) / (M + ρ)` → `TraceMask.data_step`, **identical to the official inpainting line** `x0_p = (mask*(2*y-1) + tau*x0).div(mask + tau)`
* `H` = circular convolution with OTF `K`: `x̂_0 = F⁻¹[ (K̄ ⊙ F(y) + ρ F(x_0)) / (|K|² + ρ) ]` → `VerticalBlur.data_step`; equals official `utils_sisr.data_solution` with `sf = 1` (unit test `test_vertical_blur_data_step_matches_official_fft_solver`).

Then `x_0 ← x_0 + g (x̂_0 − x_0)` with guidance scale `g = 1` (official `guidance_scale`).

## 7. Re-noising (DiffPIR Algorithm 1, official code)
`ε̂ = (x_t − √ᾱ_t x̂_0) / √(1−ᾱ_t)`
`x_{t'} = √ᾱ_{t'} x̂_0 + √(1−ζ) ( √(1−ᾱ_{t'} − η_σ²) ε̂ + η_σ z ) + √ζ √(1−ᾱ_{t'}) z'`, `z, z' ~ N(0, I)`
with `t'` the next (smaller) timestep and `η_σ = η √(1−ᾱ_{t'}) / √(1−ᾱ_t) · √β_t` (official DDIM-style term; `η = 0` by default, then the update is exactly the paper's Algorithm 1).
`ζ = 0` → deterministic (DDIM-like); `ζ = 1` → completely fresh noise each step.
→ `src/restoration/diffpir.py::diffpir_restore`, loop body after `step 2`.

## 8. Timestep sequence ("quad" skipping, official)
`seq = int( sqrt( linspace(0, T², NFE) ) )`, last element minus 1; step `i` uses `t_i = T−1−seq[i]` (found via `find_nearest(σ̄, σ̄[T−1−seq[i]])`).
Quadratic spacing spends more steps at **low** noise levels where detail is formed. → `Schedule.sampling_sequence` (unit test: identical list).

## 9. Noise-level convention (important detail)
The official code adds noise `N(0, (2σ_img)²)` on the [−1, 1] scale (i.e. `σ_img` on the [0, 1] scale) and uses `σ = max(0.001, σ_img)` in `ρ_t`, while sampling on [−1, 1]. Seismic data live on [−1, 1] already with noise std `σ_seis`; to use exactly the same `ρ_t` we set `σ = max(0.001, σ_seis / 2)` (`diffpir_restore`, first lines). Example: `σ_seis = 0.10` ↔ official `σ_img = 0.05` (the paper's noisy setting).

## 10. Final output
Official: returns `x` after the loop = the sample at `t = 1`, which contains noise of std `√(1−ᾱ_1) ≈ 0.0148` on [−1, 1] (≈ 1.9/255 for images, negligible). For seismic sections with RMS ≈ 0.05–0.3 this caps SNR (oracle test: 12.7 dB). Seismic default: return the last `x̂_0` followed by one final data step with the last timestep's `ρ` (keeps the output consistent with the observation, e.g. observed traces re-imposed for noise-free trace reconstruction). Config key `restoration.final_output: x0 | official`; full profile runs both (ablation).

## 11. Metrics (`src/metrics/metrics.py`)
On the normalised scale, data range `R = 2`:
* `MSE = mean((r − e)²)`, `RMSE = √MSE`, `MAE = mean|r − e|`
* `PSNR = 10 log10(R² / MSE)`
* `SNR = 10 log10( Σ r² / Σ (r − e)² )` (seismic convention; independent of `R`)
* `SNR improvement = SNR(e) − SNR(y)`
* `relative error = ‖r − e‖₂ / ‖r‖₂`
* `SSIM` = Wang et al. 2004 (skimage, Gaussian-free 7×7 window, `data_range = 2`)
* missing-trace variants: same formulas restricted to the missing traces
No-reference (field data): `removed = y − e`; `|corr(e, removed)|`; local windowed correlation map mean; removed-energy fraction `Σ removed² / Σ y²`; band-wise amplitude-spectrum ratios (low/mid/high thirds of Nyquist... see code for band edges).
Unit tests use hand-computable cases (e.g. constant error 0.2 → PSNR 20 dB; error 0.1 on ones → SNR 20 dB).

## 12. Forward modelling of synthetic sections (`src/preprocessing/forward_model.py`)
* impedance `Z = v ρ` (Gardner `ρ = 0.31 v^0.25` only if density were missing; both our models have density)
* two-way time `t(z) = 2 Σ_{z'≤z} Δz / v(z')`
* reflectivity on a regular time grid `r_k = (Z_{k+1} − Z_k)/(Z_{k+1} + Z_k)`
* `d = w * r` with a zero-phase Ricker wavelet `w(t) = (1 − 2π²f²t²) e^{−π²f²t²}` (25 Hz for Marmousi2, 15 Hz for BP 2004)
Unit test: a single interface at 1000 m depth with v = 2000 m/s gives a positive peak at 1.0 s and `r = 0.2` exactly.

## 13. Normalisation (`src/preprocessing/normalization.py`)
`x_n = clip(g(t) x / s, −1, 1)`, `s = P_99.5(|g x|)`, `g(t) = t^p` (p = 2 for raw shot data, 0 otherwise). Inverse `x = x_n s / g(t)`. Symmetric → polarity preserved (unit test).
