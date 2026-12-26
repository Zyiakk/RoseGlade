#!/bin/bash
# Wind check: the cameras of a shots file twice, RG_TIME seconds of world time apart, in a running editor, then the share of pixels that
# moved (and a _diff.png per camera). Usage: RG_SHOTS=<file> RG_OUT=<dir> [RG_TIME=1] scripts/roseglade/wind_probe.sh. Needs the game closed.
set -eo pipefail; source "$(dirname "$0")/../../config.sh"; source "$(dirname "$0")/kitwait.sh"
if pgrep -f '[S]hipping\.exe' >/dev/null; then echo "game is running - close it first" >&2; exit 1; fi
kit_wait wind_probe
OUT="$(readlink -m "${RG_OUT:-$BUILD/roseglade/wind}")"; mkdir -p "$OUT"; RG_SHOTS="$(readlink -f "${RG_SHOTS:?RG_SHOTS: a shots file}")"
S="$(dirname "$(readlink -f "$0")")"
LOG="$(timeout 600 systemd-run --user --scope -q -E RG_OUT="$OUT" -E RG_SHOTS="$RG_SHOTS" -E RG_TIME="${RG_TIME:-1}" "$ENGINE/Engine/Binaries/Linux/UE4Editor" "$UPROJECT" \
  "-ExecCmds=py $S/wind_probe.py" -RenderOffscreen "-ini:Engine:[DevOptions.Shaders]:bAllowAsynchronousShaderCompiling=False" -unattended -nosplash -nosound -stdout 2>&1 \
  | grep -E "WINDPROBE|LogPython: Error|Traceback" | grep -v DerivedData || true)"
echo "$LOG"
grep -q "WINDPROBE DONE" <<< "$LOG" || { echo "wind_probe: no WINDPROBE DONE" >&2; exit 1; }
"$BUILD/venv/bin/python" - "$OUT" <<'P'
import glob, os, sys
import numpy as np
from PIL import Image
d = sys.argv[1]
for a in sorted(glob.glob(d + "/*_a.png")):
    b = a[:-6] + "_b.png"
    if not os.path.exists(b): print("no", b); continue
    x, y = (np.asarray(Image.open(p).convert("RGB"), np.float32) for p in (a, b)); m = np.abs(x - y).max(-1)
    Image.fromarray(np.clip(m * 4, 0, 255).astype(np.uint8)).save(a[:-6] + "_diff.png")
    print("%-18s changed >8/255: %5.2f%%  mean %.3f  max %.0f" % (os.path.basename(a)[:-6], (m > 8).mean() * 100, m.mean(), m.max()))
P
