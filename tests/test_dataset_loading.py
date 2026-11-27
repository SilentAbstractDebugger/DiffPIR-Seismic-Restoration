import numpy as np
import segyio


def _write_segy(path, data, dt_us=2000, il=None, xl=None, ffid=None, chan=None):
    spec = segyio.spec()
    spec.format = 5
    spec.samples = list(range(data.shape[1]))
    spec.tracecount = data.shape[0]
    with segyio.create(str(path), spec) as f:
        f.bin[segyio.BinField.Interval] = dt_us
        for i, tr in enumerate(data):
            h = {segyio.TraceField.TRACE_SAMPLE_INTERVAL: dt_us, segyio.TraceField.TraceIdentificationCode: 1}
            if il is not None:
                h[segyio.TraceField.INLINE_3D] = int(il[i]); h[segyio.TraceField.CROSSLINE_3D] = int(xl[i])
            if ffid is not None:
                h[segyio.TraceField.FieldRecord] = int(ffid[i]); h[segyio.TraceField.TraceNumber] = int(chan[i])
            f.header[i] = h
            f.trace[i] = tr.astype(np.float32)


def test_read_model_2d(tmp_path):
    from src.datasets.segy_io import read_model_2d, inspect_segy
    rng = np.random.default_rng(0)
    model = rng.uniform(1500, 4500, (40, 100)).astype(np.float32)   # (nx traces, nz samples)
    p = tmp_path / "vp.segy"; _write_segy(p, model)
    out = read_model_2d(p)
    assert out.shape == (100, 40) and np.allclose(out, model.T)
    info = inspect_segy(p)
    assert info["n_traces"] == 40 and info["n_samples"] == 100 and info["dt_ms"] == 2.0


def test_read_poststack_3d_geometry(tmp_path):
    from src.datasets.segy_io import read_poststack_3d
    n_il, n_xl, ns = 5, 7, 30
    vol = np.arange(n_il * n_xl * ns, dtype=np.float32).reshape(n_il, n_xl, ns)
    il, xl = np.meshgrid(np.arange(100, 100 + n_il), np.arange(200, 200 + n_xl), indexing="ij")
    p = tmp_path / "v.sgy"; _write_segy(p, vol.reshape(-1, ns), il=il.ravel(), xl=xl.ravel())
    cube, info = read_poststack_3d(p)
    assert cube.shape == (n_il, n_xl, ns) and np.allclose(cube, vol)
    assert info["inline_range"] == [100, 104] and info["crossline_range"] == [200, 206]


def test_read_prestack_grouping_and_aux_drop(tmp_path):
    from src.datasets.segy_io import read_prestack_2d
    n_shot, n_ch, ns = 4, 6, 20
    data = np.random.default_rng(1).normal(size=(n_shot * n_ch, ns)).astype(np.float32)
    ffid = np.repeat(np.arange(1, n_shot + 1), n_ch)
    chan = np.tile(np.arange(n_ch, 0, -1), n_shot)          # reversed channel order in file
    p = tmp_path / "shots.sgy"; _write_segy(p, data, ffid=ffid, chan=chan)
    cube, info = read_prestack_2d([p])
    assert cube.shape == (n_shot, n_ch, ns) and info["n_shots"] == n_shot
    assert np.allclose(cube[0, 0], data[n_ch - 1])          # sorted by channel number


def test_patch_dataset(tmp_cfg, fixture_section):
    import json
    from src.preprocessing.builders import build_fixture
    from src.preprocessing.splits import make_split
    from src.datasets.seismic_dataset import SeismicPatchDataset
    from src.utils.config import path
    secs, scales, meta = build_fixture(0)
    d = path(tmp_cfg, "processed") / "test_fixture"; d.mkdir(parents=True)
    np.save(d / "sections.npy", secs); (d / "meta.json").write_text(json.dumps(meta))
    sp = make_split(meta, *secs.shape[::2], tmp_cfg["data"])
    path(tmp_cfg, "splits").mkdir(parents=True, exist_ok=True)
    (path(tmp_cfg, "splits") / "test_fixture.json").write_text(json.dumps(sp))
    ds = SeismicPatchDataset(tmp_cfg, ["test_fixture"], "train", augment=True)
    x = ds[0]
    assert x.shape == (1, 64, 64) and float(x.abs().max()) <= 1.0


def test_resumable_download_and_md5(tmp_path):
    """Serve a file locally, interrupt a download half-way, resume it, verify MD5, reject a bad MD5."""
    import hashlib, http.server, os, threading, functools
    from src.datasets.download import download
    payload = os.urandom(3_000_000)
    srv_dir = tmp_path / "srv"; srv_dir.mkdir(); (srv_dir / "f.bin").write_bytes(payload)

    class H(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
        def send_head(self):                       # minimal Range support
            rng = self.headers.get("Range")
            if not rng:
                return super().send_head()
            start = int(rng.split("=")[1].split("-")[0])
            data = payload[start:]
            self.send_response(206); self.send_header("Content-Length", str(len(data)))
            self.send_header("Content-Range", f"bytes {start}-{len(payload) - 1}/{len(payload)}"); self.end_headers()
            import io
            return io.BytesIO(data)
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(H, directory=str(srv_dir)))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{httpd.server_address[1]}/f.bin"
    os.environ["NO_PROXY"] = "127.0.0.1,localhost"; os.environ["no_proxy"] = "127.0.0.1,localhost"
    dest = tmp_path / "out" / "f.bin"; dest.parent.mkdir()
    (dest.parent / "f.bin.part").write_bytes(payload[:1_000_000])          # simulated interruption
    md5 = hashlib.md5(payload).hexdigest()
    download(url, dest, expected_bytes=len(payload), md5=md5, log=lambda *_: None)
    assert dest.read_bytes() == payload
    import pytest
    dest2 = tmp_path / "out" / "g.bin"
    with pytest.raises(RuntimeError, match="Integrity"):
        download(url, dest2, md5="0" * 32, log=lambda *_: None)
    assert (tmp_path / "out" / "g.bin.corrupt").exists()
    httpd.shutdown()


def test_safe_extract_rejects_traversal(tmp_path):
    import zipfile, pytest
    from src.datasets.download import extract
    z = tmp_path / "bad.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("../evil.txt", "x")
    with pytest.raises(RuntimeError, match="Unsafe"):
        extract(z, tmp_path / "x")
