import json, math
import numpy as np
import pytest
import forest_scatter as F
import layout as L
import terrain as T


@pytest.fixture(scope="module")
def data():
    return F.build()


def items(data, role=None):
    a = [it[:5] + [m["key"]] for m in data["meshes"].values() if role in (None, m["role"]) for it in m["items"]]
    return a


def xy(data, role):
    """Positions of a forest class; the Findlinge on the meadow (rocks inside the glade) are the glade's, not the forest's."""
    a = np.array([it[:2] for m in data["meshes"].values() if m["role"] == role for it in m["items"]
                  if not (role == "rock" and L.edge_distance(it[0], it[1]) < 0)])
    return a[:, 0], a[:, 1]


def test_counts_in_spec_range(data):
    c = data["counts"]
    assert 5000 <= c["tree"] <= 10000, c                  # spec: about 5,000 to 10,000 trees
    assert all(c[k] > 0 for k in F.CLASSES), c


def test_nothing_on_the_glade_and_places_free(data):
    for role in F.CLASSES:
        x, y = xy(data, role)
        d = T.edge_distance_grid(x, y)
        assert d.min() >= F.MIN_D[role] - 1e-9, role
        for px, py in zip(x, y):
            assert not L.in_pavilion(px, py, 2.0) and not L.in_pond_area(px, py, 2.0)
            assert math.hypot(px - L.START["x"], py - L.START["y"]) > 15.0


def test_paths_free(data):
    for role in F.CLASSES:
        x, y = xy(data, role)
        d, w = F.path_distance(x, y)
        assert (d > w / 2 + F.PATH_FREE[role] - 1e-9).all(), role


def test_inside_the_wall_or_far_classes(data):
    for role in F.CLASSES:
        x, y = xy(data, role)
        lim = F.FAR_M if role in F.FAR_CLASSES else L.BOUND_M
        assert max(np.abs(x).max(), np.abs(y).max()) <= lim, role
    x, y = xy(data, "tree")
    assert (np.maximum(np.abs(x), np.abs(y)) > L.BOUND_M + 5).sum() > 300     # the forest goes on behind the wall


def test_tree_density_rises_with_distance(data):
    x, y = xy(data, "tree")
    inner = np.maximum(np.abs(x), np.abs(y)) <= L.BOUND_M
    d = T.edge_distance_grid(x, y)[inner]
    # area of each distance band inside the wall, counted on a 0.5 m grid
    g = np.arange(-L.BOUND_M, L.BOUND_M, 0.5) + 0.25
    GX, GY = np.meshgrid(g, g); gd = T.edge_distance_grid(GX, GY)
    bands = [(2, 30), (30, 60), (60, 100), (100, 150), (150, 200)]
    dens = [((d >= a) & (d < b)).sum() / (((gd >= a) & (gd < b)).sum() * 0.25) for a, b in bands]
    assert all(b > a for a, b in zip(dens, dens[1:])), dens
    assert 1 / 250 < dens[0] < 1 / 80 and 1 / 30 < dens[-1] < 1 / 12, dens


def test_minimum_distances(data):
    for role in ("tree", "shrub", "rock", "wood"):
        x, y = xy(data, role)
        r = F.SPACING * np.sqrt(F.area(role, np.maximum(T.edge_distance_grid(x, y), 0)))
        order = np.argsort(x)
        xs, ys, rs = x[order], y[order], r[order]
        for k in range(len(xs)):
            j = k + 1
            while j < len(xs) and xs[j] - xs[k] < rs.max():
                if math.hypot(xs[j] - xs[k], ys[j] - ys[k]) < min(rs[k], rs[j]) - 1e-6:
                    raise AssertionError((role, xs[k], ys[k], xs[j], ys[j]))
                j += 1
    tx, ty = xy(data, "tree")
    sx, sy = xy(data, "shrub")
    for px, py in zip(sx[:400], sy[:400]):
        assert np.hypot(tx - px, ty - py).min() >= F.CROSS[("shrub", "tree")] - 1e-6


def test_every_species_and_variant_used(data):
    plants = [p for p in json.load(open(F.PLANTS))["plants"] if p["role"] != "grass"]
    names = {"SM_RG_%s_%s" % (F.camel(p["key"]), s) for p in plants for s in p["seeds"]}
    assert {n for n in data["meshes"] if not n.startswith("far:")} == names
    for n, m in data["meshes"].items():
        assert m["role"] in F.CLASSES + ("rose", "flower", "climber", "rimstone", "water", "bank", "fartree") and len(m["items"]) > 0, n


def test_groups_cluster(data):
    """Spruce stands in islands: their neighbours are more often spruce than the mixed average says."""
    t = [(it[0], it[1], it[5] == "spruce") for it in items(data, "tree") if T.edge_distance_grid(np.array([it[0]]), np.array([it[1]]))[0] > 120]
    a = np.array(t); s = a[:, 2] > 0
    share = s.mean()
    x, y = a[:, 0], a[:, 1]
    near = [s[(np.hypot(x - x[k], y - y[k]) < 10) & (np.arange(len(x)) != k)].mean() for k in np.nonzero(s)[0][:300]]
    assert np.nanmean(near) > share * 1.15, (np.nanmean(near), share)


def test_on_the_ground_and_scaled(data):
    terr = T.build()
    plants = {p["key"]: p for p in json.load(open(F.PLANTS))["plants"]}
    for it in items(data)[::50]:
        x, y, z, yaw, s, key = it
        if max(abs(x), abs(y)) > T.SIZE // 2 - 2 or key == "water_lily": continue      # lilies float on the water (test_pond_rim_lilies_and_bank)
        h = T.height_at(terr["height"], x, y)
        assert -1.0 < z - h <= 0.0, (key, z, h)
        lo, hi = plants[key]["scale"]; assert lo - 1e-6 <= s <= hi + 1e-6
        assert 0 <= yaw < 360


def test_reproducible(data):
    again = F.build()
    assert again["counts"] == data["counts"] and again["meshes"]["SM_RG_Beech_11"]["items"][:20] == data["meshes"]["SM_RG_Beech_11"]["items"][:20]


def test_rock_sink():
    d = {"meshes": {"SM_RG_Boulder_11": {"role": "rock", "items": [[0, 0, 1.0, 0, 2.0]]}, "SM_RG_Log_11": {"role": "wood", "items": [[0, 0, 1.0, 0, 1.0]]}}}
    F.apply_rock_sink(d, {"SM_RG_Boulder_11": 100.0, "SM_RG_Log_11": 50.0})
    assert d["meshes"]["SM_RG_Boulder_11"]["items"][0][2] == round(1.0 - F.ROCK_SINK * 2.0, 3)
    assert d["meshes"]["SM_RG_Log_11"]["items"][0][2] == 1.0


def test_roses_in_groups_around_the_places_and_the_edge(data):
    r = [(it[0], it[1]) for m in data["meshes"].values() if m["role"] == "rose" for it in m["items"]]
    assert data["counts"]["rose_groups"] >= 10 and len(r) == data["counts"]["rose"]
    for x, y in r:
        assert not L.in_pavilion(x, y, 1.0) and not L.in_pond_area(x, y, 1.0)            # the free rims stay free
        assert math.hypot(x - L.START["x"], y - L.START["y"]) >= F.SPAWN_FREE_M
        d, w = L.path_distance(x, y); assert d > w / 2 + 1.0
        assert L.edge_distance(x, y) < F.ROSE_SINGLES[2] + 1e-6
    # clusters of roses closer than 1.6 m: groups of 3..9 plus singles in the saum
    n = len(r); parent = list(range(n))
    def root(i):
        while parent[i] != i: parent[i] = parent[parent[i]]; i = parent[i]
        return i
    for i in range(n):
        for j in range(i + 1, n):
            if math.hypot(r[i][0] - r[j][0], r[i][1] - r[j][1]) < 1.6: parent[root(i)] = root(j)
    sizes = {}
    for i in range(n): sizes[root(i)] = sizes.get(root(i), 0) + 1
    groups = [s for s in sizes.values() if s >= F.ROSE_GROUP[0]]
    assert len(groups) >= 10 and max(groups) <= 2 * F.ROSE_GROUP[1]        # two groups may touch
    near_pav = [p for p in r if math.hypot(p[0] - L.PAVILION["c"][0], p[1] - L.PAVILION["c"][1]) < L.PAVILION["r"] + 4]
    near_pond = [p for p in r if L.in_pond_area(p[0], p[1], 3.5)]
    assert len(near_pav) >= 6 and len(near_pond) >= 6


def test_flowers_on_the_meadow_only(data):
    f = [(it[0], it[1], m["key"]) for m in data["meshes"].values() if m["role"] == "flower" for it in m["items"]]
    assert 600 < len(f) < 3000 and len({k for _, _, k in f}) >= 6
    for x, y, _ in f:
        assert L.edge_distance(x, y) < -1.0 and not L.in_pavilion(x, y, F.PLACE_FREE_M) and not L.in_pond_area(x, y, F.PLACE_FREE_M)
        assert math.hypot(x - L.START["x"], y - L.START["y"]) >= F.SPAWN_FREE_M


def test_findlinge_on_the_meadow(data):
    rocks = [(it[0], it[1]) for m in data["meshes"].values() if m["role"] == "rock" for it in m["items"] if L.edge_distance(it[0], it[1]) < 0]
    assert len(rocks) == F.FINDLINGE[0] == data["counts"]["findlinge"]
    for i, (x, y) in enumerate(rocks):
        assert not L.in_pavilion(x, y, 3.0) and not L.in_pond_area(x, y, 3.0) and math.hypot(x, y) >= 6.0
        assert all(math.hypot(x - a, y - b) >= F.FINDLINGE[3] for a, b in rocks[i + 1:])


def test_pavilion_climbers(data):
    import pavilion as PV
    c = [(it[0], it[1]) for m in data["meshes"].values() if m["role"] == "climber" for it in m["items"]]
    want = [(L.PAVILION["c"][0] + x, L.PAVILION["c"][1] + y) for x, y, _ in PV.climber_spots()]
    assert sorted((round(x, 2), round(y, 2)) for x, y in c) == sorted((round(x, 2), round(y, 2)) for x, y in want)
    keys = {m["key"] for m in data["meshes"].values() if m["role"] == "climber"}
    assert keys == {"climber_red", "climber_pink"}


def _e(x, y): return math.hypot((x - L.POND["c"][0]) / L.POND["half"][0], (y - L.POND["c"][1]) / L.POND["half"][1])


def test_pond_rim_lilies_and_bank(data):
    rim = [it for m in data["meshes"].values() if m["role"] == "rimstone" for it in m["items"]]
    assert len(rim) == F.RIM["count"] - F.RIM["gaps"]
    for it in rim:
        assert len(it) == 8 and abs(_e(it[0], it[1]) - F.RIM["e"]) <= F.RIM["e_jit"] + 0.02
        assert abs(it[5]) <= F.RIM["tilt"] and abs(it[6]) <= F.RIM["tilt"] and F.RIM["zmul"][0] <= it[7] <= F.RIM["zmul"][1]
    lil = [it for m in data["meshes"].values() if m["role"] == "water" for it in m["items"]]
    assert 15 <= len(lil) <= 45 and len({round(it[2], 4) for it in lil}) == 1          # all on the water's level
    assert all(_e(it[0], it[1]) < F.LILY["e_max"] + 0.1 for it in lil)
    bank = [it for m in data["meshes"].values() if m["role"] == "bank" for it in m["items"]]
    assert len(bank) >= 25 and all(0.8 <= _e(it[0], it[1]) <= 1.5 for it in bank)
    for it in bank: assert math.hypot(it[0], it[1]) >= F.SPAWN_FREE_M


def test_far_forest_beyond_the_landscape(data):
    import far as FAR
    q = FAR.quantised(T.build())
    far = [(k, m) for k, m in data["meshes"].items() if k.startswith("far:")]
    assert far and all(m["role"] == "fartree" and k == "far:" + m["mesh"] for k, m in far)
    pts = np.array([it[:3] for _, m in far for it in m["items"]])
    cheb = np.maximum(np.abs(pts[:, 0]), np.abs(pts[:, 1]))
    assert cheb.min() > F.FAR_M and cheb.max() <= FAR.FAR_TREES
    assert np.allclose(pts[:, 2], FAR.height(q, pts[:, 0], pts[:, 1]) - F.FAR_SINK, atol=2e-3)
    assert len(pts) > 5000
