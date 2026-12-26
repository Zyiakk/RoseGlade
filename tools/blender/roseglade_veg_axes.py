"""Pure helpers of the vegetation export (no bpy, so tests can import them): axis mapping, capsule meshes, PNG writer."""
import math, struct, zlib
import numpy as np

CM = 100.0   # TreeGen metres -> Blender units (1 unit = 1 cm in the FBX)


def axes(pos):
    """TreeGen (x, y up, z) metres -> Blender (x, -z, y) in cm (same mapping as TreeGen's Blender add-on, times 100)."""
    p = np.asarray(pos, dtype=np.float64)
    return np.stack([p[..., 0], -p[..., 2], p[..., 1]], axis=-1) * CM


def capsule_mesh(start, end, radius, seg=8, rings=3):
    """Convex capsule (cylinder with hemispherical caps) from start to end (TreeGen metres, radius metres).
    Returns (verts (n,3) in Blender cm, quads/tris as list of index tuples)."""
    a, b = axes(start), axes(end)
    r = float(radius) * CM
    d = b - a
    length = float(np.linalg.norm(d))
    z = d / length if length > 1e-9 else np.array([0.0, 0.0, 1.0])
    helper = np.array([1.0, 0.0, 0.0]) if abs(z[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
    x = np.cross(helper, z); x /= np.linalg.norm(x)
    y = np.cross(z, x)
    # rings from the bottom pole up: lower hemisphere around a, upper around b
    lat = [-math.pi / 2 + (math.pi / 2) * i / rings for i in range(rings)] + [(math.pi / 2) * i / rings for i in range(1, rings + 1)]
    verts, faces = [], []
    south = len(verts); verts.append(a - z * r)
    for i, la in enumerate(lat[1:-1], 1):
        c = a if la < 0 else b
        for k in range(seg):
            t = 2 * math.pi * k / seg
            verts.append(c + z * r * math.sin(la) + (x * math.cos(t) + y * math.sin(t)) * r * math.cos(la))
    north = len(verts); verts.append(b + z * r)
    nrings = len(lat) - 2
    for k in range(seg):
        faces.append((south, 1 + (k + 1) % seg, 1 + k))
    for i in range(nrings - 1):
        for k in range(seg):
            p0, p1 = 1 + i * seg + k, 1 + i * seg + (k + 1) % seg
            q0, q1 = p0 + seg, p1 + seg
            faces.append((p0, p1, q1, q0))
    base = 1 + (nrings - 1) * seg
    for k in range(seg):
        faces.append((base + k, base + (k + 1) % seg, north))
    return np.array(verts), faces


def png_bytes(rgba):
    """Straight RGBA8 (h, w, 4), row 0 on top, as PNG bytes."""
    a = np.ascontiguousarray(rgba, dtype=np.uint8)
    h, w, _ = a.shape
    raw = b"".join(b"\0" + a[i].tobytes() for i in range(h))

    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b"")


def to_ue_image(rgba, channel, do_bleed=False):
    """TreeGen map -> PNG pixels for UE. TreeGen rows start at V = 0 (three.js, flipY off); Blender/UE read the top row as V = 1
    (after UE's V flip), so rows are reversed. Channel 1 (normal map): three.js uses OpenGL normals (green up), UE DirectX: invert G."""
    a = np.array(rgba[::-1], dtype=np.uint8)
    if do_bleed: a = bleed(a)
    if channel == 1:
        a[..., 1] = 255 - a[..., 1]
    return a


def bleed(rgba, passes=16, thresh=128):
    """Edge bleed for colour maps with alpha: RGB of transparent pixels (alpha < thresh/255) becomes the alpha-weighted mean of the
    nearest opaque pixels (iterated 3x3 dilation), so mips do not darken the edges. Alpha is unchanged."""
    a = np.array(rgba, dtype=np.uint8)
    rgb = a[..., :3].astype(np.float64); known = (a[..., 3] >= thresh).astype(np.float64)
    wgt = known.copy()
    def box(x):
        y = np.pad(x, [(1, 1), (1, 1)] + [(0, 0)] * (x.ndim - 2), mode="edge")
        return sum(y[i:i + x.shape[0], j:j + x.shape[1]] for i in range(3) for j in range(3))
    acc = rgb * wgt[..., None]
    for _ in range(passes):
        if wgt.min() > 0: break
        sw = box(wgt); sa = box(acc)
        fill = (wgt == 0) & (sw > 0)
        acc[fill] = sa[fill] / sw[fill][:, None]; wgt[fill] = 1.0
    out = a.copy()
    t = (known == 0) & (wgt > 0)
    out[..., :3][t] = np.clip(np.rint(acc[t]), 0, 255).astype(np.uint8)
    return out


def flower_mask(tint):
    """Vertices of the blossoms: tinted warmer than green (red clearly above green), as TreeGen colours petals through the tint."""
    t = np.asarray(tint, dtype=np.float64)
    return t[:, 0] > t[:, 1] * 1.15


def recolour_flowers(tint, colour):
    """Blossom vertices (flower_mask) take `colour` (linear), keeping their brightness relative to the blossoms' mean."""
    t = np.array(tint, dtype=np.float64); m = flower_mask(t)
    if m.any():
        lum = t[m].sum(1); t[m] = np.outer(lum / lum.mean(), colour)
    return t.astype(np.float32)
