#!/usr/bin/env python3
"""Time-of-day data of BP_RG_Sky (copied from an earlier map's sky_data.py and adapted to a central European forest glade). tod 0..1: 0 midnight,
0.25 sunrise, 0.5 noon, 0.75 sunset. The blueprint advances tod by delta / DAY_SECONDS * rate(tod): dawn and dusk run slowly and take a
third of the day together. The sun runs on a tilted circle: SunPivot (yaw SUN_YAW, roll SUN_ROLL) holds the sun light, whose relative
pitch is sun_pitch(tod); it rises in the east (+x, behind the start's view, which looks west), stands SUN_NOON_ELEVATION_DEG high in the south (+y) at noon and
sets in the west. Editor Python has no numpy: only math and json here (place_world.py imports it)."""
import json, math

DAY_SECONDS = 1800.0
START_TOD = 0.42                                 # late morning: about 6.5 minutes of day before the first dusk
DAWN = (0.22, 0.29); DUSK = (0.71, 0.78)
SUN_YAW = 180.0                                  # SunPivot yaw: at sunrise (relative pitch 0) the light shines towards -x, from the east
SUN_ROLL = -35.0                                 # SunPivot roll: noon sun 90 - 35 = 55 deg above the southern (+y) horizon (UE's roll sign)
SUN_NOON_ELEVATION_DEG = 90.0 - abs(SUN_ROLL)
# Shadows read navy blue when the sky light alone fills them, nothing bounces from the sunlit ground. A warm white tint on the sky
# light and a lower hemisphere of the colour of lit meadow stand in for that bounce.
SKYLIGHT_TINT = (255, 234, 200)                  # SkyLightComponent LightColor (sRGB bytes); 242,226 left upward faces in shadow at blue 15
SKYLIGHT_LOWER = (0.30, 0.28, 0.25)              # LowerHemisphereColor (linear), the meadow's bounce
_SLOW = (DAWN[1] - DAWN[0] + DUSK[1] - DUSK[0]) * DAY_SECONDS / 600.0     # those 0.14 of tod take 600 s
_FAST = (1 - (DAWN[1] - DAWN[0] + DUSK[1] - DUSK[0])) * DAY_SECONDS / 1200.0


def rate(t):
    return _SLOW if (DAWN[0] <= t < DAWN[1] or DUSK[0] <= t < DUSK[1]) else _FAST


def seconds_for_day(n=20000):
    return sum(1.0 / n / rate((i + .5) / n) for i in range(n)) * DAY_SECONDS


def sun_pitch(t):
    """Relative pitch of the sun light in SunPivot."""
    return 90.0 - 360.0 * t


def rotator_axes(pitch, yaw, roll):
    """The x, y, z axes of a UE rotator in world space (rows of FRotationMatrix, degrees)."""
    sp, cp = math.sin(math.radians(pitch)), math.cos(math.radians(pitch)); sy, cy = math.sin(math.radians(yaw)), math.cos(math.radians(yaw))
    sr, cr = math.sin(math.radians(roll)), math.cos(math.radians(roll))
    return ((cp * cy, cp * sy, sp), (sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp),
            (-(cr * sp * cy + sr * sy), cy * sr - cr * sp * sy, cr * cp))


def sun_position(t):
    """Unit vector from the map towards the sun (world x, y, z): minus the forward vector of the light, which has relative pitch
    sun_pitch(t) in SunPivot (forward (cos p, 0, sin p) in the pivot's axes)."""
    ax, _, az = rotator_axes(0.0, SUN_YAW, SUN_ROLL); p = math.radians(sun_pitch(t))
    return tuple(-(math.cos(p) * a + math.sin(p) * c) for a, c in zip(ax, az))


def sun_elevation(t):
    """Degrees above the horizon."""
    return math.degrees(math.asin(max(-1.0, min(1.0, sun_position(t)[2]))))


def _sym(keys):
    """keys around sunset (tod >= 0.5, value after it to midnight) mirrored to the morning: t -> 1 - t."""
    out = {round(1 - k[0], 5): k[1:] for k in keys}
    out.update({round(k[0], 5): k[1:] for k in keys})
    return [[t] + list(out[t]) for t in sorted(out)]


def _f(*keys): return {"type": "float", "keys": _sym(keys)}
def _c(*keys): return {"type": "color", "keys": _sym(keys)}


# an earlier map's approved twilight mechanism (two lights, ozone and multiple scattering at dusk, low Mie and fog before sunset) with a forest's
# values: whiter and a little weaker sun (lower path), some haze by day (Mie, fog), a dark cool night with many stars. Sun-type colour curves are pre-sRGB values (SetLightColor with bSRGB false), as in an earlier map.
CURVES = {
    "C_RG_Rate": {"type": "float", "keys": [[0.0, _FAST], [DAWN[0] - 1e-3, _FAST], [DAWN[0], _SLOW], [DAWN[1] - 1e-3, _SLOW], [DAWN[1], _FAST],
                                             [DUSK[0] - 1e-3, _FAST], [DUSK[0], _SLOW], [DUSK[1] - 1e-3, _SLOW], [DUSK[1], _FAST], [1.0, _FAST]]},
    # Sun lights the ground only and is dark once the sun is 1 degree below the horizon; AtmoSun is the atmosphere's only light (channel 2).
    "C_RG_SunColor": _c((0.5, 1.0, 0.98, 0.94), (0.68, 1.0, 0.88, 0.68), (0.725, 1.0, 0.58, 0.26), (0.745, 1.0, 0.32, 0.10), (1.0, 1.0, 0.32, 0.10)),
    "C_RG_SunLux": _f((0.5, 10.0), (0.68, 7.5), (0.70, 6.5), (0.725, 4.0), (0.735, 3.0), (0.7525, 0.0), (1.0, 0.0)),
    "C_RG_AtmoSunLux": _f((0.5, 10.0), (0.72, 9.0), (0.735, 5.0), (0.745, 3.5), (0.755, 12.0), (0.76, 25.0), (0.765, 70.0), (0.77, 250.0), (0.78, 250.0), (0.79, 100.0), (0.80, 30.0), (0.82, 0.0), (1.0, 0.0)),
    "C_RG_AtmoSunColor": _c((0.5, 1.0, 0.98, 0.95), (0.72, 1.0, 0.98, 0.95), (0.74, 0.8, 0.8, 1.0), (0.755, 0.6, 0.6, 1.0), (0.77, 0.8, 0.5, 1.0), (1.0, 0.8, 0.5, 1.0)),
    "C_RG_MoonLux": _f((0.5, 0.0), (0.755, 0.0), (0.79, 0.18), (0.81, 0.21), (1.0, 0.24)),
    "C_RG_Ozone": _f((0.5, 0.001881), (0.70, 0.001881), (0.72, 0.003), (0.74, 0.006), (0.755, 0.014), (0.77, 0.03), (0.80, 0.02), (0.84, 0.001881), (1.0, 0.001881)),
    "C_RG_MultiScatter": _f((0.5, 1.0), (0.72, 1.0), (0.745, 1.5), (0.77, 2.0), (0.80, 2.0), (0.84, 1.0), (1.0, 1.0)),
    "C_RG_Rayleigh": _f((0.5, 0.0331), (0.70, 0.0331), (0.745, 0.05), (0.78, 0.06), (0.82, 0.0331), (1.0, 0.0331)),
    # forest haze: more Mie by day than the desert (0.0035), low again before sunset or it washes the sky grey
    "C_RG_Mie": _f((0.5, 0.006), (0.69, 0.005), (0.72, 0.0025), (0.755, 0.002), (0.77, 0.001), (0.80, 0.001), (1.0, 0.004)),
    # day: soft blue-green haze of a forest; night: dark, cool, no street light
    "C_RG_FogColor": _c((0.5, 0.40, 0.46, 0.50), (0.69, 0.13, 0.13, 0.16), (0.72, 0.04, 0.04, 0.06), (0.745, 0.02, 0.012, 0.022), (0.77, 0.012, 0.009, 0.03), (0.79, 0.008, 0.007, 0.025), (0.81, 0.006, 0.008, 0.02), (1.0, 0.005, 0.008, 0.02)),
    "C_RG_FogSunColor": _c((0.5, 0.22, 0.22, 0.16), (0.70, 0.22, 0.22, 0.14), (0.72, 0.25, 0.18, 0.09), (0.74, 0.27, 0.14, 0.045), (0.755, 0.5, 0.15, 0.04), (0.76, 0.24, 0.065, 0.015), (0.765, 0.082, 0.02, 0.005), (0.77, 0.019, 0.0042, 0.001), (0.78, 0.0096, 0.0019, 0.0006), (0.79, 0.012, 0.0024, 0.001), (0.80, 0.019, 0.005, 0.003), (1.0, 0.01, 0.002, 0.001)),
    "C_RG_FogDensity": _f((0.5, 0.0010), (0.70, 0.0010), (0.72, 0.0007), (0.745, 0.0007), (0.80, 0.0006), (1.0, 0.0006)),
    "C_RG_SkyLight": _f((0.5, 1.0), (0.745, 1.2), (0.76, 2.5), (0.77, 1.5), (0.80, 0.8), (0.82, 0.3), (1.0, 0.2)),
    "C_RG_Stars": _f((0.5, 0.0), (0.765, 0.0), (0.81, 1.0), (1.0, 1.0)),
}


def write(path):
    with open(path, "w") as f:
        json.dump(CURVES, f, indent=1)


# Auto exposure of the map's post process volume (place_world.py; tonemap.py exposes the shots the same way). AEM_Basic brings the
# log-average luminance to 2^bias x 0.18 within its limits: exposure = 2^bias x 0.18 / clamp(average, EXPOSURE_MIN, EXPOSURE_MAX).
# No artificial light in the forest: dusk and night are clamped at the lower limit, 2^1 x 0.18 / 0.05 = 7.2, as in an earlier map.
EXPOSURE_BIAS = 0.0                              # stage 2 (2026-12-25): bias 1 (from Dead Ollie) washed out bark and foliage in the renders
EXPOSURE_MIN = 0.025                              # halved with the bias: dusk and night keep exposure 7.2
EXPOSURE_MAX = 3.0
NIGHT_EXPOSURE = 7.2                             # 2^EXPOSURE_BIAS x 0.18 / EXPOSURE_MIN: what dusk and night get
