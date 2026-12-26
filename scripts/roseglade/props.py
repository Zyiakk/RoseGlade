#!/usr/bin/env python3
"""Where the pavilion, its bench and seats, the climbing roses' spots and the pond's water are in the world (stage 6), for Blender
(roseglade_props.py) and the editor scripts (props_material.py, place_props.py, game_bp.py): build/roseglade/props.json.
World metres (x east, y south, z up) unless a key ends in _cm. The seat actors stand at the origin and read their sockets in the use mesh's
frame, so the use copy of the bench and its sockets are in world cm. Usage: props.py <out.json>"""
import json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layout as L
import pavilion as P
import terrain as T

ARMCHAIR = "/Game/Project/Actors/Furniture/Armchair.Armchair_C"     # the game's upright seat (Female_SitChair_*)
WATER_SEG = 64


def build():
    terr = T.build(); floor = float(terr["floor"])
    top = floor + L.PAVILION["lift"]
    cx, cy = L.PAVILION["c"]
    w = lambda p: (cx + p[0], cy + p[1], top + p[2])
    seats = [{"name": n, "class": ARMCHAIR, "mesh": "Use" + n, "sockets_cm": {k: [round(c * 100, 2) for c in w(v)] for k, v in so.items()}}
             for n, so in P.seats()]
    (pcx, pcy), (ax, ay) = L.POND["c"], L.POND["half"]
    return {"pavilion": {"loc": [cx, cy, top], "yaw": 0.0}, "floor_top": top + P.FLOOR[1], "seats": seats,
            "bench_box": [[c for c in w(P.bench_box()[0])], list(P.bench_box()[1])],
            "climbers": [[cx + x, cy + y, top, yaw] for x, y, yaw in P.climber_spots()],
            "water": {"c": [pcx, pcy], "half": [ax, ay], "z": floor - L.WATER_DROP, "depth": L.POND["depth"] - L.WATER_DROP, "seg": WATER_SEG}}


if __name__ == "__main__":
    d = build(); json.dump(d, open(sys.argv[1], "w"), indent=1)
    print("PROPS OK pavilion at %.2f %.2f %.3f, water %.3f" % (*d["pavilion"]["loc"], d["water"]["z"]))
