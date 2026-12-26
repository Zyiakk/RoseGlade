import numpy as np
import far as FAR
import terrain as T


def test_skirt_meets_the_landscape_and_rises():
    terr = T.build(); q = FAR.quantised(terr)
    V, tris, uv = FAR.mesh(q)
    cheb = np.maximum(np.abs(V[:, 0]), np.abs(V[:, 1]))
    assert cheb.min() >= FAR.SKIRT_IN - FAR.STEP - 1e-6 and cheb.max() <= FAR.SKIRT_OUT + 1e-6
    inside = cheb < FAR.EDGE                                     # under the landscape: never above it
    for x, y, z in V[inside][::7]:
        assert z <= T.height_at(terr["height"], x, y) - FAR.SINK * 0.5
    edge = np.abs(cheb - FAR.EDGE) < 1e-6
    out = cheb >= FAR.SKIRT_OUT - 1e-6
    assert V[out, 2].mean() > V[edge, 2].mean() + FAR.RISE * 0.7     # rises towards the horizon
    n = np.cross(V[tris[:, 1]] - V[tris[:, 0]], V[tris[:, 2]] - V[tris[:, 0]])
    assert (n[:, 2] > 0).all()                                      # faces up
