# blender -b --factory-startup --python-exit-code 1 --python tools/blender/roseglade_props.py -- <props.json> <out dir> <repo dir>
# Stage 6: the pavilion, its bench, the bench's use copy and the pond's water as FBX (1 unit = 1 cm):
#   SM_RG_Pavilion   local (origin mid floor), slots Paint, Stone, UCX boxes (pavilion.collision_boxes)
#   SM_RG_Bench      local, slot Paint, one UCX box (pavilion.bench_box: the seat's front stays free)
#   SM_RG_UseBench   the bench inflated by pavilion.USE_INFLATE in world cm (the game's seat actors stand at the origin), slot Paint, no UCX
#   SM_RG_PondWater  an ellipse over the pond hollow, origin at its centre on the water's level, slot Water, UVs in metres
#   SM_RG_Skirt      far.py's ground round the landscape, world coordinates, slot Ground, UVs in metres
# Geometry comes from scripts/roseglade/pavilion.py in UE axes; Blender's y is UE's -y (as the vegetation export), so y is negated and the
# winding reversed to keep the faces pointing out.
import bpy, json, math, os, sys
import numpy as np
props_file, out, repo = sys.argv[sys.argv.index("--") + 1:][:3]
sys.path.insert(0, os.path.join(repo, "scripts", "roseglade"))
import pavilion as P
import far as FAR
import terrain as TR
os.makedirs(out, exist_ok=True)
pr = json.load(open(props_file))
CM = 100.0


def clear():
    bpy.ops.object.select_all(action="SELECT"); bpy.ops.object.delete()
    for coll in (bpy.data.meshes, bpy.data.materials):
        for b in list(coll): coll.remove(b)


def to_blender(V): return np.stack([V[:, 0], -V[:, 1], V[:, 2]], 1) * CM


def make(name, V, T, U, mats, slots):
    me = bpy.data.meshes.new(name)
    vb = to_blender(V); tri = T[:, ::-1]
    me.vertices.add(len(vb)); me.vertices.foreach_set("co", vb.astype(np.float32).ravel())
    me.loops.add(len(tri) * 3); me.loops.foreach_set("vertex_index", tri.ravel().astype(np.int32))
    me.polygons.add(len(tri)); me.polygons.foreach_set("loop_start", np.arange(0, len(tri) * 3, 3, dtype=np.int32))
    me.update(calc_edges=True); me.validate()
    uv = me.uv_layers.new(name="UV0"); uv.data.foreach_set("uv", U[tri.ravel()].astype(np.float32).ravel())
    for s in slots: me.materials.append(bpy.data.materials.get(s) or bpy.data.materials.new(s))
    me.polygons.foreach_set("material_index", np.array([slots.index(m) for m in mats], np.int32))
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o); return o


def box_obj(name, c, h):
    c = np.array(c, float); h = np.array(h, float)
    V = np.array([[c[0] + sx * h[0], c[1] + sy * h[1], c[2] + sz * h[2]] for sz in (-1, 1) for sy in (-1, 1) for sx in (-1, 1)])
    vb = to_blender(V)
    F = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in vb], [], F); me.update()
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o); return o


def export(objs, path):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, global_scale=1.0, apply_unit_scale=True, bake_space_transform=True,
                             object_types={"MESH"}, mesh_smooth_type="FACE", add_leaf_bones=False, path_mode="STRIP")


bpy.context.scene.unit_settings.scale_length = 0.01
report = {}
# pavilion
clear()
V, T, U, M = P.mesh(P.parts())
slots = ["Paint", "Stone"]; mats = ["Paint" if m == "paint" else "Stone" for m in M]
o = make("SM_RG_Pavilion", V, T, U, mats, slots)
ucx = [box_obj("UCX_SM_RG_Pavilion_%02d" % i, c, h) for i, (c, h) in enumerate(P.collision_boxes())]
export([o] + ucx, os.path.join(out, "SM_RG_Pavilion.fbx")); report["SM_RG_Pavilion"] = {"tris": int(len(T)), "ucx": len(ucx)}
# bench
clear()
V, T, U, M = P.mesh(P.bench_parts())
o = make("SM_RG_Bench", V, T, U, ["Paint"] * len(T), ["Paint"])
c, h = P.bench_box()
export([o, box_obj("UCX_SM_RG_Bench_00", c, h)], os.path.join(out, "SM_RG_Bench.fbx")); report["SM_RG_Bench"] = {"tris": int(len(T)), "ucx": 1}
# the bench's use copy, world coordinates
clear()
V, T, U, M = P.mesh(P.bench_parts(P.USE_INFLATE))
V = V + np.array(pr["pavilion"]["loc"])
o = make("SM_RG_UseBench", V, T, U, ["Paint"] * len(T), ["Paint"])
export([o], os.path.join(out, "SM_RG_UseBench.fbx")); report["SM_RG_UseBench"] = {"tris": int(len(T)), "ucx": 0}
# pond water: a flat ellipse, fan of triangles
clear()
w = pr["water"]; ax, ay = w["half"]; n = w["seg"]
ring = np.array([[ax * math.cos(2 * math.pi * k / n), ay * math.sin(2 * math.pi * k / n), 0.0] for k in range(n)])
V = np.vstack([[0.0, 0.0, 0.0], ring]); T = np.array([[0, 1 + k, 1 + (k + 1) % n] for k in range(n)])   # normal up (the same convention as pavilion.mesh)
U = V[:, :2] + np.array([ax, ay])
o = make("SM_RG_PondWater", V, T, U, ["Water"] * len(T), ["Water"])
export([o], os.path.join(out, "SM_RG_PondWater.fbx")); report["SM_RG_PondWater"] = {"tris": int(len(T)), "ucx": 0}
# the skirt round the landscape (world coordinates)
clear()
V, T, U = FAR.mesh(FAR.quantised(TR.build()))
o = make("SM_RG_Skirt", V, T, U, ["Ground"] * len(T), ["Ground"])
export([o], os.path.join(out, "SM_RG_Skirt.fbx")); report["SM_RG_Skirt"] = {"tris": int(len(T)), "ucx": 0}
json.dump(report, open(os.path.join(out, "props_fbx.json"), "w"), indent=1)
print("PROPS FBX OK", report)
