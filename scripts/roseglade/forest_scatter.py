#!/usr/bin/env python3
"""Where every plant, rock and piece of dead wood of the forest stands, reproducible from a seed (spec: Wald in Ringen, Vielfalt).
Per class (tree, wood, rock, shrub, ground) in this order: candidates with a density that depends on the distance d from the glade's
edge, thinned by a minimum distance (own class and the classes placed before). Species by ring weight (plants.json, blended softly
between saum, misch, tief) times a smooth noise per species (`group`: groups of beech, islands of spruce). Ground height from
terrain.py (the quantised field the landscape shows), sunk a little by class and slope.
The glade (stage 4): overgrown garden roses in groups of ROSE_GROUP around the pavilion and pond places (beyond their free rims) and
along the glade's edge, single roses in the saum; wildflowers in patches (noise per species) on the meadow, places and spawn free;
a few boulders (Findlinge) on the meadow.
Stage 6: climbing roses at the pavilion's corner panels, a ring of flat limestone blocks round the pond's water (with gaps, tilted, some sunk),
white water lilies in groups on the water, yellow flag iris, cattails and soft rush in groups on the bank.
Output (metres, x east, y south, z up; yaw degrees): {"seed", "counts", "meshes": {SM_RG_<Key>_<Seed>: {"role", "key", "items": [[x, y, z, yaw, scale], ...]}}};
an item may carry three more values, pitch, roll (degrees) and a height factor on the scale (the rim stones).
Beyond the landscape (far.py's skirt, play test 2026-12-26: the world's edge showed): the deep forest's trees at full density out to
far.FAR_TREES, as entries "far:<mesh>" with "mesh" (role fartree: no collision, no shadow), own random stream, so nothing else moves.
Usage: forest_scatter.py <out.json>"""
import json, math, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import far as FAR
import layout as L
import pavilion as PV
import terrain as T

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
PLANTS = os.path.join(ROOT, "assets", "roseglade", "plants.json")
SEED = 1225
CLASSES = ("tree", "wood", "rock", "shrub", "ground")
TREE_AREA = (150.0, 15.0)          # m² per tree at the glade's edge and from TREE_FULL_D on (spec: 1 per 150 m² to 1 per 15 m²)
TREE_FULL_D = 200.0
TREE_CURVE = 0.8                   # s = clamp(d / TREE_FULL_D)^TREE_CURVE; area = a0 * (a1/a0)^s
# m² per item in saum, misch, tief for the other classes
AREA = {"wood": (600.0, 250.0, 120.0), "rock": (400.0, 250.0, 120.0), "shrub": (25.0, 60.0, 200.0), "ground": (3.0, 4.0, 6.0)}
SPACING = 0.55                     # minimum distance = SPACING * sqrt(area per item) within a class
CROSS = {("wood", "tree"): 2.5, ("rock", "tree"): 1.5, ("rock", "wood"): 2.0, ("shrub", "tree"): 1.5, ("shrub", "wood"): 1.5,
         ("shrub", "rock"): 1.2, ("ground", "tree"): 0.6, ("ground", "wood"): 1.0, ("ground", "rock"): 0.8, ("ground", "shrub"): 0.8}
MIN_D = {"tree": 2.0, "wood": 3.0, "rock": 1.0, "shrub": 0.5, "ground": 1.0}   # m outside the glade's edge
PATH_FREE = {"tree": 1.5, "wood": 1.5, "rock": 1.0, "shrub": 1.0, "ground": 0.0}  # m beyond the path's half width
FAR_DENSITY = 14.0                 # m² per tree on the skirt (the deep forest's edge value is 15)
FAR_SINK = 0.25
FAR_CLASSES = ("tree", "wood")     # also behind the wall, up to FAR_M from the centre; the rest stays inside the wall
FAR_M = 250.0
INNER_M = L.BOUND_M - 0.5
RING_EDGES = ((25.0, 45.0), (110.0, 130.0))   # saum -> misch, misch -> tief (soft)
GROUP_SIGMA = 12.0                 # m: size of the species patches (filter sigma of the noise)
GROUP_GAIN = 1.2
SINK = {"tree": 0.15, "wood": 0.06, "rock": 0.0, "shrub": 0.05, "ground": 0.02}   # m, plus slope x SINK_SLOPE_M
SINK_SLOPE_M = 0.5
ROCK_SINK = 0.25                   # share of a rock's scaled height below the ground
# ---- glade (stage 4)
ROSE_GROUP = (3, 9)                # shrubs per group (spec)
ROSE_STEP = (0.9, 1.4)             # m between shrubs of a group
ROSE_RINGS = {"pavilion": (3, 1.8, 3.5), "pond": (3, 1.2, 3.0), "edge": (7, -4.5, -1.5)}   # groups, from, to: m beyond the place's free rim / d at the edge
ROSE_SINGLES = (8, 1.0, 12.0)      # single roses in the saum: count, d from, d to
SPAWN_FREE_M = 3.0                 # nothing within this of the spawn
PLACE_FREE_M = 0.8                 # flowers keep this from the pavilion and the pond's free rim
FLOWER_AREA = 0.7                  # m² per flower where its patches are full
FLOWER_SPACING = 0.35              # m
FLOWER_SIGMA = 4.0                 # m: size of the flower patches
FINDLINGE = (4, -12.0, -3.0, 9.0)  # boulders on the meadow: count, d from, d to, m apart (and from the places, spawn and paths)
# ---- pavilion and pond (stage 6)
RIM = {"count": 36, "gaps": 3, "e": 0.97, "e_jit": 0.03, "along_jit": 0.12, "yaw_jit": 15.0, "tilt": 8.0, "zmul": (0.22, 0.38), "sink": (0.35, 0.6)}
LILY = {"groups": 7, "size": (3, 6), "e_max": 0.72, "step": (0.35, 0.6)}
BANK = {"iris": (4, (3, 5), (1.0, 1.35)), "cattail": (2, (5, 8), (0.86, 1.0)), "rush": (4, (3, 5), (1.0, 1.4))}   # groups, size, normalised radius


def camel(key):
    return "".join(w.capitalize() for w in key.split("_"))


def ring_weights(d):
    d = np.asarray(d, dtype=np.float64)
    saum = 1 - T._smooth(*RING_EDGES[0], d); tief = T._smooth(*RING_EDGES[1], d)
    return np.stack([saum, np.clip(1 - saum - tief, 0, 1), tief], -1)


def tree_area(d):
    s = np.clip(np.asarray(d, dtype=np.float64) / TREE_FULL_D, 0, 1) ** TREE_CURVE
    return TREE_AREA[0] * (TREE_AREA[1] / TREE_AREA[0]) ** s


def area(cls, d):
    if cls == "tree": return tree_area(d)
    w = ring_weights(d)
    return 1.0 / (w @ (1.0 / np.array(AREA[cls])))


def path_distance(x, y):
    """Vectorised layout.path_distance: (distance, width)."""
    best = np.full(len(x), np.inf); width = np.zeros(len(x))
    for i in range(len(L.PATHS)):
        p = np.array(L.path_points(i)); a, b = p[:-1], p[1:]
        for (ax, ay, aw), (bx, by, bw) in zip(a, b):
            dx, dy = bx - ax, by - ay
            t = np.clip(((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy), 0, 1)
            dd = np.hypot(x - ax - t * dx, y - ay - t * dy)
            m = dd < best; best[m] = dd[m]; width[m] = aw + (bw - aw) * t[m]
    return best, width


class Grid:
    """Spatial hash of placed points with their own exclusion radius."""
    def __init__(self, cell): self.cell = cell; self.c = {}
    def near(self, x, y, r):
        cx, cy = int(math.floor(x / self.cell)), int(math.floor(y / self.cell)); k = int(math.ceil(r / self.cell))
        for i in range(cx - k, cx + k + 1):
            for j in range(cy - k, cy + k + 1):
                for px, py in self.c.get((i, j), ()):
                    if (px - x) ** 2 + (py - y) ** 2 < r * r: return True
        return False
    def add(self, x, y): self.c.setdefault((int(math.floor(x / self.cell)), int(math.floor(y / self.cell))), []).append((x, y))


def build(seed=SEED):
    plants = [p for p in json.load(open(PLANTS))["plants"] if p["role"] in CLASSES]
    rng = np.random.default_rng([seed, 3])
    terr = T.build()
    q = T.height_to_r16(terr["height"]).astype(np.float64) / 128.0 - 256.0
    gy, gx = np.gradient(q)
    slope = np.hypot(gx, gy)
    noise_rng = np.random.default_rng([seed, 7])
    noise = {p["key"]: T._noise(noise_rng, GROUP_SIGMA) for p in plants}

    def sample(f, x, y):
        """Bilinear in a SIZE x SIZE field over world metres."""
        fx, fy = np.clip(x + (T.SIZE - 1) / 2, 0, T.SIZE - 1.001), np.clip(y + (T.SIZE - 1) / 2, 0, T.SIZE - 1.001)
        j0, i0 = np.floor(fx).astype(int), np.floor(fy).astype(int); tx, ty = fx - j0, fy - i0
        return f[i0, j0] * (1 - tx) * (1 - ty) + f[i0, j0 + 1] * tx * (1 - ty) + f[i0 + 1, j0] * (1 - tx) * ty + f[i0 + 1, j0 + 1] * tx * ty

    grids, placed, out, counts = {}, {}, {}, {}
    for cls in CLASSES:
        species = [p for p in plants if p["role"] == cls]
        half = FAR_M if cls in FAR_CLASSES else INNER_M
        amin = float(area(cls, np.linspace(0, 400, 801)).min())
        n = int((2 * half) ** 2 / amin * 1.2)
        x, y = rng.uniform(-half, half, n), rng.uniform(-half, half, n)
        d = T.edge_distance_grid(x, y)
        a = area(cls, np.maximum(d, 0))
        keep = (d >= MIN_D[cls]) & (rng.uniform(0, 1, n) < amin / a)
        pd, pw = path_distance(x, y)
        keep &= pd > pw / 2 + PATH_FREE[cls]
        x, y, d, a = x[keep], y[keep], d[keep], a[keep]
        w = ring_weights(d)
        # species per candidate: ring weight x group noise
        sw = np.stack([(w @ np.array(p["rings"], dtype=np.float64)) * np.exp(p["group"] * GROUP_GAIN * sample(noise[p["key"]], x, y)) for p in species], 1)
        sw /= sw.sum(1, keepdims=True)
        pick = (rng.uniform(0, 1, len(x))[:, None] > np.cumsum(sw, 1)).sum(1)
        r_own = SPACING * np.sqrt(a)
        g = Grid(max(1.0, float(r_own.min())))
        res = []
        for k in range(len(x)):
            xi, yi = float(x[k]), float(y[k])
            if g.near(xi, yi, float(r_own[k])): continue
            if any(grids[o].near(xi, yi, CROSS[(cls, o)]) for o in grids if (cls, o) in CROSS): continue
            g.add(xi, yi); res.append(k)
        res = np.array(res, dtype=int)
        grids[cls] = Grid(3.0)
        for k in res: grids[cls].add(float(x[k]), float(y[k]))
        x, y, pick = x[res], y[res], pick[res]
        z = sample(q, x, y); sl = sample(slope, x, y)
        yaw = rng.uniform(0, 360, len(x)); u = rng.uniform(0, 1, len(x))
        counts[cls] = int(len(x))
        for si, p in enumerate(species):
            m = pick == si
            if not m.any(): continue
            seeds = rng.integers(0, len(p["seeds"]), int(m.sum()))
            lo, hi = p["scale"]; sc = lo + (hi - lo) * u[m]
            sink = SINK[cls] + sl[m] * SINK_SLOPE_M
            for j, s in enumerate(p["seeds"]):
                mm = seeds == j
                if not mm.any(): continue
                name = "SM_RG_%s_%s" % (camel(p["key"]), s)
                zz = z[m][mm] - sink[mm]
                items = np.stack([x[m][mm], y[m][mm], zz, yaw[m][mm], sc[mm]], 1)
                out[name] = {"role": cls, "key": p["key"], "seed": s, "items": np.round(items, 3).tolist()}
    glade(rng, plants_all=json.load(open(PLANTS))["plants"], out=out, counts=counts, sample=sample, q=q, seed=seed)
    far_forest(plants, out, counts, q, seed)
    return {"seed": seed, "counts": counts, "meshes": dict(sorted(out.items()))}


def _add(out, p, seed_idx, role, items):
    s = p["seeds"][seed_idx]; name = "SM_RG_%s_%s" % (camel(p["key"]), s)
    m = out.setdefault(name, {"role": role, "key": p["key"], "seed": s, "items": []})
    m["items"] += [[round(v % 360.0 if k == 3 else v, 3) for k, v in enumerate(it)] for it in items]      # yaw in 0..360


def _free(x, y, place_margin):
    """Not on a place (with its free rim plus margin), not at the spawn, not on a path."""
    if L.in_pavilion(x, y, place_margin) or L.in_pond_area(x, y, place_margin): return False
    if math.hypot(x - L.START["x"], y - L.START["y"]) < SPAWN_FREE_M: return False
    d, w = L.path_distance(x, y)
    return d > w / 2 + 1.0


def glade(rng, plants_all, out, counts, sample, q, seed):
    roses = [p for p in plants_all if p["role"] == "rose"]
    flowers = [p for p in plants_all if p["role"] == "flower"]
    taken = []                                                     # (x, y, r) of everything placed on the glade

    def clear_of(x, y, r): return all((x - a) ** 2 + (y - b) ** 2 >= (r + c) ** 2 for a, b, c in taken)

    def ring_point(kind):
        lo, hi = ROSE_RINGS[kind][1:]
        th = rng.uniform(0, 2 * math.pi)
        if kind == "pavilion":
            r = L.PAVILION["r"] + rng.uniform(lo, hi); c = L.PAVILION["c"]; return c[0] + r * math.cos(th), c[1] + r * math.sin(th)
        if kind == "pond":
            g = L.POND["rim"] + rng.uniform(lo, hi); (cx, cy), (ax, ay) = L.POND["c"], L.POND["half"]
            return cx + (ax + g) * math.cos(th), cy + (ay + g) * math.sin(th)
        r = L.clearing_radius(th) + rng.uniform(lo, hi); return r * math.cos(th), r * math.sin(th)

    rose_items, groups = [], 0
    for kind, (n, _, _) in ROSE_RINGS.items():
        made = 0
        for _ in range(400):
            if made == n: break
            cx, cy = ring_point(kind)
            if not _free(cx, cy, 1.0) or not clear_of(cx, cy, 2.5): continue
            p = roses[int(rng.integers(0, len(roses)))]; si = int(rng.integers(0, len(p["seeds"])))
            size = int(rng.integers(ROSE_GROUP[0], ROSE_GROUP[1] + 1))
            pts = [(cx, cy)]
            for _ in range(size * 30):
                if len(pts) == size: break
                bx, by = pts[int(rng.integers(0, len(pts)))]; a = rng.uniform(0, 2 * math.pi); st = rng.uniform(*ROSE_STEP)
                x, y = bx + st * math.cos(a), by + st * math.sin(a)
                if _free(x, y, 1.0) and L.edge_distance(x, y) < 1.0 and all(math.hypot(x - u, y - v) >= ROSE_STEP[0] for u, v in pts) and clear_of(x, y, 0.5):
                    pts.append((x, y))
            if len(pts) < ROSE_GROUP[0]: continue
            for x, y in pts:
                lo, hi = p["scale"]
                rose_items.append((p, si, (x, y, float(sample(q, x, y)) - 0.05, rng.uniform(0, 360), rng.uniform(lo, hi))))
                taken.append((x, y, 0.6))
            made += 1; groups += 1
    singles = 0
    for _ in range(2000):
        if singles == ROSE_SINGLES[0]: break
        th = rng.uniform(0, 2 * math.pi); r = L.clearing_radius(th) + rng.uniform(ROSE_SINGLES[1], ROSE_SINGLES[2])
        x, y = r * math.cos(th), r * math.sin(th)
        if not _free(x, y, 1.0) or not clear_of(x, y, 2.0): continue
        p = roses[int(rng.integers(0, len(roses)))]; si = int(rng.integers(0, len(p["seeds"]))); lo, hi = p["scale"]
        rose_items.append((p, si, (x, y, float(sample(q, x, y)) - 0.05, rng.uniform(0, 360), rng.uniform(lo, hi)))); taken.append((x, y, 0.6)); singles += 1
    for p, si, it in rose_items: _add(out, p, si, "rose", [it])
    counts["rose"] = len(rose_items); counts["rose_groups"] = groups

    # boulders on the meadow
    rocks = [p for p in plants_all if p["key"] in ("boulder", "erratic")]
    fl, placed = [], 0
    for _ in range(3000):
        if placed == FINDLINGE[0]: break
        th = rng.uniform(0, 2 * math.pi); r = L.clearing_radius(th) + rng.uniform(FINDLINGE[1], FINDLINGE[2])
        x, y = r * math.cos(th), r * math.sin(th)
        if not _free(x, y, 3.0) or math.hypot(x - L.START["x"], y - L.START["y"]) < 6.0 or not clear_of(x, y, 2.0): continue
        if any(math.hypot(x - a, y - b) < FINDLINGE[3] for a, b in fl): continue
        p = rocks[int(rng.integers(0, len(rocks)))]; si = int(rng.integers(0, len(p["seeds"])))
        _add(out, p, si, "rock", [(x, y, float(sample(q, x, y)), rng.uniform(0, 360), rng.uniform(0.5, 0.85))])
        fl.append((x, y)); taken.append((x, y, 1.5)); placed += 1
    counts["findlinge"] = placed

    # wildflowers in patches
    half = L.CLEARING_R * 1.1
    n = int((2 * half) ** 2 / FLOWER_AREA * 1.3)
    x, y = rng.uniform(-half, half, n), rng.uniform(-half, half, n)
    keep = T.edge_distance_grid(x, y) < -1.0
    x, y = x[keep], y[keep]
    nrng = np.random.default_rng([seed, 11])
    fields = [T._noise(nrng, FLOWER_SIGMA) for _ in flowers]
    sw = np.stack([p["weight"] * np.exp(p["group"] * 1.5 * sample(f, x, y)) for p, f in zip(flowers, fields)], 1)
    total = sw.sum(1)
    dens = np.clip(total / np.percentile(total, 70), 0, 1)                   # patches: dense where some species is strong, bare between
    keep = rng.uniform(0, 1, len(x)) < dens
    x, y, sw = x[keep], y[keep], sw[keep]
    pick = (rng.uniform(0, 1, len(x))[:, None] > np.cumsum(sw / sw.sum(1, keepdims=True), 1)).sum(1)
    g = Grid(FLOWER_SPACING); nf = 0
    for k in range(len(x)):
        xi, yi = float(x[k]), float(y[k])
        if not _free(xi, yi, PLACE_FREE_M) or g.near(xi, yi, FLOWER_SPACING) or not clear_of(xi, yi, 0.0): continue
        g.add(xi, yi); p = flowers[int(pick[k])]; lo, hi = p["scale"]
        _add(out, p, 0, "flower", [(xi, yi, float(sample(q, xi, yi)) - 0.02, rng.uniform(0, 360), rng.uniform(lo, hi))]); nf += 1
    counts["flower"] = nf
    pavilion_and_pond(rng, plants_all, out, counts, sample, q)


def far_forest(plants, out, counts, q, seed):
    rng = np.random.default_rng([seed, 13])
    trees = [p for p in plants if p["role"] == "tree"]
    w = np.array([p["rings"][2] for p in trees], dtype=np.float64); w /= w.sum()        # the deep forest's mix
    lo_r, hi_r = FAR_M, FAR.FAR_TREES
    area = (2 * hi_r) ** 2 - (2 * lo_r) ** 2
    n = int(area / FAR_DENSITY * 1.6)
    x, y = rng.uniform(-hi_r, hi_r, n), rng.uniform(-hi_r, hi_r, n)
    keep = np.maximum(np.abs(x), np.abs(y)) > lo_r
    x, y = x[keep], y[keep]
    g = Grid(3.0); r = SPACING * math.sqrt(FAR_DENSITY); res = []
    for k in range(len(x)):
        if g.near(float(x[k]), float(y[k]), r): continue
        g.add(float(x[k]), float(y[k])); res.append(k)
    x, y = x[res], y[res]
    z = FAR.height(q, x, y) - FAR_SINK
    pick = rng.choice(len(trees), len(x), p=w); u = rng.uniform(0, 1, len(x)); yaw = rng.uniform(0, 360, len(x))
    for ti, p in enumerate(trees):
        m = pick == ti
        if not m.any(): continue
        seeds = rng.integers(0, len(p["seeds"]), int(m.sum()))
        lo, hi = p["scale"]
        for j, sd in enumerate(p["seeds"]):
            mm = seeds == j
            if not mm.any(): continue
            name = "SM_RG_%s_%s" % (camel(p["key"]), sd)
            items = np.stack([x[m][mm], y[m][mm], z[m][mm], yaw[m][mm], lo + (hi - lo) * u[m][mm]], 1)
            out["far:" + name] = {"role": "fartree", "key": p["key"], "seed": sd, "mesh": name, "items": np.round(items, 3).tolist()}
    counts["fartree"] = int(len(x))


def pavilion_and_pond(rng, plants_all, out, counts, sample, q):
    by = {p["key"]: p for p in plants_all}
    (pcx, pcy), (ax, ay) = L.POND["c"], L.POND["half"]
    floor = float(sample(q, pcx + ax + L.POND["rim"] * 0.5, pcy))           # the flat rim lies at the glade's floor
    water_z = floor - L.WATER_DROP
    at = lambda e, th: (pcx + ax * e * math.cos(th), pcy + ay * e * math.sin(th))
    # climbing roses: one per corner panel, colours alternating
    cx, cy = L.PAVILION["c"]; nclimb = 0
    for i, (x, y, yaw) in enumerate(PV.climber_spots()):
        p = by["climber_red" if i % 2 == 0 else "climber_pink"]; si = (i // 2) % len(p["seeds"])        # every variant used
        wx, wy = cx + x, cy + y; lo, hi = p["scale"]
        _add(out, p, si, "climber", [(wx, wy, float(sample(q, wx, wy)) - 0.03, yaw + 180 + rng.uniform(-25, 25), rng.uniform(lo, hi))]); nclimb += 1
    counts["climber"] = nclimb
    # rim stones: even steps of arc length, a few gaps, tilted and sunk
    ths = np.linspace(0, 2 * math.pi, 2000, endpoint=False)
    pts = np.array([at(RIM["e"], t) for t in ths]); seg = np.hypot(*np.diff(np.vstack([pts, pts[:1]]), axis=0).T); arc = np.concatenate([[0], np.cumsum(seg)])
    L_arc = arc[-1]; gaps = set(int(g) for g in rng.choice(RIM["count"], RIM["gaps"], replace=False))
    stones = [p for p in plants_all if p["role"] == "rimstone"][0]; nrim = 0
    for k in range(RIM["count"]):
        if k in gaps: continue
        a = (k + 0.5 + rng.uniform(-1, 1) * RIM["along_jit"]) / RIM["count"] * L_arc
        th = float(np.interp(a, arc[:-1], ths)); e = RIM["e"] + rng.uniform(-1, 1) * RIM["e_jit"]
        x, y = at(e, th)
        tx, ty = -ax * math.sin(th), ay * math.cos(th)                       # tangent of the ellipse
        yaw = math.degrees(math.atan2(ty, tx)) + rng.uniform(-1, 1) * RIM["yaw_jit"]
        lo, hi = stones["scale"]; sc = rng.uniform(lo, hi); zm = rng.uniform(*RIM["zmul"])
        h = 1.58 * sc * zm                                                    # Limestone Outcrop is 1.58 m tall
        z = float(sample(q, x, y)) - h * rng.uniform(*RIM["sink"])
        si = int(rng.integers(0, len(stones["seeds"])))
        _add(out, stones, si, "rimstone", [(x, y, z, yaw, sc, rng.uniform(-1, 1) * RIM["tilt"], rng.uniform(-1, 1) * RIM["tilt"], zm)]); nrim += 1
    counts["rimstone"] = nrim
    # water lilies in groups on the water
    lilies = by["water_lily"]; nl = 0; centres = []
    for _ in range(400):
        if len(centres) == LILY["groups"]: break
        e = math.sqrt(rng.uniform(0, 1)) * LILY["e_max"]; th = rng.uniform(0, 2 * math.pi); c = at(e, th)
        if any(math.hypot(c[0] - u, c[1] - v) < 1.6 for u, v in centres): continue
        centres.append(c)
        n = int(rng.integers(LILY["size"][0], LILY["size"][1] + 1)); pts = [c]
        for _ in range(n * 30):
            if len(pts) == n: break
            bx, by_ = pts[int(rng.integers(0, len(pts)))]; a = rng.uniform(0, 2 * math.pi); st = rng.uniform(*LILY["step"])
            x, y = bx + st * math.cos(a), by_ + st * math.sin(a)
            if math.hypot((x - pcx) / ax, (y - pcy) / ay) < LILY["e_max"] + 0.08 and all(math.hypot(x - u, y - v) > 0.3 for u, v in pts): pts.append((x, y))
        for x, y in pts:
            lo, hi = lilies["scale"]; si = int(rng.integers(0, len(lilies["seeds"])))
            _add(out, lilies, si, "water", [(x, y, water_z, rng.uniform(0, 360), rng.uniform(lo, hi))]); nl += 1
    counts["water"] = nl
    # bank plants in groups
    nb = 0
    for key, (groups, size, (e0, e1)) in BANK.items():
        p = by[key]; made = 0
        for _ in range(400):
            if made == groups: break
            th = rng.uniform(0, 2 * math.pi); e = rng.uniform(e0, e1); cxy = at(e, th)
            if math.hypot(cxy[0] - L.START["x"], cxy[1] - L.START["y"]) < SPAWN_FREE_M + 1.0: continue
            n = int(rng.integers(size[0], size[1] + 1)); made += 1
            for _ in range(n):
                t2 = th + rng.uniform(-0.12, 0.12); e2 = min(max(e + rng.uniform(-0.06, 0.06), e0), e1); x, y = at(e2, t2)
                z = float(sample(q, x, y))                                     # cattails in the water grow from the pond's ground
                lo, hi = p["scale"]; si = int(rng.integers(0, len(p["seeds"])))
                _add(out, p, si, "bank", [(x, y, z - 0.02, rng.uniform(0, 360), rng.uniform(lo, hi))]); nb += 1
    counts["bank"] = nb


def apply_rock_sink(data, heights_cm):
    """Rocks sink by a share of their scaled height (veg.json height_cm per mesh): call before writing when veg.json is known."""
    for name, m in data["meshes"].items():
        if m["role"] == "rock":
            h = heights_cm[name] / 100.0
            for it in m["items"]: it[2] = round(it[2] - ROCK_SINK * h * it[4], 3)
    return data


def write(path, veg_json=None):
    data = build()
    if veg_json:
        apply_rock_sink(data, {v["name"]: v["height_cm"] for v in json.load(open(veg_json))})
    json.dump(data, open(path, "w"))
    print("SCATTER", data["counts"], "meshes", len(data["meshes"]))


if __name__ == "__main__":
    write(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
