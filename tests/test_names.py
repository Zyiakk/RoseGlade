import os
import rg


def test_paths():
    assert rg.MOD == "/Game/Mod/RoseGlade" and rg.MAP == rg.MOD + "/RoseGlade"
    assert rg.W == os.path.join(rg.REPO, "build", "roseglade") and rg.ASSETS == os.path.join(rg.REPO, "assets", "roseglade")
    assert os.path.isfile(os.path.join(rg.REPO, "config.sh"))
    for p in (rg.MATS, rg.TEX, rg.MESH, rg.BP, rg.SKY, rg.LAND):
        assert p.startswith(rg.MOD + "/")


def test_no_numpy_for_the_editor():
    src = open(rg.__file__).read()
    assert "numpy" not in src
