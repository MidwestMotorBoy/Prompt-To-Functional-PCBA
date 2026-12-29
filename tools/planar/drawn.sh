#!/bin/bash
# drawn.sh <board.kicad_pcb> <job.json> [drawn.py options]: shorted-turn check, then inductance, resistance and turns from the finished copper. About 1 to 2 min a part.
set -e
B=$(readlink -f "$1"); J=$(readlink -f "$2"); shift 2; H=$(cd "$(dirname "$0")" && pwd); T=$(mktemp -d); chmod 777 "$T"; trap 'rm -rf "$T"' EXIT
cp "$B" "$T/b.kicad_pcb"; cp "$H/copper_items.py" "$T/"
docker run --rm -u 0 -v "$T":/w ${KICAD_IMAGE:-kicad/kicad:10.0} sh -c 'python3 /w/copper_items.py /w/b.kicad_pcb /w/items.json 2>&1 | grep -v -i swig; chmod a+rw /w/*'
RC=0; python3 "$H/short_check.py" "$T/items.json" || RC=1; python3 "$H/drawn.py" "$T/items.json" "$J" "$@" || RC=1; exit $RC
