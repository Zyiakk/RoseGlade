"""Reader for TreeGen's engine pack (TGE1). Format and checks follow `read_tree` in TreeGen's Blender add-on
(plugins/blender/treegen.py, TreeGen 2.26.0, MIT). Needs numpy only, so tests and Blender share it.

read(path) -> {"info": header dict,
               "materials": {name: [rgba (h, w, 4) uint8, ...]},      # per material: colour+alpha, normal, ORM
               "levels": [[{"name", "pos" (n,3) f32, "nrm", "tint", "uv" (n,2), "wind" (n,4) u8, "idx" (m,3) i32}, ...], ...]}
Coordinates are TreeGen's: Y up, metres. Image row 0 belongs to V = 0."""
import json, struct
import numpy as np


def read(path):
    with open(path, "rb") as f:
        data = f.read()
    if len(data) < 8:
        raise ValueError("file too short")
    magic, size = struct.unpack_from("<4sI", data)
    if magic != b"TGE1":
        raise ValueError("bad magic %r" % magic)
    if size > 1048576 or 8 + size > len(data):
        raise ValueError("bad header length")
    info = json.loads(data[8:8 + size])
    pos = [8 + size]

    def block(n, comps, dtype):
        length = n * comps * np.dtype(dtype).itemsize
        if n < 0 or pos[0] + length > len(data):
            raise ValueError("array runs past end of file")
        a = np.frombuffer(data, dtype, n * comps, pos[0]).reshape(n, comps)
        pos[0] += length
        return a

    materials = {}
    for m in info.get("materials", []):
        maps = []
        for item in m["maps"]:
            w, h = item["width"], item["height"]
            if not (0 < w <= 4096 and 0 < h <= 4096):
                raise ValueError("bad map size")
            maps.append(block(w * h, 4, "u1").reshape(h, w, 4))
        materials[m["name"]] = maps
    levels = []
    for lv in info["levels"]:
        parts = []
        for p in lv["parts"]:
            n = p["n"]
            pos_, nrm, tint, uv = (block(n, k, "<f4") for k in (3, 3, 3, 2))
            wind = block(n, 4, "u1")
            if p["i"] % 3:
                raise ValueError("index count not a multiple of 3")
            idx = block(p["i"] // 3, 3, "<u4").astype(np.int32)
            if idx.size and (idx.min() < 0 or idx.max() >= n):
                raise ValueError("triangle index out of range")
            parts.append({"name": p["name"], "pos": pos_, "nrm": nrm, "tint": tint, "uv": uv, "wind": wind, "idx": idx})
        levels.append(parts)
    if pos[0] != len(data):
        raise ValueError("trailing data")
    return {"info": info, "materials": materials, "levels": levels}
