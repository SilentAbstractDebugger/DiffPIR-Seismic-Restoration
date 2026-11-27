# Architecture guide — the denoising U-Net

DiffPIR introduces **no new network**. It plugs a pretrained diffusion model — OpenAI's *guided-diffusion* `UNetModel` (Dhariwal & Nichol 2021, built on the DDPM U-Net of Ho et al. 2020) — into its sampler. The class lives in `original_diffpir/guided_diffusion/unet.py` and we use it unchanged for every model in this project (`src/models/unet_factory.py`).

## Building blocks (as implemented in `unet.py`)
| Block | What it does |
|---|---|
| `timestep_embedding` | sinusoidal encoding of `t` (like transformer position encodings) → `Linear → SiLU → Linear` to `4 × model_channels` |
| `ResBlock` | GroupNorm(32) → SiLU → 3×3 conv → **add timestep information** → GroupNorm → SiLU → dropout → 3×3 conv, plus a skip connection. With `use_scale_shift_norm=True` the time embedding gives a per-channel scale and shift of the normalised features ("adaptive group norm"). With `resblock_updown=True` down/up-sampling also happens inside ResBlocks. |
| `AttentionBlock` | multi-head self-attention over all spatial positions (heads of `num_head_channels` channels) at the resolutions in `attention_resolutions` |
| encoder | `input_blocks`: conv in, then per level `num_res_blocks` ResBlocks (+ attention where configured), then a down-sampling block; channels = `model_channels × channel_mult[level]` |
| middle | ResBlock → Attention → ResBlock at the lowest resolution |
| decoder | `output_blocks`: mirror of the encoder; each block concatenates the matching encoder feature (skip connection) |
| output | GroupNorm → SiLU → zero-initialised 3×3 conv to `out_channels` (C, or 2C when `learn_sigma`) |

## Models used
| Model | in/out ch | base ch | res-blocks | channel_mult | attention at | params (measured) | used for |
|---|---|---|---|---|---|---|---|
| FFHQ (`diffusion_ffhq_10m`, official) | 3 / 6 | 128 | 1 | 1,1,2,2,4,4 (256 px) | 16×16 | 93.6 M | original reproduction, zero-shot seismic |
| ImageNet uncond. (official, optional) | 3 / 6 | 256 | 2 | 1,1,2,2,4,4 | 32, 16, 8 | 552.8 M | optional ImageNet reproduction |
| seismic – smoke | 1 / 1 | 32 | 1 | 1,2,2 (64 px) | 8×8 | 1.32 M | pipeline check only |
| seismic – quick | 1 / 1 | 64 | 2 | 1,2,2,4 (128 px) | 16×16 | 20.72 M | quick experiment |
| seismic – full | 1 / 1 | 128 | 2 | 1,1,2,3,4 (128 px, guided-diffusion default) | 16×16, 8×8 | 103.87 M | full experiment |

Parameter counts were computed with `src.models.unet_factory.count_params` on the exact configurations.

## Why these choices
* **Single channel**: seismic amplitudes are one signed value per sample; replicating to RGB would waste capacity and break the noise model (3 independent noise channels). Only the zero-shot experiment replicates to 3 channels because the pretrained network requires it.
* **`learn_sigma = false`** for seismic: DiffPIR only uses the mean/`x̂_0` prediction; learned variances are irrelevant to the sampler, so the simpler ε-MSE objective is used.
* **128×128 patches**: fits a batch of 32 easily on a 48 GB GPU; large enough to contain several reflectors and faults; divisible by 16 (four down-samplings).
* **Attention at 16×16 / 8×8**: lets the network relate positions across the whole patch — reflectors are long continuous features.

## Tensor shapes through the seismic quick model (batch B)
`(B,1,128,128)` → conv → `(B,64,128,128)` → level 2 `(B,128,64,64)` → level 3 `(B,128,32,32)` → level 4 `(B,256,16,16)` (+attention) → middle `(B,256,16,16)` → decoder back up with skip concatenations → `(B,1,128,128)` = predicted noise ε.
