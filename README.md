# DiffPIR: Seismic Data Restoration

### Reproduction and Adaptation of Denoising Diffusion Models for Plug-and-Play Image Restoration

University research project under the supervision of **Prof. Simanchal Padhy**.

![Status](https://img.shields.io/badge/Experiments-Completed-success)
![Python](https://img.shields.io/badge/Python-3-blue)
![Framework](https://img.shields.io/badge/Framework-PyTorch-orange)
![GPU](https://img.shields.io/badge/GPU-NVIDIA%20Tesla%20T4-green)
![Datasets](https://img.shields.io/badge/Seismic%20Datasets-6-blue)

## 1. Project Overview

This project reproduces the original DiffPIR image restoration
framework and investigates its adaptation to synthetic and field
seismic data.

DiffPIR combines a diffusion-based learned prior with
physics-based data consistency to solve inverse problems.

The project consists of two major components:

1. Reproduction of the original DiffPIR image restoration experiments.
2. Adaptation and evaluation of DiffPIR for seismic data restoration.

### Original Paper

**Denoising Diffusion Models for Plug-and-Play Image Restoration**

Zhu, Zhang, Liang, Cao, Wen, Timofte and Van Gool,
CVPR Workshops (NTIRE), 2023.

- [Research Paper](https://arxiv.org/abs/2305.08995)
- [Official Implementation](https://github.com/yuanzhi-zhu/DiffPIR)
- [Original Project Page](https://yuanzhi-zhu.github.io/DiffPIR/)

The upstream implementation is preserved in `original_diffpir/`.

Pinned upstream commit:
`2a9898129a1b274131b98746e5b364bc20adc1e1`

The super-resolution reproduction patch is maintained separately
in `reproduction_patches/`.

## 2. Project Status

| Component | Status |
|---|---|
| CPU implementation testing | Completed |
| Original paper reproduction | Completed |
| Six seismic dataset preprocessing | Completed |
| GPU model training | Completed |
| Model validation | Completed |
| Seismic denoising | Completed |
| Missing-trace reconstruction | Completed |
| Classical baseline comparison | Completed |
| Zero-shot diffusion comparison | Completed |
| Experimental evaluation | Completed |
| Result visualization | Completed |

All major training and evaluation experiments were performed
using Google Colab with an NVIDIA Tesla T4 GPU.

The department GPU server was not used for the completed training.

## 3. Overall Methodology

```mermaid
flowchart TD
    A[Original DiffPIR Paper] --> B[Official Implementation]
    B --> C[FFHQ Benchmark Reproduction]
    B --> D[Seismic Adaptation]
    D --> E[Six Seismic Datasets]
    E --> F[Preprocessing and Spatial Splitting]
    F --> G[Patch Extraction]
    G --> H[Train Seismic Diffusion Prior]
    H --> I[DiffPIR Restoration]
    I --> J[Gaussian Denoising]
    I --> K[Missing Trace Reconstruction]
    J --> L[Evaluation and Baseline Comparison]
    K --> L
    C --> M[Experimental Analysis]
    L --> M
```

## 4. Original Paper Reproduction

The original DiffPIR framework was evaluated using the official
pretrained FFHQ diffusion model and a 100-image FFHQ benchmark.

### Restoration Tasks

- Gaussian deblurring
- Motion deblurring
- 4x super-resolution
- Box inpainting
- Random inpainting

### Published vs. Reproduced Results

| Task | Paper PSNR | Our PSNR | Paper LPIPS | Our LPIPS | Paper FID | Our FID |
|---|---:|---:|---:|---:|---:|---:|
| Gaussian deblurring | 27.36 | 24.43 | 0.236 | 0.303 | 59.65 | 77.16 |
| Motion deblurring | 26.57 | 26.66 | 0.255 | 0.262 | 65.78 | 62.99 |
| 4x super-resolution | 26.64 | 25.99 | 0.260 | 0.280 | 65.77 | 68.98 |
| Box inpainting | N/A | 22.11 | 0.117 | 0.125 | 35.72 | 38.68 |
| Random inpainting | 34.03 | 33.54 | 0.116 | 0.122 | 30.81 | 30.14 |

Higher PSNR and lower LPIPS/FID indicate better performance.

The reproduced results are reasonably close to the published
results for several tasks, although exact numerical equivalence
was not achieved. Gaussian deblurring showed the largest discrepancy.

Differences in degradation settings, preprocessing and benchmark
implementation may contribute to these discrepancies.

### Original Benchmark Comparison

![PSNR Comparison](results/figures/original_paper/published_vs_reproduced_psnr.png)

![LPIPS Comparison](results/figures/original_paper/published_vs_reproduced_lpips.png)

![FID Comparison](results/figures/original_paper/published_vs_reproduced_fid.png)

## 5. Seismic Datasets

Six datasets covering synthetic models and different field
acquisition categories were used.

| Dataset | Category |
|---|---|
| Marmousi2 | Synthetic |
| BP 2004 | Synthetic |
| Utah FORGE 2D | 2D land |
| Viking Graben | 2D marine |
| Utah FORGE 3D | 3D land |
| Netherlands F3 | 3D marine |

Synthetic seismic sections were generated through forward modelling.
Field seismic sections were processed and used as pseudo-references
for controlled restoration experiments.

Three-dimensional datasets were processed using two-dimensional
seismic slices.

### Dataset Preparation

- Seismic data loading and inspection
- Amplitude normalization
- Spatial train-validation-test splitting
- Guard bands to reduce spatial leakage
- Extraction of 128 x 128 patches
- Training data augmentation

| Split | Number of patches |
|---|---:|
| Training | 14,865 |
| Validation | 3,855 |

Dataset sources and split information are available in
[datasets/](datasets/).

## 6. Seismic Diffusion Model

A single-channel diffusion prior was trained from scratch using
the guided-diffusion U-Net architecture.

| Parameter | Configuration |
|---|---|
| Architecture | Diffusion U-Net |
| Input channels | 1 |
| Trainable parameters | Approximately 20.72 million |
| Patch size | 128 x 128 |
| Base channels | 64 |
| Channel multipliers | 1, 2, 2, 4 |
| Residual blocks | 2 |
| Diffusion timesteps | 1,000 |
| Noise schedule | Linear |
| Prediction target | Noise (epsilon) |
| Optimizer | AdamW |
| Learning rate | 0.0001 |
| Batch size | 16 |
| EMA decay | 0.9999 |
| Training precision | FP32 |
| Training steps | 30,000 |
| GPU | NVIDIA Tesla T4 |

### Training and Validation

| Metric | Result |
|---|---:|
| Completed training steps | 30,000 |
| Best validation step | 28,000 |
| Best validation loss | 0.014874 |
| Final validation loss | 0.014974 |

Training was resumed from a saved checkpoint following a
Colab runtime interruption.

![Training and Validation Curves](results/training_curves/quick_experiment/training_curves.png)

## 7. Seismic Restoration Framework

```mermaid
flowchart TD
    A[Degraded Seismic Section] --> B[DiffPIR Sampler]
    C[Trained Seismic Diffusion Prior] --> B
    D[Known Degradation Operator] --> E[Data Consistency]
    B --> F[Diffusion Denoising]
    F --> E
    E --> G{Iterations Complete?}
    G -->|No| B
    G -->|Yes| H[Restored Seismic Section]
```

The trained seismic diffusion prior is combined with the
appropriate degradation operator through the DiffPIR
iterative restoration framework.

### Inference Configuration

| Parameter | Value |
|---|---|
| Number of function evaluations | 100 |
| Sampling schedule | Quadratic |
| Lambda | 1.0 |
| Zeta | 0.3 |
| Eta | 0 |
| Tile size | 128 |
| Tile overlap | 32 |

### Evaluated Restoration Tasks

1. Gaussian noise removal with normalized noise sigma = 0.10.
2. Random missing-trace reconstruction with 50% missing traces.
3. Exploratory denoising of genuine field seismic sections.

## 8. Compared Methods

### Gaussian Denoising

- Degraded input
- Band-pass filtering
- F-X deconvolution
- DiffPIR with trained seismic prior
- DiffPIR with zero-shot FFHQ prior

### Missing Trace Reconstruction

- Degraded input
- Linear interpolation
- Projection onto Convex Sets (POCS)
- DiffPIR with trained seismic prior
- DiffPIR with zero-shot FFHQ prior

## 9. Experimental Results

### Gaussian Denoising — SNR (dB)

Higher values indicate better restoration.

| Dataset | Input | Band-pass | F-X | Seismic DiffPIR | Zero-shot |
|---|---:|---:|---:|---:|---:|
| Marmousi2 | 7.47 | 10.46 | **16.24** | 11.75 | 7.19 |
| BP 2004 | 4.83 | 9.22 | **13.37** | 9.08 | 4.51 |
| Utah FORGE 2D | 10.82 | 7.80 | 4.88 | **13.33** | 10.48 |
| Viking Graben | 11.08 | 9.77 | **14.43** | 14.05 | 10.79 |
| Utah FORGE 3D | 10.70 | 9.63 | 6.29 | **13.59** | 10.34 |
| Netherlands F3 | 8.34 | 4.12 | **12.26** | 11.66 | 7.95 |

![Denoising SNR](results/figures/quick_experiment/summary/denoise_gaussian_snr_mean.png)

![Denoising SSIM](results/figures/quick_experiment/summary/denoise_gaussian_ssim_mean.png)

### Missing Trace Reconstruction — SNR (dB)

| Dataset | Input | Linear | POCS | Seismic DiffPIR | Zero-shot |
|---|---:|---:|---:|---:|---:|
| Marmousi2 | 2.97 | **24.79** | 20.87 | 22.87 | -5.18 |
| BP 2004 | 2.97 | **19.41** | 14.94 | 14.02 | -7.71 |
| Utah FORGE 2D | 2.95 | **5.32** | 1.54 | 4.87 | -2.45 |
| Viking Graben | 3.12 | **17.44** | 12.29 | 15.25 | -2.04 |
| Utah FORGE 3D | 2.82 | 4.18 | 1.17 | **4.43** | -2.93 |
| Netherlands F3 | 3.03 | **14.50** | 10.70 | 11.89 | -4.37 |

![Missing Trace SNR](results/figures/quick_experiment/summary/missing_traces_random_snr_mean.png)

![Missing Trace SSIM](results/figures/quick_experiment/summary/missing_traces_random_ssim_mean.png)

## 10. Qualitative Results

### Marmousi2 — Gaussian Denoising

![Marmousi2 Denoising](results/figures/quick_experiment/marmousi2/denoise_gaussian_sec0_sections.png)

### BP 2004 — Missing Trace Reconstruction

![BP2004 Reconstruction](results/figures/quick_experiment/bp2004/missing_traces_random_sec0_sections.png)

### Utah FORGE 2D — Gaussian Denoising

![Utah 2D Denoising](results/figures/quick_experiment/utah_forge_2d/denoise_gaussian_sec0_sections.png)

### Viking Graben — Missing Trace Reconstruction

![Viking Reconstruction](results/figures/quick_experiment/viking_graben/missing_traces_random_sec0_sections.png)

### Utah FORGE 3D — Missing Trace Reconstruction

![Utah 3D Reconstruction](results/figures/quick_experiment/utah_forge_3d/missing_traces_random_sec0_sections.png)

### Netherlands F3 — Gaussian Denoising

![F3 Denoising](results/figures/quick_experiment/f3_netherlands/denoise_gaussian_sec0_sections.png)

Additional visualizations, amplitude spectra, trace comparisons,
zoomed sections and failure cases are available in
[results/](results/).

## 11. Key Findings

- The trained seismic DiffPIR prior outperformed the zero-shot
  FFHQ prior in all 12 controlled dataset-task comparisons.
- Seismic DiffPIR improved upon the degraded input in all
  12 comparisons.
- Average SNR improvement for Gaussian denoising was approximately
  3.37 dB over the degraded input.
- Seismic DiffPIR achieved the highest SNR among the evaluated
  methods in 3 out of 12 comparisons.
- Classical methods achieved higher SNR in the remaining
  9 comparisons.
- Domain-specific diffusion training substantially improved
  restoration relative to the natural-image prior.
- The results do not establish universal superiority over
  classical seismic restoration methods.

## 12. Evaluation Metrics

The evaluation pipeline includes:

- Signal-to-Noise Ratio (SNR)
- Peak Signal-to-Noise Ratio (PSNR)
- Structural Similarity Index (SSIM)
- Root Mean Squared Error (RMSE)
- Mean Absolute Error (MAE)
- Relative error
- SNR improvement
- Missing-trace-only metrics
- Runtime comparison
- No-reference field-data diagnostics

For the original image restoration benchmark, LPIPS and FID
were also evaluated.

## 13. Repository Structure

```text
DiffPIR-Seismic-Restoration/
|
|-- configs/                 Experiment configurations
|-- src/                     Core implementation
|   |-- baselines/           Classical restoration methods
|   |-- datasets/            Dataset loading
|   |-- degradation/         Degradation operators
|   |-- diffusion/           Diffusion schedules
|   |-- inference/           Inference pipeline
|   |-- metrics/             Evaluation metrics
|   |-- models/              U-Net architecture
|   |-- preprocessing/       Data preparation
|   |-- restoration/         DiffPIR sampler
|   |-- training/            Model training
|   |-- visualization/       Plotting utilities
|
|-- original_diffpir/        Upstream implementation
|-- reproduction_patches/    Reproduction-specific patch
|-- scripts/                 Execution scripts
|-- notebooks/               Colab execution notebooks
|-- datasets/                Metadata and spatial splits
|-- logs/                    Training and validation logs
|-- results/
|   |-- figures/             Experimental visualizations
|   |-- metrics/             Numerical results
|   |-- tables/              Comparison tables
|   |-- training_curves/     Training and validation plots
|   |-- failure_cases/       Failure analysis
|   |-- original_paper/      Original benchmark logs
|
|-- documentation/           Technical documentation
|-- setup/                   Environment setup
|-- slurm_jobs/              Optional server execution
|-- tests/                   Automated tests
|-- requirements.txt
|-- environment.yml
|-- ARTIFACT_ACCESS.md
|-- README.md
```

## 14. Installation and Reproduction

### Clone the Repository

```bash
git clone https://github.com/SilentAbstractDebugger/DiffPIR-Seismic-Restoration.git
cd DiffPIR-Seismic-Restoration
```

Access to the private repository is required.

### Install Dependencies

```bash
pip install -r requirements.txt
```

A compatible PyTorch/CUDA environment is required for GPU execution.

### Execution

The completed experiments were conducted in Google Colab.
Execution notebooks are available in `notebooks/`.

The repository also provides the following pipeline commands:

```bash
bash run_smoke_test.sh
bash run_quick_experiment.sh
bash run_full_experiment.sh
bash check_progress.sh
bash resume_pipeline.sh <profile>
```

The smoke test checks pipeline functionality and is not a
scientific benchmark.

The completed seismic results are stored under the
`quick_experiment` output directories. The directory name
reflects the execution profile, not an unexecuted experiment.

The full-experiment script is provided as an additional
execution option; its presence does not imply that a larger
benchmark was completed.

Consult the execution notebooks and experiment logs for the
actual completed run configuration before reproducing results.

### Supporting Resources

- [Execution Notebooks](notebooks/)
- [Experiment Configurations](configs/)
- [Dataset Metadata](datasets/)
- [Training Logs](logs/)
- [Experimental Results](results/)
- [Technical Documentation](documentation/)

## 15. Dataset and Checkpoint Access

Raw datasets, processed seismic arrays, trained checkpoints,
pretrained weights and complete experimental artifacts are
maintained separately in Google Drive.

The complete backup includes:

- COMPLETE_PROJECT_FINAL.tar
- ALL_RESULTS_FINAL.tar.gz

Access is provided to authorized project members.

See [ARTIFACT_ACCESS.md](ARTIFACT_ACCESS.md) for additional details.

External datasets and models must be obtained and used in
accordance with their respective licenses.

## 16. Limitations

- The controlled seismic evaluation uses a limited number of
  held-out sections.
- Field seismic data are pseudo-references rather than perfectly
  noise-free ground truth.
- Three-dimensional datasets are processed slice-wise rather
  than using a fully three-dimensional diffusion model.
- Classical methods outperform seismic DiffPIR in several cases.
- Diffusion-based restoration requires iterative inference and
  has a higher computational cost than many classical methods.
- The original image benchmark was not reproduced with exact
  numerical equivalence.
- Genuine field-data denoising lacks clean ground truth and
  therefore cannot be assessed using reference-based accuracy
  metrics.

## 17. Citation

```bibtex
@inproceedings{zhu2023denoising,
  title={Denoising Diffusion Models for Plug-and-Play Image Restoration},
  author={Zhu, Yuanzhi and Zhang, Kai and Liang, Jingyun
          and Cao, Jiezhang and Wen, Bihan and Timofte, Radu
          and Van Gool, Luc},
  booktitle={IEEE Conference on Computer Vision and Pattern
             Recognition Workshops},
  year={2023}
}
```

## 18. Acknowledgements

This project builds upon the original DiffPIR implementation
and publicly available seismic research datasets.

We acknowledge the original authors, dataset providers and
Prof. Simanchal Padhy for project supervision.

The original DiffPIR license is preserved in
[original_diffpir/LICENSE](original_diffpir/LICENSE).

See [LICENSES.md](LICENSES.md) for third-party licensing information.
