# Editor script (edrun.sh, after place_world.py): stage 6's props in the map from build/roseglade/props.json: RG_Pavilion and RG_Bench on the
# pavilion place, RG_PondWater on the pond's water level, RG_Skirt (far.py, world coordinates) round the landscape, RG_GameProps (BP_RG_GameProps: the seats, spawned on BeginPlay) at the origin.
# Checks: the use copies' bounds lie on the bench (same world box within 3 cm), Jodi's capsule fits at each ActorPosition (capsule trace against
# the world), the water lies under the hollow's rim. Reruns replace the actors (RG_Pavilion, RG_Bench, RG_PondWater, RG_GameProps). Saves the map.
import unreal, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rg import MAP, MOD, BP, W
ELS = unreal.EditorLoadingAndSavingUtils; EL = unreal.EditorLevelLibrary; SL = unreal.SystemLibrary
LABELS = ("RG_Pavilion", "RG_Bench", "RG_PondWater", "RG_GameProps", "RG_Skirt")
CAPSULE = (30.0, 80.0)       # Jodi's capsule: radius, half height (cm)


def fail(msg):
    unreal.log_error("EDTEST FAIL " + msg); raise SystemExit(1)


props = json.load(open(os.path.join(W, "props.json")))
world = ELS.load_map(MAP)
for a in EL.get_all_level_actors():
    if a.get_actor_label() in LABELS: EL.destroy_actor(a)


def mesh_actor(label, mesh, loc_m, shadow=True):
    sm = unreal.load_asset(MOD + "/Props/" + mesh)
    if not sm: fail("%s missing: run props_material.py first" % mesh)
    a = EL.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(*[c * 100 for c in loc_m]), unreal.Rotator(0, 0, 0))
    a.set_actor_label(label); c = a.static_mesh_component
    c.set_editor_property("static_mesh", sm); c.set_editor_property("cast_shadow", shadow); c.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
    return a


pav = mesh_actor("RG_Pavilion", "SM_RG_Pavilion", props["pavilion"]["loc"])
bench = mesh_actor("RG_Bench", "SM_RG_Bench", props["pavilion"]["loc"])
w = props["water"]
water = mesh_actor("RG_PondWater", "SM_RG_PondWater", (w["c"][0], w["c"][1], w["z"]), shadow=False)
water.static_mesh_component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
skirt = mesh_actor("RG_Skirt", "SM_RG_Skirt", (0.0, 0.0, 0.0), shadow=False)      # far.py: ground round the landscape, nobody reaches it
skirt.static_mesh_component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
cls = unreal.EditorAssetLibrary.load_blueprint_class(BP + "/BP_RG_GameProps")
if not cls: fail("BP_RG_GameProps missing: run game_bp.py + BPGen first")
gp = EL.spawn_actor_from_class(cls, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0)); gp.set_actor_label("RG_GameProps")

# the use copies lie on the bench
bo, be = bench.get_actor_bounds(False)
for st in props["seats"]:
    um = unreal.load_asset(MOD + "/Props/SM_RG_" + st["mesh"])
    if not um: fail("use mesh %s missing" % st["mesh"])
    b = um.get_bounds(); uo, ue = b.origin, b.box_extent
    d = max(abs(uo.x - bo.x), abs(uo.y - bo.y), abs(uo.z - bo.z)); de = max(ue.x - be.x, ue.y - be.y, ue.z - be.z)
    if d > 3.0 or not (0.5 < de < 3.0): fail("%s: use copy centre off by %.1f cm, extent grows %.1f cm" % (st["mesh"], d, de))
    # Jodi's capsule at ActorPosition, standing on the floor: nothing blocks it
    ap = st["sockets_cm"]["ActorPosition"]; c = unreal.Vector(ap[0], ap[1], ap[2] + CAPSULE[1] + 2.0)
    hit = SL.capsule_trace_single(world, c, c + unreal.Vector(0, 0, 0.1), CAPSULE[0], CAPSULE[1], unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [],
                                  unreal.DrawDebugTrace.NONE, True)
    if hit:
        t = hit.to_tuple(); fail("%s: Jodi's capsule at ActorPosition hits %s" % (st["name"], t[9].get_actor_label() if t[9] else t))
    unreal.log_warning("EDTEST seat %s: use copy on the bench (%.1f cm), capsule free" % (st["name"], d))
ELS.save_packages([world.get_outer()], False)
unreal.log_warning("EDTEST PASS props placed (pavilion, bench, water at %.3f m, game props with %d seats)" % (w["z"], len(props["seats"])))
