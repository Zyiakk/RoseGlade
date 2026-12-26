"""AltMapsUI start option (as an earlier map): the map lists one option, the time of day, and an actor takes it through BPI_AMU_Map."""
import json, os, subprocess, sys
import numpy as np
H = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "roseglade")
sys.path.insert(0, H)
import leveltable_build   # noqa: F401  (amu_options_bp imports it for PAK and FOLDER)
import amu_options_bp as A
import sky_data as S
from altmapsui import names as AMU


def _curve(name, t):
    keys = S.CURVES[name]["keys"]; return float(np.interp(t, [k[0] for k in keys], [k[1] for k in keys]))


def test_table_row_follows_the_interface():
    t = A.options_table()
    assert t["path"] == "/Game/Mod/RoseGlade/" + AMU.OPTIONS_TABLE and t["row_struct"] == AMU.OPTION_STRUCT
    row = t["rows"][A.ROW]
    assert A.ROW.startswith("RG_") and set(row) <= {m[0] for m in AMU.OPTION_MEMBERS}
    assert row["Level"] == "RoseGlade" and row["Option"] == A.OPTION and row["Kind"] == AMU.OPT_LIST
    assert len(row["Values"]) == len(row["ValueLabels"]) == len(set(row["Values"])) == 6
    assert row["Default"] == A.tod(S.START_TOD) and row["Default"] in row["Values"]      # unchanged start without a choice
    vals = [float(v) for v in row["Values"]]
    assert vals == sorted(vals) and all(0.0 <= v <= 1.0 for v in vals)


def test_day_choices_have_the_sun_up():
    for label, t in A.CHOICES:
        if label in ("Dusk", "Night"):
            assert S.sun_elevation(t) < 5.0, label
        else:
            assert S.sun_elevation(t) > 10.0, label
    assert S.sun_elevation(dict(A.CHOICES)["Dusk"]) < 0.0 < S.sun_elevation(dict(A.CHOICES)["Golden hour"]) < 20.0


def test_actor_implements_the_interface_and_sets_the_sky():
    a = A.actor(); t = json.dumps(a)
    assert a["interfaces"] == [AMU.BPI_MAP] and a["parent"] == "/Script/Engine.Actor" and a["path"].endswith("/Blueprints/BP_RG_StartOptions")
    f = a["functions"][0]
    assert f["name"] == AMU.APPLY_FN and "inputs" not in f and "outputs" not in f        # the interface brings the pins
    for s in ('"Map_Find"', '"FClamp"', '"GetActorOfClass"', '"ApplyTimeOfDay"', '"TimeOfDay"', A.SKY, A.AS_SKY):
        assert s in t, s
    assert [v["name"] for v in a["variables"]] == ["Applied"]                            # not "Taken": the output pin's name
    ex = f["graph"]["exec"]
    assert ["bf:else", "return"] in ex and ["cs:CastFailed", "return"] in ex
    assert sum(1 for n in f["graph"]["nodes"] if n["kind"] in ("return", "return_new")) == 0   # BPGen's own return node only


def test_sky_has_what_the_actor_sets():
    import sky_bp as SB
    sky = SB.spec["assets"][0]
    assert sky["path"] == A.SKY and "TimeOfDay" in [v["name"] for v in sky["variables"]]
    assert "ApplyTimeOfDay" in [f["name"] for f in sky["functions"]]


def test_placed_packed_and_checked(tmp_path):
    src = lambda n: open(os.path.join(H, n)).read()
    assert '"RG_StartOptions"' in src("place_world.py") and "BP_RG_StartOptions" in src("place_world.py")
    assert AMU.OPTIONS_TABLE in src("closure.py")
    b = src("build.sh")
    assert AMU.OPTIONS_TABLE in b and "^Mod/AltMapsUI/" in b and "check_option_file" in b
    assert "S_AMU_Option BPI_AMU_Map" in b and 'GAME_PAK_FILELIST="$FL"' in b             # imports AltMapsUI.pak brings
    r = src("rebuild_world.sh")
    assert "amu_options_bp.py" in r and "for f in S_AMU_Option BPI_AMU_Map" in r          # the kit must have AltMapsUI's stand-ins
    assert r.index('bpgen "$H/bp/manifest.txt"') < r.index("amu_options_bp.py") < r.index('step "7 world"')   # after BP_RG_Sky
    for s in ("build.sh", "rebuild_world.sh"): assert subprocess.run(["bash", "-n", os.path.join(H, s)]).returncode == 0
    subprocess.run([sys.executable, os.path.join(H, "amu_options_bp.py"), str(tmp_path)], check=True, capture_output=True)
    assert (tmp_path / "manifest.txt").read_text().split() == ["amu.json"]
    assert [x["path"] for x in json.load(open(tmp_path / "amu.json"))["assets"]] == [A.TABLE, A.ACTOR]
