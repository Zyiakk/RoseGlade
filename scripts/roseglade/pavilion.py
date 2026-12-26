"""The rose pavilion after the owner's reference (stage 6): a square white treillage pavilion. Pure geometry, no bpy: Blender (roseglade_props.py)
turns the parts into meshes, the tests check them. Local metres: origin in the middle of the place's top, x east, y south, z up (UE axes).

Parts are beams (oriented boxes: from p0 to p1, `w` across in the plane given by the normal, `t` along the normal) and lathes, each with a material:
"paint" (the white wood) or "stone" (the floor). The lattice is diagonal slats clipped to a region of a panel (plane or the curved roof faces);
the two slat directions lie on either side of the panel's plane, so crossings do not fight.
Open: east (to the spawn), north, south. West: a low balustrade with the bench in front of it, looking east through the east arch."""
import math
import numpy as np

HALF = 1.8                      # posts' centre lines on the square's sides
POST = 0.12                     # square posts
ARCH_POST = 1.15                # the arch posts' centres along a side
ARCH_SPRING, ARCH_R = 1.55, 1.05   # the arch board's centre line: springing height, radius (crown at 2.60, its outer edge 2.64)
FRIEZE = (2.70, 2.95)           # the band round the top of the walls
GABLE_TOP = 3.75
ROOF = (2.95, 4.55, 1.75)       # bell roof: base, apex, half width at the base
FINIAL = ((0.07, 0.0), (0.09, 0.05), (0.05, 0.11), (0.05, 0.16), (0.09, 0.22), (0.09, 0.27), (0.05, 0.32), (0.02, 0.38), (0.0, 0.40))
SLAT = (0.035, 0.012, 0.14)     # lattice slat width, thickness, spacing between parallel slats
FRAME = (0.08, 0.05)            # frame boards: width, thickness
BALUSTRADE = 0.90
FLOOR = (1.95, 0.04)            # stone floor: half width, thickness (its top is the floor the bench and the seats stand on)
OPEN = ("east", "north", "south")
SIDES = {"east": (1, 0), "west": (-1, 0), "south": (0, 1), "north": (0, -1)}
# bench (west side, facing east)
BENCH = {"back_x": -1.55, "front_x": -1.05, "half_w": 0.70, "seat": 0.45, "back_top": 0.95}
SEAT_Y = (-0.35, 0.35)
SEAT_GAP, SEAT_LOOK = 0.25, (0.80, 0.50)     # ActorPosition before the seat's front edge; ActorLookAt ahead and up (as an earlier map's armchair)
BENCH_BLOCK_GAP = 0.07                        # the bench's collision box ends this far behind the seat's front edge: Jodi's capsule (r 30) stands free
CAPSULE_R = 0.30
USE_INFLATE = 0.012                           # the use copy of the bench lies this far outside it (an earlier map: SEAT_COPY_INFLATE)


def _v(*a): return np.array(a, dtype=np.float64)


def beam(p0, p1, w, t, nrm, mat):
    return {"kind": "beam", "p0": _v(*p0), "p1": _v(*p1), "w": float(w), "t": float(t), "n": _v(*nrm), "mat": mat}


def side_frame(name):
    """Origin on the side's centre line at the floor, s (along the side, right when looking at it from outside... any consistent) and outward normal."""
    nx, ny = SIDES[name]
    n = _v(nx, ny, 0.0); s = _v(-ny, nx, 0.0)
    return n * HALF, s, n


def _panel_lattice(o, s, n, inside, s_rng, z_rng, out):
    """Diagonal slats over the region inside(s, z) of the panel through o (s along, z up, n normal)."""
    w, th, d = SLAT
    step = d * math.sqrt(2.0)
    for sign, off in ((1.0, th * 0.5), (-1.0, -th * 0.5)):
        lo, hi = s_rng[0] - z_rng[1], s_rng[1] - z_rng[0]
        if sign < 0: lo, hi = s_rng[0] + z_rng[0], s_rng[1] + z_rng[1]
        for c in np.arange(math.floor(lo / step) * step + step / 2, hi, step):
            zs = np.arange(z_rng[0], z_rng[1] + 1e-9, 0.01)
            ss = (c + zs) if sign > 0 else (c - zs)
            ok = np.array([s_rng[0] <= a <= s_rng[1] and inside(a, b) for a, b in zip(ss, zs)])
            k = 0
            while k < len(ok):
                if not ok[k]: k += 1; continue
                j = k
                while j + 1 < len(ok) and ok[j + 1]: j += 1
                if j > k:
                    p0 = o + s * ss[k] + _v(0, 0, zs[k]) + n * off; p1 = o + s * ss[j] + _v(0, 0, zs[j]) + n * off
                    out.append(beam(p0, p1, w, th, n, "paint"))
                k = j + 1
    return out


def roof_half(z):
    z0, z1, h0 = ROOF
    t = min(max((z - z0) / (z1 - z0), 0.0), 1.0)
    return h0 * (0.5 + 0.5 * math.cos(math.pi * t ** 0.85)) ** 0.9


def parts():
    out = []
    p = POST; fw, ft = FRAME
    # floor
    out.append(beam((-FLOOR[0], 0, FLOOR[1] / 2), (FLOOR[0], 0, FLOOR[1] / 2), 2 * FLOOR[0], FLOOR[1], (0, 0, 1), "stone"))
    f0 = FLOOR[1]
    # corner posts
    for cx in (-HALF, HALF):
        for cy in (-HALF, HALF):
            out.append(beam((cx, cy, f0), (cx, cy, FRIEZE[1]), p, p, (1, 0, 0), "paint"))
    for name in SIDES:
        o, s, n = side_frame(name)
        # arch posts
        for a in (-ARCH_POST, ARCH_POST):
            out.append(beam(o + s * a + _v(0, 0, f0), o + s * a + _v(0, 0, FRIEZE[0]), p, p, n, "paint"))
        # corner panels: rails and lattice between the corner post and the arch post
        a0, a1 = ARCH_POST + p / 2, HALF - p / 2
        for sg in (-1, 1):
            for z in (f0 + 0.10, FRIEZE[0] - 0.02):
                out.append(beam(o + s * sg * a0 + _v(0, 0, z), o + s * sg * a1 + _v(0, 0, z), ft, fw, _v(0, 0, 1), "paint"))
            lo, hi = (a0, a1) if sg > 0 else (-a1, -a0)
            _panel_lattice(o, s, n, lambda q, z: True, (lo, hi), (f0 + 0.12, FRIEZE[0] - 0.04), out)
        # arch board (semicircle between the arch posts)
        pts = [o + s * (ARCH_R * math.cos(t)) + _v(0, 0, ARCH_SPRING + ARCH_R * math.sin(t)) for t in np.linspace(0, math.pi, 25)]
        for q0, q1 in zip(pts, pts[1:]):
            out.append(beam(q0, q1, fw, ft, n, "paint"))
        # spandrels: lattice between the arch's outer edge and the posts, up to the frieze
        r_out = ARCH_R + fw / 2
        inner = ARCH_POST - p / 2
        _panel_lattice(o, s, n, lambda q, z: abs(q) < inner and (q * q + (z - ARCH_SPRING) ** 2) > r_out ** 2 and z > ARCH_SPRING,
                       (-inner, inner), (ARCH_SPRING, FRIEZE[0] - 0.01), out)
        # frieze board
        out.append(beam(o + s * -(HALF + p / 2) + n * (p / 2) + _v(0, 0, sum(FRIEZE) / 2), o + s * (HALF + p / 2) + n * (p / 2) + _v(0, 0, sum(FRIEZE) / 2),
                        FRIEZE[1] - FRIEZE[0], ft, n, "paint"))
        # gable: frame and lattice
        gh = GABLE_TOP - FRIEZE[1]; gw = HALF + p / 2
        go = o + n * (p / 2)
        out.append(beam(go + s * -gw + _v(0, 0, FRIEZE[1]), go + _v(0, 0, GABLE_TOP), fw, ft, n, "paint"))
        out.append(beam(go + s * gw + _v(0, 0, FRIEZE[1]), go + _v(0, 0, GABLE_TOP), fw, ft, n, "paint"))
        _panel_lattice(go, s, n, lambda q, z: abs(q) < (gw - 0.08) * (1 - (z - FRIEZE[1]) / gh), (-gw, gw), (FRIEZE[1] + 0.01, GABLE_TOP - 0.05), out)
        # west: the balustrade under the arch, behind the bench
        if name not in OPEN:
            out.append(beam(o + s * -inner + _v(0, 0, BALUSTRADE), o + s * inner + _v(0, 0, BALUSTRADE), fw + 0.02, ft, _v(0, 0, 1), "paint"))
            out.append(beam(o + s * -inner + _v(0, 0, f0 + 0.08), o + s * inner + _v(0, 0, f0 + 0.08), fw, ft, _v(0, 0, 1), "paint"))
            _panel_lattice(o, s, n, lambda q, z: True, (-inner, inner), (f0 + 0.10, BALUSTRADE - 0.03), out)
    # roof: four curved faces of lattice, hip ribs, finial
    z0, z1, h0 = ROOF
    for name in SIDES:
        _, s, n = side_frame(name)
        def at(q, z): return n * roof_half(z) + s * q + _v(0, 0, z)
        w, th, d = SLAT
        step = d * math.sqrt(2.0)
        for sign in (1.0, -1.0):
            for c in np.arange(-h0 - (z1 - z0), h0 + (z1 - z0), step):
                zs = np.arange(z0, z1 - 0.05, 0.02)
                qs = c + sign * (zs - z0)
                ok = np.abs(qs) < np.array([roof_half(z) - 0.04 for z in zs])
                k = 0
                while k < len(ok):
                    if not ok[k]: k += 1; continue
                    j = k
                    while j + 1 < len(ok) and ok[j + 1]: j += 1
                    for a in range(k, j):
                        q0, q1 = at(qs[a], zs[a]), at(qs[a + 1], zs[a + 1])
                        dz = (roof_half(zs[a + 1]) - roof_half(zs[a])) / (zs[a + 1] - zs[a])
                        nn = n - _v(0, 0, dz); nn = nn / np.linalg.norm(nn) + 0 * nn
                        off = nn * (th / 2) * sign
                        out.append(beam(q0 + off, q1 + off, w, th, nn, "paint"))
                    k = j + 1
    for cx, cy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        zs = np.linspace(z0, z1, 33)
        pts = [_v(cx * roof_half(z), cy * roof_half(z), z) for z in zs]
        for q0, q1 in zip(pts, pts[1:]):
            out.append(beam(q0, q1, 0.07, 0.07, _v(cx, cy, 0) / math.sqrt(2), "paint"))
    # roof base ring (sits on the frieze)
    for name in SIDES:
        o, s, n = side_frame(name)
        out.append(beam(n * h0 + s * -h0 + _v(0, 0, z0), n * h0 + s * h0 + _v(0, 0, z0), 0.08, 0.06, _v(0, 0, 1), "paint"))
    out.append({"kind": "lathe", "base": _v(0, 0, z1), "profile": FINIAL, "seg": 12, "mat": "paint"})
    return out


def bench_parts(inflate=0.0):
    """The bench (local frame of the pavilion): seat boards, back boards, legs, arm rests. inflate grows every box (the use copy)."""
    b = BENCH; f0 = FLOOR[1]; e = inflate
    out = []
    hw = b["half_w"]
    def bm(p0, p1, w, t, n):
        p0, p1 = _v(*p0), _v(*p1); ax = (p1 - p0) / np.linalg.norm(p1 - p0)
        out.append(beam(p0 - ax * e, p1 + ax * e, w + 2 * e, t + 2 * e, n, "paint")); return out
    depth = b["front_x"] - (b["back_x"] + 0.05)
    for k in range(4):                         # seat boards along y
        x = b["back_x"] + 0.05 + depth * (k + 0.5) / 4
        bm((x, -hw - e, f0 + b["seat"] - 0.0175), (x, hw + e, f0 + b["seat"] - 0.0175), depth / 4 - 0.012, 0.035, (0, 0, 1))
    for k in range(3):                         # back boards, leaning back a little
        z = f0 + 0.58 + k * 0.13; x = b["back_x"] + 0.02 - 0.04 * k
        bm((x, -hw - e, z), (x, hw + e, z), 0.10, 0.03, (1, 0, 0.12))
    for y in (-hw + 0.04, hw - 0.04):          # legs, back posts, arm rests
        bm((b["front_x"] - 0.04, y, f0), (b["front_x"] - 0.04, y, f0 + 0.66), 0.05, 0.05, (1, 0, 0))
        bm((b["back_x"] + 0.03, y, f0), (b["back_x"] - 0.03, y, f0 + b["back_top"]), 0.05, 0.05, (1, 0, 0))
        bm((b["back_x"], y, f0 + 0.66), (b["front_x"], y, f0 + 0.66), 0.06, 0.03, (0, 0, 1))
        bm((b["back_x"] + 0.03, y, f0 + 0.20), (b["front_x"] - 0.04, y, f0 + 0.20), 0.04, 0.03, (0, 0, 1))
    return out


def seats():
    """[(name, sockets local m)] for the two places on the bench; z of ActorPosition is the floor."""
    b = BENCH; f0 = FLOOR[1]
    out = []
    for i, y in enumerate(SEAT_Y):
        ap = (b["front_x"] + SEAT_GAP, y, f0)
        out.append(("Bench%d" % i, {"ActorPosition": ap, "ActorLookAt": (ap[0] + SEAT_LOOK[0], y, f0 + SEAT_LOOK[1]),
                                    "TracingPoint": ((b["back_x"] + b["front_x"]) / 2, y, f0 + b["seat"])}))
    return out


def collision_boxes():
    """Simple collision (UCX boxes) as (centre, half extents), local metres: floor, posts, corner panels, balustrade; the bench separately."""
    f0 = FLOOR[1]; p = POST
    boxes = [((0, 0, f0 / 2), (FLOOR[0], FLOOR[0], f0 / 2))]
    for cx in (-HALF, HALF):
        for cy in (-HALF, HALF):
            boxes.append(((cx, cy, FRIEZE[1] / 2), (p / 2, p / 2, FRIEZE[1] / 2)))
    for name in SIDES:
        o, s, n = side_frame(name)
        for a in (-ARCH_POST, ARCH_POST):
            c = o + s * a
            boxes.append(((c[0], c[1], FRIEZE[0] / 2), (p / 2, p / 2, FRIEZE[0] / 2)))
        mid = (ARCH_POST + HALF) / 2; half_len = (HALF - ARCH_POST) / 2
        for sg in (-1, 1):
            c = o + s * sg * mid
            ext = np.abs(s) * half_len + np.abs(n) * 0.03
            boxes.append(((c[0], c[1], FRIEZE[0] / 2), (ext[0], ext[1], FRIEZE[0] / 2)))
        if name not in OPEN:
            c = o; ext = np.abs(s) * ARCH_POST + np.abs(n) * 0.04
            boxes.append(((c[0], c[1], BALUSTRADE / 2), (ext[0], ext[1], BALUSTRADE / 2)))
    return boxes


def bench_box():
    b = BENCH; f0 = FLOOR[1]
    x0, x1 = b["back_x"] - 0.06, b["front_x"] - BENCH_BLOCK_GAP
    return (((x0 + x1) / 2, 0.0, (f0 + b["back_top"]) / 2), ((x1 - x0) / 2, b["half_w"] + 0.03, (b["back_top"] + f0) / 2))


def climber_spots():
    """Where the climbing roses stand: before each of the eight corner panels, 0.3 m outside (local m, yaw facing out)."""
    out = []
    mid = (ARCH_POST + HALF) / 2
    for name in SIDES:
        o, s, n = side_frame(name)
        for sg in (-1, 1):
            c = o + s * sg * mid + n * 0.30
            out.append((float(c[0]), float(c[1]), math.degrees(math.atan2(n[1], n[0]))))
    return out


def mesh(prts):
    """Beams and lathes -> (verts (n,3), tris (m,3), uv (n,2), material per tri). Each beam face gets its own 4 vertices (flat normals);
    UVs in metres along the face (1 texture tile = 1 m), u along the longer face axis."""
    V, T, U, M = [], [], [], []
    for pr in prts:
        if pr["kind"] == "beam":
            d = pr["p1"] - pr["p0"]; L = float(np.linalg.norm(d))
            if L < 1e-6: continue
            ax = d / L; n = pr["n"] - ax * float(np.dot(pr["n"], ax))
            if np.linalg.norm(n) < 1e-6:
                n = np.cross(ax, _v(0, 0, 1)) if abs(ax[2]) < 0.9 else np.cross(ax, _v(1, 0, 0))
            n = n / np.linalg.norm(n); sd = np.cross(n, ax)
            hw, ht = pr["w"] / 2, pr["t"] / 2
            c = [pr["p0"] + sd * a * hw + n * b * ht for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            c += [q + d for q in c]
            faces = ((0, 1, 5, 4, pr["w"], L), (1, 2, 6, 5, pr["t"], L), (2, 3, 7, 6, pr["w"], L), (3, 0, 4, 7, pr["t"], L), (0, 3, 2, 1, pr["t"], pr["w"]), (4, 5, 6, 7, pr["w"], pr["t"]))
            for a, b, cc, dd, du, dv in faces:
                base = len(V); V += [c[a], c[b], c[cc], c[dd]]
                if dv >= du: U += [(0, 0), (du, 0), (du, dv), (0, dv)]
                else: U += [(0, 0), (0, du), (dv, du), (dv, 0)]
                T += [(base, base + 1, base + 2), (base, base + 2, base + 3)]; M += [pr["mat"]] * 2
        else:
            prof, seg, b0 = pr["profile"], pr["seg"], pr["base"]
            rings = []
            for r, z in prof:
                rings.append([b0 + _v(r * math.cos(2 * math.pi * k / seg), r * math.sin(2 * math.pi * k / seg), z) for k in range(seg + 1)])
            vlen = 0.0
            for i in range(len(rings) - 1):
                (r0, z0), (r1, z1) = prof[i], prof[i + 1]; seglen = math.hypot(r1 - r0, z1 - z0)
                for k in range(seg):
                    base = len(V); V += [rings[i][k], rings[i][k + 1], rings[i + 1][k + 1], rings[i + 1][k]]
                    u0, u1 = k / seg * 0.5, (k + 1) / seg * 0.5
                    U += [(u0, vlen), (u1, vlen), (u1, vlen + seglen), (u0, vlen + seglen)]
                    T += [(base, base + 1, base + 2), (base, base + 2, base + 3)]; M += [pr["mat"]] * 2
                vlen += seglen
    return np.array(V), np.array(T, dtype=np.int64), np.array(U, dtype=np.float64), M
