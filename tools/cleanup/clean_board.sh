#!/bin/bash
# clean_board.sh <in.kicad_pcb> <out_dir> [template_dir]
#   The whole trace cleanup on one routed board, checked by KiCad:
#   dump (KiCad python) -> tclean.py -> refill zones + DRC -> any chain that DRC flags is put back as drawn -> repeat.
#   Netclasses and custom rules come from template_dir (default tools/score/template), as in grading.
#   Writes out_dir/clean.kicad_pcb (+ .kicad_pro/.kicad_dru), report.json, drc_before.json, drc_after.json, log.txt.
#   Needs docker with kicad/kicad:10.0 (KICAD_PY_IMAGE, else KICAD_IMAGE: it runs pcbnew, which KiCad 11 does not ship),
#   python3 with shapely and numpy.
set -eo pipefail
IN=$(readlink -f "$1"); OUT=$(mkdir -p "$2" && readlink -f "$2"); HERE=$(dirname $(readlink -f "$0"))
TPL=${3:-$HERE/../score/template}
K="docker run --rm -u 0 -v $OUT:/w -w /w ${KICAD_PY_IMAGE:-${KICAD_IMAGE:-kicad/kicad:10.0}}"
cd $OUT
cp $IN orig.kicad_pcb; for f in orig clean; do cp $TPL/board.kicad_pro $f.kicad_pro; cp $TPL/board.kicad_dru $f.kicad_dru; done
cp $HERE/cl_dump.py .
log() { echo "[clean] $(date +%H:%M:%S) $*" | tee -a log.txt; }
log "dump + DRC of the input"
$K sh -c "python3 cl_dump.py orig.kicad_pcb dump.json 2>&1 | grep -v swig; kicad-cli pcb drc --severity-all --format json -o drc_before.json orig.kicad_pcb >/dev/null 2>&1" | tee -a log.txt
: > revert.txt
for round in 1 2 3 4 5 6; do
  log "tclean round $round ($(wc -w < revert.txt) chains held back)"
  python3 $HERE/tclean.py orig.kicad_pcb dump.json clean.kicad_pcb --pro orig.kicad_pro --report report.json --revert revert.txt 2>&1 | tee -a log.txt
  log "refill zones + DRC"
  $K sh -c "kicad-cli pcb drc --refill-zones --save-board --severity-all --format json -o drc_after.json clean.kicad_pcb >/dev/null 2>&1"
  python3 $HERE/drcdiff.py drc_before.json drc_after.json | tee -a log.txt
  N=$(python3 $HERE/drc_revert.py drc_before.json drc_after.json report.json revert.txt)
  log "chains to hold back: $N"
  [ "$N" = "0" ] && break
done
log done
