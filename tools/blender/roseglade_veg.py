# blender -b --factory-startup --python-exit-code 1 --python tools/blender/roseglade_veg.py -- <treegen dir> <out dir> <repo dir> [--only <key>]
# TreeGen packs (.treegen) -> one FBX per LOD (LOD0 also carries the collision as convex UCX_ meshes: TreeGen's capsules on trees and
# dead trees, one hull of LOD2 on rocks and lying wood), PNG textures, veg.json. Vertex colour = tint / TINT_SCALE; colour maps with
# alpha get edge bleed. Slots whose colour map has no cut-out (wood, moss, fungi) are marked opaque (bark master in UE).
# plants.json `recolor` (copper beech): the leaf colour map keeps its brightness pattern, mean colour = recolor (linear), leaf tint grey.
# Trees get a fourth level of two crossed cards (`card` in veg.json): Cycles renders LOD0 from the front and the side (base colour
# x tint only, alpha cut-out) into T_RG_<Name>_Card_D, flat normal and constant ORM maps.
# Conventions (see the stage-2 report): 1 unit = 1 cm, axes (x, -z, y); vertex colour = TreeGen tint (linear, as is);
# UV0 = TreeGen UV, UV1 = (wind.x, 1 - wind.y), UV2 = (wind.z, 1 - wind.w) because UE's importer flips V on every channel and the
# wind data must arrive unflipped; PNG rows reversed (TreeGen row 0 is V = 0), normal map green inverted (OpenGL -> DirectX).
import bpy, json, os, sys
import numpy as np
args = sys.argv[sys.argv.index("--") + 1:]
tg_dir, out, repo = args[:3]
only = args[args.index("--only") + 1] if "--only" in args else None
sys.path.insert(0, os.path.join(repo, "scripts", "roseglade")); sys.path.insert(0, os.path.join(repo, "tools", "blender"))
import tgread
import roseglade_veg_axes as A
os.makedirs(out, exist_ok=True)
plants = {p["key"]: p for p in json.load(open(os.path.join(repo, "assets", "roseglade", "plants.json")))["plants"]}
index = json.load(open(os.path.join(tg_dir, "index.json")))
MAPS = ("D", "N", "M")
CLIP = 0.43              # TreeGen's opacity clip (also the UE masters)
CUTOUT_SHARE = 0.005     # a colour map is cut-out when more of its pixels than this are below the clip
CARD_RES = 1024          # card atlas: front view left half, side view right half, each CARD_RES/2 x CARD_RES
CARD_SCREEN = 0.04       # UE screen size below which the cards replace LOD2
HULL_ROLES = ("rock", "wood", "rimstone")
TINT_SCALE = 2.5   # old oak tints reach 2.05; stored vertex colour = tint / TINT_SCALE (UE keeps FBX colour as 8 bit in 0..1); the material multiplies it back


def camel(key):
    return "".join(w.capitalize() for w in key.split("_"))


def clear():
    bpy.ops.object.select_all(action="SELECT"); bpy.ops.object.delete()
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.images, bpy.data.cameras):
        for b in list(coll): coll.remove(b)


def build_mesh(name, parts, slots):
    pos = np.concatenate([A.axes(p["pos"]) for p in parts]); nrm = np.concatenate([A.axes(p["nrm"]) / A.CM for p in parts])
    tint = np.concatenate([p["tint"] for p in parts]) / TINT_SCALE; uv = np.concatenate([p["uv"] for p in parts])
    wind = np.concatenate([p["wind"] for p in parts]).astype(np.float32) / 255.0
    base, faces, mats = 0, [], []
    for p in parts:
        faces.append(p["idx"] + base); mats.append(np.full(len(p["idx"]), slots.index(p["name"]), np.int32)); base += len(p["pos"])
    faces = np.concatenate(faces); mats = np.concatenate(mats)
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(pos)); me.vertices.foreach_set("co", pos.astype(np.float32).ravel())
    me.loops.add(len(faces) * 3); me.loops.foreach_set("vertex_index", faces.ravel())
    me.polygons.add(len(faces)); me.polygons.foreach_set("loop_start", np.arange(0, len(faces) * 3, 3, dtype=np.int32))
    me.polygons.foreach_set("loop_total", np.full(len(faces), 3, np.int32)) if hasattr(me.polygons[0], "loop_total") else None
    me.update(calc_edges=True); me.validate()
    vi = faces.ravel()
    for k, (u, v) in enumerate(((uv[:, 0], uv[:, 1]), (wind[:, 0], 1 - wind[:, 1]), (wind[:, 2], 1 - wind[:, 3]))):
        layer = me.uv_layers.new(name="UV%d" % k)
        layer.data.foreach_set("uv", np.stack([u[vi], v[vi]], axis=-1).astype(np.float32).ravel())
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
    col.data.foreach_set("color", np.concatenate([tint[vi], np.ones((len(vi), 1), np.float32)], axis=1).astype(np.float32).ravel())
    me.polygons.foreach_set("material_index", mats)
    me.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))
    me.normals_split_custom_set_from_vertices([tuple(n / (np.linalg.norm(n) or 1)) for n in nrm])
    for s in slots:
        me.materials.append(bpy.data.materials.get(s) or bpy.data.materials.new(s))
    return me


def capsule_object(name, c):
    v, f = A.capsule_mesh(c["start"], c["end"], c["radius"], seg=8, rings=2)   # 18 vertices, convex hull for UE (UCX_)
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(x) for x in v], [], f); me.update()
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o); return o


def export(objs, path):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, global_scale=1.0, apply_unit_scale=True, bake_space_transform=True,
                             object_types={"MESH"}, mesh_smooth_type="OFF", add_leaf_bones=False, colors_type="LINEAR",
                             prioritize_active_color=True, use_mesh_modifiers=True, path_mode="STRIP")


def srgb_to_lin(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def lin_to_srgb(c):
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(np.clip(c, 0, None), 1 / 2.4) - 0.055)


def recolor_map(rgba, colour):
    """Same brightness pattern, mean colour `colour` (linear) over the opaque texels."""
    a = rgba.astype(np.float64) / 255.0
    lin = srgb_to_lin(a[..., :3]); lum = lin @ np.array([0.2126, 0.7152, 0.0722])
    m = lum[a[..., 3] >= CLIP].mean()
    out = rgba.copy()
    out[..., :3] = np.clip(np.rint(lin_to_srgb(lum[..., None] / m * np.array(colour)) * 255), 0, 255).astype(np.uint8)
    return out


def cutout(rgba):
    return float((rgba[..., 3] < CLIP * 255).mean()) > CUTOUT_SHARE


def hull_object(name, src):
    """One convex hull of a mesh object's vertices (UE: UCX_)."""
    import bmesh
    bm = bmesh.new(); bm.from_mesh(src.data)
    r = bmesh.ops.convex_hull(bm, input=bm.verts)
    for g in r.get("geom_interior", []) + r.get("geom_unused", []):
        if isinstance(g, bmesh.types.BMVert) and g.is_valid: bm.verts.remove(g)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o); return o


def render_card(name, obj, maps, slots, tint_scale, tmp):
    """Front (left half) and side (right half) of `obj` in one orthographic Cycles render: emission = colour map x vertex colour x
    tint_scale, cut at CLIP. Returns (RGBA array, row 0 = bottom like TreeGen's maps, quad corners for the card mesh)."""
    sc = bpy.context.scene
    co = np.empty(len(obj.data.vertices) * 3); obj.data.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    w = 2 * max(np.abs(co[:, 0]).max(), np.abs(co[:, 1]).max()) * 1.02; z0, z1 = co[:, 2].min(), co[:, 2].max()
    res_y = CARD_RES if (z1 - z0) > 1.4 * w else CARD_RES // 2    # each half is CARD_RES/2 wide: square halves unless the tree is slender
    S = max(2 * w, (z1 - z0) * 1.02 * CARD_RES / res_y)               # ortho scale = the wider (x) extent of the render
    H = S * res_y / CARD_RES
    for s in slots:
        m = bpy.data.materials[s]; m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
        img = bpy.data.images.new("%s_%s_D" % (name, s), maps[s][0].shape[1], maps[s][0].shape[0], alpha=True)
        img.pixels.foreach_set((maps[s][0].astype(np.float32) / 255.0).ravel()); img.alpha_mode = "CHANNEL_PACKED"
        tx = nt.nodes.new("ShaderNodeTexImage"); tx.image = img; tx.interpolation = "Linear"
        uvn = nt.nodes.new("ShaderNodeUVMap"); uvn.uv_map = "UV0"; nt.links.new(uvn.outputs[0], tx.inputs[0])
        vc = nt.nodes.new("ShaderNodeVertexColor"); vc.layer_name = "Col"
        mul = nt.nodes.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"; mul.inputs[0].default_value = 1.0
        nt.links.new(tx.outputs["Color"], mul.inputs[6]); nt.links.new(vc.outputs["Color"], mul.inputs[7])
        em = nt.nodes.new("ShaderNodeEmission"); nt.links.new(mul.outputs[2], em.inputs["Color"]); em.inputs["Strength"].default_value = tint_scale
        gt = nt.nodes.new("ShaderNodeMath"); gt.operation = "GREATER_THAN"; gt.inputs[1].default_value = CLIP
        nt.links.new(tx.outputs["Alpha"], gt.inputs[0])
        tr = nt.nodes.new("ShaderNodeBsdfTransparent"); mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(gt.outputs[0], mix.inputs[0]); nt.links.new(tr.outputs[0], mix.inputs[1]); nt.links.new(em.outputs[0], mix.inputs[2])
        out = nt.nodes.new("ShaderNodeOutputMaterial"); nt.links.new(mix.outputs[0], out.inputs["Surface"])
    obj.location = (-S / 4, 0, 0)
    side = obj.copy(); bpy.context.collection.objects.link(side); side.rotation_euler = (0, 0, np.pi / 2); side.location = (S / 4, 0, 0)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); bpy.context.collection.objects.link(cam); sc.camera = cam
    cam.data.type = "ORTHO"; cam.data.ortho_scale = S; cam.data.clip_end = 1e6
    cam.location = (0, -1e5, z0 + H / 2); cam.rotation_euler = (np.pi / 2, 0, 0)
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 16; sc.cycles.use_denoising = False
    sc.cycles.max_bounces = 0; sc.cycles.transparent_max_bounces = 64; sc.cycles.filter_width = 0.8
    sc.render.film_transparent = True; sc.render.resolution_x = CARD_RES; sc.render.resolution_y = res_y; sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"
    sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGBA"; sc.render.image_settings.color_depth = "8"
    path = os.path.join(tmp, name + "_card.png"); sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(path); px = np.empty(CARD_RES * res_y * 4, np.float32); im.pixels.foreach_get(px)
    rgba = np.clip(np.rint(px.reshape(res_y, CARD_RES, 4) * 255), 0, 255).astype(np.uint8)
    bpy.data.images.remove(im); os.remove(path)
    obj.location = (0, 0, 0); bpy.data.objects.remove(side); bpy.data.objects.remove(cam)
    return rgba, (S, H, z0)


def card_mesh(name, S, H, z0, tint_scale):
    """Two crossed quads (front in the XZ plane, side in the YZ plane), each S/2 wide and H tall from z0, UVs on the atlas halves
    (TreeGen convention: V = 0 at the bottom). Normals point up, vertex colour 1/tint_scale (the render already holds the tint),
    wind zero."""
    h = S / 4
    v = [(-h, 0, z0), (h, 0, z0), (h, 0, z0 + H), (-h, 0, z0 + H), (0, h, z0), (0, -h, z0), (0, -h, z0 + H), (0, h, z0 + H)]
    uv = [(0, 0), (0.5, 0), (0.5, 1), (0, 1), (0.5, 0), (1, 0), (1, 1), (0.5, 1)]
    f = [(0, 1, 2), (0, 2, 3), (4, 5, 6), (4, 6, 7)]
    me = bpy.data.meshes.new(name); me.from_pydata(v, [], f); me.update()
    vi = np.array(f).ravel()
    for k, data in enumerate((np.array(uv, np.float32)[vi], np.tile([0.0, 1.0], (len(vi), 1)), np.tile([0.0, 1.0], (len(vi), 1)))):
        me.uv_layers.new(name="UV%d" % k).data.foreach_set("uv", np.asarray(data, np.float32).ravel())
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER"); col.data.foreach_set("color", np.tile([1 / tint_scale] * 3 + [1.0], len(vi)).astype(np.float32))
    me.polygons.foreach_set("use_smooth", np.ones(len(f), bool))
    me.normals_split_custom_set_from_vertices([(0.0, 0.0, 1.0)] * len(v))
    me.materials.append(bpy.data.materials.get("card") or bpy.data.materials.new("card"))
    return me


bpy.context.scene.unit_settings.scale_length = 0.01
entries = [e for e in index if only in (None, e["key"], "%s:%s" % (e["key"], e["seed"]))]
if only and not entries: raise SystemExit("no variant matches --only " + only)
veg = []
for e in entries:
    d = tgread.read(os.path.join(tg_dir, e["file"])); info = d["info"]; pl = plants[e["key"]]
    name = "SM_RG_%s_%s" % (camel(e["key"]), e["seed"])
    slots = [m["name"] for m in info["materials"]]
    maps = {s: list(d["materials"][s]) for s in slots}
    if "recolor" in pl and "leaf" in maps:
        maps["leaf"][0] = recolor_map(maps["leaf"][0], pl["recolor"])
        for parts in d["levels"]:
            for p in parts:
                if p["name"] == "leaf": p["tint"] = np.repeat(p["tint"].mean(1, keepdims=True), 3, 1)
    if "flower_tint" in pl:                              # TreeGen mixes some blossoms (climbing rose) with yellow: the petals get this colour
        for parts in d["levels"]:
            for p in parts:
                if p["name"] == "leaf": p["tint"] = A.recolour_flowers(p["tint"], pl["flower_tint"])
    opaque = [s for s in slots if not cutout(maps[s][0])]
    lods, hulls, card = [], 0, None
    for k in reversed(range(len(d["levels"]))):           # LOD2 first: the hull of rocks and wood comes from it
        parts = d["levels"][k]
        clear()
        o = bpy.data.objects.new(name, build_mesh(name, parts, slots)); bpy.context.collection.objects.link(o)
        objs = [o]
        if k == len(d["levels"]) - 1 and e["role"] in HULL_ROLES and not info["capsules"]:
            hull_v = np.empty(len(o.data.vertices) * 3); o.data.vertices.foreach_get("co", hull_v)
        if k == 0:
            if info["capsules"]:
                objs += [capsule_object("UCX_%s_%02d" % (name, i), c) for i, c in enumerate(info["capsules"])]
            elif e["role"] in HULL_ROLES:
                src = bpy.data.objects.new("hullsrc", bpy.data.meshes.new("hullsrc")); bpy.context.collection.objects.link(src)
                hv = hull_v.reshape(-1, 3); src.data.from_pydata([tuple(x) for x in hv], [], []); src.data.update()
                objs.append(hull_object("UCX_%s_00" % name, src)); bpy.data.objects.remove(src)
            hulls = len(objs) - 1
        fn = "%s_LOD%d.fbx" % (name, k); export(objs, os.path.join(out, fn)); lods.insert(0, fn)
        if k == 0 and e["role"] == "tree":
            for x in objs[1:]: bpy.data.objects.remove(x)
            atlas, (S, H, z0) = render_card(name, o, maps, slots, TINT_SCALE, out)
            clear()
            c = bpy.data.objects.new(name, card_mesh(name, S, H, z0, TINT_SCALE)); bpy.context.collection.objects.link(c)
            card = "%s_LOD%d.fbx" % (name, len(d["levels"])); export([c], os.path.join(out, card))
    mats = {}
    for s in slots:
        mats[s] = {}
        for ch, m in zip(MAPS, maps[s]):
            fn = "T_RG_%s_%s_%s_%s.png" % (camel(e["key"]), e["seed"], s.capitalize(), ch)
            open(os.path.join(out, fn), "wb").write(A.png_bytes(A.to_ue_image(m, MAPS.index(ch), do_bleed=(ch == "D" and s not in opaque))))
            mats[s][ch] = fn
    if card:
        base = "T_RG_%s_%s_Card_" % (camel(e["key"]), e["seed"])
        flat = np.zeros((64, 64, 4), np.uint8); flat[...] = (128, 128, 255, 255)
        orm = np.zeros((64, 64, 4), np.uint8); orm[...] = (255, 204, 0, 255)       # AO 1, roughness 0.8, metal 0
        open(os.path.join(out, base + "D.png"), "wb").write(A.png_bytes(A.to_ue_image(atlas, 0, do_bleed=True)))
        open(os.path.join(out, base + "N.png"), "wb").write(A.png_bytes(flat)); open(os.path.join(out, base + "M.png"), "wb").write(A.png_bytes(orm))
        mats["card"] = {ch: base + ch + ".png" for ch in MAPS}
    veg.append({"name": name, "key": e["key"], "seed": e["seed"], "role": e["role"], "habit": e.get("habit", "natural"), "lods": lods,
                "screen": [l["below"] for l in info["levels"]], "slots": slots, "opaque": opaque, "materials": mats,
                "card": card, "card_screen": CARD_SCREEN if card else None,
                "height_cm": info["height"] * A.CM, "tint": pl["tint"], "recolor": pl.get("recolor"), "flower_tint": pl.get("flower_tint"), "capsules": len(info["capsules"]), "hulls": hulls,
                "wind": info["wind"], "tint_scale": TINT_SCALE, "collision": "UCX convex hulls" if hulls else "none", "wind_uv_v_flipped": True, "normal_green_inverted": True, "texture_rows_reversed": True})
    print("VEG", name, "%.0f cm" % (info["height"] * A.CM), "tris", e["triangles"], "hulls", hulls, "opaque", opaque, "card", bool(card))
if True:   # merge into an existing veg.json when only one variant was exported
    path = os.path.join(out, "veg.json")
    if only and os.path.exists(path):
        old = [v for v in json.load(open(path)) if v["name"] not in {x["name"] for x in veg}]; veg = old + veg
    json.dump(veg, open(path, "w"), indent=1)
print("VEG OK", len(entries))
