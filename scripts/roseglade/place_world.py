# Editor script (edrun.sh, the sky is a Blueprint with movable lights): the day-night sky BP_RG_Sky (sky_bp.py; its sun is checked against
# sky_data.sun_position at sunrise, noon, sunset and the start time, and left at START_TOD), AltMapsUI's start option actor
# BP_RG_StartOptions (amu_options_bp.py), post process, game mode and the player start on the glade (layout.START, height from land.json).
import unreal, os, sys, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rg import MAP, BP, LAND_DIR
import sky_data, layout
ELS = unreal.EditorLoadingAndSavingUtils; EL = unreal.EditorLevelLibrary
world = ELS.load_map(MAP)
land = json.load(open(os.path.join(LAND_DIR, "land.json")))
for a in EL.get_all_level_actors():
    if a.get_actor_label() in ("RG_Sky", "RG_PP", "RG_Start", "RG_StartOptions") or isinstance(a, unreal.PlayerStart): EL.destroy_actor(a)


def spawn(cls, label, loc=(0.0, 0.0, 0.0), rot=None):
    a = EL.spawn_actor_from_class(cls, unreal.Vector(*loc), rot or unreal.Rotator(roll=0.0, pitch=0.0, yaw=0.0)); a.set_actor_label(label); return a


cls = unreal.EditorAssetLibrary.load_blueprint_class(BP + "/BP_RG_Sky")
if not cls:
    unreal.log_error("EDTEST FAIL BP_RG_Sky missing: run sky_bp.py + BPGen first (rebuild_world.sh step 5b)"); raise SystemExit(1)
sky = spawn(cls, "RG_Sky")
sun_of = lambda: next(c for c in sky.get_components_by_class(unreal.DirectionalLightComponent) if c.get_name() == "Sun")
for t in (0.25, 0.5, 0.75, sky_data.START_TOD):                   # the start time last: the map is saved with it
    sky.set_editor_property("TimeOfDay", t); sky.call_method("ApplyNow")
    f = sun_of().get_forward_vector(); want = [-v for v in sky_data.sun_position(t)]
    off = math.degrees(math.acos(max(-1.0, min(1.0, f.x * want[0] + f.y * want[1] + f.z * want[2]))))
    unreal.log_warning("EDTEST sun tod %.2f off %.2f deg" % (t, off))
    if off > 1.0:
        unreal.log_error("EDTEST FAIL sun direction at tod %.2f is %.1f deg off sky_data.sun_position" % (t, off)); raise SystemExit(1)

oc = unreal.EditorAssetLibrary.load_blueprint_class(BP + "/BP_RG_StartOptions")
if not oc:
    unreal.log_error("EDTEST FAIL BP_RG_StartOptions missing: run amu_options_bp.py + BPGen first (rebuild_world.sh step 5c)"); raise SystemExit(1)
spawn(oc, "RG_StartOptions")

v = spawn(unreal.PostProcessVolume, "RG_PP"); v.set_editor_property("unbound", True)
pp = v.get_editor_property("settings")
for k, val in (("auto_exposure_method", unreal.AutoExposureMethod.AEM_BASIC), ("auto_exposure_min_brightness", sky_data.EXPOSURE_MIN),
               ("auto_exposure_max_brightness", sky_data.EXPOSURE_MAX), ("auto_exposure_bias", sky_data.EXPOSURE_BIAS),
               ("auto_exposure_speed_up", 1.0), ("auto_exposure_speed_down", 0.6), ("bloom_intensity", 0.6), ("vignette_intensity", 0.3)):
    pp.set_editor_property("override_" + k, True); pp.set_editor_property(k, val)
outline = unreal.load_asset("/Game/Project/Material/ShaderOutline_Inst")       # the game's item outline, as on its own maps
pp.set_editor_property("weighted_blendables", unreal.WeightedBlendables(array=[unreal.WeightedBlendable(weight=1.0, object=outline)]))
v.set_editor_property("settings", pp)

GM = "/Game/Project/Classes/GameMode/TKA_GameMode_Challenge"                  # as an earlier map: no challenge start text
gm = unreal.EditorAssetLibrary.load_blueprint_class(GM)
if not gm: unreal.log_error("EDTEST FAIL game mode asset does not load: " + GM); raise SystemExit(1)
world.get_world_settings().set_editor_property("default_game_mode", gm)

s = layout.START; z = land["start_z_m"] * 100.0 + 100.0                      # capsule centre 1 m above the meadow
spawn(unreal.PlayerStart, "RG_Start", (s["x"] * 100.0, s["y"] * 100.0, z), unreal.Rotator(roll=0.0, pitch=0.0, yaw=s["yaw"]))
ELS.save_packages([world.get_outer()], False)
unreal.log_warning("EDTEST PASS world placed (sky, start options, pp, game mode, start at z %.0f cm)" % z)
