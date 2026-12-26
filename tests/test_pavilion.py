import math
import numpy as np
import pytest
import layout as L
import pavilion as P
import props


@pytest.fixture(scope="module")
def geo():
    V, T, U, M = P.mesh(P.parts())
    return V, T, U, M


def test_fits_the_place_and_the_reference_shape(geo):
    V = geo[0]
    assert np.abs(V[:, :2]).max() <= P.FLOOR[0] + 1e-6 and math.hypot(P.FLOOR[0], P.FLOOR[0]) < L.PAVILION["r"]
    assert 4.5 < V[:, 2].max() <= 5.0 and V[:, 2].min() >= -1e-9
    assert 20000 < len(geo[1]) < 150000
    assert set(geo[3]) == {"paint", "stone"}


def test_faces_point_outwards():
    prts = [p for p in P.parts() if p["kind"] == "beam"][::7]
    V, T, _, _ = P.mesh(prts)
    k = 0
    for p in prts:
        c = (p["p0"] + p["p1"]) / 2
        for f in range(6):
            a, b, cc = V[T[k]]; assert np.dot(np.cross(b - a, cc - a), (a + b + cc) / 3 - c) >= 0
            k += 2


def test_openings_free_to_walk_through(geo):
    """East, north and south arches: room for Jodi (capsule r 0.3, 1.8 m): nothing within 0.95 m of the middle below 1.5 m, within 0.7 m below 2.1 m."""
    V, T, _, M = geo
    cen = V[T].mean(1)
    for name in P.OPEN:
        nx, ny = P.SIDES[name]
        along = cen[:, 0] * -ny + cen[:, 1] * nx; out = cen[:, 0] * nx + cen[:, 1] * ny
        wall = (np.abs(out - P.HALF) < 0.15) & (cen[:, 2] > 0.1)
        hit = wall & (((np.abs(along) < 0.95) & (cen[:, 2] < 1.5)) | ((np.abs(along) < 0.7) & (cen[:, 2] < 2.1)))
        assert not hit.any(), name
    assert "west" not in P.OPEN


def test_seats_stand_free_and_face_east():
    boxes = P.collision_boxes()[1:] + [P.bench_box()]          # not the floor (she stands on it)
    for name, so in P.seats():
        ap, la, tp = (np.array(so[k]) for k in ("ActorPosition", "ActorLookAt", "TracingPoint"))
        assert la[0] > ap[0] and abs(la[1] - ap[1]) < 1e-9                      # looks east, along the bench's normal
        assert abs(ap[2] - P.FLOOR[1]) < 1e-9 and abs(tp[2] - (P.FLOOR[1] + P.BENCH["seat"])) < 1e-9
        for c, h in boxes:                                                      # the capsule (r 30, 1.6 m) touches no collision box
            dx = max(abs(ap[0] - c[0]) - h[0], 0); dy = max(abs(ap[1] - c[1]) - h[1], 0)
            assert math.hypot(dx, dy) > P.CAPSULE_R + 0.01 or c[2] - h[2] > 1.7, (name, c, h)
        assert abs(ap[0]) + P.CAPSULE_R < P.HALF - P.POST and abs(ap[1]) + P.CAPSULE_R < P.HALF - P.POST
    assert abs(P.SEAT_Y[0] - P.SEAT_Y[1]) >= 2 * P.CAPSULE_R


def test_bench_box_leaves_the_seat_front_free():
    (cx, _, _), (hx, _, _) = P.bench_box()
    assert abs((cx + hx) - (P.BENCH["front_x"] - P.BENCH_BLOCK_GAP)) < 1e-9
    V, _, _, _ = P.mesh(P.bench_parts())
    assert abs(V[:, 0].max() - P.BENCH["front_x"]) < 0.03 and V[:, 1].max() <= P.BENCH["half_w"] + 0.03


def test_use_copy_is_inflated():
    a = P.mesh(P.bench_parts())[0]; b = P.mesh(P.bench_parts(P.USE_INFLATE))[0]
    assert np.all(b.max(0) - a.max(0) > P.USE_INFLATE * 0.9) and np.all(a.min(0) - b.min(0) > P.USE_INFLATE * 0.9)


def test_climbers_outside_the_corner_panels():
    sp = P.climber_spots()
    assert len(sp) == 8
    for x, y, yaw in sp:
        assert max(abs(x), abs(y)) > P.HALF + 0.2 and min(abs(x), abs(y)) > P.ARCH_POST          # outside, beside the arches
        assert math.hypot(x, y) < L.PAVILION["r"] - 0.5


def test_props_world():
    d = props.build()
    cx, cy, top = d["pavilion"]["loc"]
    assert (cx, cy) == L.PAVILION["c"]
    for st in d["seats"]:
        ap = st["sockets_cm"]["ActorPosition"]
        assert abs(ap[2] / 100 - d["floor_top"]) < 1e-4 and abs(ap[0] / 100 - (cx + P.BENCH["front_x"] + P.SEAT_GAP)) < 1e-4
    w = d["water"]
    assert w["z"] < top - L.PAVILION["lift"] and 0.25 < w["depth"] < 0.4
