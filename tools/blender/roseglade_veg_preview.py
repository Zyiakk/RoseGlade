# blender -b --factory-startup --python-exit-code 1 --python tools/blender/roseglade_veg_preview.py -- <veg dir> <out dir> [--only <key>]
# Side view (Cycles) of every variant's LOD0, re-imported from the FBX and textured with the exported PNGs (the real UE inputs),
# so UV orientation, normal-map convention and leaf placement can be judged by eye.
import bpy, json, math, os, sys
from mathutils import Vector
args = sys.argv[sys.argv.index("--") + 1:]
vdir, out = args[:2]; only = args[args.index("--only") + 1] if "--only" in args else None
zoom = float(args[args.index("--zoom") + 1]) if "--zoom" in args else 1.0       # close-up: divides the distance
look = float(args[args.index("--look") + 1]) if "--look" in args else 0.5      # height fraction the camera looks at
os.makedirs(out, exist_ok=True)
veg = json.load(open(os.path.join(vdir, "veg.json")))
for v in veg:
    if only and v["key"] != only: continue
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene; sc.unit_settings.scale_length = 0.01
    bpy.ops.import_scene.fbx(filepath=os.path.join(vdir, v["lods"][0]), colors_type="LINEAR")
    for o in [o for o in sc.objects if o.name.startswith("UCX_")]: bpy.data.objects.remove(o)
    obj = next(o for o in sc.objects if o.type == "MESH")
    def img(fn, cs):
        im = bpy.data.images.load(os.path.join(vdir, fn)); im.colorspace_settings.name = cs; im.alpha_mode = "STRAIGHT"; return im
    for slot in obj.material_slots:
        nm = slot.material.name.split(".")[0]; m = slot.material = bpy.data.materials.new(nm); m.use_nodes = True
        nt = m.node_tree; nt.nodes.clear(); N, L = nt.nodes.new, nt.links.new
        out_n = N("ShaderNodeOutputMaterial"); bsdf = N("ShaderNodeBsdfPrincipled")
        d = N("ShaderNodeTexImage"); d.image = img(v["materials"][nm]["D"], "sRGB")
        nrm = N("ShaderNodeTexImage"); nrm.image = img(v["materials"][nm]["N"], "Non-Color")
        orm = N("ShaderNodeTexImage"); orm.image = img(v["materials"][nm]["M"], "Non-Color")
        col = N("ShaderNodeVertexColor"); col.layer_name = "Col"
        mul = N("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"; mul.inputs[0].default_value = 1
        L(d.outputs["Color"], mul.inputs[6]); sc2 = N("ShaderNodeVectorMath"); sc2.operation = "SCALE"; sc2.inputs["Scale"].default_value = v["tint_scale"]; L(col.outputs["Color"], sc2.inputs[0]); L(sc2.outputs[0], mul.inputs[7]); L(mul.outputs[2], bsdf.inputs["Base Color"])
        sep = N("ShaderNodeSeparateColor"); comb = N("ShaderNodeCombineColor"); inv = N("ShaderNodeMath"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1
        L(nrm.outputs["Color"], sep.inputs[0]); L(sep.outputs[0], comb.inputs[0]); L(sep.outputs[1], inv.inputs[1]); L(inv.outputs[0], comb.inputs[1]); L(sep.outputs[2], comb.inputs[2])
        nm_n = N("ShaderNodeNormalMap"); L(comb.outputs[0], nm_n.inputs["Color"]); L(nm_n.outputs[0], bsdf.inputs["Normal"])
        osep = N("ShaderNodeSeparateColor"); L(orm.outputs["Color"], osep.inputs[0]); L(osep.outputs[1], bsdf.inputs["Roughness"])
        if nm == "bark":
            L(bsdf.outputs[0], out_n.inputs[0])
        else:
            gt = N("ShaderNodeMath"); gt.operation = "GREATER_THAN"; gt.inputs[1].default_value = 0.43
            L(d.outputs["Alpha"], gt.inputs[0]); tr = N("ShaderNodeBsdfTransparent"); mx = N("ShaderNodeMixShader")
            L(gt.outputs[0], mx.inputs[0]); L(tr.outputs[0], mx.inputs[1]); L(bsdf.outputs[0], mx.inputs[2]); L(mx.outputs[0], out_n.inputs[0])
    h = v["height_cm"]
    bpy.ops.object.light_add(type="SUN", rotation=(math.radians(55), 0, math.radians(35))); bpy.context.object.data.energy = 4
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes["Background"]; bg.inputs[0].default_value = (0.75, 0.82, 0.95, 1); bg.inputs[1].default_value = 1.0
    bpy.ops.mesh.primitive_plane_add(size=h * 6, location=(0, 0, -0.3)); g = bpy.context.object
    gm = bpy.data.materials.new("g"); gm.use_nodes = True; gm.node_tree.nodes["Principled BSDF"].inputs[0].default_value = (0.12, 0.2, 0.06, 1); g.data.materials.append(gm)
    cam = bpy.data.cameras.new("c"); cam.lens = 50; cam.sensor_width = 36; cam.clip_start = 1.0; cam.clip_end = 1.0e6
    co = bpy.data.objects.new("c", cam); sc.collection.objects.link(co); sc.camera = co
    dist = (h * 2.3 if v["role"] != "grass" else h * 3.0) / zoom
    co.location = (0, -dist, h * look); co.rotation_euler = (math.radians(90), 0, 0)
    sc.render.engine = "CYCLES"; sc.cycles.samples = 48; sc.cycles.device = "CPU"; sc.cycles.use_denoising = False
    sc.render.resolution_x = 900; sc.render.resolution_y = 1200; sc.render.film_transparent = False
    sc.view_settings.view_transform = "Standard"
    sc.render.filepath = os.path.join(out, "preview_%s_%s%s.png" % (v["key"], v["seed"], "" if zoom == 1.0 else "_close"))
    bpy.ops.render.render(write_still=True); print("PREVIEW", sc.render.filepath)
print("PREVIEW OK")
