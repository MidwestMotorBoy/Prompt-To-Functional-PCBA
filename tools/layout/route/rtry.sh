#!/bin/bash
# rtry.sh <run> <route_plan file> [--metric=loss|quiet|opens|tidy] [--keep] [--name=NEW]   (layout.sh rtry)
#   try a route plan (route/eplan.py) on a routed run: fork, route only the nets the plan names (--keep the rest),
#   score, compare with the run; one line RTRY KEEP|REVERT; exit 0 for KEEP. See route/rtry.py.
HERE=$(cd "$(dirname "$0")" && pwd); . "$HERE/../env.sh"
exec python3 "$HERE/rtry.py" "$@"
