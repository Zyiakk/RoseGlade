"""Names shared by the RoseGlade scripts. Editor Python has no array library: only os here."""
import os
MOD = "/Game/Mod/RoseGlade"
MAP = MOD + "/RoseGlade"
MATS = MOD + "/Materials"
TEX = MOD + "/Textures"
MESH = MOD + "/Meshes"
BP = MOD + "/Blueprints"
SKY = MOD + "/Sky"                                # time-of-day curves (sky_data.py, written by sky_assets.py)
LAND = MOD + "/Landscape"                         # layer infos of the landscape import
SRC_MAP = os.environ.get("TEMPLATE_MAP", "")     # a map to copy world settings and game mode from (config.sh; only create_map.py)
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
W = os.path.join(REPO, "build", "roseglade")      # build output
ASSETS = os.path.join(REPO, "assets", "roseglade")  # generated textures (gen_textures.py, committed)
FBX = os.path.join(W, "fbx")
LAND_DIR = os.path.join(W, "land")                # terrain.py output, read by import_land.py
