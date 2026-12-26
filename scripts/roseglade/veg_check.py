# Editor script (edrun.sh, full editor after veg_material.py): reads the saved plants back in a fresh process. LOD count and screen
# sizes against veg.json (`screen`; veg_material.py's own process cannot read them back), collision (trees: one convex hull per
# capsule, rocks and lying wood one, others none; veg.json `hulls`), cards as LOD3 of trees, slots on their instances, and the parents; M_RG_Bark and M_RG_Leaf are recompiled here, and edrun.sh fails on
# "Failed to compile Material" for M_RG_.
import unreal, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rg import MOD, MATS, W
ESML = unreal.EditorStaticMeshLibrary; MEL = unreal.MaterialEditingLibrary
VEG = MOD + "/Veg"
veg = json.load(open(os.path.join(W, "veg", "veg.json")))
bad = []
for name in ("M_RG_Bark", "M_RG_Leaf"):
    m = unreal.load_asset(MATS + "/" + name)
    if not m: bad.append((name, "missing")); continue
    MEL.recompile_material(m)
    st = MEL.get_statistics(m)
    unreal.log_warning("EDTEST %s ps %d vs %d samplers %d" % (name, st.num_pixel_shader_instructions, st.num_vertex_shader_instructions, st.num_samplers))
    # the statistics stay 0 in an editor started for a script (shaders compile asynchronously): a compile error shows as
    # "Failed to compile Material" in the log, which edrun.sh turns into a failure; the render (render.sh) shows the result
for v in veg:
    n = v["name"]; mesh = unreal.load_asset(VEG + "/" + n)
    if not mesh: bad.append((n, "missing")); continue
    sizes = [round(x, 3) for x in ESML.get_lod_screen_sizes(mesh)]
    hulls, simple = ESML.get_convex_collision_count(mesh), ESML.get_simple_collision_count(mesh)
    screen = v["screen"][:1] if v["role"] == "grass" else v["screen"] + ([v["card_screen"]] if v.get("card") else [])   # grasses: LOD0 only; trees: + cards
    if ESML.get_lod_count(mesh) != len(screen): bad.append((n, "lods", ESML.get_lod_count(mesh)))
    if len(sizes) != len(screen) or any(abs(a - b) > 0.005 for a, b in zip(sizes, screen)): bad.append((n, "screen", sizes, screen))
    want = v["hulls"]
    if hulls != want or simple: bad.append((n, "collision hulls %d simple %d, want %d" % (hulls, simple, want)))
    mats = []
    for i, sm in enumerate(mesh.static_materials):
        mi = sm.material_interface; mats.append(mi.get_name() if mi else None)
        exp = "MI_RG_%s_%s" % (n[len("SM_RG_"):], str(sm.material_slot_name).capitalize())
        if not mi or mi.get_name() != exp: bad.append((n, "slot %d" % i, mats[-1], exp))
        elif mi.get_base_material().get_name() != ("M_RG_Bark" if str(sm.material_slot_name) in v["opaque"] else "M_RG_Leaf"): bad.append((n, "parent", mi.get_base_material().get_name()))
    unreal.log_warning("EDTEST check %s screen %s hulls %d mats %s" % (n, sizes, hulls, mats))
if bad:
    unreal.log_error("EDTEST FAIL veg check: %s" % bad); raise SystemExit(1)
unreal.log_warning("EDTEST PASS veg check %d" % len(veg))
