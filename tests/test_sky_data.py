import json, math
import pytest
import sky_data as S


def seconds_between(a, b, n=20000):
    return sum((b - a) / n / S.rate(a + (b - a) * (i + .5) / n) for i in range(n)) * S.DAY_SECONDS


def value(name, t):
    k = S.CURVES[name]["keys"]
    for a, b in zip(k, k[1:]):
        if a[0] <= t <= b[0]:
            f = (t - a[0]) / (b[0] - a[0] or 1)
            return [p + (q - p) * f for p, q in zip(a[1:], b[1:])]


def test_day_lasts_30_minutes():
    assert abs(S.seconds_for_day() - 1800) < 15


def test_dawn_and_dusk_are_a_third_of_the_day():
    assert 540 < seconds_between(*S.DAWN) + seconds_between(*S.DUSK) < 660


def test_start_late_morning_with_minutes_of_daylight():
    assert 300 < seconds_between(S.START_TOD, S.DUSK[0]) < 480
    assert S.sun_elevation(S.START_TOD) > 40.0


def test_sun_path_east_south_west():
    rise, noon, set_ = S.sun_position(0.25), S.sun_position(0.5), S.sun_position(0.75)
    assert rise == pytest.approx((1.0, 0.0, 0.0), abs=1e-9)                   # sunrise in the east: behind the start's view
    assert set_ == pytest.approx((-1.0, 0.0, 0.0), abs=1e-9)                  # sunset in the west
    assert noon[1] > 0 and S.sun_elevation(0.5) == pytest.approx(S.SUN_NOON_ELEVATION_DEG)    # noon in the south (+y)
    assert S.sun_elevation(0.0) == pytest.approx(-S.SUN_NOON_ELEVATION_DEG)
    assert all(abs(math.hypot(*S.sun_position(t / 50)) - 1.0) < 1e-9 for t in range(51))


def test_curves_start_and_end_equal():
    for name, c in S.CURVES.items():
        k = c["keys"]
        assert k[0][0] == 0.0 and k[-1][0] == 1.0, name
        assert k[0][1:] == k[-1][1:], name
        assert [x[0] for x in k] == sorted(x[0] for x in k), name
        assert name.startswith("C_RG_"), name


def test_sunset_is_red_noon_is_white():
    r, g, b = value("C_RG_SunColor", 0.745)
    assert r > 1.5 * g and g > b
    assert min(value("C_RG_SunColor", 0.5)) > 0.9


def test_forest_night_dark_with_stars():
    assert value("C_RG_Stars", 0.5)[0] == 0 and value("C_RG_Stars", 0.0)[0] == 1.0
    r, g, b = value("C_RG_FogColor", 0.0)
    assert b > r                                                                  # cool, no street light in the fog
    assert value("C_RG_SkyLight", 0.0)[0] <= 0.25
    r, g, b = value("C_RG_FogColor", 0.5)
    assert b > r                                                                  # blue-green haze by day


def test_ozone_higher_at_dusk_than_at_noon():
    assert value("C_RG_Ozone", 0.77)[0] > 2 * value("C_RG_Ozone", 0.5)[0]
    assert abs(value("C_RG_Ozone", 0.5)[0] - 0.001881) < 1e-9


def test_no_direct_sun_more_than_one_degree_below_the_horizon():
    for i in range(10001):
        t = i / 10000
        if S.sun_elevation(t) < -1:
            assert value("C_RG_SunLux", t)[0] == 0, t


def test_write(tmp_path):
    p = tmp_path / "c.json"; S.write(str(p))
    assert set(json.load(open(p))) == set(S.CURVES)


def test_map_exposure_is_one_table():
    """The map's auto exposure lives in sky_data; place_world.py sets it on RG_PP and
    render.sh tonemaps with it; dusk and night are clamped at the lower limit: 2^bias x 0.18 / min = 7.2 (bias 0 since stage 2) (no artificial light)."""
    import os
    H = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "roseglade")
    pw = open(os.path.join(H, "place_world.py")).read(); rs = open(os.path.join(H, "render.sh")).read()
    assert all(k in pw for k in ("sky_data.EXPOSURE_MIN", "sky_data.EXPOSURE_MAX", "sky_data.EXPOSURE_BIAS", '"auto_exposure_bias"'))
    assert "tonemap.py\" \"$OUT\" --map" in rs
    assert S.EXPOSURE_BIAS == 0.0 and 2 ** S.EXPOSURE_BIAS * 0.18 / S.EXPOSURE_MIN == pytest.approx(S.NIGHT_EXPOSURE) and S.NIGHT_EXPOSURE == 7.2
