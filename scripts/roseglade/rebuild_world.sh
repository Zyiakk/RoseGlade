#!/bin/bash
# Rebuilds the RoseGlade map from the generators in order and stops at the first failure.
# Usage: scripts/roseglade/rebuild_world.sh [--no-deploy]   (build.sh gets the flag).
# Needs: the game closed, build/venv (numpy, Pillow, pytest, pytest-xdist), blender, node (config.sh NODE) and TreeGen (config.sh TREEGEN). Waits while another editor/cook run uses the kit.
set -eo pipefail; source "$(dirname "$0")/../../config.sh"; source "$(dirname "$0")/kitwait.sh"
S="$W/scripts/roseglade"; H="$BUILD/roseglade"; PY="$BUILD/venv/bin/python"; [ -x "$PY" ] || PY=python3
KC="$(dirname "$UPROJECT")/Content"
if pgrep -f '[S]hipping\.exe' >/dev/null; then echo "game is running - close it first" >&2; exit 1; fi
step() { echo; echo "=== rebuild_world: $* ($(date +%T))"; }
wait_kit() { kit_wait rebuild_world; }
bpgen() {   # bpgen <manifest> <raw log>   (as Dead Ollie's rebuild_world.sh)
  wait_kit
  "$ALTUI_DEV/scripts/ue.sh" "$UPROJECT" -run=TKA_BPGen.BPGen -manifest="$1" -unattended -nullrhi -nosplash -stdout > "$2" 2>&1 || true
  grep -E "BPGEN|Error:" "$2" | grep -v LogDerivedDataCache | sort -u | tail -8
  grep -q "BPGEN manifest ok" "$2" || { echo "BPGen: no 'manifest ok' in $2" >&2; exit 1; }
  ! grep -q "BPGEN FAILED" "$2" || { echo "BPGen: an asset failed in $2" >&2; exit 1; }
  ! grep -qE "errors=[1-9]|warnings=[1-9]|LogBlueprint: Error" "$2" || { echo "BPGen: errors or warnings in $2" >&2; exit 1; }
}
mkdir -p "$H"
step "2 textures";         "$PY" "$S/gen_textures.py"
step "3 terrain";          "$PY" "$S/terrain.py" "$H/land"
step "3c props";           "$PY" "$S/props.py" "$H/props.json"           # stage 6: pavilion, bench, seats, water (world)
step "3b treegen";         "$NODE" "$W/tools/treegen/generate.mjs" "$W/assets/roseglade/plants.json" "$H/treegen"     # cached per recipe and seed
step "4 blender sky";      blender -b --factory-startup --python-exit-code 1 --python "$W/tools/blender/roseglade_sky.py" -- "$H/fbx" | grep -E "SKY|Error|Traceback"
step "4b blender veg"
blender -b --factory-startup --python-exit-code 1 --python "$W/tools/blender/roseglade_veg.py" -- "$H/treegen" "$H/veg" "$W" > "$H/blender_veg.log" 2>&1 || { tail -20 "$H/blender_veg.log" >&2; exit 1; }
grep -E "VEG|Error|Traceback" "$H/blender_veg.log" | tail -12 || true
step "4d blender props";   blender -b --factory-startup --python-exit-code 1 --python "$W/tools/blender/roseglade_props.py" -- "$H/props.json" "$H/props" "$W" | grep -E "PROPS|Error|Traceback"
step "4c scatter";         "$PY" "$S/forest_scatter.py" "$H/scatter.json" "$H/veg/veg.json"   # reads veg.json for the rocks' sink
# the tests read the TreeGen packs and veg.json of 3b and 4b: they run after them, and none may skip
step "1 tests (after 3b, 4b)"; RG_REQUIRE_TREEGEN=1 "$PY" -m pytest -q -n "${RG_TEST_WORKERS:-10}" --basetemp="$H/pytest-tmp" "$W/tests"
step "5 map, plants, land material (grass), sky assets"; wait_kit
"$ALTUI_DEV/scripts/edtest.sh" "$S/create_map.py" "$S/veg_material.py" "$S/landscape_material.py" "$S/sky_assets.py" "$S/props_material.py"
step "5a veg check";       "$S/edrun.sh" "$S/veg_check.py"        # LOD screen sizes only read back right in a fresh editor
# create_map.py wipes all map actors: steps 6 to 8 always follow it
step "5b sky_bp + BPGen"
"$PY" "$S/sky_bp.py" "$H/bp"
rm -f "$KC/Mod/RoseGlade/Blueprints/BP_RG_Sky.uasset"                  # BPGen keeps existing components unchanged: start from nothing
bpgen "$H/bp/manifest.txt" "$H/bpgen_raw.log"
step "5c amu_options_bp + BPGen (AltMapsUI's start option)"
for f in S_AMU_Option BPI_AMU_Map; do
  [ -f "$KC/Mod/AltMapsUI/$f.uasset" ] || { echo "kit lacks /Game/Mod/AltMapsUI/$f.uasset: run AltMapsUI's own build first, with --no-deploy (in $ALTMAPSUI_DEV/scripts)" >&2; exit 1; }; done
"$PY" "$S/amu_options_bp.py" "$H/bp_amu"
rm -f "$KC/Mod/RoseGlade/Blueprints/BP_RG_StartOptions.uasset" "$KC/Mod/RoseGlade/AltMapsUI_Options.uasset"
bpgen "$H/bp_amu/manifest.txt" "$H/bpgen_amu_raw.log"
step "5d game_bp + BPGen (the bench's seats with the game's sitting)"
"$PY" "$S/game_bp.py" "$H/props.json" "$H/bp_game"
rm -f "$KC/Mod/RoseGlade/Blueprints/BP_RG_GameProps.uasset" "$KC/Project/Classes/Items/ItemComp_Sofa.uasset"   # BPGen keeps components; the kit's stub of the game's seat component
bpgen "$H/bp_game/manifest.txt" "$H/bpgen_game_raw.log"
step "6 landscape";        "$S/edrun.sh" "$S/import_land.py"
step "7 world";            "$S/edrun.sh" "$S/place_world.py"
step "7b forest";           "$S/edrun.sh" "$S/place_veg.py"
step "7d props";            "$S/edrun.sh" "$S/place_props.py"     # pavilion, bench, pond water, seats (BP_RG_GameProps)
step "7c grass bake";       "$S/edrun.sh" "$S/grass_bake.py"      # after every change to M_RG_Land or the ground; the cook cannot bake (NullRHI)
step "8 caption"
"$PY" "$S/caption.py"                 # band from the committed game screenshot assets/roseglade/caption_source.jpg (+ Nexus header)
wait_kit; "$ALTUI_DEV/scripts/edtest.sh" "$S/caption.py"
step "9 build";            "$S/build.sh" "$@"
echo "ROSEGLADE REBUILD OK"
