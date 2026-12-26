# Editor script (edtest.sh): the TreeGen plants of build/roseglade/veg (tools/blender/roseglade_veg.py, veg.json) into the kit.
# Textures -> /Game/Mod/RoseGlade/Veg/Tex, meshes SM_RG_<Key>_<Seed> -> /Game/Mod/RoseGlade/Veg (LOD0 from its FBX with the UCX hulls,
# LOD1/2 imported from their own FBX, screen sizes from veg.json `screen`; trees get the crossed cards as LOD3 (`card`, `card_screen`);
# grasses keep LOD0 only), masters M_RG_Bark (opaque) and M_RG_Leaf (masked, two sided foliage) with TreeGen's wind (veg_wind.HLSL) and
# instances MI_RG_<Key>_<Seed>_<Slot> in /Game/Mod/RoseGlade/Materials. Slots listed in veg.json `opaque` (bark, cut wood, logs, moss,
# fungi, rocks) use M_RG_Bark, the rest and the cards M_RG_Leaf. Collision: veg.json `hulls` convex hulls (UCX) or none.
# Base colour = map x vertex colour x tint_scale (TreeGen's tint, stored scaled down) x instance tint (plants.json's range over
# PerInstanceRandom; bark of trees and shrubs a quarter of it). TreeGen's rigid assets (rocks, lying wood, moss, fungi) do not sway (Strength 0). Reruns in place: masters rebuilt (delete_all_material_expressions), instances emptied of all overrides and set anew every time, values read back.
import unreal, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rg import MOD, MATS, W
import veg_wind
AT = unreal.AssetToolsHelpers.get_asset_tools(); MEL = unreal.MaterialEditingLibrary; EAL = unreal.EditorAssetLibrary; ESML = unreal.EditorStaticMeshLibrary
P = unreal.MaterialProperty
VEG_DIR = os.path.join(W, "veg"); VEG = MOD + "/Veg"; VEG_TEX = VEG + "/Tex"
CLIP = 0.43                # TreeGen's opacity mask clip (TreeGenMaterial.cpp, TreeGenCoverage)
MAX_WPO_CM = 65.0          # TreeGen's MaxWorldPositionOffsetDisplacement (UE 5 only): in 4.27 the meshes' bounds grow by it instead, so swaying tips are not culled
BARK_TINT_SHARE = 0.25     # bark varies less than foliage: a quarter of the leaf's tint spread, centred on 1
LEAF_MIN_ROUGHNESS = 0.6   # TreeGen's leaf roughness (beech 0.38) mirrors the sky on the dark leaves: beech crowns read pale blue-grey (stage-2 look pass)
LEAF_SSS = (0.5, 0.5, 0.35)   # light through the leaf: half the leaf's colour, a little yellower, so back-lit leaves do not wash out
SPECULAR = {"leaf": 0.35, "bark": 0.3}   # below UE's 0.5: rough bark and waxy-matt leaves mirror the bright sky less (stage-2 look pass)


def fail(msg):
    unreal.log_error("EDTEST FAIL " + msg); raise SystemExit(1)


veg = json.load(open(os.path.join(VEG_DIR, "veg.json")))
PLANTS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "assets", "roseglade", "plants.json")))["plants"]
want_n = sum(len(p["seeds"]) for p in PLANTS)
if len(veg) != want_n: fail("veg.json has %d variants, plants.json %d" % (len(veg), want_n))
scales = {v["tint_scale"] for v in veg}
if len(scales) != 1: fail("tint_scale differs: %s" % scales)
TINT_SCALE = scales.pop()
for v in veg:
    w = v["wind"]
    if w["flutter"] != veg_wind.FLUTTER: fail("%s wind %s: veg_wind.FLUTTER is %s" % (v["name"], w, veg_wind.FLUTTER))
    if not v.get("wind_uv_v_flipped") or not v.get("normal_green_inverted"): fail("%s: export flags %s" % (v["name"], v))

# ---- textures: D colour (+ alpha on leaves), N normal map (green already DirectX), M = ORM linear
tasks, texs = [], []
for v in veg:
    for mat in v["materials"].values():
        for kind_, f in mat.items():   # (includes the card maps)
            n = os.path.splitext(f)[0]; texs.append((n, kind_))
            t = unreal.AssetImportTask(); t.set_editor_property("filename", os.path.join(VEG_DIR, f)); t.set_editor_property("destination_path", VEG_TEX)
            t.set_editor_property("destination_name", n); t.set_editor_property("automated", True); t.set_editor_property("replace_existing", True); t.set_editor_property("save", False); tasks.append(t)
AT.import_asset_tasks(tasks)
for n, k in texs:
    x = unreal.load_asset(VEG_TEX + "/" + n)
    if not x: fail("texture %s not imported" % n)
    if k == "N":
        x.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP); x.set_editor_property("srgb", False)
    elif k == "M":
        x.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS); x.set_editor_property("srgb", False)
    if "_Leaf_" in n and any(n.startswith("T_RG_" + v["name"][6:] + "_") for v in veg if v["role"] in ("grass", "flower")):
        x.set_editor_property("never_stream", True)      # thin blades: a streamed low mip turns the tufts into blobs (an earlier map)
    EAL.save_loaded_asset(x)


class G:
    """Graph helper (an earlier map): connect calls only return False on a wrong pin name, so each one is asserted."""
    def __init__(self, m): self.m = m; self.y = 0
    def node(self, cls, **props):
        self.y += 140; e = MEL.create_material_expression(self.m, cls, -900, self.y)
        for k, v in props.items(): e.set_editor_property(k, v)
        return e
    def link(self, a, out, b, pin): assert MEL.connect_material_expressions(a, out, b, pin), (b.get_name(), pin)
    def out(self, a, out, prop): assert MEL.connect_material_property(a, out, prop), prop
    def const(self, v): return self.node(unreal.MaterialExpressionConstant, r=v)
    def scalar(self, name, v): return self.node(unreal.MaterialExpressionScalarParameter, parameter_name=name, default_value=v)
    def vector(self, name, c): return self.node(unreal.MaterialExpressionVectorParameter, parameter_name=name, default_value=unreal.LinearColor(c[0], c[1], c[2], 1.0))
    def tex(self, name, texture, st):
        return self.node(unreal.MaterialExpressionTextureSampleParameter2D, parameter_name=name, texture=texture, sampler_type=st)
    def mul(self, a, ao, b, bo):
        e = self.node(unreal.MaterialExpressionMultiply); self.link(a, ao, e, "A"); self.link(b, bo, e, "B"); return e
    def custom(self, code, output, inputs):
        """inputs: name -> (node, its output pin), in this order."""
        c = self.node(unreal.MaterialExpressionCustom, code=code, output_type=output)
        pins = []
        for name in inputs:
            i = unreal.CustomInput(); i.set_editor_property("input_name", name); pins.append(i)
        c.set_editor_property("inputs", pins)
        for name, (e, out) in inputs.items(): self.link(e, out, c, name)
        return c


def fresh(path, name, cls, factory):
    p = path + "/" + name
    if EAL.does_asset_exist(p):
        a = unreal.load_asset(p)
        if cls is unreal.Material: MEL.delete_all_material_expressions(a)   # in place: deleting a material a mesh uses crashes the commandlet
        return a
    return AT.create_asset(name, path, cls, factory)


def wind(g):
    """TreeGen's wind as World Position Offset: one HLSL for bark and leaf, so a crown stays on its trunk."""
    wp = g.node(unreal.MaterialExpressionWorldPosition)
    wp.set_editor_property("world_position_shader_offset", unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    op = g.node(unreal.MaterialExpressionObjectPositionWS)          # the instance's position in a vertex shader of instanced meshes
    local = g.node(unreal.MaterialExpressionSubtract); g.link(wp, "", local, "A"); g.link(op, "", local, "B")
    lz = g.node(unreal.MaterialExpressionComponentMask, r=False, g=False, b=True, a=False); g.link(local, "", lz, "")
    oxy = g.node(unreal.MaterialExpressionComponentMask, r=True, g=True, b=False, a=False); g.link(op, "", oxy, "")
    uv1 = g.node(unreal.MaterialExpressionTextureCoordinate, coordinate_index=1); uv2 = g.node(unreal.MaterialExpressionTextureCoordinate, coordinate_index=2)
    data = g.node(unreal.MaterialExpressionAppendVector); g.link(uv1, "", data, "A"); g.link(uv2, "", data, "B")
    src = {"Pos": (wp, ""), "Nrm": (g.node(unreal.MaterialExpressionVertexNormalWS), ""), "LocalZ": (lz, ""), "Data": (data, ""), "Origin": (oxy, ""),
           "Strength": (g.scalar("Strength", 0.78), ""), "Speed": (g.scalar("Speed", 1.0), ""), "FlutterHz": (g.scalar("FlutterHz", 3.0), ""),
           "Height": (g.scalar("Height", 1000.0), "")}
    c = g.custom(veg_wind.HLSL, unreal.CustomMaterialOutputType.CMOT_FLOAT3, {n: src[n] for n in veg_wind.INPUTS})
    assert unreal.ZELandscapeLib.connect_world_position_offset(c)   # that pin is hidden from Python's enum


def master(name, leaf):
    m = fresh(MATS, name, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("used_with_instanced_static_meshes", True)   # without it the game draws the default material on every instance
    m.set_editor_property("used_with_static_lighting", False)
    m.set_editor_property("two_sided", True)                          # as TreeGen: cards, and open ends of the branch tubes
    if leaf:
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED); m.set_editor_property("opacity_mask_clip_value", CLIP)
        m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE); m.set_editor_property("dithered_lod_transition", True)
    else:
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE); m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    first = next(v for v in veg if ("leaf" if leaf else "bark") in v["materials"])["materials"]["leaf" if leaf else "bark"]
    deftex = lambda k: unreal.load_asset(VEG_TEX + "/" + os.path.splitext(first[k])[0])
    g = G(m)
    d = g.tex("D", deftex("D"), unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    n = g.tex("N", deftex("N"), unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    orm = g.tex("M", deftex("M"), unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    vc = g.mul(g.node(unreal.MaterialExpressionVertexColor), "", g.const(TINT_SCALE), "")   # the export halved TreeGen's tint
    colour = g.mul(d, "RGB", vc, "")
    lo, hi = g.vector("TintLow", (1, 1, 1)), g.vector("TintHigh", (1, 1, 1))     # per instance, PerInstanceRandom (0 on a plain mesh actor)
    t = g.node(unreal.MaterialExpressionLinearInterpolate); g.link(lo, "", t, "A"); g.link(hi, "", t, "B")
    g.link(g.node(unreal.MaterialExpressionPerInstanceRandom), "", t, "Alpha")
    colour = g.mul(colour, "", t, "")
    if leaf:
        sss = g.node(unreal.MaterialExpressionConstant3Vector, constant=unreal.LinearColor(LEAF_SSS[0], LEAF_SSS[1], LEAF_SSS[2], 1.0))
        g.out(g.mul(colour, "", sss, ""), "", P.MP_SUBSURFACE_COLOR)  # TreeGen: the tinted colour through the leaf; here darker (LEAF_SSS)
        g.out(d, "A", P.MP_OPACITY_MASK)
        rough = g.node(unreal.MaterialExpressionMax); g.link(orm, "G", rough, "A"); g.link(g.const(LEAF_MIN_ROUGHNESS), "", rough, "B")
    else:
        rough = orm
    g.out(colour, "", P.MP_BASE_COLOR)
    g.out(g.const(SPECULAR["leaf" if leaf else "bark"]), "", P.MP_SPECULAR)
    g.out(n, "RGB", P.MP_NORMAL)
    g.out(orm, "R", P.MP_AMBIENT_OCCLUSION); g.out(rough, "" if leaf else "G", P.MP_ROUGHNESS); g.out(orm, "B", P.MP_METALLIC)
    wind(g)
    MEL.recompile_material(m); EAL.save_loaded_asset(m)
    return m


masters = {"bark": master("M_RG_Bark", False), "leaf": master("M_RG_Leaf", True)}
stats = [(k, MEL.get_statistics(v).num_pixel_shader_instructions, MEL.get_statistics(v).num_vertex_shader_instructions) for k, v in sorted(masters.items())]
unreal.log_warning("EDTEST veg masters: %s" % stats)


def kind(v, slot):
    return "bark" if slot in v["opaque"] else "leaf"


def still(v):
    """TreeGen's rigid assets (rocks, lying wood, moss, fungi): no wind, as TreeGen's Unity importer (strength 0)."""
    return bool(v["wind"]["rigid"])


def tint_range(v, slot):
    """plants.json's range; bark of trees and shrubs: a quarter of its spread around 1."""
    lo, hi = v["tint"]
    if kind(v, slot) == "leaf" or v["role"] not in ("tree", "shrub", "rose"): return lo, hi
    h = [(b - a) * BARK_TINT_SHARE / 2 for a, b in zip(lo, hi)]
    return [1 - x for x in h], [1 + x for x in h]


def instance(v, slot):
    name = "MI_RG_%s_%s" % (v["name"][len("SM_RG_"):], slot.capitalize())
    p = MATS + "/" + name
    # parameters set on an old instance of a rebuilt master pile up (an earlier map): start from no overrides. Deleting the instance a
    # mesh still uses crashes the commandlet (ObjectTools::GatherObjectReferencersForDeletion), so it is emptied, not deleted.
    if EAL.does_asset_exist(p):
        mi = unreal.load_asset(p); MEL.clear_all_material_instance_parameters(mi)
    else:
        mi = AT.create_asset(name, MATS, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, masters[kind(v, slot)])
    want_tex = {k: unreal.load_asset(VEG_TEX + "/" + os.path.splitext(f)[0]) for k, f in v["materials"][slot].items()}
    for k, t in want_tex.items(): MEL.set_material_instance_texture_parameter_value(mi, k, t)
    w = v["wind"]
    want_s = {"Strength": 0.0 if still(v) or slot == "card" else float(w["strength"]), "Speed": float(w["speed"]), "FlutterHz": float(w["flutterHz"]), "Height": float(v["height_cm"])}
    for k, x in want_s.items(): MEL.set_material_instance_scalar_parameter_value(mi, k, x)
    lo, hi = tint_range(v, slot)
    MEL.set_material_instance_vector_parameter_value(mi, "TintLow", unreal.LinearColor(lo[0], lo[1], lo[2], 1.0))
    MEL.set_material_instance_vector_parameter_value(mi, "TintHigh", unreal.LinearColor(hi[0], hi[1], hi[2], 1.0))
    MEL.update_material_instance(mi); EAL.save_loaded_asset(mi)
    for k, t in want_tex.items():
        if MEL.get_material_instance_texture_parameter_value(mi, k) != t: fail("%s %s reads back %s" % (name, k, MEL.get_material_instance_texture_parameter_value(mi, k)))
    for k, x in want_s.items():
        if abs(MEL.get_material_instance_scalar_parameter_value(mi, k) - x) > 1e-3: fail("%s %s reads back %s, want %s" % (name, k, MEL.get_material_instance_scalar_parameter_value(mi, k), x))
    if abs(MEL.get_material_instance_vector_parameter_value(mi, "TintHigh").g - hi[1]) > 1e-3: fail("%s TintHigh" % name)
    return mi


# ---- meshes: LOD0 with the UCX hulls, normals and vertex colours as written, no lightmap UVs (they would overwrite the wind in UV1)
def import_task(v):
    t = unreal.AssetImportTask(); t.set_editor_property("filename", os.path.join(VEG_DIR, v["lods"][0])); t.set_editor_property("destination_path", VEG)
    t.set_editor_property("destination_name", v["name"]); t.set_editor_property("automated", True); t.set_editor_property("replace_existing", True); t.set_editor_property("save", False)
    o = unreal.FbxImportUI(); o.set_editor_property("import_materials", False); o.set_editor_property("import_textures", False); o.set_editor_property("import_as_skeletal", False)
    d = o.static_mesh_import_data
    d.set_editor_property("combine_meshes", True); d.set_editor_property("auto_generate_collision", False); d.set_editor_property("one_convex_hull_per_ucx", True)
    d.set_editor_property("generate_lightmap_u_vs", False); d.set_editor_property("import_mesh_lo_ds", False)
    d.set_editor_property("vertex_color_import_option", unreal.VertexColorImportOption.REPLACE)
    d.set_editor_property("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    t.set_editor_property("options", o); return t


AT.import_asset_tasks([import_task(v) for v in veg])
bad, rows = [], []
for v in veg:
    n = v["name"]; mesh = unreal.load_asset(VEG + "/" + n)
    if not mesh: fail("mesh %s missing" % n)
    # three levels with TreeGen's screen sizes, then each level replaced by its own FBX (import_lod keeps the source model's screen size)
    # grass: LOD0 only (landscape grass, stage 2): TreeGen's LOD1/2 of a tuft drop a card at about a metre (screen size 0.41)
    files = v["lods"] + ([v["card"]] if v.get("card") else [])
    screens = v["screen"] + ([v["card_screen"]] if v.get("card") else [])
    want_lods = 1 if v["role"] == "grass" else len(files)
    if want_lods == 1:
        ESML.remove_lods(mesh)
    else:
        opt = unreal.EditorScriptingMeshReductionOptions(); opt.set_editor_property("auto_compute_lod_screen_size", False)
        steps = []
        for s in screens:
            r = unreal.EditorScriptingMeshReductionSettings(); r.set_editor_property("percent_triangles", 1.0); r.set_editor_property("screen_size", float(s)); steps.append(r)
        opt.set_editor_property("reduction_settings", steps)
        ESML.set_lods(mesh, opt)
    for k in range(1, want_lods):
        b = ESML.get_lod_build_settings(mesh, k)
        b.set_editor_property("generate_lightmap_u_vs", False); b.set_editor_property("recompute_normals", False); ESML.set_lod_build_settings(mesh, k, b)
        if ESML.import_lod(mesh, k, os.path.join(VEG_DIR, files[k])) != k: bad.append((n, "import_lod %d" % k))
    if v.get("card") and want_lods == len(files):
        # import_lod does not map the card FBX's material reliably (a reimport put it on slot 0, bark): the card level gets the slot
        # "card" by hand, created when missing
        names = [str(m.material_slot_name) for m in mesh.static_materials]
        if "card" not in names:
            sms = list(mesh.static_materials); sms.append(unreal.StaticMaterial(None, "card")); mesh.set_editor_property("static_materials", sms)
            names.append("card")
        k = len(v["lods"])
        for j in range(mesh.get_num_sections(k)): ESML.set_lod_material_slot(mesh, names.index("card"), k, j)
    for k in range(want_lods):
        b = ESML.get_lod_build_settings(mesh, k)
        if b.get_editor_property("generate_lightmap_u_vs"): b.set_editor_property("generate_lightmap_u_vs", False); ESML.set_lod_build_settings(mesh, k, b)
    # materials by slot name: bark, leaf
    slots = v["slots"] + (["card"] if v.get("card") else [])
    mis = {s: instance(v, s) for s in slots}
    seen = []
    for i, sm in enumerate(mesh.static_materials):
        s = str(sm.material_slot_name)
        if s in mis: mesh.set_material(i, mis[s]); seen.append(s)
        else: bad.append((n, "slot %d %s" % (i, s)))
    if sorted(seen) != sorted(slots): bad.append((n, "slots", seen, slots))
    for k in range(ESML.get_lod_count(mesh)):
        secs = [str(mesh.static_materials[ESML.get_lod_material_slot(mesh, k, j)].material_slot_name) for j in range(mesh.get_num_sections(k))]
        want_secs = ["card"] if v.get("card") and k == len(v["lods"]) else v["slots"]
        if not set(secs) <= set(want_secs) or not secs: bad.append((n, "lod %d sections %s" % (k, secs)))
    # collision: the UCX hulls of the export (TreeGen's capsules on trees and dead trees, one hull on rocks and lying wood), else none
    if v["hulls"]:
        if ESML.get_convex_collision_count(mesh) != v["hulls"]: bad.append((n, "hulls %d != %d" % (ESML.get_convex_collision_count(mesh), v["hulls"])))
    else:
        ESML.remove_collisions(mesh)
        if ESML.get_convex_collision_count(mesh) + ESML.get_simple_collision_count(mesh): bad.append((n, "collision left"))
    bs = mesh.get_editor_property("body_setup")
    if bs:   # hulls also for complex queries: no per-triangle collision on leaf cards
        bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX); mesh.set_editor_property("body_setup", bs)
    ext = unreal.Vector(MAX_WPO_CM, MAX_WPO_CM, MAX_WPO_CM)
    mesh.set_editor_property("positive_bounds_extension", ext); mesh.set_editor_property("negative_bounds_extension", ext)
    EAL.save_loaded_asset(mesh)
    lods = ESML.get_lod_count(mesh)
    uvs = [ESML.get_num_uv_channels(mesh, k) for k in range(lods)]
    verts = [ESML.get_number_verts(mesh, k) for k in range(lods)]
    if lods != want_lods: bad.append((n, "lods %d, want %d" % (lods, want_lods)))
    # the screen sizes are not read back here: the render data of this process still holds the values before set_lods (0); after a
    # reload they are right. veg_check.py (edrun) compares them with veg.json.
    if any(u < 3 for u in uvs): bad.append((n, "uv channels %s" % uvs))
    if not (verts[0] >= verts[-1] > 0): bad.append((n, "verts %s" % verts))
    vc = unreal.ZELandscapeLib.vertex_color_stats(mesh)
    row = "%s lods %d screen %s verts %s uvs %s hulls %d mats %s colours %s" % (n, lods, v["screen"], verts, uvs, ESML.get_convex_collision_count(mesh), sorted(mis), vc)
    rows.append(row); unreal.log_warning("EDTEST mesh " + row)
if bad: fail("meshes: %s" % bad)
unreal.log_warning("EDTEST PASS veg meshes=%d masters=%d" % (len(veg), len(masters)))
