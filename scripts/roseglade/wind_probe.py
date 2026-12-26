# Editor script (wind_probe.sh, running editor with -ExecCmds): the cameras of a shots file at two world times, one PNG each, compared
# offline by wind_probe.sh. Material time (View.GameTime, TreeGen's wind in M_RG_Bark/M_RG_Leaf) only runs with engine ticks, which a
# script started with -ExecutePythonScript (render.py) never sees: a slate tick callback takes the shots (as an earlier map's wind probe).
# Env: RG_OUT, RG_SHOTS (shots file, only "name", "loc", "rot", "fov" are used), RG_TIME (seconds between the two shots).
import unreal, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rg import MAP
OUT = os.environ["RG_OUT"]; GAP = float(os.environ.get("RG_TIME") or 1.0)
SHOTS = json.load(open(os.environ["RG_SHOTS"]))
world = unreal.EditorLoadingAndSavingUtils.load_map(MAP)
rt = unreal.RenderingLibrary.create_render_target2d(world, 1280, 800, unreal.TextureRenderTargetFormat.RTF_RGBA8)
cap = unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0)); cc = cap.capture_component2d
cc.set_editor_property("texture_target", rt); cc.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR); cc.set_editor_property("capture_every_frame", False)
pp = cc.get_editor_property("post_process_settings"); pp.set_editor_property("override_auto_exposure_method", True); pp.set_editor_property("auto_exposure_method", unreal.AutoExposureMethod.AEM_MANUAL)
pp.set_editor_property("override_auto_exposure_bias", True); pp.set_editor_property("auto_exposure_bias", 10.0)
cc.set_editor_property("post_process_settings", pp); cc.set_editor_property("post_process_blend_weight", 1.0)
flags = []
for f in ("EyeAdaptation", "PostProcessMaterial", "BillboardSprites", "Editor", "TextRender", "TemporalAA", "AntiAliasing", "MotionBlur"):
    e = unreal.EngineShowFlagsSetting(); e.set_editor_property("show_flag_name", f); e.set_editor_property("enabled", False); flags.append(e)
cc.set_editor_property("show_flag_settings", flags)
unreal.SystemLibrary.execute_console_command(world, "r.TextureStreaming 0")
unreal.ZELandscapeLib.update_grass([unreal.Vector(*s["loc"]) for s in SHOTS])


def shoot(tag):
    for s in SHOTS:
        cap.set_actor_location_and_rotation(unreal.Vector(*s["loc"]), unreal.Rotator(s["rot"][2], s["rot"][0], s["rot"][1]), False, False)
        cc.set_editor_property("fov_angle", s.get("fov", 90))
        for _ in range(2):
            cc.capture_scene(); unreal.RenderingLibrary.export_render_target(world, rt, OUT, "%s_%s.png" % (s["name"], tag))
    unreal.log_warning("WINDPROBE %s world time %.3f" % (tag, unreal.GameplayStatics.get_time_seconds(world)))


state = {"frames": 0, "t0": None}


def tick(dt):
    state["frames"] += 1
    t = unreal.GameplayStatics.get_time_seconds(world)
    if state["frames"] == 40:
        state["t0"] = t; shoot("a")
    elif state["t0"] is not None and t - state["t0"] >= GAP and not state.get("done"):
        state["done"] = True; shoot("b"); unreal.log_warning("WINDPROBE DONE gap %.3f s" % (t - state["t0"])); unreal.SystemLibrary.quit_editor()
    elif state["frames"] > 20000:
        unreal.log_warning("WINDPROBE GAVE UP world time %.3f" % t); unreal.SystemLibrary.quit_editor()


handle = unreal.register_slate_post_tick_callback(tick)
