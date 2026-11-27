import numpy as np
import pytest


def test_normalization_roundtrip_and_polarity():
    from src.preprocessing.normalization import denormalize_section, normalize_section, time_gain
    rng = np.random.default_rng(0)
    x = rng.normal(size=(200, 50)).astype(np.float32) * 3
    g = time_gain(200, 0.004, 2.0)
    r = normalize_section(x, 100.0, g)          # percentile 100 -> no clipping -> exact inverse
    assert r["clipped_fraction"] == 0
    back = denormalize_section(r["data"], r["scale"], g)
    assert np.allclose(back, x, atol=1e-4)
    assert np.all(np.sign(r["data"][x != 0]) == np.sign(x[x != 0]))   # polarity preserved


def test_patch_roundtrip_overlap():
    from src.preprocessing.patches import extract_tiles, merge_tiles
    x = np.random.default_rng(1).normal(size=(150, 230)).astype(np.float32)
    tiles, pos, shp, orig = extract_tiles(x, 64, 16)
    y = merge_tiles(tiles, pos, shp, orig, 16)
    assert y.shape == x.shape and np.allclose(x, y, atol=1e-5)


def test_patch_roundtrip_small_input_padding():
    from src.preprocessing.patches import extract_tiles, merge_tiles
    x = np.random.default_rng(2).normal(size=(40, 50)).astype(np.float32)
    tiles, pos, shp, orig = extract_tiles(x, 64, 16)
    assert tiles.shape[1:] == (64, 64)
    assert np.allclose(merge_tiles(tiles, pos, shp, orig, 16), x, atol=1e-5)


def test_lateral_split_no_leakage():
    from src.preprocessing.splits import check_no_leakage, lateral_split, patch_index
    sp = lateral_split(3, 1000, {"train": 0.7, "val": 0.15, "test": 0.15}, 128)
    check_no_leakage(sp, 128)
    tr, va, te = sp["ranges"]["train"], sp["ranges"]["val"], sp["ranges"]["test"]
    assert va[0] - tr[1] == 128 and te[0] - va[1] == 128
    idx = patch_index(sp["train"], 256, 128, 64)
    assert (idx[:, 2] + 128 <= tr[1]).all()                 # every train patch inside the train block


def test_slice_split_guard():
    from src.preprocessing.splits import slice_split
    sp = slice_split(100, 300, {"train": 0.7, "val": 0.15, "test": 0.15}, 8)
    tr = {s for s, _, _ in sp["train"]}; va = {s for s, _, _ in sp["val"]}; te = {s for s, _, _ in sp["test"]}
    assert not (tr & va or tr & te or va & te)
    assert min(va) - max(tr) > 8 and min(te) - max(va) > 8


def test_leakage_detector_catches_overlap():
    from src.preprocessing.splits import check_no_leakage
    with pytest.raises(AssertionError):
        check_no_leakage({"train": [[0, 0, 100]], "val": [[0, 90, 150]], "test": []}, 64)


def test_forward_model_single_interface():
    from src.preprocessing.forward_model import synthesize
    vp = np.full((400, 3), 2000.0); vp[200:] = 3000.0           # interface at 200 * 5 m = 1000 m
    out = synthesize(vp, np.ones_like(vp), dz=5.0, dt=0.002, nt=600, f_peak=25)
    tr = out["section"][:, 0]
    t_peak = np.argmax(np.abs(tr)) * 0.002
    assert abs(t_peak - 1.0) < 0.006                          # two-way time 2*1000/2000 = 1.0 s
    assert tr[np.argmax(np.abs(tr))] > 0                        # positive impedance contrast -> positive peak
    r = out["reflectivity"][:, 0]
    assert np.isclose(r.max(), (3000 - 2000) / (3000 + 2000), atol=1e-6)


def test_velocity_unit_detection():
    from src.preprocessing.forward_model import to_ms
    v, note = to_ms(np.array([1.5, 2.0, 4.5]))
    assert note.startswith("km/s") and v[0] == 1500


def _segy(path, data, **kw):
    from tests.test_dataset_loading import _write_segy
    _write_segy(path, data, **kw)


def test_builders_on_synthetic_files(tmp_path):
    """Every dataset builder on small files with the real file names/formats."""
    import json
    from src.preprocessing.builders import BUILDERS
    from src.preprocessing.splits import check_no_leakage, make_split
    from src.utils.config import load_config
    cfg = load_config("full_experiment")
    rng = np.random.default_rng(0)
    # synthetic model (Marmousi2 layout: one depth column per trace, km/s velocities)
    d = tmp_path / "m"; d.mkdir()
    vp = np.repeat(np.linspace(1.5, 4.5, 300)[None, :], 64, 0).astype(np.float32)      # (traces, depth)
    _segy(d / "vp_marmousi-ii.segy", vp); _segy(d / "density_marmousi-ii.segy", np.full_like(vp, 2.2))
    dc = dict(cfg["datasets"]["marmousi2"]); dc["preprocessing"] = dict(dc["preprocessing"], lateral_decimation=2, n_time_samples=256)
    secs, sc, meta = BUILDERS["convolutional_synthetic"]("marmousi2", dc, d, 99.5)
    assert secs.shape == (1, 256, 32) and np.abs(secs).max() <= 1 and meta["forward_model"]["velocity_unit_detected"].startswith("km/s")
    # prestack 2D (Viking layout: FieldRecord + TraceNumber headers)
    d = tmp_path / "v"; d.mkdir()
    n_shot, n_ch, ns = 300, 12, 200
    ffid = np.repeat(np.arange(n_shot), n_ch) + 1; ch = np.tile(np.arange(1, n_ch + 1), n_shot)
    _segy(d / "seismic.segy", rng.normal(size=(n_shot * n_ch, ns)).astype(np.float32), dt_us=4000, ffid=ffid, chan=ch)
    dc = dict(cfg["datasets"]["viking_graben"]); dc["preprocessing"] = dict(dc["preprocessing"], channels_per_shot=n_ch, n_offset_sections=4)
    secs, sc, meta = BUILDERS["prestack_2d"]("viking_graben", dc, d, 99.5)
    assert secs.shape == (4, ns, n_shot) and meta["dt_s"] == 0.004 and meta["read_info"]["n_shots"] == n_shot
    sp = make_split(meta, *secs.shape[::2], dict(cfg["data"], guard_band_traces=16)); check_no_leakage(sp, 16)
    # post-stack 3D SEG-Y (Teapot layout: inline/crossline in bytes 189/193)
    d = tmp_path / "t"; d.mkdir()
    n_il, n_xl = 40, 30
    il, xl = np.meshgrid(np.arange(1, n_il + 1), np.arange(1, n_xl + 1), indexing="ij")
    _segy(d / "filt_mig.sgy", rng.normal(size=(n_il * n_xl, 100)).astype(np.float32), il=il.ravel(), xl=xl.ravel())
    secs, sc, meta = BUILDERS["poststack_3d"]("teapot_dome", cfg["datasets"]["teapot_dome"], d, 99.5)
    assert secs.shape == (n_il, 100, n_xl) and "slices_of_3d" in meta["section_type"]
    sp = make_split(meta, *secs.shape[::2], cfg["data"]); check_no_leakage(sp, 128)
    # F3 numpy benchmark layout
    d = tmp_path / "f" / "extracted" / "data" / "train"; d.mkdir(parents=True)
    np.save(d / "train_seismic.npy", rng.normal(size=(50, 60, 80)).astype(np.float32))
    secs, sc, meta = BUILDERS["poststack_3d_npy"]("f3_netherlands", cfg["datasets"]["f3_netherlands"], tmp_path / "f", 99.5)
    assert secs.shape == (50, 80, 60)
    json.dumps(meta)                                            # metadata must be JSON-serialisable
