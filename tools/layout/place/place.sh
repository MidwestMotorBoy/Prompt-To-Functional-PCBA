#!/bin/bash
# place.sh <subcommand> ...      placement subcommands (layout.sh calls these; each also runs on its own)
#   pinmap <REF...> [run]            which pad is on which side, with nets (in <run>'s placement, else the template)
#   moves <run> <moves.txt>          moves -> <run>/placement.json (eplace.py) + overlap / off-board lines
#   apply <run>  (layout.sh apply-place) <run>/placement.json -> <run>/bare.kicad_pcb (template, parts moved and flipped,
#                                    copper stripped) with KiCad; then <run>/bare.place.json (dump of what KiCad made)
#   check-place <run|board.kicad_pcb> [--refs=U401,...]
#                                    placement check -> <run>/placecheck.txt, placecheck.json; prints FAIL lines,
#                                    the first WARN lines (WALLED and FRONT as one count each when there are 10
#                                    or more of the kind) and the PLACECHECK summary
#   render-place <run|board.kicad_pcb> [--window=x0,y0,x1,y1] [--out=file.png]
#                                    picture -> <run>/place.png (a --window crop: place_<x0>_<y0>_<x1>_<y1>.png); power
#                                    parts in colour, FAIL parts red, WARN parts magenta (runs the check first)
#   sites <run> [--trial] [--cu] [--jobs=N]
#                                    via-site and escape check with the router's own rules, about 1 min, no KiCad:
#                                    FAIL SHUTIN (a net with no path on its own), WARN NOSITE (a pin whose via sites its
#                                    neighbours use up); --trial adds a trial route of the signals (WARN BOXED, +2 min);
#                                    --cu tests the planned board <run>/cu.e.json (hand copper counts) -> <run>/sites.txt
#   For a board file the outputs go beside it as <name>.placecheck.*, <name>.place.png.
#   block <run> <REF | section | x0,y0,x1,y1> [--cu] [--nofix]
#                                    trial route of one block right after you place it (about 1 min): every pin left
#                                    open, why, and tested moves that close it (FIX lines to paste) -> <run>/block.txt
#   flow <run> [--min_a=0.5]         macro view: sections, power trees between them, data links between blocks ->
#                                    <run>/flow.png; WARN CROSS / THROUGH / REPEAT (see flow.py), seconds
#   parts <run> [section name | REF ... | --unplaced]
#                                    the schematic for placing: sections and their parts, what each pad connects to,
#                                    which pin a capacitor serves, what is still beside the board
#   yard <run> x0,y0,x1,y1 [--side=F]  can planned power copper leak into an escape yard
#   loose <run>                      power pads off the planned copper although power_open is empty (needs dc.json)
# A <run> is a folder name under $RUNS or a path. A board file is dumped with KiCad first (<board>.place.json) and its
# placement relative to the template written beside it (<board>.placement.json, fromboard.py).
set -o pipefail
HERE=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
if [ -z "$LAYOUT_RUN" ] && [ "$1" = pinmap ]; then for _a in "${@:2}"; do if [ -d "${RUNS:-${LAYOUT_RUNS:-/nonexistent}}/$_a" ] || [[ $_a == */* && -d $_a ]]; then export LAYOUT_RUN=$_a; fi; done
elif [ -z "$LAYOUT_RUN" ] && [ -n "$2" ]; then export LAYOUT_RUN=$2; fi
. "$HERE/../env.sh"; . "$HERE/common.sh"
sub=$1; shift
rundir() { case $1 in */*) mkdir -p "$1" && (cd "$1" && pwd);; *) echo "$RUNS/$1";; esac; }
# src <run|board>: sets BASE, PL (placement or empty), OUTD (folder for outputs), TAG
src() {
  local a=$1
  if [[ $a == *.kicad_pcb ]]; then
    [ -f "$a" ] || { echo "no board $a" >&2; exit 1; }
    local d=${a%.kicad_pcb}.place.json; PL=${a%.kicad_pcb}.placement.json
    [ -s "$d" ] && [ "$d" -nt "$a" ] || place_dump "$a" "$d" || exit 1
    BASE=$(place_base) || exit 1; python3 "$PLACE/fromboard.py" "$BASE" "$d" "$PL" >&2 || exit 1
    OUTD=$(cd "$(dirname "$a")" && pwd); TAG=$(basename "${a%.kicad_pcb}"); PRE=$TAG.
  else
    OUTD=$(rundir "$a"); [ -d "$OUTD" ] || { echo "no run folder $OUTD" >&2; exit 1; }
    if [ -f "$OUTD/base.e.json" ]; then BASE=$OUTD/base.e.json; else BASE=$(place_base) || exit 1; fi
    PL=$OUTD/placement.json; [ -f "$PL" ] || PL=""; TAG=$(basename "$OUTD"); PRE=""
  fi
}
case $sub in
  pinmap)
    refs=(); run=""
    for x in "$@"; do if [ -d "$RUNS/$x" ] || [[ $x == */* && -d $x ]]; then run=$(rundir "$x"); else refs+=("$x"); fi; done
    if [ -n "$run" ] && [ -f "$run/base.e.json" ]; then BASE=$run/base.e.json; else BASE=$(place_base) || exit 1; fi
    PL=""; [ -n "$run" ] && [ -f "$run/placement.json" ] && PL=$run/placement.json
    python3 "$PLACE/pinmap.py" "$BASE" ${PL:+--p "$PL"} "${refs[@]}" ;;
  moves)
    O=$(rundir "$1"); mkdir -p "$O"; [ "$(readlink -f "$2")" = "$O/moves.txt" ] || cp "$2" "$O/moves.txt"
    BASE=$(place_base) || exit 1
    python3 "$PLACE/eplace.py" "$BASE" "$O/moves.txt" "$O/placement.json" ;;
  apply)
    O=$(rundir "$1"); TPL=$BOARD_TEMPLATE_DIR
    cp "$TPL/board.kicad_pcb" "$O/in.kicad_pcb"; for e in kicad_pro kicad_dru; do cp "$TPL/board.$e" "$O/bare.$e"; done
    cp "$PLACE/apply.py" "$O/"; [ -f "$O/placement.json" ] || echo '{}' > "$O/placement.json"
    kicad_run "$O" "python3 apply.py in.kicad_pcb bare.kicad_pcb placement.json --strip 2>&1 | grep -v swig" || exit 1
    place_dump "$O/bare.kicad_pcb" "$O/bare.place.json" ;;
  check-place)
    src "$1"; shift
    CK=$OUTD/${PRE}placecheck
    python3 "$PLACE/pcheck.py" "$BASE" $PL --json="$CK.json" "$@" > "$CK.txt"; rc=$?
    grep "^FAIL" "$CK.txt"
    # WALLED and FRONT come by the dozen on a dense board: a count per kind unless there are few (PLACE_FEW, default
    # under 10 of a kind are listed); the other kinds as lines, the first PLACE_WARN_LINES. Every line is in $CK.txt
    grep "^WARN" "$CK.txt" | grep -v "^WARN \(WALLED\|FRONT\) " | head -${PLACE_WARN_LINES:-15}
    for k in WALLED FRONT; do n=$(grep -c "^WARN $k " "$CK.txt")
      if [ "$n" -ge "${PLACE_FEW:-10}" ]; then echo "WARN $k x $n (count only; the lines: grep 'WARN $k' $CK.txt)"; else grep "^WARN $k " "$CK.txt"; fi; done
    n=$(grep -c "^WARN" "$CK.txt"); [ "$n" -gt "${PLACE_WARN_LINES:-15}" ] && echo "... $n WARN lines in all: $CK.txt"
    tail -1 "$CK.txt"; exit $rc ;;
  sites)
    src "$1"; shift; SO=$OUTD/${PRE}sites; ex=()
    [ -f "$OUTD/base.e.json" ] || { echo "sites needs a run folder (layout.sh init / moves first)"; exit 1; }
    for x in "$@"; do case $x in --cu) [ -f "$OUTD/cu.e.json" ] && ex+=("--board=$OUTD/cu.e.json") || { echo "no cu.e.json: run layout.sh place first"; exit 1; };; *) ex+=("$x");; esac; done
    python3 "$PLACE/sites.py" "$OUTD/base.e.json" $PL --json="$SO.json" "${ex[@]}" > "$SO.txt" 2>"$SO.err"; rc=$?
    grep "^FAIL\|^WARN" "$SO.txt"; tail -1 "$SO.txt"; [ -s "$SO.txt" ] || tail -3 "$SO.err"; exit $rc ;;
  render-place)
    src "$1"; shift; out=""; extra=()
    for x in "$@"; do case $x in --out=*) out=${x#--out=};; --window=*) w=${x#--window=}; extra+=("$x"); out=${out:-$OUTD/${PRE}place_${w//,/_}.png};; *) extra+=("$x");; esac; done
    out=${out:-$OUTD/${PRE}place.png}; CK=$OUTD/${PRE}placecheck
    python3 "$PLACE/pcheck.py" "$BASE" $PL --json="$CK.json" > "$CK.txt"
    python3 "$PLACE/room.py" "$BASE" $PL --json="$OUTD/${PRE}room.json" --quiet > /dev/null 2>&1 || true
    python3 "$PLACE/render.py" "$BASE" $PL "$out" --check="$CK.json" --room="$OUTD/${PRE}room.json" --title="$TAG" "${extra[@]}"
    tail -1 "$CK.txt" ;;
  block)
    src "$1"; shift; [ -f "$OUTD/base.e.json" ] || { echo "block needs a run folder (layout.sh init / moves first)"; exit 1; }
    python3 "$PLACE/block.py" "$OUTD" "$@" --json="$OUTD/${PRE}block.json" | tee "$OUTD/${PRE}block.txt" ;;
  flow)
    src "$1"; shift; python3 "$PLACE/flow.py" "$BASE" $PL --png="$OUTD/${PRE}flow.png" --json="$OUTD/${PRE}flow.json" --txt="$OUTD/${PRE}flow.txt" --title="$TAG" "$@" ;;
  parts)
    src "$1"; shift; python3 "$PLACE/parts.py" "$BASE" ${PL:+--p "$PL"} "$@" ;;
  yard)
    src "$1"; shift; python3 "$PLACE/yard.py" "$BASE" $PL "$@" ;;
  loose)
    python3 "$PLACE/loose.py" "$(rundir "$1")" ;;
  *) sed -n '2,23p' "$0"; exit 1 ;;
esac
