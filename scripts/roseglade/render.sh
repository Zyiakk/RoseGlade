#!/bin/bash
# Renders a shots file in the full editor (offscreen) and tonemaps the .hdr shots to .png like the map's auto exposure (RG_PP: sky_data.EXPOSURE_*).
# Env: RG_SHOTS (shots file, relative to the current directory or absolute; default scripts/roseglade/shots/shots_glade.json), RG_MAP,
# RG_OUT (default build/roseglade/shots), RG_EV (exposure), RG_PPV (off: map post process volumes off). A shot's "tod" sets the sky's time.
set -eo pipefail; source "$(dirname "$0")/../../config.sh"; source "$(dirname "$0")/kitwait.sh"
if pgrep -f '[S]hipping\.exe' >/dev/null; then echo "game is running - close it first" >&2; exit 1; fi
kit_wait render
[ -z "$RG_SHOTS" ] || RG_SHOTS="$(readlink -f "$RG_SHOTS")"
# OUT absolute: the editor runs in the engine's binary folder
OUT="$(readlink -m "${RG_OUT:-$BUILD/roseglade/shots}")"; PY="$BUILD/venv/bin/python"; [ -x "$PY" ] || PY=python3
ED="$ENGINE/Engine/Binaries/Linux/UE4Editor"
LOG="$(timeout 900 systemd-run --user --scope -q -E RG_MAP="$RG_MAP" -E RG_OUT="$OUT" -E RG_SHOTS="$RG_SHOTS" -E RG_EV="$RG_EV" -E RG_PPV="$RG_PPV" \
  "$ED" "$UPROJECT" -ExecutePythonScript="$(dirname "$(readlink -f "$0")")/render.py" -RenderOffscreen "-ini:Engine:[DevOptions.Shaders]:bAllowAsynchronousShaderCompiling=False" -unattended -nosplash -nosound -stdout 2>&1 \
  | grep -E "SCRENDER|LogPython: Error|Traceback|Error:" | grep -v LogDerivedDataCache || true)"
echo "$LOG"
grep -q "SCRENDER DONE" <<< "$LOG" || { echo "render: no SCRENDER DONE" >&2; exit 1; }
"$PY" "$W/scripts/roseglade/tonemap.py" "$OUT" --map
