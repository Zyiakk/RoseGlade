# Editor script (edrun.sh, full editor with a real RHI): renders the grass maps of the landscape into the map and saves it (as an earlier map
# Exile). The game only shows grass types whose weight data came with the map (LandscapeGrass.cpp), and the cook runs with -nullrhi,
# where RenderGrassMap gives up: so this runs after anything that changes M_RG_Land (landscape_material.py) or the ground (import_land.py).
# Reads the data back from the saved map: every component with data, none outdated, the three GT_RG_* types each with samples.
import unreal, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rg import MAP
ELS = unreal.EditorLoadingAndSavingUtils
world = ELS.load_map(MAP)
before = unreal.ZELandscapeLib.grass_map_stats(); unreal.log_warning("EDTEST grass before: " + before)
after = unreal.ZELandscapeLib.build_grass_maps(); unreal.log_warning("EDTEST grass baked: " + after)
ELS.save_packages([world.get_outer()], False)
world = ELS.load_map(MAP)
back = unreal.ZELandscapeLib.grass_map_stats(); unreal.log_warning("EDTEST grass back from the saved map: " + back)
n = {k: int(v) for k, v in re.findall(r"(rhi_null|null|components|with_data|outdated)=(\d+)", back)}
types = re.findall(r"(GT_RG_\w+)=(\d+)/(\d+)", back)
if n.get("null", 1) or n.get("components", 0) != n.get("with_data", -1) or n.get("outdated", 1) or len(types) != 3 or not all(int(s) > 0 for _, _, s in types):
    unreal.log_error("EDTEST FAIL grass maps: " + back); raise SystemExit(1)
unreal.log_warning("EDTEST PASS grass maps in the map: " + back)
