"""TreeGen's wind for UE 4.27 (veg_wind.py): the HLSL of the material and its Python twin."""
import math, os, re
import veg_wind

H = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "roseglade")
BASE = dict(pos=(1234.0, -567.0, 800.0), nrm=(0.0, 0.6, 0.8), origin=(1200.0, -600.0), strength=0.78, speed=1.0, flutter_hz=3.0, height=1800.0)


def test_hlsl_has_no_unity_names():
    for n in ("_Time", "_Motion", "_Shape", "normalWS.xz", "_TreeZone", "_TreeOrigin", "_TreePulse", "localY"):
        assert n not in veg_wind.HLSL, n


def test_hlsl_reads_game_time_and_names_its_source():
    assert "View.GameTime" in veg_wind.HLSL
    assert "TreeGenWind.hlsl" in veg_wind.HLSL and "MIT" in veg_wind.HLSL


def test_hlsl_inputs_are_exactly_these():
    assert veg_wind.INPUTS == ("Pos", "Nrm", "LocalZ", "Data", "Origin", "Strength", "Speed", "FlutterHz", "Height")
    code = re.sub(r"//.*", "", veg_wind.HLSL)
    for n in veg_wind.INPUTS:
        assert re.search(r"\b%s\b" % n, code), n
    # every capitalised identifier the code reads is an input, the View, a constant or an HLSL keyword
    known = set(veg_wind.INPUTS) | {"View", "GameTime"}
    for n in set(re.findall(r"\b[A-Z][A-Za-z]*\b", code)):
        assert n in known, n


def test_hlsl_returns_cm_with_the_map_wind_direction():
    assert veg_wind.WIND_DIR_DEG == 60
    a = math.radians(60)
    assert "%.6f" % math.cos(a) in veg_wind.HLSL and "%.6f" % math.sin(a) in veg_wind.HLSL
    assert "/ 100.0" in veg_wind.HLSL and "* 100.0" in veg_wind.HLSL
    assert veg_wind.HLSL.strip().splitlines()[-1].startswith("return")


def test_hlsl_and_reference_share_treegen_numbers():
    import inspect
    ref = inspect.getsource(veg_wind.reference)
    for k in (".084", ".112", ".047", "1.72", "2.45", ".055", ".13", ".78", ".27", ".34", "1.71", ".48", ".35", ".22", ".21", ".33", "6.283185"):
        assert k in veg_wind.HLSL and k in ref, k


def test_zero_at_the_foot():
    for t in (0.0, 1.3, 7.7):
        for data in ((0, 0, 0, 0), (1.0, 0.4, 0.6, 1.0)):
            d = veg_wind.reference(local_z=0.0, data=data, t=t, **BASE)
            # no sway at the foot; a leaf there can still flutter, a trunk vertex (data.x = 0) never moves
            if data[0] == 0:
                assert d == (0.0, 0.0, 0.0)


def test_trunk_only_sways_along_the_wind():
    a = math.radians(veg_wind.WIND_DIR_DEG)
    moved = 0
    for t in (0.0, 0.5, 1.3, 2.9, 7.7):
        d = veg_wind.reference(local_z=1500.0, data=(0.0, 0.7, 0.3, 1.0), t=t, **BASE)
        assert d[2] == 0.0                                       # crown sway is horizontal
        assert abs(d[0] * math.sin(a) - d[1] * math.cos(a)) < 1e-9   # and along the wind direction
        moved = max(moved, math.hypot(d[0], d[1]))
    assert 5.0 < moved < 100.0                                   # cm at 15 m of an 18 m tree


def test_sway_grows_with_height():
    t = 0.0
    low = veg_wind.reference(local_z=300.0, data=(0, 0, 0, 0), t=t, **BASE)
    high = veg_wind.reference(local_z=1500.0, data=(0, 0, 0, 0), t=t, **BASE)
    assert math.hypot(*high) > math.hypot(*low) > 0


def test_leaf_tip_flutters_over_time():
    ds = [veg_wind.reference(local_z=1500.0, data=(1.0, 0.3, 0.5, 1.0), t=t, **BASE) for t in (0.0, 0.05, 0.1, 0.15)]
    trunk = [veg_wind.reference(local_z=1500.0, data=(0.0, 0.3, 0.5, 1.0), t=t, **BASE) for t in (0.0, 0.05, 0.1, 0.15)]
    assert any(abs(a[2]) > 0.1 for a in ds)                      # flutter lifts along the normal and the wind
    assert len({tuple(round(v, 4) for v in d) for d in ds}) == 4
    assert all(d != tr for d, tr in zip(ds, trunk))


def test_no_strength_no_wind():
    b = dict(BASE, strength=0.0)
    assert veg_wind.reference(local_z=1500.0, data=(1, .3, .5, 1), t=1.0, **b) == (0.0, 0.0, 0.0)


def test_material_script_uses_the_one_source():
    s = open(os.path.join(H, "veg_material.py")).read()
    assert "veg_wind.HLSL" in s and "veg_wind.INPUTS" in s
    assert "used_with_instanced_static_meshes" in s and "connect_world_position_offset" in s
    assert "EDTEST PASS" in s and "EDTEST FAIL" in s and "numpy" not in s
