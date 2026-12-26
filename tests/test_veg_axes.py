import os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "blender"))
import roseglade_veg_axes as A


def test_axes():
    assert np.allclose(A.axes((1, 2, 3)), (100, -300, 200))
    assert np.allclose(A.axes([[0, 1, 0], [1, 0, 0]]), [[0, 0, 100], [100, 0, 0]])


def test_capsule_geometry():
    v, f = A.capsule_mesh((0, 0, 0), (0, 2, 0), 0.5)          # TreeGen Y up -> Blender Z up
    assert abs(v[:, 2].min() - (-50)) < 1e-6 and abs(v[:, 2].max() - 250) < 1e-6
    assert np.abs(v[:, :2]).max() <= 50 + 1e-6
    assert max(i for q in f for i in q) == len(v) - 1


def test_capsule_tilted_axis():
    s, e = (0.1, 0.2, 0.3), (1.0, 3.0, -0.5)
    v, _ = A.capsule_mesh(s, e, 0.2)
    a, b = A.axes(s), A.axes(e)
    d = (b - a) / np.linalg.norm(b - a)
    t = (v - a) @ d
    assert abs(t.min() + 20) < 1e-6 and abs(t.max() - (np.linalg.norm(b - a) + 20)) < 1e-6
    radial = np.linalg.norm((v - a) - np.outer(t, d), axis=1)
    assert radial.max() <= 20 + 1e-6


def test_images():
    n = np.zeros((2, 2, 4), np.uint8); n[0, :, 1] = 10; n[1, :, 1] = 200
    o = A.to_ue_image(n, 1)
    assert o[0, 0, 1] == 55 and o[1, 0, 1] == 245           # rows reversed, green inverted
    assert A.to_ue_image(n, 0)[0, 0, 1] == 200
    assert A.png_bytes(n)[:8] == b"\x89PNG\r\n\x1a\n"


def test_bleed_fills_transparent_edges_not_alpha():
    img = np.zeros((16, 16, 4), np.uint8)
    img[4:12, 4:12] = (60, 160, 40, 255)          # opaque leaf, black transparent surround
    out = A.bleed(img)
    assert (out[..., 3] == img[..., 3]).all()
    assert (out[4:12, 4:12] == img[4:12, 4:12]).all()
    ring = out[2:14, 2:14].copy(); ring[2:10, 2:10] = 0
    edge = np.zeros((16, 16), bool); edge[3:13, 3:13] = True; edge[4:12, 4:12] = False
    mean = out[edge][:, :3].mean(0); opaque = np.array([60, 160, 40])
    assert (np.abs(mean - opaque) <= 0.25 * opaque).all()
    assert (out[0, 0, :3] == (60, 160, 40)).all()   # 4 px away, within 16 passes


def test_to_ue_image_bleed_flag():
    img = np.zeros((4, 4, 4), np.uint8); img[1:3, 1:3] = (10, 200, 10, 255)
    assert A.to_ue_image(img, 0, do_bleed=True)[0, 0, 1] == 200
    assert A.to_ue_image(img, 0)[0, 0, 1] == 0


def test_recolour_flowers_keeps_leaves_and_brightness():
    import numpy as np
    t = np.array([[0.1, 0.3, 0.05], [0.8, 0.6, 0.2], [0.4, 0.3, 0.1]], np.float32)       # a leaf, a bright and a dark blossom
    out = A.recolour_flowers(t, (0.5, 0.03, 0.06))
    assert np.allclose(out[0], t[0])
    assert out[1, 0] > out[1, 1] * 5 and out[2, 0] > out[2, 1] * 5                          # red now
    assert out[1].sum() > out[2].sum() and abs(out[1:].sum(1).mean() - 0.59) < 1e-5         # brightness pattern kept, mean = the colour's sum
