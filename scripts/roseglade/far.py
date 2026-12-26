"""The world beyond the landscape (play test 2026-12-26: from the invisible wall the ground ended and the sky showed): a skirt of forest ground
round the landscape, rising gently outwards so the horizon is ground and trees, and the deep forest on it (forest_scatter.far_forest).
World metres (x east, y south, z up). The skirt starts SKIRT_IN inside the landscape's edge, 0.5 m under the terrain there (the landscape
covers the overlap), and reaches SKIRT_OUT; no collision (nobody gets past the wall)."""
import math
import numpy as np
import layout as L
import terrain as T

EDGE = (T.SIZE - 1) / 2.0           # 252 m: the landscape's edge
SKIRT_IN, SKIRT_OUT, STEP = EDGE - 2.0, 420.0, 4.0
SINK = 0.5                          # the skirt's inner rim lies this far under the terrain
RISE, RISE_SPAN = 22.0, 140.0       # metres it rises over this distance beyond the edge (smoothstep)
WAVE = 2.5                          # gentle hills on it (metres)
FAR_TREES = 330.0                   # the deep forest goes on to here (Chebyshev distance from the centre)


def _edge_height(terr_q, x, y):
    """Terrain height at the nearest point of the landscape's border (bilinear on the quantised field)."""
    cx = np.clip(x, -EDGE + 0.01, EDGE - 0.01); cy = np.clip(y, -EDGE + 0.01, EDGE - 0.01)
    fx, fy = cx + EDGE, cy + EDGE
    j0, i0 = np.floor(fx).astype(int), np.floor(fy).astype(int); tx, ty = fx - j0, fy - i0
    j0 = np.clip(j0, 0, T.SIZE - 2); i0 = np.clip(i0, 0, T.SIZE - 2)
    q = terr_q
    return q[i0, j0] * (1 - tx) * (1 - ty) + q[i0, j0 + 1] * tx * (1 - ty) + q[i0 + 1, j0] * (1 - tx) * ty + q[i0 + 1, j0 + 1] * tx * ty


def quantised(terr):
    return T.height_to_r16(terr["height"]).astype(np.float64) / 128.0 - 256.0


def height(q, x, y):
    """Skirt height at world (x, y) (arrays), for points from SKIRT_IN outwards."""
    x = np.asarray(x, dtype=np.float64); y = np.asarray(y, dtype=np.float64)
    out = np.maximum(np.abs(x), np.abs(y)) - EDGE
    t = np.clip(out / RISE_SPAN, 0, 1); s = t * t * (3 - 2 * t)
    wave = WAVE * np.sin(x / 37.0 + 1.3) * np.sin(y / 53.0 + 0.4) * s
    return _edge_height(q, x, y) - SINK * (1 - s) + RISE * s + wave


def mesh(q):
    """Grid over the square ring SKIRT_IN..SKIRT_OUT: (verts (n,3), tris (m,3), uv (n,2) in metres)."""
    c = np.arange(-SKIRT_OUT, SKIRT_OUT + 1e-9, STEP)
    X, Y = np.meshgrid(c, c)
    n = len(c)
    Z = height(q, X, Y)
    V = np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1)
    tris = []
    for i in range(n - 1):
        for j in range(n - 1):
            xs, ys = c[j:j + 2], c[i:i + 2]
            if max(abs(xs).max(), abs(ys).max()) <= SKIRT_IN: continue         # wholly inside: the landscape is there
            a, b, cc, d = i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j
            tris += [(a, b, cc), (a, cc, d)]                                       # normal up (right-handed in UE axes, as pavilion.mesh)
    T_ = np.array(tris, dtype=np.int64)
    used = np.unique(T_); remap = -np.ones(len(V), np.int64); remap[used] = np.arange(len(used))
    V = V[used]; T_ = remap[T_]
    return V, T_, V[:, :2].copy()
