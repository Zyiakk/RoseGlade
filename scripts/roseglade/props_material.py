# Editor script (edtest.sh): stage 6's props. Imports build/roseglade/props (roseglade_props.py) into /Game/Mod/RoseGlade/Props and the textures
# T_RG_paint_*, T_RG_flagstone_*, T_RG_water_N; builds M_RG_Surface (opaque, colour and normal map in metres, Roughness, UVScale) with the
# instances MI_RG_Paint and MI_RG_Stone, and M_RG_Water (translucent, lit per pixel, dark, two panning ripple normals, more see-through where it
# is shallow over the ground: depth fade). Collision: pavilion and bench keep their UCX boxes (simple as complex), the use copy of the bench
# collides per triangle (an earlier map build 43: the game's view line must hit the piece), the water none. The use copy gets the sockets of
# props.json (ActorPosition, ActorLookAt, TracingPoint; world cm, the seat actors stand at the origin), read back.
# Reruns in place: materials rebuilt (delete_all_material_expressions), instances emptied and set anew.
import unreal, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rg import MOD, MATS, TEX, ASSETS, W
AT = unreal.AssetToolsHelpers.get_asset_tools(); MEL = unreal.MaterialEditingLibrary; EAL = unreal.EditorAssetLibrary; ESML = unreal.EditorStaticMeshLibrary
P = unreal.MaterialProperty
PROPS = MOD + "/Props"; SRC = os.path.join(W, "props")
MESHES = ("SM_RG_Pavilion", "SM_RG_Bench", "SM_RG_UseBench", "SM_RG_PondWater", "SM_RG_Skirt")
SURFACES = {"MI_RG_Paint": ("paint", 0.72, 1.0), "MI_RG_Stone": ("flagstone", 0.9, 1.0 / 1.2),   # texture, roughness, tiles per metre
            "MI_RG_Ground": ("leaf_litter", 0.85, 1.0 / 3.0)}                                     # the skirt beyond the landscape: its leaf litter (landscape_material imports it)
WATER = {"colour": (0.012, 0.022, 0.018), "rough": 0.05, "opacity": (0.45, 0.93), "fade_cm": 45.0, "ripple_cm": (140.0, 90.0), "speed": (0.012, 0.009),
         "flatten": 0.55}
SLOT_MI = {"Paint": "MI_RG_Paint", "Stone": "MI_RG_Stone", "Water": "M_RG_Water", "Ground": "MI_RG_Ground"}


def fail(msg):
    unreal.log_error("EDTEST FAIL " + msg); raise SystemExit(1)


props = json.load(open(os.path.join(W, "props.json")))
tasks = []
for n in ("paint", "flagstone"):
    for k in "DN":
        tasks.append(("T_RG_%s_%s" % (n, k), os.path.join(ASSETS, "T_RG_%s_%s.png" % (n, k))))
tasks.append(("T_RG_water_N", os.path.join(ASSETS, "T_RG_water_N.png")))
its = []
for name, f in tasks:
    t = unreal.AssetImportTask(); t.set_editor_property("filename", f); t.set_editor_property("destination_path", TEX); t.set_editor_property("destination_name", name)
    t.set_editor_property("automated", True); t.set_editor_property("replace_existing", True); t.set_editor_property("save", False); its.append(t)
AT.import_asset_tasks(its)
for name, _ in tasks:
    x = unreal.load_asset(TEX + "/" + name)
    if not x: fail("texture %s" % name)
    if name.endswith("_N"):
        x.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP); x.set_editor_property("srgb", False)
    EAL.save_loaded_asset(x)


def fresh_material(name):
    p = MATS + "/" + name
    if EAL.does_asset_exist(p):
        m = unreal.load_asset(p); MEL.delete_all_material_expressions(m); return m
    return AT.create_asset(name, MATS, unreal.Material, unreal.MaterialFactoryNew())


def ex(m, cls, x, y, **kw):
    e = MEL.create_material_expression(m, cls, x, y)
    for k, v in kw.items(): e.set_editor_property(k, v)
    return e


def link(a, ao, b, bi):
    if not MEL.connect_material_expressions(a, ao, b, bi): fail("link %s -> %s.%s" % (a.get_name(), b.get_name(), bi))


def out(a, ao, prop):
    if not MEL.connect_material_property(a, ao, prop): fail("output %s" % prop)


# ---- M_RG_Surface
m = fresh_material("M_RG_Surface")
uv = ex(m, unreal.MaterialExpressionTextureCoordinate, -1200, 0)
sc = ex(m, unreal.MaterialExpressionScalarParameter, -1200, 120, parameter_name="UVScale", default_value=1.0)
uvs = ex(m, unreal.MaterialExpressionMultiply, -1000, 40); link(uv, "", uvs, "A"); link(sc, "", uvs, "B")
d = ex(m, unreal.MaterialExpressionTextureSampleParameter2D, -800, 0, parameter_name="D", texture=unreal.load_asset(TEX + "/T_RG_paint_D"))
n = ex(m, unreal.MaterialExpressionTextureSampleParameter2D, -800, 300, parameter_name="N", texture=unreal.load_asset(TEX + "/T_RG_paint_N"),
       sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
link(uvs, "", d, "UVs"); link(uvs, "", n, "UVs")
r = ex(m, unreal.MaterialExpressionScalarParameter, -800, 600, parameter_name="Roughness", default_value=0.8)
out(d, "RGB", P.MP_BASE_COLOR); out(n, "RGB", P.MP_NORMAL); out(r, "", P.MP_ROUGHNESS)
MEL.recompile_material(m); EAL.save_loaded_asset(m)
mis = {}
for name, (tex, rough, tiles) in SURFACES.items():
    p = MATS + "/" + name
    if EAL.does_asset_exist(p):
        mi = unreal.load_asset(p); MEL.clear_all_material_instance_parameters(mi)
    else:
        mi = AT.create_asset(name, MATS, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, m)
    MEL.set_material_instance_texture_parameter_value(mi, "D", unreal.load_asset(TEX + "/T_RG_%s_D" % tex))
    MEL.set_material_instance_texture_parameter_value(mi, "N", unreal.load_asset(TEX + "/T_RG_%s_N" % tex))
    MEL.set_material_instance_scalar_parameter_value(mi, "Roughness", rough); MEL.set_material_instance_scalar_parameter_value(mi, "UVScale", tiles)
    MEL.update_material_instance(mi); EAL.save_loaded_asset(mi)
    if abs(MEL.get_material_instance_scalar_parameter_value(mi, "Roughness") - rough) > 1e-4: fail("%s roughness" % name)
    mis[name] = mi

# ---- M_RG_Water
w = fresh_material("M_RG_Water")
w.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
w.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
w.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
wp = ex(w, unreal.MaterialExpressionWorldPosition, -1600, 0)
xy = ex(w, unreal.MaterialExpressionComponentMask, -1400, 0, r=True, g=True, b=False, a=False); link(wp, "", xy, "")
normals = []
for i, (size, speed) in enumerate(zip(WATER["ripple_cm"], WATER["speed"])):
    dv = ex(w, unreal.MaterialExpressionDivide, -1200, i * 250); link(xy, "", dv, "A")
    k = ex(w, unreal.MaterialExpressionConstant, -1350, 120 + i * 250, r=size); link(k, "", dv, "B")
    pn = ex(w, unreal.MaterialExpressionPanner, -1000, i * 250, speed_x=speed * (1 if i == 0 else -0.7), speed_y=speed * (0.6 if i == 0 else 1.0)); link(dv, "", pn, "Coordinate")
    s = ex(w, unreal.MaterialExpressionTextureSample, -800, i * 250, texture=unreal.load_asset(TEX + "/T_RG_water_N"), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    link(pn, "", s, "UVs"); normals.append(s)
ad = ex(w, unreal.MaterialExpressionAdd, -600, 100); link(normals[0], "RGB", ad, "A"); link(normals[1], "RGB", ad, "B")
up = ex(w, unreal.MaterialExpressionConstant3Vector, -600, 250, constant=unreal.LinearColor(0, 0, 1, 1))
fl = ex(w, unreal.MaterialExpressionLinearInterpolate, -400, 150); link(ad, "", fl, "A"); link(up, "", fl, "B")
fk = ex(w, unreal.MaterialExpressionConstant, -600, 350, r=WATER["flatten"]); link(fk, "", fl, "Alpha")
nn = ex(w, unreal.MaterialExpressionNormalize, -250, 150); link(fl, "", nn, "VectorInput")
col = ex(w, unreal.MaterialExpressionConstant3Vector, -400, -150, constant=unreal.LinearColor(*WATER["colour"], 1.0))
rough = ex(w, unreal.MaterialExpressionConstant, -400, 450, r=WATER["rough"])
df = ex(w, unreal.MaterialExpressionDepthFade, -600, 600)
fd = ex(w, unreal.MaterialExpressionConstant, -800, 650, r=WATER["fade_cm"]); link(fd, "", df, "FadeDistance")
op = ex(w, unreal.MaterialExpressionLinearInterpolate, -300, 600)
o0 = ex(w, unreal.MaterialExpressionConstant, -500, 750, r=WATER["opacity"][0]); o1 = ex(w, unreal.MaterialExpressionConstant, -500, 820, r=WATER["opacity"][1])
link(o0, "", op, "A"); link(o1, "", op, "B"); link(df, "", op, "Alpha")
out(col, "", P.MP_BASE_COLOR); out(nn, "", P.MP_NORMAL); out(rough, "", P.MP_ROUGHNESS); out(op, "", P.MP_OPACITY)
spec = ex(w, unreal.MaterialExpressionConstant, -400, 520, r=0.5); out(spec, "", P.MP_SPECULAR)
MEL.recompile_material(w); EAL.save_loaded_asset(w)
mis["M_RG_Water"] = w

# ---- M_RG_UseOutline: the use copies of the bench (only custom depth, for the game's focus outline). An opaque copy still writes the depth
# prepass (bRenderInDepthPass is not settable at runtime); lying 1.2 cm outside the bench it hid the real bench, which then showed black
# (play test 2026-12-26, when aiming at it). A translucent material never enters the depth prepass (DepthRendering.cpp) and with
# AllowTranslucentCustomDepthWrites still writes custom depth (opacity 1 >= clip value); RenderInMainPass false keeps it out of the translucency.
uo = fresh_material("M_RG_UseOutline")
uo.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
uo.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
uo.set_editor_property("allow_translucent_custom_depth_writes", True)
uk = ex(uo, unreal.MaterialExpressionConstant, -400, 0, r=0.0); out(uk, "", P.MP_EMISSIVE_COLOR)
u1 = ex(uo, unreal.MaterialExpressionConstant, -400, 120, r=1.0); out(u1, "", P.MP_OPACITY)
MEL.recompile_material(uo); EAL.save_loaded_asset(uo)
if not uo.get_editor_property("allow_translucent_custom_depth_writes") or uo.get_editor_property("blend_mode") != unreal.BlendMode.BLEND_TRANSLUCENT:
    fail("M_RG_UseOutline settings")
mis["M_RG_UseOutline"] = uo

# ---- meshes
USE = ["SM_RG_" + st["mesh"] for st in props["seats"]]            # one use copy per seat (ItemComp_Sofa reads fixed socket names), each from SM_RG_UseBench.fbx
its = []
for name in MESHES + tuple(USE):
    srcf = "SM_RG_UseBench" if name in USE else name
    t = unreal.AssetImportTask(); t.set_editor_property("filename", os.path.join(SRC, srcf + ".fbx")); t.set_editor_property("destination_path", PROPS)
    t.set_editor_property("destination_name", name); t.set_editor_property("automated", True); t.set_editor_property("replace_existing", True); t.set_editor_property("save", False)
    o = unreal.FbxImportUI(); o.set_editor_property("import_materials", False); o.set_editor_property("import_textures", False); o.set_editor_property("import_as_skeletal", False)
    dd = o.static_mesh_import_data
    dd.set_editor_property("combine_meshes", True); dd.set_editor_property("auto_generate_collision", False); dd.set_editor_property("one_convex_hull_per_ucx", True)
    dd.set_editor_property("generate_lightmap_u_vs", False)
    t.set_editor_property("options", o); its.append(t)
AT.import_asset_tasks(its)
want_ucx = {"SM_RG_Pavilion": json.load(open(os.path.join(SRC, "props_fbx.json")))["SM_RG_Pavilion"]["ucx"],
            "SM_RG_Bench": 1, "SM_RG_UseBench": 0, "SM_RG_PondWater": 0, "SM_RG_Skirt": 0}
for name in MESHES + tuple(USE):
    mesh = unreal.load_asset(PROPS + "/" + name)
    if not mesh: fail("mesh %s" % name)
    for i, sm in enumerate(mesh.static_materials):
        slot = str(sm.material_slot_name)
        if slot not in SLOT_MI: fail("%s: slot %s" % (name, slot))
        mesh.set_material(i, mis["M_RG_UseOutline"] if (name == "SM_RG_UseBench" or name in USE) else mis[SLOT_MI[slot]])
    if (name == "SM_RG_UseBench" or name in USE) and any(sm.material_interface != mis["M_RG_UseOutline"] for sm in mesh.static_materials):
        fail("%s: not M_RG_UseOutline" % name)
    bs = mesh.get_editor_property("body_setup")
    hulls = ESML.get_convex_collision_count(mesh)
    if name == "SM_RG_UseBench" or name in USE:
        ESML.remove_collisions(mesh); bs = mesh.get_editor_property("body_setup")
        bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    elif name in ("SM_RG_PondWater", "SM_RG_Skirt"):
        ESML.remove_collisions(mesh); bs = mesh.get_editor_property("body_setup")
        bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
    else:
        if hulls != want_ucx[name]: fail("%s: %d hulls, want %d" % (name, hulls, want_ucx[name]))
        bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
    mesh.set_editor_property("body_setup", bs)
    EAL.save_loaded_asset(mesh)
    unreal.log_warning("EDTEST prop %s: %d verts, hulls %d" % (name, ESML.get_number_verts(mesh, 0), ESML.get_convex_collision_count(mesh)))

# ---- the sockets of each seat's use copy (a reimport keeps sockets; Python may not read their list: set an existing one, add a missing one)
for st in props["seats"]:
    p = PROPS + "/SM_RG_" + st["mesh"]
    um = unreal.load_asset(p)
    if not um: fail("use mesh %s" % p)
    for sn, loc in st["sockets_cm"].items():
        so = um.find_socket(sn)
        if not so:
            so = unreal.StaticMeshSocket(um); so.set_editor_property("socket_name", sn); um.add_socket(so)
        so.set_editor_property("relative_location", unreal.Vector(*loc))
    for sn, loc in st["sockets_cm"].items():
        f = um.find_socket(sn); got = f.get_editor_property("relative_location") if f else None
        if not got or max(abs(got.x - loc[0]), abs(got.y - loc[1]), abs(got.z - loc[2])) > 0.01: fail("%s socket %s reads %s, want %s" % (p, sn, got, loc))
    EAL.save_loaded_asset(um)
    unreal.log_warning("EDTEST seat %s: %s" % (st["name"], st["sockets_cm"]))
unreal.log_warning("EDTEST PASS props meshes=%d seats=%d" % (len(MESHES) + len(USE), len(props["seats"])))
