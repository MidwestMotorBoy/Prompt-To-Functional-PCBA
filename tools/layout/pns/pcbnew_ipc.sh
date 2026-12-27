#!/bin/bash
# pcbnew_ipc.sh start <work dir> <board file> <display number> [router mode: walk|shove]
# pcbnew_ipc.sh stop  <display number>      (stopx also ends the Xvfb)
#   Runs KiCad 10 pcbnew (docker $KICAD_IMAGE, default kicad/kicad:10.0) with the IPC API server on, drawing on a host
#   Xvfb :<display>. <work dir> is mounted at /w and must hold <board file> (+ .kicad_pro/.kicad_dru beside it); the API
#   socket lands in <work dir>/sock/api.sock and the client connects to ipc://<work dir>/sock/api.sock.
#   The KiCad config is a copy of pns/kicad-config/10.0 (first-run wizard dismissed, API server on) in
#   <work dir>/kicad-config, with the router mode set: walk = Walk around (pcbnew.json tools.pns.mode 2), shove = 1.
#   Waits until the API answers with the board loaded (prints the socket) or fails after PNS_START_TIMEOUT s (90).
#   Container name kpns-<display>; CPU limit PNS_CPUS (2).
set -o pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
# image: PNS_IMAGE, else KICAD_PY_IMAGE (env.sh: kicad/kicad:10.0 when KICAD_IMAGE is KiCad 11: pns_close.py refills with
# pcbnew python, and KiCad 10 cannot read a board a KiCad 11 pcbnew saved), else KICAD_IMAGE. A KiCad 11 GUI does run
# here (PNS_IMAGE=kicad/kicad:11.0.x, KICAD_PY_IMAGE likewise has no pcbnew then): its settings folder is 11.0
IMG=${PNS_IMAGE:-${KICAD_PY_IMAGE:-${KICAD_IMAGE:-kicad/kicad:10.0}}}; PY=${PNS_PY:-${PNS_VENV:-$HOME/.cache/layout-pns/venv}/bin/python}
case $1 in
stop) docker rm -f kpns-$2 >/dev/null 2>&1; exit 0;;
stopx) docker rm -f kpns-$2 >/dev/null 2>&1; pkill -f "Xvfb :$2 " 2>/dev/null; rm -f /tmp/.X$2-lock; exit 0;;
start) ;;
*) sed -n '2,10p' "$0"; exit 1;;
esac
W=$(cd "$2" && pwd) || exit 1; PCB=$3; N=$4; MODE=${5:-walk}
[ -f "$W/$PCB" ] || { echo "no $W/$PCB"; exit 1; }
SOCK=$W/sock; CFG=$W/kicad-config
mkdir -p "$SOCK"; rm -rf "$CFG"; mkdir -p "$CFG"
M=2; [ "$MODE" = shove ] && M=1
for V in 10.0 11.0; do   # KiCad reads the folder of its own major version
cp -r "$HERE/kicad-config/10.0" "$CFG/$V"
python3 - "$CFG/$V/pcbnew.json" "$M" <<'P'
import json, sys
p, m = sys.argv[1], int(sys.argv[2]); d = json.load(open(p))
d['tools']['pns']['mode'] = m; d['system']['file_history'] = []
json.dump(d, open(p, 'w'), indent=2)
P
for t in fp-lib-table sym-lib-table; do
  if [ -f "$HERE/kicad-config/.$t" ]; then cp "$HERE/kicad-config/.$t" "$CFG/$V/$t"
  else docker run --rm "$IMG" sh -c "cat /home/kicad/.config/kicad/$V/$t" > "$CFG/$V/$t" 2>/dev/null; fi
done
done
rm -f "$W"/~*.lck   # a lock left by a killed pcbnew opens an 'already open' dialog that blocks the load
chown -R 1000:1000 "$SOCK" "$CFG" "$W" 2>/dev/null; rm -f "$SOCK"/api.sock "$SOCK"/api.lock
if ! pgrep -f "Xvfb :$N " >/dev/null; then rm -f /tmp/.X$N-lock /tmp/.X11-unix/X$N; (Xvfb :$N -screen 0 1920x1080x24 -ac -nolisten tcp >/dev/null 2>&1 &); sleep 1; fi
docker rm -f kpns-$N >/dev/null 2>&1
docker run -d --name kpns-$N --cpus ${PNS_CPUS:-2} -e DISPLAY=:$N -v /tmp/.X11-unix:/tmp/.X11-unix -v "$CFG":/home/kicad/.config/kicad \
  -v "$SOCK":/tmp/kicad -v "$W":/w -w /w "$IMG" pcbnew "/w/$PCB" >/dev/null || { echo "docker run failed"; exit 1; }
"$PY" - "ipc://$SOCK/api.sock" "${PNS_START_TIMEOUT:-90}" <<'P' || { echo "pcbnew did not answer; docker logs kpns-$N:"; docker logs kpns-$N 2>&1 | tail -5; exit 1; }
import sys, time, os
from kipy import KiCad
sock, tmo = sys.argv[1], float(sys.argv[2]); t0 = time.time()
while time.time() - t0 < tmo:
    if os.path.exists(sock[6:]):
        try:
            k = KiCad(socket_path=sock, timeout_ms=5000); b = k.get_board()
            if len(b.get_footprints()) > 0: sys.exit(0)
        except Exception: pass
    time.sleep(0.5)
sys.exit(1)
P
echo "ipc://$SOCK/api.sock"
