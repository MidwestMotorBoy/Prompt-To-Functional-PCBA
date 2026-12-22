#!/bin/bash
# layout.sh nets <run> [REF | x0 y0 x1 y1]  ->  place/nets.py: the connections of a placement as text and pictures (seconds, no KiCad)
HERE=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
[ -n "$1" ] || { echo "usage: layout.sh nets <run> [REF | x0 y0 x1 y1] [--all] [--nopng]"; exit 1; }
[ -n "$LAYOUT_RUN" ] || export LAYOUT_RUN=$1
. "$HERE/../env.sh"; . "$HERE/common.sh"
case $1 in */*) R=$(cd "$1" 2>/dev/null && pwd);; *) R=$RUNS/$1;; esac
[ -f "$R/base.e.json" ] && [ -f "$R/placement.json" ] || { echo "no placement in ${R:-$1}: run layout.sh moves first"; exit 1; }
shift
exec python3 "$PLACE/nets.py" "$R/base.e.json" "$R/placement.json" "$R" "$@"
