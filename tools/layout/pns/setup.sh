#!/bin/bash
# setup.sh: what `layout.sh pns` needs on a fresh container (idempotent, about 30 s):
#   - a python venv at PNS_VENV (default ~/.cache/layout-pns/venv) with kicad-python 0.9.3 (kipy, the IPC API client)
#     and python-xlib (XTEST keys and clicks: there is no xdotool); pip only, pypi is reachable through the proxy
#   - Xvfb on the host (/usr/bin/Xvfb; pcbnew in docker draws on it through /tmp/.X11-unix; apt inside the KiCad
#     image is blocked by the proxy, so the X server cannot live in the container)
#   - docker with the image KICAD_IMAGE (kicad/kicad:10.0); the daemon is started if it is not running
set -e
: "${PNS_VENV:=$HOME/.cache/layout-pns/venv}"
if [ ! -x "$PNS_VENV/bin/python" ] || ! "$PNS_VENV/bin/python" -c "import kipy, Xlib" 2>/dev/null; then
  python3 -m venv "$PNS_VENV"; "$PNS_VENV/bin/pip" install -q -r "$(dirname "$0")/requirements.txt"; fi
command -v Xvfb >/dev/null || { echo "no Xvfb on the host: install the xvfb package (apt-get install -y xvfb)"; exit 1; }
docker info >/dev/null 2>&1 || { (sudo dockerd >/tmp/dockerd.log 2>&1 &); sleep 5; }
I=${PNS_IMAGE:-${KICAD_PY_IMAGE:-${KICAD_IMAGE:-kicad/kicad:10.0}}}; docker image inspect $I >/dev/null 2>&1 || docker pull $I
echo "pns setup ok: $PNS_VENV"
