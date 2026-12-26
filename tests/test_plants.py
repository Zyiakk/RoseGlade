import json, os
D = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "roseglade", "plants.json")))
P = D["plants"]
ROLES = {"tree", "shrub", "ground", "rock", "wood", "grass", "rose", "flower", "climber", "water", "bank", "rimstone"}
GLADE_ROLES = ("rose", "flower", "climber", "water", "bank", "rimstone")
FOREST = [p for p in P if p["role"] not in ("grass",) + GLADE_ROLES]
GLADE = [p for p in P if p["role"] in GLADE_ROLES]


def test_version_and_keys_unique():
    assert D["version"] == 2 and D["rings"] == ["saum", "misch", "tief"]
    keys = [p["key"] for p in P]
    assert len(keys) == len(set(keys)) and all(k == k.lower() and " " not in k for k in keys)


def test_roles_and_fields():
    for p in P:
        assert p["role"] in ROLES, p["key"]
        assert "collision" not in p, "collision follows the role (generate.mjs)"
        if p in GLADE:
            lo, hi = p["scale"]; assert 0.1 <= lo <= hi <= 1.6, p["key"]
            assert "rings" not in p and (p["role"] != "flower" or p["weight"] > 0), p["key"]
        elif p["role"] != "grass":
            assert len(p["rings"]) == 3 and all(w >= 0 for w in p["rings"]) and sum(p["rings"]) > 0, p["key"]
            lo, hi = p["scale"]; assert 0.1 <= lo <= hi <= 1.6, p["key"]
            assert p["group"] >= 0
        if "recolor" in p:
            assert len(p["recolor"]) == 3 and all(0 <= c <= 1 for c in p["recolor"])


def test_tint_range_and_seeds():
    for p in P:
        lo, hi = p["tint"]
        assert len(lo) == len(hi) == 3
        for v in lo + hi:
            assert 0.7 <= v <= 1.3
        assert all(a <= b for a, b in zip(lo, hi))
        assert len(p["seeds"]) >= 1 and len(set(p["seeds"])) == len(p["seeds"])


def test_each_ring_has_trees_understorey_and_ground():
    for i, ring in enumerate(D["rings"]):
        have = {p["role"] for p in FOREST if p["rings"][i] > 0}
        assert {"tree", "ground", "wood"} <= have, ring
        assert "shrub" in have or ring == "tief", ring       # deep forest: too dark for much undergrowth (spec)
    assert all(p["rings"][2] > 0 for p in FOREST if p["role"] == "rock")


def test_spec_species_present():
    names = {p["species"] for p in P}
    for s in ("European Beech", "English Oak", "European Hornbeam", "Small-leaved Lime", "Norway Maple", "Silver Birch", "Norway Spruce", "Scots Pine",
              "Common Hazel", "Blackberry Bramble", "Dog Rose", "Bracken"):
        assert s in names, s
    assert any("recolor" in p and p["species"] == "European Beech" for p in P), "copper beech"
    roses = [p for p in P if p["role"] == "rose"]
    assert {"Garden Rose", "French Rose"} <= {p["species"] for p in roses}
    tips = {p.get("recipe", {}).get("tips") for p in roses if p["species"] == "Garden Rose"}
    assert None in tips and len(tips) == 3, "red (TreeGen's own), pink and white garden roses"
    for s in ("Oxeye Daisy", "Harebell", "Red Clover", "Cow Parsley"):
        assert s in names, s


def test_species_in_catalog():
    """Every species and habit exists in TreeGen (index.json is written only for names the generator found)."""
    idx = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "build", "roseglade", "treegen", "index.json")
    if os.environ.get("RG_REQUIRE_TREEGEN") or os.path.exists(idx):
        e = json.load(open(idx))
        assert {(x["key"], x["seed"]) for x in e} == {(p["key"], s) for p in P for s in p["seeds"]}
        assert {x["key"]: x["habit"] for x in e} == {p["key"]: p.get("habit", "natural") for p in P}
