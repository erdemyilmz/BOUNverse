import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from geospatial.projection import LocalFrame  # noqa: E402
from geospatial.terrain import Heightfield  # noqa: E402
from generation import meshes as M  # noqa: E402
from reconstruction.align import apply, umeyama  # noqa: E402
from video_processing import analysis as A  # noqa: E402


def test_projection_axes_and_roundtrip():
    f = LocalFrame(41.0841, 29.0508, 100)
    x, z = f.lonlat_to_xz(29.0508 + 0.001, 41.0841 + 0.001)  # NE of origin
    assert x > 0 and z < 0                                    # east = +x, north = -z
    assert abs(x - 83.9) < 1.0 and abs(-z - 111.0) < 1.0
    lon, lat = f.xz_to_lonlat(x, z)
    assert abs(lon - 29.0518) < 1e-9 and abs(lat - 41.0851) < 1e-9


def test_heightfield_sample_matches_mesh_triangles():
    rng = np.random.default_rng(0)
    y = rng.uniform(0, 10, (5, 6)).astype(np.float32)
    hf = Heightfield(-10, -20, 4.0, y, np.zeros_like(y, bool))
    xs = hf.x0 + np.arange(hf.nx) * hf.step
    zs = hf.z0 + np.arange(hf.nz) * hf.step
    mesh = M.grid_mesh(xs, zs, y)
    assert (mesh.face_normals[:, 1] > 0).all()
    V, F = mesh.vertices, mesh.faces
    for _ in range(60):
        px, pz = rng.uniform(-9.9, 9.9), rng.uniform(-19.9, -4.1)
        for f in F:
            a, b, c = V[f][:, [0, 2]]
            T = np.column_stack([b - a, c - a])
            l1, l2 = np.linalg.solve(T, np.array([px, pz]) - a)
            if l1 >= -1e-9 and l2 >= -1e-9 and l1 + l2 <= 1 + 1e-9:
                y_mesh = V[f[0], 1] + l1 * (V[f[1], 1] - V[f[0], 1]) + l2 * (V[f[2], 1] - V[f[0], 1])
                assert hf.sample(px, pz) == pytest.approx(y_mesh, abs=1e-4)
                break
        else:
            raise AssertionError("point not on any face")


def test_extrusion_is_y_up_and_closed():
    m = M.extrude_footprint([(0, 0), (10, 0), (10, 6), (0, 6)], [], -2, 9)
    assert np.allclose(m.bounds, [[0, -2, 0], [10, 9, 6]])
    assert m.is_watertight and m.volume > 0


def test_pitched_roof_normals_point_outward():
    roof, rh = M.pitched_roof([(0, 0), (20, 0), (20, 8), (0, 8)], 10.0, "hipped", 30)
    assert rh == pytest.approx(4 * np.tan(np.radians(30)))
    assert (roof.face_normals[:, 1] >= -1e-9).all()


def test_umeyama_recovers_similarity():
    rng = np.random.default_rng(1)
    src = rng.normal(size=(6, 3))
    ang = 0.7
    R = np.array([[np.cos(ang), 0, np.sin(ang)], [0, 1, 0], [-np.sin(ang), 0, np.cos(ang)]])
    dst = 3.5 * (R @ src.T).T + [10, 2, -5]
    s, R2, t = umeyama(src, dst)
    assert s == pytest.approx(3.5) and np.allclose(apply(s, R2, t, src), dst)


def _textured(seed, shift=0):
    """Synthetic 'scene': smooth colour field with many hard-edged rectangles (natural-ish
    statistics, so blur changes sharpness but not the colour histogram)."""
    rng = np.random.default_rng(seed)
    low = rng.uniform(40, 220, (6, 8, 3)).astype(np.float32)
    img = cv2.resize(low, (1280, 480), interpolation=cv2.INTER_CUBIC).clip(0, 255).astype(np.uint8)
    for _ in range(220):
        x, y = int(rng.integers(0, 1240)), int(rng.integers(0, 450))
        w, h = int(rng.integers(6, 40)), int(rng.integers(6, 30))
        col = tuple(int(c) for c in img[y, x] // 2)
        cv2.rectangle(img, (x, y), (x + w, y + h), col, -1)
    return np.ascontiguousarray(img[:, shift % 640: shift % 640 + 640])


def test_blur_dedupe_and_scene_measures():
    a, b = _textured(1), _textured(1, 40)
    other = _textured(2)
    ga, gb, go = (cv2.cvtColor(x, cv2.COLOR_BGR2GRAY) for x in (a, b, other))
    assert A.sharpness(ga) > 5 * A.sharpness(cv2.GaussianBlur(ga, (21, 21), 8))
    assert A.hamming(A.dhash(ga), A.dhash(ga)) == 0
    assert A.hamming(A.dhash(ga), A.dhash(go)) > 15
    m = A.OrbMatcher(2000)
    assert m.inliers(m.detect(ga), m.detect(gb)) > 40


def test_video_stage_on_synthetic_clip(tmp_path, monkeypatch):
    from video_processing import pipeline as P
    vid = tmp_path / "synthetic_clip.mp4"
    w = cv2.VideoWriter(str(vid), cv2.VideoWriter_fourcc(*"mp4v"), 10, (640, 480))
    for i in range(40):                        # shot 1: panning texture
        w.write(_textured(1, i * 6))
    for i in range(30):                        # shot 2: different scene, half blurred
        f = _textured(7, i * 5)
        w.write(cv2.GaussianBlur(f, (31, 31), 12) if (i // 2) % 2 else f)
    w.release()
    monkeypatch.setattr(P, "FRAMES_DIR", tmp_path / "frames")
    monkeypatch.setattr(P, "OUT", tmp_path / "out")
    vcfg = P.read_json(P.VIDEO_CFG)
    vcfg["sampling"]["fps"] = 5
    res = P.process_video({"id": "synthetic", "path": vid}, vcfg)
    assert res["shots"] == 2
    assert res["rejected"]["rejected_blur"] >= 5
    assert 5 <= res["kept"] < res["sampled"]
