#!/usr/bin/env python3
"""Generated textures of RoseGlade, written to assets/roseglade (committed): ground layers T_RG_<layer>_D (albedo, sRGB) and _N (normal
from a height field), tiling, 1024 px; star dome T_RG_Stars and moon T_RG_Moon (from an earlier map's gen_textures.py). Self-made recipes,
no photo or CC0 textures. Usage: gen_textures.py [out dir]   (default assets/roseglade)"""
import os, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rg import ASSETS
S = 1024


def noise(rng, sigma, size=S):
    w = rng.standard_normal((size, size)); fy, fx = np.fft.fftfreq(size)[:, None], np.fft.rfftfreq(size)[None, :]
    n = np.fft.irfft2(np.fft.rfft2(w) * np.exp(-2 * (np.pi * sigma) ** 2 * (fx ** 2 + fy ** 2)), s=(size, size))
    return n / np.abs(n).max()


def normal(h, slope):
    """Tangent normal from a height field; slope = rms slope of the surface (about 0.3 is lively but flat)."""
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)); gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1))
    k = slope / max(np.sqrt((gx ** 2 + gy ** 2).mean()), 1e-9)
    n = np.stack([-gx * k, -gy * k, np.ones_like(h)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return ((n * 0.5 + 0.5) * 255).astype(np.uint8)


# Mean albedo of each ground (linear RGB): measured natural ranges, greyer than the raw recipes. The first editor renders (stage 1) showed the
# meadow lime-green (almost no blue) and the leaf litter orange like sand: grade() scales each channel in linear space to these means and keeps
# the recipe's detail.
ALBEDO = {"meadow": (0.045, 0.080, 0.022), "leaf_litter": (0.080, 0.056, 0.032), "moss": (0.028, 0.050, 0.014),
          "path": (0.068, 0.055, 0.041),     # trodden earth: greyer and a little darker than the litter beside it
          "paint": (0.62, 0.61, 0.57),       # old white paint: off-white with grey wood where it flaked (fresh white paint is about 0.8)
          "flagstone": (0.20, 0.17, 0.13)}   # weathered sandstone slabs, darker joints with moss


def _lin(c): return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
def _srgb(c): return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(np.maximum(c, 0), 1 / 2.4) - 0.055)


def grade(col, target):
    """col: sRGB 0..1 image; returns it with the linear channel means of target."""
    lin = _lin(np.clip(col, 0, 1))
    return _srgb(lin * (np.array(target) / lin.reshape(-1, 3).mean(0))[None, None, :])


def save(out, name, col, h, slope):
    if name in ALBEDO: col = grade(col, ALBEDO[name])
    Image.fromarray((np.clip(col, 0, 1) * 255).astype(np.uint8)).save(os.path.join(out, "T_RG_%s_D.png" % name))
    Image.fromarray(normal(h, slope)).save(os.path.join(out, "T_RG_%s_N.png" % name))


def stamp(img, y, x, vals):
    """Write vals at (y, x) with wrap-around (tiling); later entries win."""
    img[y % S, x % S] = vals


def meadow(out):
    """Short meadow seen from above: thousands of single blades (dark base, light tip) in several greens over dark soil,
    a few dry yellow blades, broad light and shade patches."""
    rng = np.random.default_rng(1); c, m = noise(rng, 60), noise(rng, 14)
    soil = np.array((0.07, 0.11, 0.04))
    col = np.broadcast_to(soil, (S, S, 3)).copy(); h = np.zeros((S, S))
    greens = np.array(((0.14, 0.30, 0.06), (0.20, 0.38, 0.08), (0.27, 0.45, 0.10), (0.33, 0.50, 0.14), (0.18, 0.33, 0.10), (0.24, 0.40, 0.05)))
    dry = np.array(((0.45, 0.42, 0.20), (0.38, 0.34, 0.16)))
    N = 70000; steps = 14
    x0 = rng.uniform(0, S, N); y0 = rng.uniform(0, S, N); ang = rng.uniform(0, 2 * np.pi, N); ln = rng.uniform(10, 24, N)
    bend = rng.uniform(-0.5, 0.5, N)
    tone = rng.integers(0, len(greens), N); isdry = rng.random(N) < 0.035; dtone = rng.integers(0, 2, N)
    base = np.where(isdry[:, None], dry[dtone], greens[tone])
    for i in range(steps):
        t = i / (steps - 1)
        a = ang + bend * t
        x = (x0 + np.cos(a) * ln * t).astype(int); y = (y0 + np.sin(a) * ln * t).astype(int)
        shade = 0.55 + 0.6 * t
        v = base * shade
        for dx, dy in ((0, 0), (1, 0)):
            stamp(col, y + dy, x + dx, v)
            stamp(h, y + dy, x + dx, t + rng.uniform(0, 0.15, N))
    col = col * (1 + c[..., None] * 0.22 + m[..., None] * 0.10)
    save(out, "meadow", col, h + c * 0.1, 0.3)


def leaf_litter(out):
    """Beech and oak leaf litter: hundreds of overlapping pointed leaves with midrib in brown, ochre, rust and dark brown, twigs."""
    rng = np.random.default_rng(2); c = noise(rng, 50)
    col = np.broadcast_to(np.array((0.13, 0.08, 0.04)), (S, S, 3)).copy(); h = np.zeros((S, S))
    tones = np.array(((0.38, 0.22, 0.10), (0.50, 0.35, 0.17), (0.26, 0.15, 0.07), (0.46, 0.30, 0.17), (0.40, 0.22, 0.12), (0.34, 0.26, 0.14)))
    N = 2600
    for i in range(N):
        L = rng.uniform(16, 34); W = L * rng.uniform(0.38, 0.55); th = rng.uniform(0, np.pi)
        r = int(L) + 2; yy, xx = np.mgrid[-r:r + 1, -r:r + 1].astype(float)
        u = (xx * np.cos(th) + yy * np.sin(th)) / L; v = (-xx * np.sin(th) + yy * np.cos(th)) / W
        # pointed ellipse: width tapers towards both ends, slightly fatter on one side of the middle
        wid = np.clip(1 - u * u, 0, 1) ** 0.7 * (1 + 0.25 * u)
        mask = (np.abs(v) < wid) & (np.abs(u) < 1)
        tone = tones[rng.integers(0, len(tones))] * rng.uniform(0.8, 1.15)
        rib = np.abs(v) < 0.06
        side = (np.abs(np.sin((u * 7 + np.abs(v) * 4) * 2.2)) < 0.12) & (np.abs(v) > 0.06)
        shade = 1 - 0.45 * rib - 0.12 * side + 0.15 * (1 - np.abs(v)) - 0.1 * (np.abs(v) > wid * 0.85)
        y0 = int(rng.integers(0, S)); x0 = int(rng.integers(0, S))
        ys = (np.arange(-r, r + 1) + y0) % S; xs = (np.arange(-r, r + 1) + x0) % S
        sub = col[np.ix_(ys, xs)]; hs = h[np.ix_(ys, xs)]
        sub[mask] = (tone[None] * shade[mask][:, None]); hs[mask] = (i / N) + 0.15 * (1 - np.abs(v[mask])) - 0.1 * rib[mask]
        col[np.ix_(ys, xs)] = sub; h[np.ix_(ys, xs)] = hs
    for i in range(46):                                    # twigs
        L = rng.uniform(50, 150); th = rng.uniform(0, 2 * np.pi); x0, y0 = rng.uniform(0, S, 2); bend = rng.uniform(-0.4, 0.4)
        tt = np.linspace(0, 1, int(L * 2)); a = th + bend * tt
        x = (x0 + np.cumsum(np.cos(a)) * 0.5).astype(int); y = (y0 + np.sin(a).cumsum() * 0.5).astype(int)
        for dx, dy in ((0, 0), (1, 0), (0, 1)):
            stamp(col, y + dy, x + dx, np.array((0.20, 0.14, 0.09)) * rng.uniform(0.9, 1.3)); stamp(h, y + dy, x + dx, 1.3)
    col = col * (1 + c[..., None] * 0.15)
    save(out, "leaf_litter", col, h, 0.35)


def moss(out):
    """Cushion moss: overlapping soft domes of many sizes with a fuzzy surface, dark in the gaps, bright and lit on top."""
    rng = np.random.default_rng(3); c = noise(rng, 40); fine = noise(rng, 0.8); mid = noise(rng, 2.5)
    h = np.zeros((S, S)); tint = np.zeros((S, S))
    for i in range(1700):
        R = float(np.exp(rng.uniform(np.log(6), np.log(38)))); r = int(R * 1.4) + 2; yy, xx = np.mgrid[-r:r + 1, -r:r + 1].astype(float)
        q = np.hypot(xx, yy * rng.uniform(0.75, 1.25)) / R
        dome = (1 - q ** 2.5).clip(0, 1) ** 0.6 * R * rng.uniform(0.3, 0.55) + i * 0.004
        y0 = int(rng.integers(0, S)); x0 = int(rng.integers(0, S))
        ys = (np.arange(-r, r + 1) + y0) % S; xs = (np.arange(-r, r + 1) + x0) % S
        sub = h[np.ix_(ys, xs)]; tb = tint[np.ix_(ys, xs)]; win = (q < 1) & (dome > sub)
        sub[win] = dome[win]; tb[win] = rng.uniform(-1, 1)
        h[np.ix_(ys, xs)] = sub; tint[np.ix_(ys, xs)] = tb
    h = h + fine * 0.8 + mid * 0.8
    hn = (h - h.min()) / (h.max() - h.min())
    gy = np.roll(h, -1, 0) - np.roll(h, 1, 0); gx = np.roll(h, -1, 1) - np.roll(h, 1, 1)
    light = np.clip(0.5 - (gx * 0.6 + gy * 0.8) * 0.35, 0.2, 1.0)
    dark, bright = np.array((0.04, 0.10, 0.03)), np.array((0.22, 0.38, 0.09))
    yel = np.array((0.30, 0.38, 0.08))
    t = np.clip(hn ** 1.2 * 1.1 + fine * 0.12, 0, 1)[..., None]
    col = dark + (bright - dark) * t
    col = col + (yel - bright) * (np.clip(tint, 0, 1) * 0.5 * t[..., 0])[..., None]
    col = col * (0.6 + light[..., None] * 0.9) * (1 + c[..., None] * 0.15)
    save(out, "moss", col, h, 0.35)


def path(out):
    """Trodden forest path: compacted grey-brown earth with soft dips and cracks, embedded pebbles, a few flattened leaf bits and roots."""
    rng = np.random.default_rng(4); c = noise(rng, 45); m = noise(rng, 10); f = noise(rng, 1.2)
    col = np.array((0.29, 0.26, 0.22))[None, None, :] * (1 + c[..., None] * 0.18 + m[..., None] * 0.12 + f[..., None] * 0.06)
    h = c * 0.6 + m * 0.4 + f * 0.25
    crack = (np.abs(noise(rng, 14)) < 0.006) & (noise(rng, 30) > 0.25)       # a few thin dry cracks in drier patches
    col[crack] *= 0.6; h[crack] -= 0.6
    for i in range(450):                                                    # pebbles, half sunk into the earth
        R = float(np.exp(rng.uniform(np.log(2.5), np.log(9)))); r = int(R) + 2; yy, xx = np.mgrid[-r:r + 1, -r:r + 1].astype(float)
        th = rng.uniform(0, np.pi); u = (xx * np.cos(th) + yy * np.sin(th)) / R; v = (-xx * np.sin(th) + yy * np.cos(th)) / (R * rng.uniform(0.55, 0.9))
        q = u * u + v * v; mask = q < 1
        tone = np.array((0.40, 0.37, 0.32)) * rng.uniform(0.75, 1.15) + rng.uniform(-0.015, 0.015, 3)
        y0, x0 = int(rng.integers(0, S)), int(rng.integers(0, S))
        ys = (np.arange(-r, r + 1) + y0) % S; xs = (np.arange(-r, r + 1) + x0) % S
        sub = col[np.ix_(ys, xs)]; hs = h[np.ix_(ys, xs)]
        sub[mask] = tone[None] * (0.75 + 0.35 * (1 - q[mask]))[:, None]; hs[mask] = 0.8 + 0.6 * (1 - q[mask])
        col[np.ix_(ys, xs)] = sub; h[np.ix_(ys, xs)] = hs
    for i in range(90):                                                     # flattened leaf bits, darker than in the litter
        L = rng.uniform(8, 18); W = L * 0.45; th = rng.uniform(0, np.pi); r = int(L) + 2; yy, xx = np.mgrid[-r:r + 1, -r:r + 1].astype(float)
        u = (xx * np.cos(th) + yy * np.sin(th)) / L; v = (-xx * np.sin(th) + yy * np.cos(th)) / W
        mask = (np.abs(v) < np.clip(1 - u * u, 0, 1) ** 0.7) & (np.abs(u) < 1)
        y0, x0 = int(rng.integers(0, S)), int(rng.integers(0, S))
        ys = (np.arange(-r, r + 1) + y0) % S; xs = (np.arange(-r, r + 1) + x0) % S
        sub = col[np.ix_(ys, xs)]; sub[mask] = np.array((0.28, 0.17, 0.08)) * rng.uniform(0.7, 1.1); col[np.ix_(ys, xs)] = sub
    for i in range(6):                                                      # roots crossing the path
        L = rng.uniform(250, 600); th = rng.uniform(0, 2 * np.pi); x0, y0 = rng.uniform(0, S, 2); bend = rng.uniform(-0.6, 0.6)
        tt = np.linspace(0, 1, int(L)); a = th + bend * np.sin(tt * 3)
        x = (x0 + np.cumsum(np.cos(a))).astype(int); y = (y0 + np.cumsum(np.sin(a))).astype(int)
        wdt = int(rng.integers(5, 11))
        for dx in range(wdt):
            for dy in range(wdt):
                lit = 1 - abs(dy - wdt / 2) / wdt                           # rounded: lit along the middle
                stamp(col, y + dy, x + dx, np.array((0.27, 0.21, 0.16)) * (0.6 + 0.6 * lit)); stamp(h, y + dy, x + dx, 1.2 + 0.8 * lit)
    save(out, "path", col, h, 0.3)


def paint(out):
    """Old white paint on wood: brushed off-white over a faint vertical grain, dirt in streaks, small flakes and a few larger patches where it
    peeled and the grey wood shows. One tile is 1 m (pavilion boards), the grain runs along v (the boards' length)."""
    rng = np.random.default_rng(5); c = noise(rng, 60); m = noise(rng, 8)
    yy, xx = np.mgrid[0:S, 0:S].astype(float)
    grain = np.sin(xx / S * 2 * np.pi * 90 + noise(rng, 30) * 9) * 0.5 + 0.5
    col = np.array((0.86, 0.85, 0.81))[None, None, :] * (1 - 0.04 * grain[..., None] + c[..., None] * 0.04 + m[..., None] * 0.02)
    h = grain * 0.15 + m * 0.1
    streak = np.clip(noise(rng, 3) * 1.5 + np.abs(noise(rng, 40)) * 0.6 - 0.4, 0, 1) * 0.5     # grey dirt streaks running down (along v)
    streak = np.maximum(streak, np.roll(streak, 6, 0) * 0.9)
    col *= (1 - 0.18 * streak[..., None])
    peel = noise(rng, 14) + noise(rng, 2.5) * 0.3                                  # peeled patches: grey weathered wood, edges a little raised
    wood = np.array((0.42, 0.40, 0.36))[None, None, :] * (0.85 + 0.25 * grain[..., None])
    msk = np.clip((peel - 0.55) * 12, 0, 1)
    col = col * (1 - msk[..., None]) + wood * msk[..., None]
    edge = np.clip(1 - np.abs(peel - 0.55) * 30, 0, 1)
    col *= (1 - 0.15 * edge[..., None]); h = h - msk * 0.6 + edge * 0.3
    save(out, "paint", col, h, 0.15)


def flagstone(out):
    """Old sandstone floor slabs: rectangles of 2 to 4 cells (a cell is 1/8 of the 1.2 m tile), each slab its own tone and pits, worn
    lighter in the middle, dark joints with moss and soil."""
    rng = np.random.default_rng(6); fine = noise(rng, 1.5); mid = noise(rng, 6); big = noise(rng, 40)
    n = 8; cs = S // n
    owner = -np.ones((n, n), int); slabs = []
    for y in range(n):
        for x in range(n):
            if owner[y, x] >= 0: continue
            w = int(rng.integers(1, 3)); hh = int(rng.integers(1, 3))
            w = min(w, n - x); hh = min(hh, n - y)
            while w > 1 and (owner[y, x:x + w] >= 0).any(): w -= 1
            owner[y:y + hh, x:x + w] = np.where(owner[y:y + hh, x:x + w] < 0, len(slabs), owner[y:y + hh, x:x + w]); slabs.append((x, y, w, hh))
    yy, xx = np.mgrid[0:S, 0:S]
    sid = owner[yy // cs, xx // cs]
    tones = np.array([(0.62, 0.54, 0.43)]) * rng.uniform(0.86, 1.1, (len(slabs), 1)) + rng.uniform(-0.012, 0.012, (len(slabs), 1)) * np.array([(1.0, 0.6, 0.2)])
    col = tones[sid] * (1 + mid[..., None] * 0.10 + fine[..., None] * 0.06 + big[..., None] * 0.08)
    # distance to the slab's own edge -> joints and worn rims
    x0 = np.array([sl[0] for sl in slabs])[sid] * cs; y0 = np.array([sl[1] for sl in slabs])[sid] * cs
    x1 = x0 + np.array([sl[2] for sl in slabs])[sid] * cs; y1 = y0 + np.array([sl[3] for sl in slabs])[sid] * cs
    de = np.minimum.reduce([xx - x0, x1 - 1 - xx, yy - y0, y1 - 1 - yy]).astype(float) + noise(rng, 2) * 3
    joint = de < 5
    moss = (noise(rng, 5) > 0.1) & joint
    col[joint] = np.array((0.16, 0.13, 0.10)); col[moss] = np.array((0.12, 0.20, 0.06)) * (1 + fine[moss][:, None] * 0.3)
    col = col * (1 - 0.12 * np.clip(1 - de / 40, 0, 1)[..., None])                   # rims a little darker, middles worn
    pits = noise(rng, 0.9) > 0.55
    col[pits & ~joint] *= 0.8
    h = np.clip(de / 25, 0, 1) * 0.8 + mid * 0.2 + fine * 0.1 - pits * 0.15
    save(out, "flagstone", col, h, 0.35)


def water_normal(out):
    """Small calm ripples for the pond: a tiling height field of overlapping round wavelets, as a normal map (T_RG_water_N)."""
    rng = np.random.default_rng(7)
    h = noise(rng, 5) * 0.6 + noise(rng, 14) * 1.0 + noise(rng, 2) * 0.2
    Image.fromarray(normal(h, 0.12)).save(os.path.join(out, "T_RG_water_N.png"))


def stars(out):
    rng = np.random.default_rng(11); st = np.zeros((2048, 4096, 3), np.float32)
    for mag, n in ((1.0, 60), (0.55, 400), (0.28, 1500), (0.12, 3000)):
        y = np.arcsin(rng.uniform(0.0, 1.0, n)) / (np.pi / 2) * 1023 + 1024   # upper half only, even over the sphere
        x = rng.uniform(0, 4096, n)
        tint = np.stack([rng.uniform(.75, 1, n), rng.uniform(.85, 1, n), np.ones(n)], -1) * mag
        st[y.astype(int) % 2048, x.astype(int) % 4096] = np.maximum(st[y.astype(int) % 2048, x.astype(int) % 4096], tint)
    Image.fromarray((np.clip(st[::-1], 0, 1) * 255).astype(np.uint8)).save(os.path.join(out, "T_RG_Stars.png"))


def moon(out):
    M = 512; yy, xx = np.mgrid[-1:1:M * 1j, -1:1:M * 1j]; r = np.hypot(xx, yy); rng = np.random.default_rng(12)
    maria = noise(rng, 30, M) * 0.9 + noise(rng, 8, M) * 0.25
    disc = np.clip((1 - r) * 40, 0, 1); shade = 0.78 + maria * 0.28
    a = np.stack([shade, shade * 0.98, shade * 0.93, disc], -1)
    Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8), "RGBA").save(os.path.join(out, "T_RG_Moon.png"))


def make(out=ASSETS):
    os.makedirs(out, exist_ok=True)
    meadow(out); leaf_litter(out); moss(out); path(out); paint(out); flagstone(out); water_normal(out); stars(out); moon(out)
    print("TEXTURES OK", out)


if __name__ == "__main__":
    make(*sys.argv[1:2])
