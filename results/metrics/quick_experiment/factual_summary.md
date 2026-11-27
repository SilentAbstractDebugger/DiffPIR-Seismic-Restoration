# Factual summary of measured results - profile `quick_experiment`

Auto-generated from results/*/metrics.json. Numbers only; interpretation is yours.

## bp2004 / denoise_gaussian  (reference: clean_synthetic)
- fx_decon: SNR 13.37 dB (sd 0.00), PSNR 34.57 dB, SSIM 0.818, n=1
- bandpass: SNR 9.22 dB (sd 0.00), PSNR 30.41 dB, SSIM 0.640, n=1
- diffpir_seismic: SNR 9.08 dB (sd 0.00), PSNR 30.27 dB, SSIM 0.609, n=1
- degraded: SNR 4.83 dB (sd 0.00), PSNR 26.03 dB, SSIM 0.409, n=1
- diffpir_zeroshot: SNR 4.51 dB (sd 0.00), PSNR 25.70 dB, SSIM 0.391, n=1

## bp2004 / missing_traces_random  (reference: clean_synthetic)
- linear_interp: SNR 19.41 dB (sd 0.00), PSNR 40.61 dB, SSIM 0.987, n=1
- pocs: SNR 14.94 dB (sd 0.00), PSNR 36.14 dB, SSIM 0.899, n=1
- diffpir_seismic: SNR 14.02 dB (sd 0.00), PSNR 35.22 dB, SSIM 0.945, n=1
- degraded: SNR 2.97 dB (sd 0.00), PSNR 24.17 dB, SSIM 0.703, n=1
- diffpir_zeroshot: SNR -7.71 dB (sd 0.00), PSNR 13.49 dB, SSIM 0.068, n=1

## f3_netherlands / denoise_gaussian  (reference: observed_field_data_controlled_test)
- fx_decon: SNR 12.26 dB (sd 0.00), PSNR 29.92 dB, SSIM 0.875, n=1
- diffpir_seismic: SNR 11.66 dB (sd 0.00), PSNR 29.32 dB, SSIM 0.846, n=1
- degraded: SNR 8.34 dB (sd 0.00), PSNR 26.00 dB, SSIM 0.755, n=1
- diffpir_zeroshot: SNR 7.95 dB (sd 0.00), PSNR 25.61 dB, SSIM 0.739, n=1
- bandpass: SNR 4.12 dB (sd 0.00), PSNR 21.78 dB, SSIM 0.518, n=1

## f3_netherlands / missing_traces_random  (reference: observed_field_data_controlled_test)
- linear_interp: SNR 14.50 dB (sd 0.00), PSNR 32.16 dB, SSIM 0.962, n=1
- diffpir_seismic: SNR 11.89 dB (sd 0.00), PSNR 29.54 dB, SSIM 0.904, n=1
- pocs: SNR 10.70 dB (sd 0.00), PSNR 28.36 dB, SSIM 0.864, n=1
- degraded: SNR 3.03 dB (sd 0.00), PSNR 20.69 dB, SSIM 0.522, n=1
- diffpir_zeroshot: SNR -4.37 dB (sd 0.00), PSNR 13.29 dB, SSIM 0.144, n=1

## marmousi2 / denoise_gaussian  (reference: clean_synthetic)
- fx_decon: SNR 16.24 dB (sd 0.00), PSNR 34.80 dB, SSIM 0.876, n=1
- diffpir_seismic: SNR 11.75 dB (sd 0.00), PSNR 30.31 dB, SSIM 0.727, n=1
- bandpass: SNR 10.46 dB (sd 0.00), PSNR 29.02 dB, SSIM 0.682, n=1
- degraded: SNR 7.47 dB (sd 0.00), PSNR 26.03 dB, SSIM 0.553, n=1
- diffpir_zeroshot: SNR 7.19 dB (sd 0.00), PSNR 25.76 dB, SSIM 0.537, n=1

## marmousi2 / missing_traces_random  (reference: clean_synthetic)
- linear_interp: SNR 24.79 dB (sd 0.00), PSNR 43.35 dB, SSIM 0.990, n=1
- diffpir_seismic: SNR 22.87 dB (sd 0.00), PSNR 41.43 dB, SSIM 0.979, n=1
- pocs: SNR 20.87 dB (sd 0.00), PSNR 39.43 dB, SSIM 0.959, n=1
- degraded: SNR 2.97 dB (sd 0.00), PSNR 21.54 dB, SSIM 0.586, n=1
- diffpir_zeroshot: SNR -5.18 dB (sd 0.00), PSNR 13.38 dB, SSIM 0.092, n=1

## utah_forge_2d / denoise_gaussian  (reference: observed_field_data_controlled_test)
- diffpir_seismic: SNR 13.33 dB (sd 0.00), PSNR 28.48 dB, SSIM 0.900, n=1
- degraded: SNR 10.82 dB (sd 0.00), PSNR 25.97 dB, SSIM 0.864, n=1
- diffpir_zeroshot: SNR 10.48 dB (sd 0.00), PSNR 25.63 dB, SSIM 0.852, n=1
- bandpass: SNR 7.80 dB (sd 0.00), PSNR 22.95 dB, SSIM 0.727, n=1
- fx_decon: SNR 4.88 dB (sd 0.00), PSNR 20.03 dB, SSIM 0.560, n=1

## utah_forge_2d / missing_traces_random  (reference: observed_field_data_controlled_test)
- linear_interp: SNR 5.32 dB (sd 0.00), PSNR 20.47 dB, SSIM 0.656, n=1
- diffpir_seismic: SNR 4.87 dB (sd 0.00), PSNR 20.02 dB, SSIM 0.578, n=1
- degraded: SNR 2.95 dB (sd 0.00), PSNR 18.10 dB, SSIM 0.444, n=1
- pocs: SNR 1.54 dB (sd 0.00), PSNR 16.69 dB, SSIM 0.386, n=1
- diffpir_zeroshot: SNR -2.45 dB (sd 0.00), PSNR 12.70 dB, SSIM 0.185, n=1

## utah_forge_3d / denoise_gaussian  (reference: observed_field_data_controlled_test)
- diffpir_seismic: SNR 13.59 dB (sd 0.00), PSNR 28.91 dB, SSIM 0.912, n=1
- degraded: SNR 10.70 dB (sd 0.00), PSNR 26.03 dB, SSIM 0.874, n=1
- diffpir_zeroshot: SNR 10.34 dB (sd 0.00), PSNR 25.66 dB, SSIM 0.863, n=1
- bandpass: SNR 9.63 dB (sd 0.00), PSNR 24.95 dB, SSIM 0.785, n=1
- fx_decon: SNR 6.29 dB (sd 0.00), PSNR 21.61 dB, SSIM 0.611, n=1

## utah_forge_3d / missing_traces_random  (reference: observed_field_data_controlled_test)
- diffpir_seismic: SNR 4.43 dB (sd 0.00), PSNR 19.75 dB, SSIM 0.525, n=1
- linear_interp: SNR 4.18 dB (sd 0.00), PSNR 19.50 dB, SSIM 0.563, n=1
- degraded: SNR 2.82 dB (sd 0.00), PSNR 18.15 dB, SSIM 0.419, n=1
- pocs: SNR 1.17 dB (sd 0.00), PSNR 16.50 dB, SSIM 0.369, n=1
- diffpir_zeroshot: SNR -2.93 dB (sd 0.00), PSNR 12.40 dB, SSIM 0.194, n=1

## viking_graben / denoise_gaussian  (reference: observed_field_data_controlled_test)
- fx_decon: SNR 14.43 dB (sd 0.00), PSNR 29.42 dB, SSIM 0.872, n=1
- diffpir_seismic: SNR 14.05 dB (sd 0.00), PSNR 29.04 dB, SSIM 0.844, n=1
- degraded: SNR 11.08 dB (sd 0.00), PSNR 26.06 dB, SSIM 0.756, n=1
- diffpir_zeroshot: SNR 10.79 dB (sd 0.00), PSNR 25.78 dB, SSIM 0.741, n=1
- bandpass: SNR 9.77 dB (sd 0.00), PSNR 24.75 dB, SSIM 0.742, n=1

## viking_graben / missing_traces_random  (reference: observed_field_data_controlled_test)
- linear_interp: SNR 17.44 dB (sd 0.00), PSNR 32.42 dB, SSIM 0.951, n=1
- diffpir_seismic: SNR 15.25 dB (sd 0.00), PSNR 30.24 dB, SSIM 0.915, n=1
- pocs: SNR 12.29 dB (sd 0.00), PSNR 27.28 dB, SSIM 0.795, n=1
- degraded: SNR 3.12 dB (sd 0.00), PSNR 18.10 dB, SSIM 0.518, n=1
- diffpir_zeroshot: SNR -2.04 dB (sd 0.00), PSNR 12.95 dB, SSIM 0.201, n=1

## Genuine field-data denoising (no-reference diagnostics)
- utah_forge_2d sec0 diffpir_seismic: residual-signal corr 0.153, removed energy 0.1%, high-band spectrum ratio 0.94
- utah_forge_2d sec0 fx_decon: residual-signal corr 0.237, removed energy 30.9%, high-band spectrum ratio 0.28
- viking_graben sec0 diffpir_seismic: residual-signal corr 0.071, removed energy 0.1%, high-band spectrum ratio 0.99
- viking_graben sec0 fx_decon: residual-signal corr 0.098, removed energy 2.1%, high-band spectrum ratio 0.85
- utah_forge_3d sec0 diffpir_seismic: residual-signal corr 0.083, removed energy 0.1%, high-band spectrum ratio 0.95
- utah_forge_3d sec0 fx_decon: residual-signal corr 0.369, removed energy 21.7%, high-band spectrum ratio 0.36
- f3_netherlands sec0 diffpir_seismic: residual-signal corr 0.037, removed energy 0.1%, high-band spectrum ratio 0.98
- f3_netherlands sec0 fx_decon: residual-signal corr 0.318, removed energy 2.0%, high-band spectrum ratio 0.84