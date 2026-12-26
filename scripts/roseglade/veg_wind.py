"""TreeGen's wind as HLSL for a UE 4.27 Custom node (World Position Offset), the one source for bark and leaf masters, and its
Python twin `reference` for the tests. Plain math only: the editor's Python imports this module (no numpy there).

Source: TreeGen Studio 2.26.0 (MIT), engine kit plugins/unity/Runtime/TreeGenWind.hlsl, function TreeGenWind. Changes for UE:
world position in cm (÷100 in, ×100 out), Z up instead of Y (Unity xz -> UE xy, Unity y -> UE z), _Time.y -> View.GameTime,
_Motion (strength, speed, flutter, flutterHz) and _Shape (height, direction) -> inputs per material instance and constants,
TreeGen's wind zones (_TreeZone, _TreeOrigin, _TreePulse) left out (off in TreeGen by default). One wind direction for the
whole map: WIND_DIR_DEG. Wind bytes from UV1 = (data.x, data.y), UV2 = (data.z, data.w): x tip weight, y phase, z frequency
spread, w amplitude.
"""
import math

WIND_DIR_DEG = 60          # one direction for the map, degrees from +X towards +Y
FLUTTER = 1.0              # TreeGen's _Motion.z; every pack of this stage has wind.flutter 1 (veg_material.py checks)
INPUTS = ("Pos", "Nrm", "LocalZ", "Data", "Origin", "Strength", "Speed", "FlutterHz", "Height")
_DX, _DY = math.cos(math.radians(WIND_DIR_DEG)), math.sin(math.radians(WIND_DIR_DEG))

HLSL = """// TreeGenWind() of TreeGen Studio 2.26.0 (MIT), plugins/unity/Runtime/TreeGenWind.hlsl, for UE 4.27 (veg_wind.py)
// Pos world position (cm), Nrm world normal, LocalZ height above the instance origin (cm), Data wind bytes (UV1, UV2),
// Origin instance origin xy (cm), Strength, Speed, FlutterHz, Height (cm) from the wind head of the pack
float2 dir = float2(%.6f, %.6f);
float3 p = Pos / 100.0;
float2 o = Origin / 100.0;
float hm = Height / 100.0;
float t = View.GameTime * Speed;
float gust = sin(t * 1.72 + dot(p.xy, float2(.35, .22)));
float h = saturate((LocalZ / 100.0) / max(.001, hm));
float sway = h * h * min(1., hm * .55) * (.084 + .112 * gust + .047 * sin(t * 2.45 + p.z));
float phase = Data.y * 6.283185 + dot(o, float2(.21, .33));
float a = t * (FlutterHz > 0 ? FlutterHz * 6.283185 : 8. + 7. * Data.z) + phase;
float tip = Data.x * Data.x * Data.w * %.6f * (.055 + .13 * Data.z) * (.78 + .27 * gust);
float3 d = float3(dir.x, dir.y, 0) * sway + tip * (Nrm * (sin(a) + .34 * sin(a * 1.71 + phase)) + float3(dir.x, dir.y, .35) * .48 * cos(a));
return d * Strength * 100.0;""" % (_DX, _DY, FLUTTER)


def reference(pos, nrm, local_z, data, origin, strength, speed, flutter_hz, height, t):
    """The HLSL above in Python: UE units (cm), returns the offset in cm as (x, y, z). t = View.GameTime (s)."""
    p = [v / 100.0 for v in pos]; o = [v / 100.0 for v in origin]; hm = height / 100.0
    tt = t * speed
    gust = math.sin(tt * 1.72 + p[0] * .35 + p[1] * .22)
    h = min(1.0, max(0.0, (local_z / 100.0) / max(.001, hm)))
    sway = h * h * min(1., hm * .55) * (.084 + .112 * gust + .047 * math.sin(tt * 2.45 + p[2]))
    phase = data[1] * 6.283185 + o[0] * .21 + o[1] * .33
    a = tt * (flutter_hz * 6.283185 if flutter_hz > 0 else 8. + 7. * data[2]) + phase
    tip = data[0] * data[0] * data[3] * FLUTTER * (.055 + .13 * data[2]) * (.78 + .27 * gust)
    wave = math.sin(a) + .34 * math.sin(a * 1.71 + phase)
    lift = (_DX, _DY, .35)
    d = [(_DX, _DY, 0.0)[i] * sway + tip * (nrm[i] * wave + lift[i] * .48 * math.cos(a)) for i in range(3)]
    return tuple(v * strength * 100.0 for v in d)
