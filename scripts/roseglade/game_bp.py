#!/usr/bin/env python3
"""BPGen spec of BP_RG_GameProps (actor RG_GameProps at the origin, placed by place_props.py): the bench in the pavilion as two seats with the
game's own sitting (stage 6). Ported from an earlier map's game_bp.py (seats, Seat Zoom; research in internal design notes
bett-lichtschalter.md and SampleMap internal design notes):

- On BeginPlay one Armchair_C per seat (the game's upright chair: nothing but its use component ItemComp_Sofa, the root) at the origin. Its
  root gets our use copy of the bench (SM_RG_UseBench<i>, world cm, with the sockets ActorPosition / ActorLookAt / TracingPoint the game reads),
  drawn only into custom depth (the game's focus outline round our bench; the real bench stays in the map), no shadow, the game's profile
  OverlapItem, object type Vehicle: the seat takes the use key only when the view line itself hits it (an earlier map build 43).
- The game then does the rest: Jodi walks to ActorPosition, turns to ActorLookAt, sits (Female_SitChair_*), the camera circles her, E gets up.
- Seat Zoom (each tick): while the seat camera is on (Jodi.Focus on Character), the mouse wheel changes "fov for focus" within the game's
  limits (the game zooms there only with W / S), and Wanna Use Focused Item stays false (else she sits down again right after getting up).
Spawned, not placed: a cooked map does not run construction scripts again, so a placed game actor would lack its components (an earlier map build 13).
Usage: game_bp.py <props.json> <outdir>"""
import json, os, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
sys.path.append(os.path.join(os.environ["ALTUI_DEV"], "assets", "gen"))     # bpdsl (read only)
from bpdsl import G, K_GS, K_MATH, E_ACTOR, E_PC, P_ITEMCOMP, P_JODI, P_PC, blueprint, component, fn, param, var
from rg import BP, MOD

PATH = BP + "/BP_RG_GameProps"
ITEMCOMP_SOFA = "/Game/Project/Classes/Items/ItemComp_Sofa"   # the game's seat component; the kit lacks it: a stub here, never packed
E = "/Script/Engine."
SMC = E + "StaticMeshComponent"; PRIM = E + "PrimitiveComponent"
ZOOM_STEP, ZOOM_PAD_RATE, FOV_FOCUS = 3.0, 20.0, (40.0, 80.0)
SEAT_OBJECT_TYPE = "ECC_Vehicle"


def R(id): return "@%s.ReturnValue" % id


def stub_augments():
    return [blueprint(P_PC, mode="augment", variables=[var("Input Look Values", "struct:/Script/CoreUObject.Vector"), var("is using gamepad", "bool")]),
            blueprint(P_JODI, mode="augment", variables=[var("Focus on Character", "bool"), var("fov for focus", "float"), var("Wanna Use Focused Item", "bool")]),
            blueprint(ITEMCOMP_SOFA, P_ITEMCOMP, variables=[var("Interactive Montage", "object:/Script/Engine.AnimMontage")])]


def f_seat_zoom():
    g = G(); dt = "@entry.dt"
    g.call("pp", K_GS, "GetPlayerPawn", inp={"PlayerIndex": "0"}); g.cast("cj", P_JODI, R("pp"), pure=False, miss="ignore"); J = "@cj.AsJodi"
    g.n("foc", "get", var="Focus on Character", cls=P_JODI, inp={"self": J}); g.branch("bf", "@foc.Focus on Character")
    g.n("wu", "set", var="Wanna Use Focused Item", cls=P_JODI, inp={"self": J, "Wanna Use Focused Item": "false"})
    g.call("pc", K_GS, "GetPlayerController", inp={"PlayerIndex": "0"}); g.cast("cp", P_PC, R("pc"), pure=False, miss="ignore"); C = "@cp.AsTKA_Controller"
    g.n("cur", "get", var="bShowMouseCursor", cls=E_PC, inp={"self": C}); g.n("liv", "get", var="Input Look Values", cls=P_PC, inp={"self": C})
    g.call("lb", K_MATH, "BreakVector", inp={"InVec": "@liv.Input Look Values"})
    g.call("nz", K_MATH, "NotEqual_FloatFloat", inp={"A": "@lb.Z", "B": "0.0"}); g.call("nc", K_MATH, "Not_PreBool", inp={"A": "@cur.bShowMouseCursor"})
    g.call("go", K_MATH, "BooleanAND", inp={"A": R("nz"), "B": R("nc")}); g.branch("bz", R("go"))
    g.n("ugp", "get", var="is using gamepad", cls=P_PC, inp={"self": C})
    g.call("pr", K_MATH, "Multiply_FloatFloat", inp={"A": dt, "B": str(ZOOM_PAD_RATE)})
    g.call("st", K_MATH, "SelectFloat", inp={"A": R("pr"), "B": str(ZOOM_STEP), "bPickA": "@ugp.is using gamepad"})
    g.call("dz", K_MATH, "Multiply_FloatFloat", inp={"A": "@lb.Z", "B": R("st")})
    g.n("fv", "get", var="fov for focus", cls=P_JODI, inp={"self": J})
    g.call("nf", K_MATH, "Subtract_FloatFloat", inp={"A": "@fv.fov for focus", "B": R("dz")})
    g.call("cl", K_MATH, "FClamp", inp={"Value": R("nf"), "Min": str(FOV_FOCUS[0]), "Max": str(FOV_FOCUS[1])})
    g.n("sf", "set", var="fov for focus", cls=P_JODI, inp={"self": J, "fov for focus": R("cl")})
    g.chain("entry", "cj", "bf", "wu", "cp", "bz", "sf")
    return fn("Seat Zoom", [param("dt", "float")], graph=g)


def seats(g, props):
    chain = []
    for i, st in enumerate(props["seats"]):
        p = "st%d" % i
        g.call(p + "t", K_MATH, "MakeTransform", inp={"Location": "0.0,0.0,0.0", "Rotation": "0.0,0.0,0.0", "Scale": "1.0,1.0,1.0"})
        g.n(p, "spawn", **{"class": st["class"], "in": {"SpawnTransform": R(p + "t"), "CollisionHandlingOverride": "AlwaysSpawn"}})
        g.call(p + "r", E_ACTOR, "K2_GetRootComponent", inp={"self": R(p)})
        g.cast(p + "c", SMC, R(p + "r"), pure=False, miss="ignore"); c = "@%sc.AsStatic Mesh Component" % p
        mesh = "%s/Props/SM_RG_%s.SM_RG_%s" % (MOD, st["mesh"], st["mesh"])
        g.call(p + "m", SMC, "SetStaticMesh", inp={"self": c, "NewMesh": mesh})
        g.call(p + "v", PRIM, "SetRenderInMainPass", inp={"self": c, "bValue": "false"})
        g.call(p + "s", PRIM, "SetCastShadow", inp={"self": c, "NewCastShadow": "false"})
        g.call(p + "p", PRIM, "SetCollisionProfileName", inp={"self": c, "InCollisionProfileName": "OverlapItem", "bUpdateOverlaps": "true"})
        g.call(p + "o", PRIM, "SetCollisionObjectType", inp={"self": c, "Channel": SEAT_OBJECT_TYPE})
        chain += [p, p + "c", p + "m", p + "v", p + "s", p + "p", p + "o"]
    return chain


def spec(props):
    g = G(); g.event("bp", E_ACTOR, "ReceiveBeginPlay")
    g.chain("bp", *seats(g, props))
    g.event("tk", E_ACTOR, "ReceiveTick")
    g.n("sz", "call_self", function="Seat Zoom", inp={"dt": "@tk.DeltaSeconds"}); g.chain("tk", "sz")
    gp = blueprint(PATH, E_ACTOR, components=[component("Root", E + "SceneComponent", Mobility="Static")], event_graph=g, functions=[f_seat_zoom()],
                   defaults={"bCanBeDamaged": False})
    return {"assets": stub_augments() + [gp]}


if __name__ == "__main__":
    props, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    json.dump(spec(json.load(open(props))), open(os.path.join(out, "game.json"), "w"), indent=1)
    open(os.path.join(out, "manifest.txt"), "w").write("game.json\n")
    print("GAME BP SPEC OK")
