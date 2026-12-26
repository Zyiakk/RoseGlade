#!/usr/bin/env python3
"""Height field and layer weights of RoseGlade, reproducible from a seed. World: map centre (0, 0), 1 quad = 1 m, 505 x 505 vertices
(4 x 4 components of 2 x 63 quads). Landscape scale z 100: one r16 step = 100/128 cm, 32768 = 0 m. Gentle hills (about +-6 m, 60-150 m
across), the glade a flat hollow (layout.py), the pavilion place a flat disc 15 cm up, the pond a 40 cm hollow with a flat rim.
Usage: terrain.py <outdir>"""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layout as L

SIZE = 505
LAYERS = ("meadow", "leaf_litter", "moss", "path")
HILL_SIGMAS = ((30.0, 2.0), (15.0, 0.8))          # (filter sigma in m, standard deviation in m): broad swells and smaller hills, about +-6 m in all
FLAT_R = 0.6                                      # share of the glade radius that is dead flat (pavilion and pond lie inside)
HOLLOW = 0.8                                      # m the glade's flat floor lies below its edge
BLEND_M = 30.0                                    # m outside the edge over which the hollow joins the hills


def world_xy():
    c = np.arange(SIZE, dtype=np.float64) - (SIZE - 1) / 2
    X, Y = np.meshgrid(c, c)
    return X, Y


def edge_distance_grid(X, Y):
    """layout.edge_distance on arrays (one formula: layout._WAVES)."""
    theta = np.arctan2(Y - L.CLEARING_C[1], X - L.CLEARING_C[0])
    r = np.hypot(X - L.CLEARING_C[0], Y - L.CLEARING_C[1])
    return r - L.CLEARING_R * (1.0 + sum(a * np.cos(k * theta + p) for k, a, p in L._WAVES))


POND_EARTH = (0.88, 1.0)                          # normalised pond radius over which the meadow gives way to earth (the water's edge lies at about 0.9)
PATH_FADE_M = 1.2                                 # the path's edge blends into the litter over this width (the landscape has 1 m between vertices)


def path_distance_grid(X, Y):
    """layout.path_distance on arrays: (distance to the nearest centre line, width there)."""
    best = np.full(X.shape, np.inf); width = np.zeros(X.shape)
    for i in range(len(L.PATHS)):
        p = L.path_points(i)
        for (ax, ay, aw), (bx, by, bw) in zip(p, p[1:]):
            dx, dy = bx - ax, by - ay
            lo_x, hi_x, lo_y, hi_y = min(ax, bx) - 4, max(ax, bx) + 4, min(ay, by) - 4, max(ay, by) + 4
            j0, j1 = int(max(0, lo_x + (SIZE - 1) / 2)), int(min(SIZE, hi_x + (SIZE - 1) / 2 + 1))
            i0, i1 = int(max(0, lo_y + (SIZE - 1) / 2)), int(min(SIZE, hi_y + (SIZE - 1) / 2 + 1))
            xs, ys = X[i0:i1, j0:j1], Y[i0:i1, j0:j1]
            t = np.clip(((xs - ax) * dx + (ys - ay) * dy) / (dx * dx + dy * dy), 0, 1)
            dd = np.hypot(xs - ax - t * dx, ys - ay - t * dy)
            b = best[i0:i1, j0:j1]; w = width[i0:i1, j0:j1]; m = dd < b
            b[m] = dd[m]; w[m] = aw + (bw - aw) * t[m]
    return best, width


def grid_index(x, y):
    i, j = int(round(y + (SIZE - 1) / 2)), int(round(x + (SIZE - 1) / 2))
    if not (0 <= i < SIZE and 0 <= j < SIZE): raise ValueError("outside the landscape: %s, %s" % (x, y))
    return i, j


def height_at(h, x, y):
    """Ground height in m at world (x, y), bilinear over the r16-quantised field (what the landscape shows)."""
    q = height_to_r16(h).astype(np.float64) / 128.0 - 256.0
    fx, fy = x + (SIZE - 1) / 2, y + (SIZE - 1) / 2
    j0, i0 = int(np.floor(fx)), int(np.floor(fy))
    if not (0 <= i0 < SIZE - 1 and 0 <= j0 < SIZE - 1): raise ValueError("outside the landscape: %s, %s" % (x, y))
    tx, ty = fx - j0, fy - i0
    return float(q[i0, j0] * (1 - tx) * (1 - ty) + q[i0, j0 + 1] * tx * (1 - ty) + q[i0 + 1, j0] * (1 - tx) * ty + q[i0 + 1, j0 + 1] * tx * ty)


def _noise(rng, sigma):
    w = rng.standard_normal((SIZE, SIZE))
    fy, fx = np.fft.fftfreq(SIZE)[:, None], np.fft.rfftfreq(SIZE)[None, :]
    n = np.fft.irfft2(np.fft.rfft2(w) * np.exp(-2 * (np.pi * sigma) ** 2 * (fx ** 2 + fy ** 2)), s=(SIZE, SIZE))
    return n / (n.std() + 1e-12)


def _smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def build(seed=1225):
    rng = np.random.default_rng([seed, 505])
    X, Y = world_xy()
    hills = sum(a * _noise(rng, s) for s, a in HILL_SIGMAS)
    r = np.hypot(X - L.CLEARING_C[0], Y - L.CLEARING_C[1])
    d = edge_distance_grid(X, Y)
    redge = r - d
    ring = (d > BLEND_M - 2) & (d < BLEND_M + 2)
    floor = float(hills[ring].mean()) - HOLLOW                          # the hollow sits in the hills around it
    inner = floor + HOLLOW * _smooth(FLAT_R, 1.0, r / redge)            # flat floor, rising to the edge
    w = _smooth(0.0, BLEND_M, d)
    h = np.where(d <= 0, inner, (1 - w) * (floor + HOLLOW) + w * hills)
    # pavilion: flat disc, 1 m skirt down to the floor
    pr = np.hypot(X - L.PAVILION["c"][0], Y - L.PAVILION["c"][1])
    top = floor + L.PAVILION["lift"]
    h = np.where(pr <= L.PAVILION["r"], top, np.where(pr <= L.PAVILION["r"] + 1.0,
                 top + (h - top) * _smooth(L.PAVILION["r"], L.PAVILION["r"] + 1.0, pr), h))
    # pond: flat bottom inside half the radius, rim at the floor
    (cx, cy), (ax, ay) = L.POND["c"], L.POND["half"]
    e = np.hypot((X - cx) / ax, (Y - cy) / ay)
    h = np.where(e <= 1.0, floor - L.POND["depth"] * (1 - _smooth(0.5, 1.0, e)), h)
    # layers: meadow in the glade (soft, wavy edge), moss in patches in the forest, leaf litter the rest
    wav = _noise(rng, 2.0); wav = wav / np.abs(wav).max() * 1.2         # the meadow's edge wanders at most 1.2 m
    meadow = 1 - _smooth(-2.0, 4.0, d + wav)
    moss = (1 - meadow) * _smooth(0.3, 1.2, _noise(rng, 6.0)) * _smooth(5.0, 20.0, d)
    leaf = 1 - meadow - moss
    # trails (layout.PATHS): trodden earth over the full width, fading out over PATH_FADE_M; it replaces the other layers there
    pd, pw = path_distance_grid(X, Y)
    path = 1 - _smooth(pw / 2 - PATH_FADE_M / 2, pw / 2 + PATH_FADE_M / 2, pd)
    path = np.maximum(path, 1 - _smooth(POND_EARTH[0], POND_EARTH[1], e))           # stage 6: earth (the path layer) as the pond's ground under the water
    meadow, leaf, moss = (meadow * (1 - path), leaf * (1 - path), moss * (1 - path))
    layers = {"meadow": meadow.astype(np.float32), "leaf_litter": leaf.astype(np.float32), "moss": moss.astype(np.float32), "path": path.astype(np.float32)}
    return {"height": h.astype(np.float32), "layers": layers, "floor": floor}


def height_to_r16(h):
    return np.clip(np.rint(h * 128.0 + 32768), 0, 65535).astype(np.uint16)


def write(outdir):
    os.makedirs(outdir, exist_ok=True); d = build()
    height_to_r16(d["height"]).tofile(os.path.join(outdir, "height.r16"))
    w = {n: np.rint(v * 255).astype(np.int32) for n, v in d["layers"].items()}
    w["leaf_litter"] = np.clip(255 - w["meadow"] - w["moss"] - w["path"], 0, 255)   # weights must add up to 255
    for n in LAYERS: w[n].astype(np.uint8).tofile(os.path.join(outdir, n + ".raw"))
    json.dump({"size": SIZE, "num_subsections": 2, "subsection_quads": 63, "scale_xy": 100.0, "scale_z": 100.0,
               "layers": list(LAYERS), "start_z_m": d["floor"]}, open(os.path.join(outdir, "land.json"), "w"), indent=1)


if __name__ == "__main__":
    write(sys.argv[1])
