import math
import layout as L


def _ring(n=720):
    return [2 * math.pi * i / n for i in range(n)]


def test_clearing_about_45_m_irregular():
    rs = [L.clearing_radius(t) for t in _ring()]
    assert 21.0 <= min(rs) < 22.0 and 23.0 < max(rs) <= 24.0          # irregular, about 45 m across
    assert abs(sum(rs) / len(rs) - L.CLEARING_R) < 0.05
    assert L.edge_distance(0, 0) == -L.clearing_radius(0.0)
    assert abs(L.edge_distance(L.clearing_radius(1.0) * math.cos(1.0), L.clearing_radius(1.0) * math.sin(1.0))) < 1e-9


def _outline(kind, n=360):
    if kind == "pav":
        (cx, cy), r = L.PAVILION["c"], L.PAVILION["r"]
        return [(cx + r * math.cos(a), cy + r * math.sin(a)) for a in _ring(n)]
    (cx, cy), (ax, ay), m = L.POND["c"], L.POND["half"], L.POND["rim"]
    return [(cx + (ax + m) * math.cos(a), cy + (ay + m) * math.sin(a)) for a in _ring(n)]


def test_places_8_m_inside_the_forest_edge():
    for kind in ("pav", "pond"):
        assert max(L.edge_distance(x, y) for x, y in _outline(kind)) <= -8.0, kind


def test_places_6_m_apart():
    d = min(math.hypot(px - qx, py - qy) for px, py in _outline("pav") for qx, qy in _outline("pond"))
    assert d >= 6.0


def test_sizes():
    assert L.PAVILION["r"] * 2 == 8.0 and L.PAVILION["lift"] == 0.15
    assert tuple(2 * h for h in L.POND["half"]) == (6.0, 10.0) and L.POND["depth"] == 0.4 and L.POND["rim"] == 1.5
    assert L.pond_norm(*L.POND["c"]) == 0.0 and abs(L.pond_norm(L.POND["c"][0] + 3.0, 0.0) - 1.0) < 1e-12


def test_start_free_and_facing_the_pavilion():
    x, y = L.START["x"], L.START["y"]
    assert not L.in_pavilion(x, y, 1.0) and not L.in_pond_area(x, y, 1.0)
    yaw = math.radians(L.START["yaw"]); px, py = L.PAVILION["c"]
    to = math.atan2(py - y, px - x)
    assert abs(math.atan2(math.sin(to - yaw), math.cos(to - yaw))) < math.radians(5)


def test_bound_15_m_inside_the_landscape():
    assert L.HALF_M - L.BOUND_M == 15.0 and L.HALF_M * 2 == 504.0


def test_no_numpy_for_the_editor():
    assert "numpy" not in open(L.__file__).read()


def test_three_paths_inside_the_wall_and_away_from_the_places():
    assert len(L.PATHS) == 3
    for i in range(3):
        p = L.path_points(i)
        length = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(p, p[1:]))
        assert 150.0 <= length <= 220.0, (i, length)
        assert max(max(abs(x), abs(y)) for x, y, _ in p) <= L.BOUND_M - 10.0, i
        assert -1.5 < L.edge_distance(p[0][0], p[0][1]) < 0.0            # starts at the edge
        assert L.edge_distance(p[-1][0], p[-1][1]) > 120.0                # ends in the deep forest
        assert all(L.edge_distance(x, y) > -2.0 for x, y, _ in p)          # never crosses the glade
        assert 1.0 <= p[0][2] <= 1.5 and p[-1][2] < p[0][2]
        for x, y, _ in p:
            assert not L.in_pavilion(x, y, 6.0) and not L.in_pond_area(x, y, 6.0)


def test_paths_do_not_meet():
    pts = [L.path_points(i) for i in range(3)]
    for i in range(3):
        for j in range(i + 1, 3):
            assert min(math.hypot(a[0] - b[0], a[1] - b[1]) for a in pts[i] for b in pts[j]) > 15.0


def test_path_distance():
    x, y, w = L.path_points(1)[40]
    d, ww = L.path_distance(x, y); assert d < 1e-9 and abs(ww - w) < 1e-9
    assert L.path_distance(0.0, 0.0)[0] > 15.0
