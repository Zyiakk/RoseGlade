import os
import numpy as np
from PIL import Image
import gen_textures as G
import terrain


def test_textures(tmp_path):
    G.make(str(tmp_path))
    for n in terrain.LAYERS:
        d = np.asarray(Image.open(tmp_path / ("T_RG_%s_D.png" % n))).astype(float)
        nm = np.asarray(Image.open(tmp_path / ("T_RG_%s_N.png" % n))).astype(float)
        assert d.shape == (1024, 1024, 3) and nm.shape == (1024, 1024, 3)
        # tiles: the seam differs no more than neighbouring rows inside
        seam = np.abs(d[0] - d[-1]).mean(); inner = np.abs(d[500] - d[501]).mean()
        assert seam < 2.5 * inner + 1.0, n
        assert nm[..., 2].mean() > 200                                          # normals point up
    g = np.asarray(Image.open(tmp_path / "T_RG_meadow_D.png")).astype(float).mean((0, 1))
    l = np.asarray(Image.open(tmp_path / "T_RG_leaf_litter_D.png")).astype(float).mean((0, 1))
    m = np.asarray(Image.open(tmp_path / "T_RG_moss_D.png")).astype(float).mean((0, 1))
    assert g[1] > g[0] and g[1] > g[2]                                          # meadow green
    assert l[0] > l[2] and l[0] > l[1] * 0.9                                    # leaf litter brown
    assert m[1] > m[0] and m[1] > m[2] and m.sum() < g.sum()                    # moss darker green
    assert Image.open(tmp_path / "T_RG_Stars.png").size == (4096, 2048)
    assert Image.open(tmp_path / "T_RG_Moon.png").mode == "RGBA"


def test_natural_albedo(tmp_path):
    G.make(str(tmp_path))
    for n, want in G.ALBEDO.items():
        a = np.asarray(Image.open(tmp_path / ("T_RG_%s_D.png" % n))).astype(float) / 255
        lin = G._lin(a).reshape(-1, 3).mean(0)
        assert np.allclose(lin, want, rtol=0.08), (n, lin)
