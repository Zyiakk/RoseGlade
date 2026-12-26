"""Static checks of the editor scripts (they only run inside the editor)."""
import os, subprocess
H = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "roseglade")


def src(n): return open(os.path.join(H, n)).read()


def test_shell_syntax():
    for f in ("edrun.sh", "kitwait.sh"):
        out = subprocess.run(["bash", "-n", os.path.join(H, f)], capture_output=True)
        assert out.returncode == 0, (f, out.stderr)


def test_editor_scripts_pass_and_fail_loudly():
    for f in ("create_map.py", "landscape_material.py", "import_land.py", "place_world.py"):
        s = src(f)
        assert "EDTEST PASS" in s and ("EDTEST FAIL" in s or f == "create_map.py"), f
        assert "numpy" not in s, f


def test_landscape_material_has_the_terrain_layers():
    import terrain
    s = src("landscape_material.py")
    assert "LAYERS = %r" % list(terrain.LAYERS) in s


def test_landscape_grass_types_and_places():
    s = src("landscape_material.py")
    for t in ("GT_RG_Meadow", "GT_RG_MeadowTall", "GT_RG_Edge"):
        assert '"%s"' % t in s, t
    for k in ("layout.PAVILION", "layout.POND", "layout._WAVES", "layout.CLEARING_R", "set_grass_type", "connect_grass_output", "EDTEST FAIL"):
        assert k in s, k
    b = src("grass_bake.py")
    assert "len(types) != 3" in b and "GT_RG_" in b and "build_grass_maps" in b and "EDTEST PASS" in b and "EDTEST FAIL" in b


def test_grass_edge_formula_matches_layout():
    """The edge distance in the edge grass's HLSL is layout.edge_distance (evaluated here in Python from the generated string)."""
    import math, re, layout
    s = src("landscape_material.py")
    ns = {"layout": layout}
    exec(s[s.index("EDGE_HLSL = "):s.index("# distance outside the pavilion")], ns)
    code = ns["EDGE_HLSL"]
    expr = re.search(r"float d = (.*);", code).group(1).replace("length(q)", "math.hypot(qx, qy)").replace("cos", "math.cos")
    for x, y in ((10.0, -20.0), (-30.0, 5.0), (3.0, 24.0), (-15.0, -15.0)):
        qx, qy = x - layout.CLEARING_C[0], y - layout.CLEARING_C[1]; th = math.atan2(qy, qx)
        assert abs(eval(expr) - layout.edge_distance(x, y)) < 1e-4, (x, y)


def test_place_world_uses_layout_and_sky_data():
    s = src("place_world.py")
    assert "layout.BOUND_M" in src("import_land.py")
    for k in ("layout.START", "sky_data.EXPOSURE_MIN", "sky_data.EXPOSURE_MAX", "sky_data.EXPOSURE_BIAS",
              "start_z_m", "TKA_GameMode_Challenge", "ShaderOutline_Inst"):
        assert k in s, k


def test_forest_placement_and_chain():
    s = src("place_veg.py")
    for k in ("RG_Forest_", "RG_VegProbe_", "add_instanced_mesh", "scatter.json", "veg.json", "TILE_M = 64.0", "\"hulls\"", "EDTEST PASS", "EDTEST FAIL"):
        assert k in s, k
    assert "numpy" not in s
    r = src("rebuild_world.sh")
    order = ["3 terrain", "3c props", "3b treegen", "4b blender veg", "4d blender props", "forest_scatter.py", "RG_REQUIRE_TREEGEN=1", "veg_material.py\" \"$S/landscape_material.py", "veg_check.py",
             "7 world", "place_veg.py", "place_props.py", "grass_bake.py", "9 build"]
    pos = [r.index(k) for k in order]
    assert pos == sorted(pos), list(zip(order, pos))
    out = subprocess.run(["bash", "-n", os.path.join(H, "rebuild_world.sh")], capture_output=True)
    assert out.returncode == 0, out.stderr


def test_seats_follow_earlier_map():
    s = src("game_bp.py")
    for k in ("Armchair", "SetRenderInMainPass", "OverlapItem", "ECC_Vehicle", "Seat Zoom", "fov for focus", "Wanna Use Focused Item", "ItemComp_Sofa"):
        assert k in s or k in src("props.py"), k
    p = src("props_material.py")
    for k in ("add_socket", "find_socket", "CTF_USE_COMPLEX_AS_SIMPLE", "sockets_cm"):
        assert k in p, k
    r = src("rebuild_world.sh")
    assert "ItemComp_Sofa.uasset" in r and r.index("props_material.py") < r.index("bp_game/manifest.txt") < r.index("place_props.py")
