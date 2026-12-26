import json, math
import numpy as np
import pytest
import layout as L
import terrain as T


@pytest.fixture(scope="module")
def land():
    return T.build()


def _at(a, x, y):
    return T.height_at(a, x, y)


def test_grid():
    X, Y = T.world_xy()
    assert X.shape == (T.SIZE, T.SIZE) == (505, 505) and X[0, 0] == -252 and X[0, -1] == 252 and Y[-1, 0] == 252
    assert (T.SIZE - 1) % 126 == 0                                        # whole components of 2 x 63 quads


def test_gentle_hills(land):
    h = land["height"]; X, Y = T.world_xy(); out = np.hypot(X, Y) > 80
    assert 6.0 <= (h[out].max() - h[out].min()) <= 16.0                   # about +-6 m
    gy, gx = np.gradient(h.astype(np.float64))
    assert np.degrees(np.arctan(np.hypot(gx, gy))).max() <= 20.0


def test_glade_floor_flat_hollow(land):
    h, f = land["height"], land["floor"]
    assert abs(_at(h, 0, 0) - f) < 0.02
    pts = [(12 * math.cos(a), 12 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 72)]
    pts = [(x, y) for x, y in pts if not L.in_pavilion(x, y, 2.0) and not (L.pond_norm(x, y) <= 1.1)]   # the pavilion disc and pond hollow have their own heights
    assert len(pts) > 40 and all(abs(_at(h, x, y) - f) < 0.02 for x, y in pts)
    rim = [_at(h, (L.clearing_radius(a) + 2) * math.cos(a), (L.clearing_radius(a) + 2) * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 72)]
    assert np.mean(rim) > f + 0.3                                         # a hollow: the edge lies higher


def test_pavilion_place_flat_and_lifted(land):
    h, f = land["height"], land["floor"]; X, Y = T.world_xy()
    m = np.hypot(X - L.PAVILION["c"][0], Y - L.PAVILION["c"][1]) <= L.PAVILION["r"]
    assert h[m].max() - h[m].min() < 0.02 and abs(h[m].mean() - (f + L.PAVILION["lift"])) < 0.02


def test_pond_hollow_and_flat_rim(land):
    h, f = land["height"], land["floor"]; X, Y = T.world_xy()
    (cx, cy), (ax, ay) = L.POND["c"], L.POND["half"]
    e = np.hypot((X - cx) / ax, (Y - cy) / ay)
    assert abs(_at(h, cx, cy) - (f - L.POND["depth"])) < 0.02
    rim = (e > 1.0) & np.vectorize(L.in_pond_area)(X, Y)
    assert np.abs(h[rim] - f).max() < 0.02


def test_layers(land):
    w = land["layers"]; X, Y = T.world_xy()
    assert set(w) == set(T.LAYERS)
    d = np.vectorize(L.edge_distance)(X, Y)
    pond = np.hypot((X - L.POND["c"][0]) / L.POND["half"][0], (Y - L.POND["c"][1]) / L.POND["half"][1])
    assert w["meadow"][(d < -4) & (pond > 1.02)].min() > 0.95 and w["meadow"][d > 6].max() < 0.05    # the pond's ground is earth (stage 6)
    assert w["leaf_litter"][d > 6].mean() > 0.5 and 0.05 < w["moss"][d > 20].mean() < 0.5
    s = sum(w.values()); assert np.allclose(s, 1.0, atol=1e-5)


def test_reproducible(land):
    assert np.array_equal(T.build()["height"], land["height"])


def test_write(tmp_path, land):
    T.write(str(tmp_path))
    j = json.load(open(tmp_path / "land.json"))
    assert j["size"] == 505 and j["num_subsections"] == 2 and j["subsection_quads"] == 63 and j["layers"] == list(T.LAYERS)
    r = np.fromfile(tmp_path / "height.r16", np.uint16).reshape(505, 505)
    assert abs((int(r[252, 252]) - 32768) * 100 / 128 / 100 - land["floor"]) < 0.01
    ws = sum(np.fromfile(tmp_path / (n + ".raw"), np.uint8).astype(int) for n in T.LAYERS)
    assert (ws == 255).all()
    assert abs(j["start_z_m"] - land["floor"]) < 0.01


def test_edge_distance_grid_matches_layout():
    X, Y = T.world_xy()
    d = T.edge_distance_grid(X, Y)
    for x, y in ((0, 0), (10.3, -4.2), (-30, 25), (100, 100), (-250, 3)):
        i, j = T.grid_index(x, y)
        assert abs(d[i, j] - L.edge_distance(X[i, j], Y[i, j])) < 1e-9


def test_grid_index_and_height_at(land):
    h = land["height"]
    assert T.grid_index(0, 0) == (252, 252) and T.grid_index(-252, 252) == (504, 0)
    with pytest.raises(ValueError): T.grid_index(253, 0)
    q = T.height_to_r16(h).astype(np.float64) / 128 - 256
    assert T.height_at(h, 10, -7) == pytest.approx(q[245, 262])
    mid = T.height_at(h, 10.5, -7)
    assert min(q[245, 262], q[245, 263]) - 1e-9 <= mid <= max(q[245, 262], q[245, 263]) + 1e-9


def test_half_size_linked():
    assert L.HALF_M == (T.SIZE - 1) / 2


def test_path_layer(land):
    import layout as L
    w = land["layers"]
    for i in range(len(L.PATHS)):
        for x, y, wd in L.path_points(i)[5::10]:
            gi, gj = T.grid_index(x, y)
            assert w["path"][gi - 1:gi + 2, gj - 1:gj + 2].max() > 0.65, (i, x, y)     # 1 m grid: the nearest vertex can lie 0.3 m beside a 0.9 m path
    X, Y = T.world_xy()
    pd, _ = T.path_distance_grid(X, Y)
    pond = np.hypot((X - L.POND["c"][0]) / L.POND["half"][0], (Y - L.POND["c"][1]) / L.POND["half"][1])
    assert w["path"][(pd > 3) & (pond > 1.0)].max() < 1e-6 and w["path"][pd < 0.2].min() > 0.8
    assert w["path"][pond < 0.85].min() > 0.99                        # stage 6: earth under the pond's water
    assert np.allclose(sum(w[n] for n in T.LAYERS), 1.0, atol=1e-5)


def test_land_material_has_the_terrain_layers():
    import ast, os
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "roseglade", "landscape_material.py")).read()
    line = next(l for l in src.splitlines() if l.startswith("LAYERS = "))
    assert tuple(ast.literal_eval(line.split("=", 1)[1].split("#")[0].strip())) == T.LAYERS
