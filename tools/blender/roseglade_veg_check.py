# blender -b --factory-startup --python-exit-code 1 --python tools/blender/roseglade_veg_check.py -- <treegen dir> <veg dir> <repo dir> <name>
# Re-imports LOD0..2 of one exported variant and compares colours, UV channels, normals, height and capsules with the TreeGen pack.
import bpy, json, os, sys
import numpy as np
tg_dir, vdir, repo, name = sys.argv[sys.argv.index("--") + 1:][:4]
sys.path.insert(0, os.path.join(repo, "scripts", "roseglade")); sys.path.insert(0, os.path.join(repo, "tools", "blender"))
import tgread
import roseglade_veg_axes as A
veg = next(v for v in json.load(open(os.path.join(vdir, "veg.json"))) if v["name"] == name)
idx = next(e for e in json.load(open(os.path.join(tg_dir, "index.json"))) if e["key"] == veg["key"] and e["seed"] == veg["seed"])
d = tgread.read(os.path.join(tg_dir, idx["file"]))
bpy.context.scene.unit_settings.scale_length = 0.01
for k, fn in enumerate(veg["lods"]):
    bpy.ops.object.select_all(action="SELECT"); bpy.ops.object.delete()
    bpy.ops.import_scene.fbx(filepath=os.path.join(vdir, fn), colors_type="LINEAR")
    objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    main = [o for o in objs if not o.name.startswith("UCX_")]; caps = [o for o in objs if o.name.startswith("UCX_")]
    assert len(main) == 1, [o.name for o in objs]
    assert len(caps) == (veg["hulls"] if k == 0 else 0), (len(caps), veg["hulls"])
    me = main[0].data
    assert [m.name.split(".")[0] for m in me.materials] == veg["slots"], [m.name for m in me.materials]
    parts = d["levels"][k]
    vi = np.concatenate([p["idx"] + off for p, off in zip(parts, np.cumsum([0] + [len(p["pos"]) for p in parts[:-1]]))]).ravel()
    pos = np.concatenate([A.axes(p["pos"]) for p in parts])
    def grey(p):                                       # the export's changes to the leaf tint (copper beech, blossom colour)
        t = p["tint"]
        if p["name"] == "leaf" and veg.get("recolor"): t = np.repeat(t.mean(1, keepdims=True), 3, 1)
        if p["name"] == "leaf" and veg.get("flower_tint"): t = A.recolour_flowers(t, veg["flower_tint"])
        return t
    tint = np.concatenate([grey(p) for p in parts])
    uv = np.concatenate([p["uv"] for p in parts]); wind = np.concatenate([p["wind"] for p in parts]) / 255.0
    n = len(vi); assert len(me.loops) == n and len(me.polygons) == n // 3, (len(me.loops), n)
    lv = np.empty(n, np.int32); me.loops.foreach_get("vertex_index", lv)
    co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    # imported mesh keeps loop order: positions must match (importer applies cm -> unit conversion; compare up to one global factor)
    M = np.array(main[0].matrix_world)
    got = (co @ M[:3, :3].T + M[:3, 3])[lv]; want = pos[vi]
    f = np.abs(want).max() / max(np.abs(got).max(), 1e-9)
    assert np.allclose(got * f, want, atol=1e-2 * max(1, f)), "positions differ"
    names = [l.name for l in me.uv_layers]; assert names == ["UV0", "UV1", "UV2"], names
    def uvs(i):
        a = np.empty(n * 2, np.float32); me.uv_layers[i].data.foreach_get("uv", a); return a.reshape(-1, 2)
    e0 = uv[vi]; assert np.allclose(uvs(0), e0, atol=1e-4), "UV0"
    assert np.allclose(uvs(1), np.stack([wind[vi, 0], 1 - wind[vi, 1]], 1), atol=1e-4), "UV1"
    assert np.allclose(uvs(2), np.stack([wind[vi, 2], 1 - wind[vi, 3]], 1), atol=1e-4), "UV2"
    ca = me.color_attributes[0]; c = np.empty(n * 4, np.float32); ca.data.foreach_get("color", c); c = c.reshape(-1, 4)
    assert c[:, :3].max() <= 1.0 and tint.max() <= veg["tint_scale"], "colour above 1"
    assert np.allclose(c[:, :3] * veg["tint_scale"], tint[vi], atol=2e-3), "vertex colour"
    nn = np.empty(n * 3, np.float32); me.corner_normals.foreach_get("vector", nn); nn = nn.reshape(-1, 3)
    wn = np.concatenate([A.axes(p["nrm"]) for p in parts])[vi]; wn /= np.linalg.norm(wn, axis=1, keepdims=True)
    gn = nn @ M[:3, :3].T
    cosn = (gn * wn).sum(1); assert np.percentile(cosn, 1) > 0.99, "normals differ (min cos %.3f)" % cosn.min()
    z = got[:, 2] * f
    h = z.max() - z.min()
    if k == 0: assert abs(z.max() / (idx["height"] * 100) - 1) < 0.01 or abs(h / (idx["height"] * 100) - 1) < 0.02, (z.max(), idx["height"] * 100)
    print("CHECK", fn, "ok", "tris", n // 3, "scale f=%.3f" % f, "colour max %.2f" % c[:, :3].max(), "zmax %.1f" % z.max())
print("VEGCHECK OK")
