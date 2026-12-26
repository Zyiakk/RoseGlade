# Editor script (edrun.sh, after place_world.py): the forest and the glade's roses, flowers and boulders of build/roseglade/scatter.json (forest_scatter.py) as hierarchical instanced
# meshes, one actor RG_Forest_<ix>_<iy> per TILE_M tile with one HISM component per mesh (ZELandscapeLib.add_instanced_mesh appends a
# component to an actor of the same label), so culling works per tile. Cull distances and shadows per class (spec: Bildrate); collision
# where the mesh has hulls (veg.json `hulls`). Tint per instance comes from PerInstanceRandom in the materials. Reruns replace the forest
# (old RG_Forest_* and the stage-2 probe RG_VegProbe_* are deleted first). Saves the map.
import unreal, json, os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rg import MAP, MOD, W
ELS = unreal.EditorLoadingAndSavingUtils; EL = unreal.EditorLevelLibrary
PREFIX = "RG_Forest_"
OLD = ("RG_Forest_", "RG_VegProbe_")
TILE_M = 64.0
# (start, end) cull distance in cm per class, 0 = never; keys that need their own
CULL = {"tree": (0, 0), "wood": (0, 0), "rock": (0, 0), "shrub": (12000, 15000), "ground": (4000, 5000), "rose": (15000, 18000), "flower": (4000, 5000),
        "climber": (0, 0), "rimstone": (0, 0), "water": (5000, 7000), "bank": (8000, 10000), "fartree": (0, 0)}
CULL_KEY = {"stone": (5000, 6000), "haircap": (3000, 4000), "cushion_moss": (3000, 4000), "fly_agaric": (3000, 4000), "porcini": (3000, 4000)}
SHADOW = {"tree": True, "wood": True, "rock": True, "shrub": True, "ground": False, "rose": True, "flower": False,
          "climber": True, "rimstone": True, "water": False, "bank": True, "fartree": False}


def fail(msg):
    unreal.log_error("EDTEST FAIL " + msg); raise SystemExit(1)


scatter = json.load(open(os.path.join(W, "scatter.json")))
veg = {v["name"]: v for v in json.load(open(os.path.join(W, "veg", "veg.json")))}
world = ELS.load_map(MAP)
gone = 0
for a in EL.get_all_level_actors():
    if a.get_actor_label().startswith(OLD): EL.destroy_actor(a); gone += 1
total, comps, tiles = 0, 0, set()
for key, m in sorted(scatter["meshes"].items()):
    name = m.get("mesh", key)                       # "far:<mesh>": the same mesh beyond the landscape (role fartree)
    if name not in veg: fail("%s not in veg.json" % name)
    sm = unreal.load_asset(MOD + "/Veg/" + name)
    if not sm: fail("mesh %s missing: run veg_material.py first" % name)
    by_tile = {}
    for it in m["items"]:
        x, y, z, yaw, s = it[:5]
        pitch, roll, zm = it[5:8] if len(it) == 8 else (0.0, 0.0, 1.0)     # rim stones: tilted, flattened
        k = (int(math.floor(x / TILE_M)), int(math.floor(y / TILE_M)))
        by_tile.setdefault(k, []).append(unreal.Transform(unreal.Vector(x * 100, y * 100, z * 100), unreal.Rotator(roll, pitch, yaw), unreal.Vector(s, s, s * zm)))
    cull = CULL_KEY.get(m["key"], CULL[m["role"]])
    for (ix, iy), tfs in sorted(by_tile.items()):
        label = "%s%d_%d" % (PREFIX, ix, iy)
        c = unreal.ZELandscapeLib.add_instanced_mesh(label, sm, tfs, cull[0], cull[1], veg[name]["hulls"] > 0 and m["role"] != "fartree", SHADOW[m["role"]])
        if not c or c.get_instance_count() != len(tfs): fail("instances of %s in %s" % (name, label))
        total += len(tfs); comps += 1; tiles.add(label)
want = sum(len(m["items"]) for m in scatter["meshes"].values())
if total != want: fail("%d instances, want %d" % (total, want))
ELS.save_packages([world.get_outer()], False)
unreal.log_warning("EDTEST PASS forest %d instances, %d components in %d tiles (removed %d old actors) counts %s" % (total, comps, len(tiles), gone, scatter["counts"]))
