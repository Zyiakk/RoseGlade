"""Where things are on the glade: one source for terrain.py, the scatter (stage 3) and the editor scripts. World metres, map centre (0, 0),
x east, y south (UE axes). Editor Python has no array library: only math here."""
import math

CLEARING_C = (0.0, 0.0)
CLEARING_R = 22.5                                   # mean radius: about 45 m across
_WAVES = ((3, 0.03, 1.1), (5, 0.02, 2.3), (7, 0.01, 0.4))   # (harmonic, share of the radius, phase): an irregular edge, at most 6 % in or out
PAVILION = {"c": (-9.0, 0.0), "r": 4.0, "lift": 0.15}       # flat round place, 8 m across, 15 cm above the meadow
POND = {"c": (7.5, 0.0), "half": (3.0, 5.0), "depth": 0.4, "rim": 1.5}   # 6 x 10 m oval hollow (long axis north-south), 40 cm deep, 1.5 m free rim
WATER_DROP = 0.08                                   # the pond's water lies this far below the hollow's rim (stage 6)
START = {"x": 0.0, "y": 0.0, "yaw": 180.0}          # spawn in the middle, looking west at the pavilion place
HALF_M = 252.0                                      # half the landscape (505 vertices, 1 m apart)
BOUND_M = 237.0                                     # invisible wall 15 m inside the landscape edge


def clearing_radius(theta):
    return CLEARING_R * (1.0 + sum(a * math.cos(k * theta + p) for k, a, p in _WAVES))


def edge_distance(x, y):
    """Metres to the glade's edge along the ray from its centre: negative inside."""
    dx, dy = x - CLEARING_C[0], y - CLEARING_C[1]
    return math.hypot(dx, dy) - clearing_radius(math.atan2(dy, dx))


def pond_norm(x, y):
    (cx, cy), (ax, ay) = POND["c"], POND["half"]
    return math.hypot((x - cx) / ax, (y - cy) / ay)


def in_pavilion(x, y, margin=0.0):
    (cx, cy) = PAVILION["c"]
    return math.hypot(x - cx, y - cy) <= PAVILION["r"] + margin


def in_pond_area(x, y, margin=0.0):
    """The pond with its free rim (and margin), as an ellipse grown by rim + margin on both axes."""
    (cx, cy), (ax, ay) = POND["c"], POND["half"]; g = POND["rim"] + margin
    return math.hypot((x - cx) / (ax + g), (y - cy) / (ay + g)) <= 1.0


# ---- trails: three paths leave the glade's edge (none at the pavilion or the pond place, which lie west and east), wander and end in the
# forest. A path is a polyline sampled every PATH_STEP_M from just inside the edge; its heading swings with two sines; width shrinks
# from PATH_WIDTH[0] to PATH_WIDTH[1]. (angle deg as atan2(y, x), length m, swing amplitudes deg, phases)
PATHS = ((100.0, 205.0, (18.0, 9.0), (0.3, 1.9)), (228.0, 170.0, (14.0, 11.0), (2.2, 0.7)), (322.0, 190.0, (16.0, 8.0), (4.1, 3.0)))
PATH_STEP_M = 2.0
PATH_WIDTH = (1.4, 0.9)
_SWING_M = (70.0, 23.0)            # wavelengths of the two swings


def path_points(i):
    """[(x, y, width m)] of path i from 1 m inside the glade's edge to its end."""
    ang, length, amp, ph = PATHS[i]
    th = math.radians(ang); r = clearing_radius(th) - 1.0
    x, y = CLEARING_C[0] + r * math.cos(th), CLEARING_C[1] + r * math.sin(th)
    pts, n = [], int(length / PATH_STEP_M)
    for k in range(n + 1):
        s = k * PATH_STEP_M; f = s / length
        pts.append((x, y, PATH_WIDTH[0] + (PATH_WIDTH[1] - PATH_WIDTH[0]) * f))
        h = th + math.radians(sum(a * math.sin(2 * math.pi * s / w + p) for a, w, p in zip(amp, _SWING_M, ph)) * min(1.0, s / 20.0))
        x += PATH_STEP_M * math.cos(h); y += PATH_STEP_M * math.sin(h)
    return pts


def path_distance(x, y):
    """(metres from the nearest path's centre line, that path's width there); (inf, 0) without paths."""
    best = (float("inf"), 0.0)
    for i in range(len(PATHS)):
        p = path_points(i)
        for (ax, ay, aw), (bx, by, bw) in zip(p, p[1:]):
            dx, dy = bx - ax, by - ay; t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
            dd = math.hypot(x - ax - t * dx, y - ay - t * dy)
            if dd < best[0]: best = (dd, aw + (bw - aw) * t)
    return best
