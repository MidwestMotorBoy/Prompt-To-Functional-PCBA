#!/bin/bash
# look.sh <run> [board name] [--place] [--check [findings.json]] [--prev=look.json]     (this is `layout.sh look`)
# look.sh <board.kicad_pcb> [outdir] [--check [findings.json]] [--prev=look.json]
# Picture review, the step that catches what the scores miss. Seconds, no KiCad.
#   (no option)  draw the review pictures and packet.md into <run>/look_<board>/ (board: latest of clean, rt, cu)
#   --place      placement only, from <run>/placement.json (after `layout.sh moves`): <run>/look_place/ with parts.png
#   --check      test the reviewer's findings.json against the board, cut a marked crop per finding, write
#                look.json (verdict) and todo.md (what to do about each finding). Exit 1 while a reject is open,
#                2 when findings.json is not usable
#   --prev=FILE  an earlier look.json of this design: its reject and fix findings go into the packet to be checked again
# The reviewer is a model (or person) that did not lay the board out: it reads packet.md, looks at every picture and
# writes findings.json in the same folder. Rubric: skills/layout-verify-and-grade/references/picture-review.md.
# `layout.sh grade` reads look_<board>/look.json: an open reject fails the gate line picture_review.
set -o pipefail
HERE=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
[ -z "$LAYOUT_RUN" ] && [ -n "$1" ] && [ ! -f "$1" ] && export LAYOUT_RUN=$1
[ -f "$HERE/../env.sh" ] && . "$HERE/../env.sh" >/dev/null 2>&1
PY=${PYTHON:-python3}
POS=(); PLACE=0; CHECK=0; PREV=""
for a in "$@"; do case $a in --place) PLACE=1;; --check) CHECK=1;; --prev=*) PREV=$a;; -h|--help) sed -n '2,14p' "$0"; exit 2;; --*) echo "unknown option $a"; exit 2;; *) POS+=("$a");; esac; done
[ ${#POS[@]} -ge 1 ] || { sed -n '2,14p' "$0"; exit 2; }
if [ -f "${POS[0]}" ] && [[ ${POS[0]} == *.kicad_pcb ]]; then
  IN=$(readlink -f "${POS[0]}"); NAME=$(basename "$IN" .kicad_pcb); OUT=$(dirname "$IN")/look_$NAME; FJ=""
  if [ $CHECK = 1 ]; then FJ=${POS[2]:-}; [ -n "${POS[1]:-}" ] && { if [[ ${POS[1]} == *.json ]]; then FJ=${POS[1]}; else OUT=${POS[1]}; fi; }
  else OUT=${POS[1]:-$OUT}; fi
else
  case ${POS[0]} in */*) R=${POS[0]};; *) R=$RUNS/${POS[0]};; esac
  [ -d "$R" ] || { echo "no board file or run folder: ${POS[0]}"; exit 2; }
  NAME=""; FJ=""
  for p in "${POS[@]:1}"; do if [[ $p == *.json ]]; then FJ=$p; else NAME=$p; fi; done
  if [ $PLACE = 1 ]; then
    [ -f "$R/placement.json" ] && [ -f "$R/base.e.json" ] || { echo "no $R/placement.json: run layout.sh moves first"; exit 2; }
    OUT=$R/look_place
  else
    if [ -z "$NAME" ]; then for b in clean pn rt cu; do [ -f "$R/$b.kicad_pcb" ] && { NAME=$b; break; }; done; fi
    IN=$R/$NAME.kicad_pcb; [ -f "$IN" ] || { echo "no $IN"; exit 2; }; OUT=$R/look_$NAME
  fi
fi
if [ $CHECK = 1 ]; then
  [ -f "$OUT/pics.json" ] || { echo "no pictures in $OUT: run look without --check first"; exit 2; }
  exec $PY "$HERE/look.py" check "$OUT" ${FJ:+"$FJ"}
fi
if [ $PLACE = 1 ]; then exec $PY "$HERE/look.py" render --placement "$R/base.e.json" "$R/placement.json" "$OUT" $PREV; fi
exec $PY "$HERE/look.py" render "$IN" "$OUT" $PREV
