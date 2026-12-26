# Editor script (edtest.sh): imports the ground textures, builds M_RG_Land: the layers of terrain.py, weight-blended, two tiling scales
# against visible repeats (as an earlier map). Reruns in place: the landscape keeps its material.
# Landscape grass (stage 2): the TreeGen grasses of veg_material.py as grass types GT_RG_* in a Landscape Grass Output, weights from the
# layers and layout.py's places. After any change here the grass maps must be baked again: grass_bake.py (full editor).
import unreal, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rg import MOD, MATS, TEX, ASSETS
import layout
AT = unreal.AssetToolsHelpers.get_asset_tools(); MEL = unreal.MaterialEditingLibrary; EAL = unreal.EditorAssetLibrary
LAYERS = ['meadow', 'leaf_litter', 'moss', 'path']   # = terrain.LAYERS (test_terrain)
ROUGH = {"meadow": 0.9, "leaf_litter": 0.85, "moss": 0.95, "path": 0.9}
FAR_SHARE = 0.3                                   # share of the far (17 m) tile in the albedo
TASKS = []
for n in LAYERS:
    for s in "DN":
        t = unreal.AssetImportTask(); t.set_editor_property("filename", os.path.join(ASSETS, "T_RG_%s_%s.png" % (n, s)))
        t.set_editor_property("destination_path", TEX); t.set_editor_property("destination_name", "T_RG_%s_%s" % (n, s))
        t.set_editor_property("automated", True); t.set_editor_property("replace_existing", True); t.set_editor_property("save", False); TASKS.append(t)
AT.import_asset_tasks(TASKS)
for n in LAYERS:
    d = unreal.load_asset(TEX + "/T_RG_%s_N" % n)
    if not d: unreal.log_error("EDTEST FAIL texture T_RG_%s_N not imported" % n); raise SystemExit(1)
    d.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP); d.set_editor_property("srgb", False)
    EAL.save_loaded_asset(d); EAL.save_loaded_asset(unreal.load_asset(TEX + "/T_RG_%s_D" % n))
P = MATS + "/M_RG_Land"
if EAL.does_asset_exist(P):
    m = unreal.load_asset(P); MEL.delete_all_material_expressions(m)   # in place: the map's landscape holds on to this material
else:
    m = AT.create_asset("M_RG_Land", MATS, unreal.Material, unreal.MaterialFactoryNew())


def expr(cls, x, y): return MEL.create_material_expression(m, cls, x, y)


def blend_node(y, values):
    b = expr(unreal.MaterialExpressionLandscapeLayerBlend, -300, y)
    ins = []
    for n in LAYERS:
        i = unreal.LayerBlendInput(); i.set_editor_property("layer_name", n); i.set_editor_property("blend_type", unreal.LandscapeLayerBlendType.LB_WEIGHT_BLEND)
        i.set_editor_property("preview_weight", 1.0 if n == "meadow" else 0.0); ins.append(i)
    b.set_editor_property("layers", ins)
    for n in LAYERS: MEL.connect_material_expressions(values[n], "", b, "Layer " + n)
    return b


def coords(scale, x, y):
    c = expr(unreal.MaterialExpressionLandscapeLayerCoords, x, y); c.set_editor_property("mapping_scale", scale); return c


base, nrm, rough = {}, {}, {}
near, far = coords(3.0, -1800, 0), coords(17.0, -1800, 200)       # 3 m and 17 m tiles
for i, n in enumerate(LAYERS):
    y = i * 420
    d1 = expr(unreal.MaterialExpressionTextureSample, -1400, y); d1.set_editor_property("texture", unreal.load_asset(TEX + "/T_RG_%s_D" % n)); d1.set_editor_property("sampler_source", unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
    d2 = expr(unreal.MaterialExpressionTextureSample, -1400, y + 150); d2.set_editor_property("texture", d1.get_editor_property("texture")); d2.set_editor_property("sampler_source", unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
    MEL.connect_material_expressions(near, "", d1, "UVs"); MEL.connect_material_expressions(far, "", d2, "UVs")
    # 70 % near tile (detail up close), 30 % far tile (breaks the repeat): an even mean blurred the meadow in the stage-1 renders
    mix = expr(unreal.MaterialExpressionLinearInterpolate, -1000, y + 120); MEL.connect_material_expressions(d1, "RGB", mix, "A"); MEL.connect_material_expressions(d2, "RGB", mix, "B")
    far_w = expr(unreal.MaterialExpressionConstant, -1100, y + 220); far_w.set_editor_property("r", FAR_SHARE); MEL.connect_material_expressions(far_w, "", mix, "Alpha"); base[n] = mix
    nn = expr(unreal.MaterialExpressionTextureSample, -1400, y + 280); nn.set_editor_property("texture", unreal.load_asset(TEX + "/T_RG_%s_N" % n)); nn.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL); nn.set_editor_property("sampler_source", unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
    MEL.connect_material_expressions(near, "", nn, "UVs"); nrm[n] = nn
    r = expr(unreal.MaterialExpressionConstant, -900, y + 300); r.set_editor_property("r", ROUGH[n]); rough[n] = r
MEL.connect_material_property(blend_node(0, base), "", unreal.MaterialProperty.MP_BASE_COLOR)
MEL.connect_material_property(blend_node(500, nrm), "", unreal.MaterialProperty.MP_NORMAL)
MEL.connect_material_property(blend_node(1000, rough), "", unreal.MaterialProperty.MP_ROUGHNESS)
# ---- landscape grass. Density: instances per 100 m2 (LandscapeGrass.cpp), each instance one TreeGen tuft (LOD0 only, veg_material.py).
# GT_RG_Meadow: ryegrass, the greenest and leafiest tuft, dense and short everywhere on the meadow, also the only grass on the pavilion
# and pond places (short lawn: its scale is the lawn's, 0.5 to 0.65 of 51 cm). GT_RG_MeadowTall: common bent with panicles in patches
# (noise), not on the places. GT_RG_Edge: short creeping bent where the meadow thins into the leaf litter, up to EDGE_M metres outside
# the glade's edge. (The plan had creeping bent as the meadow and ryegrass at the edge: creeping bent's straw panicles made the whole
# meadow read pale yellow in the stage-2 renders.)
GRASS_DIR = MOD + "/Grass"; VEG = MOD + "/Veg/SM_RG_"
#         name                mesh              density cull0  cull1  s0    s1    noise (period cm, lo, hi, offset cm) or None
GRASS = (("GT_RG_Meadow", "Ryegrass_3", 3000.0, 4500, 6000, 0.5, 0.65, None),
         ("GT_RG_MeadowTall", "Bent_3", 350.0, 5000, 7000, 0.8, 1.15, (900.0, 0.5, 0.68, 0.0)),
         ("GT_RG_Edge", "CreepingBent_3", 400.0, 4000, 5500, 0.6, 0.9, None))
EDGE_M = 8.0                                      # edge grass reaches this far outside the glade's edge, fading over its last 2 m
FREE_SOFT_M = 0.5                                 # the tall grass fades over this much outside the places
PAV_C, PAV_R = layout.PAVILION["c"], layout.PAVILION["r"]
POND_C, POND_A = layout.POND["c"], (layout.POND["half"][0] + layout.POND["rim"], layout.POND["half"][1] + layout.POND["rim"])   # with its free rim
# layout.edge_distance in HLSL: radius along the ray from the glade's centre with layout._WAVES
EDGE_HLSL = ("float2 q = Pos.xy / 100.0 - float2(%f, %f);\nfloat th = atan2(q.y, q.x);\nfloat d = length(q) - %f * (1.0%s);\n"
             % (layout.CLEARING_C[0], layout.CLEARING_C[1], layout.CLEARING_R, "".join(" + %f * cos(%d.0 * th + %f)" % (a, k, p) for k, a, p in layout._WAVES)))
# distance outside the pavilion circle and the pond ellipse with its rim (metres, approximate for the ellipse: normalised minus 1 times the short half axis)
# stage 6: no grass under the pond's water nor on the pavilion's stone floor (pavilion.FLOOR half width, square); `nw` multiplies every grass type
WATER_E = 0.93                                    # normalised pond radius where the grass ends (the water's edge lies at about 0.9)
FLOOR_HALF = 2.0
NOGRASS_HLSL = ("float2 m0 = Pos.xy / 100.0;\nfloat ew = length((m0 - float2(%f, %f)) / float2(%f, %f));\n"
                "float2 fq = abs(m0 - float2(%f, %f));\nfloat nw = smoothstep(%f, %f, ew) * saturate(max(fq.x, fq.y) - %f);\n"
                % (POND_C[0], POND_C[1], layout.POND["half"][0], layout.POND["half"][1], PAV_C[0], PAV_C[1], WATER_E, WATER_E + 0.07, FLOOR_HALF))
FREE_HLSL = ("float2 m = Pos.xy / 100.0;\nfloat pav = length(m - float2(%f, %f)) - %f;\nfloat pond = (length((m - float2(%f, %f)) / float2(%f, %f)) - 1.0) * %f;\n"
             "float fr = saturate(min(pav, pond) / %f);\n" % (PAV_C[0], PAV_C[1], PAV_R, POND_C[0], POND_C[1], POND_A[0], POND_A[1], min(POND_A), FREE_SOFT_M))
if not all(EAL.does_asset_exist(VEG + g[1]) for g in GRASS):
    unreal.log_error("EDTEST FAIL grass meshes missing: run veg_material.py first"); raise SystemExit(1)
meadow = expr(unreal.MaterialExpressionLandscapeLayerSample, 200, 1400); meadow.set_editor_property("parameter_name", "meadow"); meadow.set_editor_property("preview_weight", 1.0)
litter = expr(unreal.MaterialExpressionLandscapeLayerSample, 200, 1500); litter.set_editor_property("parameter_name", "leaf_litter"); litter.set_editor_property("preview_weight", 0.0)
pos = expr(unreal.MaterialExpressionWorldPosition, 200, 1600)
weights, types = [], []
for i, (name, model, density, c0, c1, s0, s1, noise) in enumerate(GRASS):
    t = unreal.ZELandscapeLib.set_grass_type(GRASS_DIR, name, unreal.load_asset(VEG + model), density, c0, c1, s0, s1)
    if not t: unreal.log_error("EDTEST FAIL grass type " + name); raise SystemExit(1)
    c = expr(unreal.MaterialExpressionCustom, 500, 1400 + i * 200); c.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    ins = ["G", "Pos"] + (["N"] if noise else [])
    if name == "GT_RG_Meadow":      # on the meadow layer, places included (short lawn there)
        code = NOGRASS_HLSL + "return smoothstep(0.25, 0.6, G) * nw;"
    elif name == "GT_RG_MeadowTall":
        code = NOGRASS_HLSL + FREE_HLSL + "return smoothstep(0.35, 0.7, G) * smoothstep(%f, %f, N) * fr * nw;" % (noise[1], noise[2])
    else:                            # G = leaf litter here: from where the meadow thins out to EDGE_M outside the edge
        code = NOGRASS_HLSL + EDGE_HLSL + "return smoothstep(0.1, 0.5, G) * saturate((%f - d) / 2.0) * nw;" % EDGE_M
    pins = []
    for n in ins:
        q = unreal.CustomInput(); q.set_editor_property("input_name", n); pins.append(q)
    c.set_editor_property("code", code); c.set_editor_property("inputs", pins)
    MEL.connect_material_expressions(litter if name == "GT_RG_Edge" else meadow, "", c, "G"); MEL.connect_material_expressions(pos, "", c, "Pos")
    if noise:
        nz = expr(unreal.MaterialExpressionNoise, 200, 1700 + i * 200)
        nz.set_editor_property("noise_function", unreal.NoiseFunction.NOISEFUNCTION_GRADIENT_ALU); nz.set_editor_property("scale", 1.0 / noise[0]); nz.set_editor_property("levels", 3)
        nz.set_editor_property("output_min", 0.0); nz.set_editor_property("output_max", 1.0); nz.set_editor_property("turbulence", False)
        MEL.connect_material_expressions(pos, "", nz, "Position"); MEL.connect_material_expressions(nz, "", c, "N")
    weights.append(c); types.append(t)
if not unreal.ZELandscapeLib.connect_grass_output(weights, types): unreal.log_error("EDTEST FAIL grass output"); raise SystemExit(1)
for t in types: EAL.save_loaded_asset(t)
MEL.recompile_material(m); EAL.save_loaded_asset(m)
unreal.log_warning("EDTEST PASS land material layers=%d grass types=%d" % (len(LAYERS), len(types)))
