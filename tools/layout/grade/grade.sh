#!/bin/bash
# grade.sh <board.kicad_pcb> [outdir] [options]      grade one routed board (outdir default: <board dir>/grade_<name>)
# grade.sh <run> [board name] [options]              grade $RUNS/<run>/<board>.kicad_pcb (default: latest of clean, rt,
#                                                    cu) into $RUNS/<run>/grade_<board>/   (this is `layout.sh grade`)
# options: [--hot] [--no-coup] [--tag NAME] [--jobs N] [--look look.json] [--need-look]
#          [--placement-points P] [--cost-usd USD] [--reuse-points R] [--ref-usd 77] [--allow-open 3V3:L201]
# Grades the board with its own copper and saved fills. Netclasses and custom DRC rules always come from the board
# pack's template (BOARD_TEMPLATE_DIR: its .kicad_pro and .kicad_dru), whatever the board's own project says.
# The picture review (layout.sh look -> <board dir>/look_<name>/look.json, or --look FILE) adds the gate line
# picture_review; --need-look makes the gate incomplete without one.
# Writes in outdir: gate.json, metrics.json, score.json, score.md, timing.json, place.png, tracks.png,
# cu_<layer>.png, proxies.txt, plus the raw solver outputs (drc*.json, dc.json, thermal.json, hot.json, hot_gate.log,
# clean_/tidy_/expo_/coup_/coup_sum_<tag>.json and their logs).
# Environment (all optional; tools/layout/env.sh and the board pack's board.sh are sourced first when present):
#   REPO               repo root (default: three folders above this script)
#   GRADE_COMPARE      solver folder with board.py, peec.py, loops.py, coup.py, coup_post.py, victims.py
#                      (default $REPO/tools/battery-bank/groundup/compare)
#   BOARD_CONSTRAINTS, BOARD_NETLIST, BOARD_TEMPLATE_DIR, HOT_LOOPS   from the board pack (board.sh; required, no default)
#   GRADE_LIMITS       limits dir for the hot-loop gate (pack; default designs/<x>/limits beside the constraints'
#                      designs/<x>/out; map = <dir>map.json). Without one the gate line says the limits are missing
#   GRADE_PAIRS        placement-proxy pairs file (pack grade_pairs.json; none: no pair lines)
#   PLACE_RULES        placement rules (pack place_rules.json): the top_side_only gate line
#   RUBRIC, COUP_GROUPS, COUP_VICTIMS, GRADE_ALLOW_OPEN, POWER_PARTS   pack values (tools/layout/docs/board-pack.md)
#   BOARD_BUDGETS      the design's budgets.json (default: beside the design's out/ folder; tools/layout/docs/budgets.md):
#                      points against the design's own limits, operating modes of the DC loss, layout rules
#                      (rules_check.py -> rules.json, rules.txt; gate line design_rules, line Rules /10)
#   template/hand_hot.json of the pack: optional reference loops for the hot-loop table
#   KICAD_MODE         docker (default, image $KICAD_IMAGE, default kicad/kicad:10.0) or native (kicad-cli and
#                      $KICAD_PY, a python that imports pcbnew, on PATH)
#   COUP_RASTER        coupling raster, default edge (calibrated); peec reproduces grades stored before 2026-12-06
#   PYTHON             python for the solvers (default python3; numpy scipy shapely pyamg pillow matplotlib)
{   # whole script in one block: bash parses it before running, so editing this file cannot break a running grade
set -o pipefail
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
[ -f "$HERE/../env.sh" ] && . "$HERE/../env.sh" >/dev/null 2>&1
REPO=${REPO:-$(cd "$HERE/../../.." && pwd)}
T=$REPO/tools
COMPARE=${GRADE_COMPARE:-$T/battery-bank/groundup/compare}
C=${BOARD_CONSTRAINTS:-}; NETLIST=${BOARD_NETLIST:-}; TPL=${BOARD_TEMPLATE_DIR:-}; LIMITS=${GRADE_LIMITS:-}
[ -f "$C" ] && [ -f "$NETLIST" ] && [ -f "$TPL/board.kicad_pro" ] || { echo "grade: the board pack must give BOARD_CONSTRAINTS, BOARD_NETLIST and BOARD_TEMPLATE_DIR (got '$C' '$NETLIST' '$TPL'; ${PACK_NOTE:-no pack})"; exit 2; }
echo "[grade] ${PACK_NOTE:-board pack $(basename "${BOARD:-?}")}"
PY=${PYTHON:-python3}
KICAD_MODE=${KICAD_MODE:-docker}
KICAD_IMAGE=${KICAD_IMAGE:-kicad/kicad:10.0}
KICAD_PY_IMAGE=${KICAD_PY_IMAGE:-$KICAD_IMAGE}    # pcbnew steps (env.sh: kicad/kicad:10.0 when KICAD_IMAGE is KiCad 11)
KICAD_PY=${KICAD_PY:-python3}
RUNS=${RUNS:-${LAYOUT_RUNS:-$(cd "$REPO/.." && pwd)/runs}}

usage() { sed -n '2,6p' "$0"; exit 2; }
POS=(); HOT=0; COUP=1; TAG=""; JOBS=1; SCOREARGS=()
while [ $# -gt 0 ]; do
  case $1 in
    --hot) HOT=1;; --no-coup) COUP=0;;
    --tag) TAG=$2; shift;; --jobs) JOBS=$2; shift;;
    --placement-points|--cost-usd|--reuse-points|--ref-usd|--allow-open) SCOREARGS+=("$1" "$2"); shift;;
    --look) LOOK=$(readlink -f "$2"); shift;; --need-look) SCOREARGS+=(--need-look);;
    -h|--help) usage;;
    --*) echo "unknown option $1"; usage;;
    *) POS+=("$1");;
  esac; shift
done
[ ${#POS[@]} -ge 1 ] || usage
if [ -f "${POS[0]}" ]; then                       # board mode
  IN=$(readlink -f "${POS[0]}"); NAME=$(basename "$IN" .kicad_pcb)
  OUT=${POS[1]:-$(dirname "$IN")/grade_$NAME}
else                                              # run mode
  case ${POS[0]} in */*) R=${POS[0]};; *) R=$RUNS/${POS[0]};; esac
  [ -d "$R" ] || { echo "no board file or run folder: ${POS[0]}"; exit 2; }
  NAME=${POS[1]:-}; if [ -z "$NAME" ]; then for b in clean pn rt cu; do [ -f "$R/$b.kicad_pcb" ] && { NAME=$b; break; }; done; fi
  IN=$(readlink -f "$R/$NAME.kicad_pcb"); OUT=$R/grade_$NAME
  [ -f "$IN" ] || { echo "no $R/$NAME.kicad_pcb"; exit 2; }
  TAG=${TAG:-$(basename "$R")_$NAME}
fi
LOOK=${LOOK:-$(dirname "$IN")/look_$NAME/look.json}   # the picture review of this board, when there is one (layout.sh look)
[ -f "$LOOK" ] && SCOREARGS+=(--look "$LOOK")
TAG=${TAG:-$NAME}
mkdir -p "$OUT"; OUT=$(readlink -f "$OUT"); cd "$OUT" || exit 2
export PYTHONPATH="$COMPARE${PYTHONPATH:+:$PYTHONPATH}"
T0=$(date +%s); declare -A TS
log() { echo "[grade $TAG] $(date +%H:%M:%S) $*"; }
step() { TS[$1]=$(( $(date +%s) - ${TS0:-$T0} )); TS0=$(date +%s); }
TS0=$T0

rm -f gate.json score.json score.md metrics.json timing.json drc.json drc_refill.json cu.json dc.json dc.modes.json rules.json rules.txt rules.log thermal.json loss.npz hot.json hot_gate.json hot_gate.log hot_part_*.log \
      viapad.json clean_*.json tidy_*.json expo_*.json coup_*.json proxies.txt proxies.json place.png tracks.png cu_*.png   # never mix in an older grade
cp "$IN" cu.kicad_pcb; cp "$TPL/board.kicad_pro" cu.kicad_pro; cp "$TPL/board.kicad_dru" cu.kicad_dru
cp cu.kicad_pcb rf.kicad_pcb; cp cu.kicad_pro rf.kicad_pro; cp cu.kicad_dru rf.kicad_dru
cp "$T/copper/cu_dump.py" .
KCLI="kicad-cli pcb drc --severity-all --format json -o drc.json cu.kicad_pcb >/dev/null 2>&1; \
 kicad-cli pcb drc --refill-zones --save-board --severity-all --format json -o drc_refill.json rf.kicad_pcb >/dev/null 2>&1"
KPY="python3 cu_dump.py cu.kicad_pcb cu.json 2>&1 | grep -v swig"   # rf.kicad_pcb is not read again: KiCad 11 may save it
KCMD="$KCLI; $KPY"
[ "$KICAD_MODE" = native ] && KCMD=${KCMD//python3 /$KICAD_PY }
log "drc (saved fills, refilled) + copper dump [$KICAD_MODE]"
if [ "$KICAD_MODE" = native ]; then sh -c "$KCMD"
elif [ "$KICAD_PY_IMAGE" = "$KICAD_IMAGE" ]; then docker run --rm -u 0 -v "$OUT":/w -w /w "$KICAD_IMAGE" sh -c "$KCMD; chown -R $(id -u):$(id -g) /w"
else docker run --rm -u 0 -v "$OUT":/w -w /w "$KICAD_IMAGE" sh -c "$KCLI; chown -R $(id -u):$(id -g) /w"
  docker run --rm -u 0 -v "$OUT":/w -w /w "$KICAD_PY_IMAGE" sh -c "$KPY; chown -R $(id -u):$(id -g) /w"; fi
[ -s drc.json ] && [ -s cu.json ] || { log "KiCad step failed (drc.json / cu.json missing)"; exit 1; }
step drc

log "dc loss + thermal"
$PY "$T/copper/dc_score.py" cu.kicad_pcb cu.json "$C" dc.json --lossmap=loss.npz > dc.log 2>&1 || log "dc_score failed, see dc.log"
$PY "$T/copper/thermal.py" cu.kicad_pcb cu.json "$C" loss.npz thermal.json > thermal.log 2>&1 || log "thermal failed, see thermal.log"
step dc_thermal

log "renders"
for L in $($PY -c "import json,sys; print(' '.join(json.load(open('cu.json'))['layers']))"); do $PY "$T/copper/render.py" cu.kicad_pcb cu.json cu_${L%%.*}.png $L - 10 > /dev/null 2>&1; done
PCB=$OUT/cu.kicad_pcb TAG=$TAG OUT=$OUT $PY "$HERE/render2.py" > render.log 2>&1 && mv -f place_$TAG.png place.png && mv -f tracks_$TAG.png tracks.png
step renders

log "cleanliness (clean, stairs, tidy) + switch-node exposure"
PCB=$OUT/cu.kicad_pcb TAG=$TAG PRO=$TPL/board.kicad_pro $PY "$HERE/clean.py" > clean.log 2>&1 || log "clean.py failed"
PCB=$OUT/cu.kicad_pcb TAG=$TAG $PY "$HERE/tidy.py" 40 > tidy.log 2>&1 || log "tidy.py failed"
PCB=$OUT/cu.kicad_pcb TAG=$TAG $PY "$HERE/expo.py" > expo.log 2>&1 || log "expo.py failed"
PCB=$OUT/cu.kicad_pcb $PY "$HERE/place_proxy.py" ${GRADE_PAIRS:+"$GRADE_PAIRS"} > proxies.txt 2>&1 || log "place_proxy.py failed"
BUD=$($PY -c "import sys; sys.path.insert(0, sys.argv[1]); import boardpack; print(boardpack.budgets_path() or '')" "$T/copper" 2>/dev/null)
if [ -n "$BUD" ]; then
  log "budgets of the design: $BUD"
  if $PY -c "import json,sys; sys.exit(0 if json.load(open(sys.argv[1])).get('rules') else 1)" "$BUD" 2>/dev/null; then
    $PY "$HERE/rules_check.py" cu.kicad_pcb "$BUD" --constraints "$C" --out rules.json > rules.txt 2> rules.log; RC=$?
    [ $RC -le 1 ] || log "rules_check.py failed (exit $RC), see rules.log"
    sed 's/^/  /' rules.txt
  fi
fi
$PY "$HERE/../helpers/viapad.py" --dump=cu.json --pcb=cu.kicad_pcb --out=viapad.json > viapad.log 2>&1 && log "$(tail -1 viapad.log)" || log "viapad.py failed, see viapad.log"
step clean_expo

if [ $COUP = 1 ]; then
  log "coupling field solve, one per switch group (board pack COUP_GROUPS or the constraints' switching nets)"
  rm -f coup_$TAG.json
  PCB=$OUT/cu.kicad_pcb TAG=$TAG $PY "$COMPARE/coup.py" > coup.log 2>&1 || log "coup.py failed, see coup.log"
  (cd "$OUT" && PCB=$OUT/cu.kicad_pcb TAG=$TAG $PY "$COMPARE/coup_post.py" > coup_post.log 2>&1) || log "coup_post.py failed"
  step coupling
fi

if [ $HOT = 1 ]; then
  log "hot loops (3-D loop solver), $JOBS job(s)"
  rm -f hot_part_*.log hot_part_*.out
  if [ -n "${HOT_LOOPS:-}" ]; then IFS=';' read -ra LOOPS <<< "$HOT_LOOPS"
  else mapfile -t LOOPS < <($PY -c "import json,sys; print('\n'.join(json.load(open(sys.argv[1])).get('hot_loops', {})))" "$C"); fi
  if [ ${#LOOPS[@]} -eq 0 ] || [ -z "${LOOPS[0]}" ]; then log "no hot loops declared for this board: nothing to solve"; else
  i=0
  for L in "${LOOPS[@]}"; do
    i=$((i+1))
    ( PCB=cu.kicad_pcb OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 $PY "$T/floorplan/hot_score.py" "$C" "$L" > hot_part_$i.out 2>&1; grep -F -- "$L {" hot_part_$i.out | tail -1 > hot_part_$i.log ) &
    while [ "$(jobs -rp | wc -l)" -ge "$JOBS" ]; do sleep 2; done
  done
  wait
  for f in hot_part_*.out; do [ -s "${f%.out}.log" ] || log "loop solve failed for one loop ($f): $(tail -1 "$f")"; done
  $PY - <<'P'
import json, glob
out = {}
for f in sorted(glob.glob('hot_part_*.log')):
    for l in open(f):
        if ' {' in l:
            k, v = l.split(' {', 1); out[k] = json.loads('{' + v)
json.dump(out, open('hot.json', 'w'), indent=1)
print(len(out), 'loops solved')
P
  HREF=""; [ -s "$TPL/hand_hot.json" ] && HREF=$TPL/hand_hot.json     # reference loops (optional)
  if [ -n "$LIMITS" ] && [ -f "${LIMITS%/}map.json" ]; then
    (cd "$REPO" && $PY tools/floorplan/power_gate.py "$C" "$NETLIST" "${LIMITS%/}" "${LIMITS%/}map.json" "$OUT/hot.json" $HREF) > hot_gate.log 2>&1
  else echo "no part limits for the hot-loop gate: the board pack's GRADE_LIMITS ('$LIMITS') has no <dir>map.json" > hot_gate.log; log "hot-loop gate: no limits (GRADE_LIMITS)"; fi
  fi
  step hot
fi

PLACE_RULES=${PLACE_RULES:-} $PY "$HERE/metrics.py" "$OUT" "$TAG" > metrics.log 2>&1 || log "metrics.py failed, see metrics.log"
$PY "$HERE/score.py" "$OUT" "${SCOREARGS[@]}" > score.log 2>&1 || log "score.py failed, see score.log"
step score
{ echo "{"; for k in "${!TS[@]}"; do echo "  \"$k\": ${TS[$k]},"; done; echo "  \"total\": $(( $(date +%s) - T0 ))"; echo "}"; } > timing.json
cat score.md
log "done in $(( $(date +%s) - T0 )) s -> $OUT (gate.json score.json metrics.json place.png tracks.png proxies.txt)"
exit
}
