import json, os, shutil, struct, subprocess
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
TG = os.path.join(ROOT, "build", "roseglade", "treegen")


def blender(script, *args):
    exe = shutil.which("blender")
    assert exe, "blender not found"
    r = subprocess.run([exe, "-b", "--factory-startup", "--python-exit-code", "1", "--python", os.path.join(ROOT, "tools", "blender", script), "--", *args],
                       capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-2000:]
    return r.stdout


def png_size(p):
    d = open(p, "rb").read(24)
    assert d[:8] == b"\x89PNG\r\n\x1a\n"
    return struct.unpack(">II", d[16:24])


def test_hazel_export_and_roundtrip(tmp_path):
    assert os.path.exists(os.path.join(TG, "index.json")), "run tools/treegen/generate.mjs first"
    seed = next(p for p in json.load(open(os.path.join(ROOT, "assets", "roseglade", "plants.json")))["plants"] if p["key"] == "hazel")["seeds"][0]
    out = str(tmp_path / "veg")
    assert "VEG OK 1" in blender("roseglade_veg.py", TG, out, ROOT, "--only", "hazel:%d" % seed)
    v = json.load(open(os.path.join(out, "veg.json")))
    assert len(v) == 1 and len(v[0]["lods"]) == 3 and v[0]["slots"] == ["bark", "leaf"]
    s = v[0]["screen"]; assert s[0] > s[1] > s[2]
    for f in v[0]["lods"]: assert os.path.getsize(os.path.join(out, f)) > 1000
    for mat in v[0]["materials"].values():
        for fn in mat.values(): assert png_size(os.path.join(out, fn)) == (512, 512)
    assert v[0]["tint_scale"] == 2.5 and v[0]["collision"] == "none" and v[0]["hulls"] == 0 and v[0]["card"] is None
    assert v[0]["opaque"] == ["bark"]
    assert "VEGCHECK OK" in blender("roseglade_veg_check.py", TG, out, ROOT, v[0]["name"])


def test_rock_gets_one_hull_and_opaque_slots(tmp_path):
    out = str(tmp_path / "veg")
    assert "VEG OK 1" in blender("roseglade_veg.py", TG, out, ROOT, "--only", "boulder:11")
    v = json.load(open(os.path.join(out, "veg.json")))[0]
    assert v["role"] == "rock" and v["hulls"] == 1 and v["capsules"] == 0 and v["collision"].startswith("UCX")
    assert v["opaque"] == v["slots"] and v["card"] is None
    assert "VEGCHECK OK" in blender("roseglade_veg_check.py", TG, out, ROOT, v["name"])


def test_tree_card_and_copper_recolour(tmp_path):
    from PIL import Image
    import numpy as np
    out = str(tmp_path / "veg")
    assert "VEG OK 1" in blender("roseglade_veg.py", TG, out, ROOT, "--only", "copper_beech:41")
    v = json.load(open(os.path.join(out, "veg.json")))[0]
    assert v["hulls"] == v["capsules"] == 6 and v["card"] == v["name"] + "_LOD3.fbx" and 0 < v["card_screen"] < v["screen"][-1]
    assert os.path.getsize(os.path.join(out, v["card"])) > 1000 and v["lods"] == [v["name"] + "_LOD%d.fbx" % k for k in range(3)]
    card = np.asarray(Image.open(os.path.join(out, v["materials"]["card"]["D"])).convert("RGBA"))
    assert card.shape[1] == 1024 and card.shape[0] in (512, 1024)
    on = card[..., 3] > 128
    assert 0.1 < on.mean() < 0.9, "card coverage"
    leaf = np.asarray(Image.open(os.path.join(out, v["materials"]["leaf"]["D"])).convert("RGBA")).astype(float)
    m = leaf[leaf[..., 3] > 128][:, :3].mean(0)
    assert m[0] > 1.5 * m[1], "copper beech leaves are red: %s" % m
    assert "VEGCHECK OK" in blender("roseglade_veg_check.py", TG, out, ROOT, v["name"])


def test_all_variants_tint_fits_scale():
    import sys, numpy as np
    sys.path.insert(0, os.path.join(ROOT, "scripts", "roseglade"))
    import tgread
    scale = 2.5
    for e in json.load(open(os.path.join(TG, "index.json"))):
        d = tgread.read(os.path.join(TG, e["file"]))
        m = max(p["tint"].max() for lv in d["levels"] for p in lv)
        assert m / scale <= 1.0, (e["key"], e["seed"], m)
