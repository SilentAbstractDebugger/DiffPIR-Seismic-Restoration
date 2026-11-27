# Known limitations (read before interpreting or presenting results)

## Execution status
* **Nothing has been executed on the department GPU.** The build environment had no access to the server, no GPU, and no access to the dataset/checkpoint hosts. No dataset, checkpoint, training run or result is included; all such outputs are produced by the pipeline on the server.
* Dataset URLs were taken from official/curated pages (SEG Wiki, the Madagascar recipes SEG Wiki points to, Zenodo) but could not be test-downloaded here. `--check-urls` verifies them first; manual fallbacks are documented.
* Exact dataset dimensions (Alaska channels/samples, Teapot sample count, F3 volume shapes, BP grid size) are measured at runtime, not assumed.

## Scientific limitations
* **2D network**: the 3D datasets are processed as independent 2D inline slices (slice-wise 2D), not volumetrically; crossline continuity is not enforced.
* **Gaussian data term**: DiffPIR's data step assumes white Gaussian noise. Band-limited, coherent (ground roll, swell) and erratic noise violate it; results on such noise test robustness, not optimality.
* **Synthetic data**: convolutional modelling (no multiples, transmission loss, diffractions, mode conversion, spreading); a migrated-section approximation. Clean but simpler than real recordings.
* **Field "references"**: in controlled tests the observed field section (with its own noise) is the reference; metrics measure recovery of that section, not of the unknown true earth response. Genuine field restoration is judged only by no-reference diagnostics.
* **Common-offset sections** from raw shot gathers have not been NMO-corrected/stacked; they contain direct waves and multiples, and a t² gain was applied.
* **Prior capacity/budget**: quick profile = 20.7 M parameters, 30 000 steps; full = 103.9 M, 200 000 steps — far below the compute used for the official FFHQ prior. One prior is trained on all six datasets jointly.
* **Tiling**: tiles are restored independently (exact for denoising and trace masks; approximate for the blur operator near tile edges).
* **Final-output modification**: seismic runs return x̂0 + a final data step instead of the official x_t at t = 1 (justified in `documentation/mathematics_guide.md` §10; official convention run as an ablation in the full profile).
* **Zero-shot prior**: grey→RGB replication and channel averaging is one reasonable choice, not the only one.
* **Hallucination**: generative priors can create plausible but false reflectors, especially in large gaps; inspect zoom/trace figures and failure cases.
* **Baselines**: fixed reasonable parameters, not exhaustively tuned; BM3D, curvelet and deep-learning baselines are not included.
* **Original code vs paper text**: the official default configs do not all use the paper's λ/ζ (we set them to the paper's values); the official code draws the Gaussian-blur std per image between 3 and 9, the paper states 3.0 — we run the code as published.
* **Original reproduction**: demo = 5 images (not comparable 1:1 with the paper's 100-image averages); the official SR script sweeps λ over 11 values (all reported); FID for 100 images is high-variance; FFHQ images must be obtained by the user; ImageNet evaluation images require an ImageNet account (not automated).

## Software/testing limitations
* Tested on CPU with Python 3.13 / torch 2.x (see TEST_REPORT.md); the server uses Python 3.10 / torch 2.3.1 — first job 01 runs the full test-suite there.
* PowerShell scripts could not be executed on the build machine (no PowerShell available); they were reviewed manually. Shell scripts were syntax-checked (`bash -n`) and the non-Slurm path was executed; Slurm submission itself could not be tested.
* `motionblur` (needed only for the original motion-deblur task) has no licence file upstream, so it is fetched at setup time rather than shipped.
