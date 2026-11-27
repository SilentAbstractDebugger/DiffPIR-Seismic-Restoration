# Datasets

All six datasets are downloaded by `scripts/download_datasets.py` (Slurm job `02_download_data.sh`) into the folders below, verified, and recorded with size + SHA256 in `datasets/dataset_manifest.json` (created on first download). **No dataset file is included in the READY_TO_RUN ZIP** (size and licences); the scripts fetch them. URLs come from the official/curated sources listed; they could not be test-downloaded on the machine that built this project (network allow-list), so the first thing job 02 does is `--check-urls`.

| Key | Category | Dataset | Official page | Files fetched | Licence / redistribution | Folder |
|---|---|---|---|---|---|---|
| `marmousi2` | synthetic | Marmousi2 (AGL Elastic Marmousi), Univ. of Houston | https://wiki.seg.org/wiki/AGL_Elastic_Marmousi | `vp_marmousi-ii.segy`, `density_marmousi-ii.segy` (155,653,444 B each, Madagascar mirror); fallback: official `elastic-marmousi-model.tar.gz` (S3) | CC BY 4.0 — redistribution allowed with attribution | `synthetic/marmousi2/` |
| `bp2004` | synthetic | 2004 BP velocity estimation benchmark | https://wiki.seg.org/wiki/2004_BP_velocity_estimation_benchmark_model | `vel_z6.25m_x12.5m_exact.segy.gz`, `density_z6.25m_x12.5m.segy.gz`, README PDF | BP notice: as-is; redistribute only with original notice + documented modifications | `synthetic/bp2004/` |
| `alaska_31_81` | real 2D land | USGS NPRA Alaska line 31-81 (raw shot records, 1981) | https://wiki.seg.org/wiki/Alaska_2D_land_line_31-81 | `L23535.SGY`, `L23536.SGY`, `L23537.SGY` (+ survey notes PDF) | U.S. public domain (doi:10.5066/P13KJR2T) | `real_2d_land/` |
| `viking_graben` | real 2D marine | Mobil AVO Viking Graben line 12 (North Sea) | https://wiki.seg.org/wiki/Mobil_AVO_viking_graben_line_12 | `seismic.segy` (1001 shots × 120 ch × 1500 samples, 4 ms — per SEP/Madagascar docs; ≈ 720 MB) | released for research via SEG Open Data; **no formal licence text found → not redistributed** | `real_2d_marine/` |
| `teapot_dome` | real 3D land | Teapot Dome 3D, NPR-3 Wyoming (DOE / RMOTC) | https://wiki.seg.org/wiki/Teapot_dome_3D_survey | `filt_mig.sgy` (filtered migrated volume; 345 inlines × 188 crosslines, 2 ms per Madagascar docs) | non-proprietary; acknowledge RMOTC & U.S. DOE | `real_3d_land/` |
| `f3_netherlands` | real 3D marine | Netherlands F3 block, Alaudah et al. facies benchmark volumes | https://zenodo.org/records/3755060 | `data.zip` (1.1 GB, published MD5 `bc5932279831a95c0b244fd765376d85`), uses `train/train_seismic.npy` | Zenodo record MIT; F3 survey CC BY-SA 3.0 (dGB) | `real_3d_marine/` |

What each one is and how it is used: `documentation/dataset_guide.md`. Exact dimensions, sample intervals, trace counts are **measured** (`scripts/inspect_datasets.py` → `inspection_report.json`; `processed/dataset_summary.json`), not assumed.

Manual download (only if a URL fails): open the official page, download the file named above, put it in the folder shown, then run job 02 again — it verifies and records the file.

Generated folders: `processed/<key>/` (normalised sections, scales, meta), `splits/<key>.json` (train/val/test spatial blocks), `processed/test_fixture/` (a small layered-model **pipeline test fixture**, never reported as a dataset).

Storage (estimates): raw ≈ 7 GB (F3 zip 1.1 GB + extracted ≈ 2 GB; Viking ≈ 0.7 GB; Teapot, Alaska, models < 1 GB each), processed ≈ 1–2 GB.
