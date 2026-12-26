# Editor script (edrun.sh, full editor): landscape from build/roseglade/land (terrain.py), the border box and the invisible walls.
import unreal, json, os, sys, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rg import MAP, MATS, MESH, LAND, REPO, LAND_DIR, FBX
import layout
H = os.path.dirname(os.path.abspath(__file__))
PY = os.path.join(REPO, "build", "venv", "bin", "python")
subprocess.check_call([PY if os.path.exists(PY) else "python3", os.path.join(H, "terrain.py"), LAND_DIR])
subprocess.check_call(["blender", "-b", "--factory-startup", "--python-exit-code", "1", "--python",
                       os.path.join(REPO, "tools", "blender", "roseglade_bound.py"), "--", FBX], stdout=subprocess.DEVNULL)
j = json.load(open(os.path.join(LAND_DIR, "land.json"))); PM = "/Game/Project/Surfaces/PhysicalMaterials/"
for n in j["layers"]:                                                        # the import does not handle a layer without data
    if not any(open(os.path.join(LAND_DIR, n + ".raw"), "rb").read()):
        unreal.log_error("EDTEST FAIL layer without weight: " + n); raise SystemExit(1)
j["phys"] = {n: PM + "PM_Grass.PM_Grass" for n in j["layers"]}             # soft ground everywhere: grass footsteps and hits
json.dump(j, open(os.path.join(LAND_DIR, "land.json"), "w"), indent=1)
ELS = unreal.EditorLoadingAndSavingUtils; EL = unreal.EditorLevelLibrary
world = ELS.load_map(MAP)
for a in EL.get_all_level_actors():
    if isinstance(a, unreal.Landscape) or a.get_actor_label().startswith("RG_Bound_"): EL.destroy_actor(a)
ok = unreal.ZELandscapeLib.import_landscape(LAND_DIR, unreal.load_asset(MATS + "/M_RG_Land"), LAND)
if not ok: unreal.log_error("EDTEST FAIL landscape import"); raise SystemExit(1)
t = unreal.AssetImportTask(); t.set_editor_property("filename", os.path.join(FBX, "SM_RG_Bound.fbx")); t.set_editor_property("destination_path", MESH); t.set_editor_property("destination_name", "SM_RG_Bound")
t.set_editor_property("automated", True); t.set_editor_property("replace_existing", True); t.set_editor_property("save", False)
o = unreal.FbxImportUI(); o.set_editor_property("import_materials", False); o.set_editor_property("import_textures", False); o.set_editor_property("import_as_skeletal", False)
o.static_mesh_import_data.set_editor_property("combine_meshes", True); o.static_mesh_import_data.set_editor_property("auto_generate_collision", False); t.set_editor_property("options", o)
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
box = unreal.load_asset(MESH + "/SM_RG_Bound")
ext = box.get_bounds().box_extent
if max(abs(ext.x - 50), abs(ext.y - 50), abs(ext.z - 50)) > 0.5: unreal.log_error("EDTEST FAIL SM_RG_Bound is not a 100 cm box: %s" % ext); raise SystemExit(1)
unreal.EditorStaticMeshLibrary.remove_collisions(box); unreal.EditorStaticMeshLibrary.add_simple_collisions(box, unreal.ScriptingCollisionShapeType.BOX)
unreal.EditorAssetLibrary.save_asset(MESH + "/SM_RG_Bound")
B = layout.BOUND_M * 100.0; T = 500.0; WALL_Z = 20000.0                     # walls 10 m thick (T is half), 200 m tall, centred on 0 m
for name, x, y, sx, sy in (("N", 0, -B - T, B + 2 * T, T), ("S", 0, B + T, B + 2 * T, T), ("W", -B - T, 0, T, B + 2 * T), ("E", B + T, 0, T, B + 2 * T)):
    b = EL.spawn_actor_from_object(box, unreal.Vector(x, y, 0), unreal.Rotator(0, 0, 0))
    b.set_actor_label("RG_Bound_" + name); b.set_actor_scale3d(unreal.Vector(sx * 2 / 100.0, sy * 2 / 100.0, WALL_Z / 100.0))
    b.set_actor_hidden_in_game(True); c = b.static_mesh_component; c.set_collision_profile_name("BlockAll"); c.set_editor_property("cast_shadow", False)
land = [a for a in EL.get_all_level_actors() if isinstance(a, unreal.Landscape)]
if len(land) != 1: unreal.log_error("EDTEST FAIL landscapes in the map: %d" % len(land)); raise SystemExit(1)
ELS.save_packages([world.get_outer()], False)
unreal.log_warning("EDTEST PASS landscape imported size=%d, border at +-%.0f m" % (j["size"], layout.BOUND_M))
