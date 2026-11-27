#!/usr/bin/env python
"""Download the official pretrained DiffPIR priors, record SHA256, test-load into the
expected architecture, link them into original_diffpir/model_zoo, and pre-cache the
VGG16 weights LPIPS needs (compute nodes may have no internet).

  python scripts/download_checkpoints.py                  # FFHQ model (~360 MB) + LPIPS weights
  python scripts/download_checkpoints.py --imagenet       # also the 2.1 GB ImageNet model
  python scripts/download_checkpoints.py --verify-only    # re-hash + load test
No official checksums are published for these files; the manifest stores the SHA256
we measured so later copies can be compared against it.
"""
import _bootstrap  # noqa: F401
import os
import sys
import time

from src.datasets.download import download, file_hash, gdrive_download
from src.utils.config import ROOT, common_argparser, config_from_args, path
from src.utils.misc import load_json, save_json
from src.utils.progress import Progress, tracked_stage
from src.utils.storage import GB, ensure_space


def link_into_original(src, name):
    zoo = ROOT / "original_diffpir" / "model_zoo"
    dst = zoo / name
    if dst.is_symlink() or dst.exists():
        return dst
    try:
        os.symlink(os.path.relpath(src, zoo), dst)
    except OSError:  # filesystems without symlinks (e.g. some Windows setups): copy instead
        import shutil
        shutil.copy2(src, dst)
    return dst


def test_load(cfg, name):
    import torch
    from src.models.unet_factory import build_pretrained_unet, count_params
    spec = cfg["checkpoints"]["pretrained"][name]
    m = build_pretrained_unet(spec["architecture"])
    sd = torch.load(path(cfg, "checkpoints") / "pretrained" / spec["file"], map_location="cpu")
    m.load_state_dict(sd, strict=True)
    with torch.no_grad():
        out = m(torch.zeros(1, 3, 64, 64), torch.tensor([10]))
    return {"strict_load": True, "params_M": round(count_params(m) / 1e6, 2), "output_channels": int(out.shape[1])}


def main():
    ap = common_argparser(__doc__)
    ap.add_argument("--imagenet", action="store_true")
    ap.add_argument("--verify-only", action="store_true")
    ap.add_argument("--skip-lpips", action="store_true")
    args = ap.parse_args()
    cfg = config_from_args(args)
    pre = path(cfg, "checkpoints") / "pretrained"
    pre.mkdir(parents=True, exist_ok=True)
    man_path = path(cfg, "checkpoints") / "checkpoint_manifest.json"
    man = load_json(man_path) if man_path.exists() else {"pretrained": {}, "seismic": {}}
    names = ["diffusion_ffhq_10m"] + (["256x256_diffusion_uncond"] if args.imagenet else [])
    prog = Progress(path(cfg, "progress_manifest"))
    with tracked_stage(prog, "download_checkpoints", cfg["profile"], {"models": names}) as rec:
        if not args.verify_only:
            ensure_space(cfg, ROOT, int((0.5 + 2.2 * args.imagenet) * GB), "pretrained checkpoints")
        for name in names:
            spec = cfg["checkpoints"]["pretrained"][name]
            dest = pre / spec["file"]
            if not args.verify_only:
                print(f"=== {name}")
                if spec.get("gdrive_id"):
                    gdrive_download(spec["gdrive_id"], dest)
                else:
                    download(spec["url"], dest)
            if not dest.exists():
                raise FileNotFoundError(f"{dest} missing")
            r = {"file": os.path.relpath(dest, ROOT), "bytes": dest.stat().st_size, "sha256": file_hash(dest),
                 "source": spec.get("url") or spec.get("source"), "architecture": spec["architecture"],
                 "training_data": spec["training_data"], "license": spec["license"],
                 "checked": time.strftime("%Y-%m-%d %H:%M:%S")}
            r["load_test"] = test_load(cfg, name)
            r["linked_as"] = os.path.relpath(link_into_original(dest, spec["file"]), ROOT)
            man["pretrained"][name] = r
            print(f"  OK {spec['file']}: {r['bytes'] / 1e6:.1f} MB sha256={r['sha256'][:16]}... load={r['load_test']}")
            rec["outputs"].append(r["file"])
        if not args.skip_lpips:
            import torch  # noqa: F401
            import lpips
            lpips.LPIPS(net="vgg", verbose=False)   # downloads VGG16 weights into $TORCH_HOME once
            man["lpips_vgg_cached_in"] = os.environ["TORCH_HOME"]
            print("  LPIPS VGG weights cached in", os.environ["TORCH_HOME"])
        save_json(man, man_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
