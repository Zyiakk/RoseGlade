import json, os, struct
import numpy as np
import pytest
import tgread

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
INDEX = os.path.join(ROOT, "build", "roseglade", "treegen", "index.json")


def make(extra=b"", magic=b"TGE1"):
    head = {"height": 1.0, "capsules": [],
            "materials": [{"name": "bark", "maps": [{"width": 2, "height": 2}] * 3}],
            "levels": [{"below": 1, "parts": [{"name": "bark", "n": 3, "i": 3}]}]}
    h = json.dumps(head).encode()
    b = struct.pack("<4sI", magic, len(h)) + h
    for k in range(3):
        b += bytes(range(k, k + 16))
    b += np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]], "<f4").tobytes()
    b += np.array([[0, 0, 1]] * 3, "<f4").tobytes()
    b += np.array([[1, .5, 1]] * 3, "<f4").tobytes()
    b += np.array([[0, 0], [1, 0], [0, 1]], "<f4").tobytes()
    b += np.array([[10, 20, 30, 40]] * 3, "u1").tobytes()
    b += np.array([0, 1, 2], "<u4").tobytes()
    return b + extra


def test_read_small(tmp_path):
    f = tmp_path / "a.treegen"; f.write_bytes(make())
    d = tgread.read(str(f))
    assert d["info"]["height"] == 1.0
    m = d["materials"]["bark"]
    assert len(m) == 3 and m[0].shape == (2, 2, 4) and m[0][0, 0, 0] == 0 and m[1][0, 0, 0] == 1
    p = d["levels"][0][0]
    assert p["name"] == "bark" and p["pos"].shape == (3, 3) and p["uv"].shape == (3, 2) and p["wind"].shape == (3, 4)
    assert p["idx"].shape == (1, 3) and list(p["wind"][0]) == [10, 20, 30, 40] and p["tint"][0, 1] == 0.5


def test_bad_magic(tmp_path):
    f = tmp_path / "a.treegen"; f.write_bytes(make(magic=b"XXXX"))
    with pytest.raises(ValueError):
        tgread.read(str(f))


def test_trailing(tmp_path):
    f = tmp_path / "a.treegen"; f.write_bytes(make(b"\0"))
    with pytest.raises(ValueError):
        tgread.read(str(f))


def test_truncated(tmp_path):
    f = tmp_path / "a.treegen"; f.write_bytes(make()[:-6])
    with pytest.raises(ValueError):
        tgread.read(str(f))


def test_generated_files():
    if not os.path.exists(INDEX):
        if os.environ.get("RG_REQUIRE_TREEGEN") == "1":
            pytest.fail("build/roseglade/treegen/index.json missing")
        return
    idx = json.load(open(INDEX))
    assert idx
    for e in idx:
        d = tgread.read(os.path.join(os.path.dirname(INDEX), e["file"]))
        assert len(d["levels"]) == 3
        tri = [sum(len(p["idx"]) for p in lv) for lv in d["levels"]]
        assert tri[0] > tri[1] >= tri[2] > 0 or e["role"] == "grass"
        for lv in d["levels"]:
            for p in lv:
                assert p["idx"].max() < len(p["pos"])
        assert 0.3 * e["catalogHeight"] <= d["info"]["height"] <= 2.0 * e["catalogHeight"]
        if e["role"] == "tree":
            assert len(d["info"]["capsules"]) >= 1
