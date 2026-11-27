# Theory guide — from zero to DiffPIR on seismic data

Plain-language explanations, building up step by step. Equations are repeated with full detail in `mathematics_guide.md`; network details in `architecture_guide.md`; where each idea lives in the code in `code_walkthrough.md`.

---

## Part 1 — Seismic data

**What seismic data is.** A seismic survey sends a short sound pulse into the ground (land: vibrator trucks or small explosives; sea: air guns towed behind a ship). The sound travels down, and every time it meets a boundary between two rock layers with different properties, part of it bounces back. Sensors at the surface (geophones on land, hydrophones in a towed streamer at sea) record the returning vibrations over a few seconds.

**A trace** is the recording of one sensor for one shot: a list of numbers (amplitudes) sampled every few milliseconds (here 2 or 4 ms). It looks like a wiggly line going down in time. Each wiggle is an echo from a layer boundary.

**What the amplitude means.** Its size says how strongly the rock properties change at that boundary (the *reflection coefficient*, from the change in *acoustic impedance* = velocity × density). Its sign (polarity) says whether the impedance increases (positive) or decreases (negative). That is why we must never flip or offset amplitudes carelessly: polarity carries geology.

**A section** is many traces side by side: an image with time going down and position going across. Continuous dark/light bands are *reflectors* (layer boundaries); breaks in them are *faults*.

**Shot gather vs. stacked section.** Raw field data are organised by shot (one shot, many receivers at different distances = *offsets*). Processing (sorting, moveout correction, stacking, migration) turns many shots into one clean image of the subsurface: a *stacked/migrated section*. In this project:
* the two 2D field lines (Alaska land, Viking Graben marine) are **raw shot gathers**; we build **common-offset sections** (one trace per shot from the same receiver channel → an image across the line);
* the two 3D field datasets (Teapot Dome land, F3 marine) are already **migrated post-stack volumes**.

**A 3D volume** is a stack of sections: inline × crossline × time. We cut it into 2D *inline slices*. The network is 2D, so this is **slice-wise 2D processing of a 3D volume, not volumetric 3D processing**.

**2D vs 3D.** 2D surveys record along one line (an image); 3D surveys record over an area (a cube).
**Land vs marine.** Land data have strong surface noise (ground roll, wind, traffic), irregular geometry, weathered near-surface layers. Marine data have a water layer (no reflections in the water, then a strong seabed reflection), water-column multiples, swell noise.
**Synthetic vs real.** Synthetic data are computed from a known earth model, so we know the perfect, noise-free answer ("ground truth"). Real field data come from real surveys and always contain noise; there is no perfect answer.

**Velocity model ≠ seismic data.** Marmousi2 and the BP 2004 model are *earth models* (velocity and density in depth), not recordings. We turn them into seismic sections with a forward model (Part 6).

## Part 2 — Restoration and inverse problems

**Restoration** = recovering a clean signal from a damaged observation.

**Forward (degradation) model:** `y = H(x) + n`
* `x` the clean section we want, `y` what we observe, `H` the damage operator, `n` random noise.
* Denoising: `H` = identity (nothing removed, only noise added).
* Missing traces: `H` = a mask that sets some traces to zero (dead sensors, gaps, obstacles, sparse acquisition).
* Resolution enhancement: `H` = blurring with a band-limited wavelet (the recorded signal has limited bandwidth).

**Inverse problem** = find `x` from `y`. It is *ill-posed*: many different `x` explain the same `y` (what was in a missing trace? which wiggles are noise?). We need extra knowledge about what realistic `x` look like: a **prior**.

**Noise.** Random noise is unpredictable from trace to trace. *Gaussian white noise* has a bell-curve distribution and equal energy at all frequencies — the assumption behind DiffPIR's data term. Real seismic noise is often **not** white Gaussian: it can be coloured (concentrated in a frequency band), coherent (ground roll), or erratic (spikes, bad traces). We test both white and band-limited noise, and report where the Gaussian assumption fails.

**Super-resolution** in images = making a sharper, larger image. For seismic, the analogous goal is *bandwidth extension / deblurring* of the wavelet; we include a vertical-blur operator (optional task) but keep the main experiments to denoising and trace reconstruction, where the forward model is exact.

## Part 3 — Diffusion models

**Idea.** Take clean images and destroy them slowly by adding a little noise at each of `T = 1000` steps until only pure noise is left (*forward diffusion*). Train a network to undo one small step (*reverse diffusion*). Once trained, start from pure noise and undo all steps → a brand-new realistic image. The network has learned what realistic images look like: it *is* a prior.

**Forward diffusion (DDPM, Ho et al. 2020).** With a schedule `β_1 … β_T` (small numbers growing linearly from 0.0001 to 0.02), define `ᾱ_t = (1−β_1)…(1−β_t)`. Then the noisy version at step `t` can be made in one go:
`x_t = √ᾱ_t · x_0 + √(1−ᾱ_t) · ε`, with `ε` standard Gaussian noise. At `t=0` it is the clean image; at `t=1000` it is almost pure noise.

**Noise prediction.** The network `ε_θ(x_t, t)` looks at a noisy image and the step number and predicts the noise `ε` that was added. **Training loss**: the mean squared error between predicted and true noise (`L_simple`). From a noise prediction we get a clean-image estimate: `x̂_0 = (x_t − √(1−ᾱ_t) ε_θ) / √ᾱ_t`. So the network is a **denoiser** that works at every noise level.

**Why "score"?** The noise prediction is (up to a scale) the *score* — the direction in which the image becomes more probable. Denoising score matching and DDPM are two views of the same thing.

**Sampling** = repeatedly predict the clean image and step to a slightly less noisy version. DDPM uses all 1000 steps; DDIM-style samplers skip steps. DiffPIR uses **100** steps or fewer (NFE = number of function evaluations = how many times the network runs).

## Part 4 — The denoising network (U-Net)

A **U-Net** is a convolutional network shaped like a "U": the left side shrinks the image step by step (to see big structures), the right side grows it back (to restore detail), and *skip connections* copy features from left to right at each size so fine detail is not lost. Ideal for "image in, image of the same size out".

* **Residual blocks**: each block adds a correction to its input instead of replacing it (stable training of deep networks).
* **Timestep embedding**: the step number `t` is turned into a vector (sine/cosine waves at many frequencies, then two linear layers) and fed into every residual block, so one network can denoise every noise level.
* **Attention**: at low resolutions (e.g. 16×16 features), every position can look at every other position — useful for long, continuous structures such as reflectors that cross the whole patch.

DiffPIR uses OpenAI's *guided-diffusion* U-Net. We use **the same class** for our seismic model (1 channel instead of 3). Details: `architecture_guide.md`.

## Part 5 — Plug-and-play restoration and DiffPIR

**Plug-and-play (PnP).** Write restoration as an optimisation: find `x` that (a) agrees with the data — *data fidelity* `‖y − H(x)‖²` — and (b) looks realistic — *prior* `P(x)`. **Half-quadratic splitting (HQS)** splits this into two easier problems solved in turns:
1. *prior step*: denoise the current estimate → handled by any good denoiser ("plug in" a denoiser);
2. *data step*: find the image closest to the denoised one that still fits the data → often a closed-form formula.
Classic PnP methods (e.g. DPIR) use a discriminative CNN denoiser.

**DiffPIR's idea.** Use a **diffusion model as the plug-in denoiser** and embed the HQS iterations inside the diffusion sampling loop. At each sampling step `t`:
1. **Prior step** — the diffusion model predicts the clean image `x_0^(t)` from the current noisy `x_t`.
2. **Data step** — correct it to agree with the observation: `x̂_0 = argmin ‖y − H x‖² + ρ_t ‖x − x_0^(t)‖²`. The weight `ρ_t = λ σ_n² / σ̄_t²` grows as the noise level `σ̄_t` falls: early on (very noisy) the data dominate, at the end the prior dominates.
3. **Re-noise** — compute the "effective noise" `ε̂` that links `x_t` and `x̂_0`, then go to the next (lower) noise level by mixing a deterministic part (`ε̂`) and fresh random noise, with mixing weight `ζ`.

Key hyper-parameters: **NFE** (number of steps, quality vs. time), **λ** (strength of the data/prior balance), **ζ** (how much fresh noise: more = more "generative", less = more deterministic), **σ_n** (assumed observation-noise level).

**Why it is attractive.** No retraining for each new task: the same prior handles denoising, missing traces and deblurring — only the data step changes.

## Part 6 — Adapting DiffPIR to seismic data (what we added)

1. **A seismic prior.** A natural-image model learned faces/objects, not reflectors. We train the same U-Net architecture from scratch on seismic patches (single channel, amplitudes in [−1, 1]).
2. **Zero-shot comparison.** We also run the original FFHQ face model on seismic data (grey patch copied to 3 colour channels, output averaged back to 1) to show how much a domain-specific prior matters.
3. **Seismic operators.** Denoising (identity `H`), missing traces (column mask), vertical blur (circular convolution in time). The trace-mask data step is the official inpainting formula applied to whole traces; the denoising data step is the same formula with every trace observed.
4. **Synthetic seismic from earth models.** Convolutional modelling: impedance → reflectivity in two-way time → convolve with a Ricker wavelet. Simple, exact clean reference; no multiples or diffractions (limitation).
5. **Normalisation** that keeps polarity: divide by the 99.5th percentile of |amplitude|, clip to [−1, 1], store the scale (reversible). Raw shot gathers first get a `t²` gain (compensates spherical spreading so deep reflections are not near zero).
6. **Patches and tiling.** Train on 128×128 patches; restore full sections by overlapping tiles blended with smooth weights.
7. **Leakage-free splits.** Train/validation/test are separate spatial blocks with an unused gap, so overlapping patches never appear in two splits.
8. **Final-output convention.** The official code outputs the sample at the last, nearly clean step (`t=1`), which still contains noise of standard deviation ≈ 0.015 on [−1, 1]. Negligible for photos, but it limits the SNR on seismic sections, so the seismic runs return the final clean estimate `x_0` after one last data-consistency step. The official behaviour is kept as an ablation.

## Part 7 — Training vs. inference

* **Training** (once, hours on the GPU): learn `ε_θ` from clean seismic patches. Only the diffusion loss is used; the network never sees the degradations.
* **Inference / restoration** (per task, seconds–minutes): run DiffPIR with the frozen network and the task's operator `H`.

## Part 8 — Evaluation

* With ground truth (synthetic, or field data used as reference in a *controlled* test where we add the corruption ourselves): **SNR** (dB), **PSNR**, **SSIM**, **RMSE**, **MAE**, **relative error**, **SNR improvement**. For missing traces we also compute them **on the missing traces only** (the actual reconstruction).
* Without ground truth (genuine field denoising): we cannot compute these honestly. We look at the **removed part** (input − output: should look like noise, not reflectors), its correlation with the output (high = signal leakage), and **amplitude spectra** (did we remove high frequencies that were signal?).
* Natural-image metrics like LPIPS/FID are used only for the original-paper reproduction (as in the paper), not for seismic data.

## Part 9 — Complete data flow (one test section, denoising)

```
raw SEG-Y / .npy           datasets/<category>/...                         (shots, volumes, models)
  │ src/datasets/segy_io.py                    read traces → (n_traces, n_samples) arrays
  ▼
2D sections (T × X)        src/preprocessing/builders.py                    float32, time down, traces across
  │ normalisation (polarity kept)              src/preprocessing/normalization.py
  ▼
datasets/processed/<key>/sections.npy (S, T, X) in [−1,1]  + splits/<key>.json (train/val/test blocks)
  │ training patches (B, 1, 128, 128)          src/datasets/seismic_dataset.py
  ▼
U-Net ε_θ(x_t, t): (B,1,128,128) → (B,1,128,128)                            src/training/trainer.py
  │ checkpoint  checkpoints/seismic/<profile>/ema_best.pt
  ▼
test window ref (e.g. 256 × 256) ─ degrade ─▶ y (+ mask)                     src/degradation/operators.py
  │ tiles (N, 128, 128) → DiffPIR loop (100 NFE) → tiles → blended section  src/restoration/{diffpir,tiling}.py
  ▼
restored (256 × 256) ─ metrics vs ref ─ figures/tables                        src/metrics, src/visualization
```

Tensor shapes: `(B, C, T, X)` = batch, channels (1 for seismic, 3 for the natural-image model), time samples, traces.
