#!/bin/bash
# Several placements of one board compared by blind pairwise judging, then merged by one lead engineer
# (skills/layout-placement-team/SKILL.md).
#   judge plan [--against=RUN] [--out=DIR] [--judges=2] RUN RUN ...
#        packets, judge prompts and batch task files (about 8 prompts each, one fresh agent per batch) for every pair of
#        the runs, or with --against for that run against each of the others. RUN: a run in $RUNS, a folder with
#        final_moves.txt or moves.txt, or a moves file; NAME=RUN names it (default: the folder's name). Every run is
#        placed again in DIR/runs (default DIR: $RUNS/judge1, judge2, ...); a FAIL line in `moves` refuses the plan
#   judge rank DIR
#        verdicts -> ranking with flips and uncertainty, and the faults the judges named per run (DIR/rank.json)
#   merge DIR NEW
#        folder NEW ($RUNS/NEW, or a path) for the lead engineer: candidates/1.. in ranked order (moves, notes, pictures,
#        nets.txt, named faults), runs/, tmp/, prompt.txt
# The board is LAYOUT_BOARD, else the pack the first run records. No KiCad after the start board's dump.
set -o pipefail
HERE=$(cd "$(dirname "$(readlink -f "$0")")" && pwd); L=$HERE/../layout.sh
REPO=${REPO:-$(cd "$HERE/../../.." && pwd)}; RUNS=${RUNS:-${LAYOUT_RUNS:-$(cd "$REPO/.." && pwd)/runs}}
usage() { sed -n '4,14p' "$0" | sed 's/^# \{0,1\}//'; exit 1; }
die() { echo "REFUSED: $*" >&2; exit 1; }
boardenv() { unset BOARD LAYOUT_RUN; . "$HERE/../env.sh"; }        # the pack's constraints, budgets, rules for the python tools

plan() {
  local OUT="" AG="" J=2 A=() a NM F D P; declare -A SRC
  for a in "$@"; do case $a in --against=*) AG=${a#*=};; --out=*) OUT=${a#*=};; --judges=*) J=${a#*=};; --*) echo "unknown option $a"; usage;; *) A+=("$a");; esac; done
  [ -n "$AG" ] && { local seen=0; for a in "${A[@]}"; do [ "$a" = "$AG" ] && seen=1; done; [ $seen = 1 ] || A=("$AG" "${A[@]}"); }
  [ ${#A[@]} -ge 2 ] || usage
  [[ $J =~ ^[1-9]$ ]] || die "--judges=$J"
  local N=() first=""
  for a in "${A[@]}"; do
    NM=""; P=$a; [[ $a =~ ^([A-Za-z0-9._-]+)=(.+)$ ]] && { NM=${BASH_REMATCH[1]}; P=${BASH_REMATCH[2]}; }
    P=${P%/}; [[ $P == */* || -f $P ]] || P=$RUNS/$P
    if [ -f "$P" ]; then F=$P; elif [ -f "$P/final_moves.txt" ]; then F=$P/final_moves.txt; elif [ -f "$P/moves.txt" ]; then F=$P/moves.txt; else die "no moves.txt for $a (looked in $P)"; fi
    F=$(readlink -f "$F"); D=$(dirname "$F"); [ -n "$NM" ] || NM=$(basename "$D")
    [ -z "${SRC[$NM]}" ] || die "two runs are called $NM: name them, e.g. A1=$a"
    SRC[$NM]=$F; N+=("$NM"); [ "$a" = "$AG" ] && first=$NM
    if [ -f "$D/board.path" ]; then P=$(cat "$D/board.path"); [ -n "$LAYOUT_BOARD" ] || { export LAYOUT_BOARD=$P; [ "$P" -ef "$HERE/../boards/$(basename "$P")" ] && LAYOUT_BOARD=$(basename "$P"); }
      [ "$(basename "$P")" = "$(basename "$LAYOUT_BOARD")" ] || die "$a is a placement of $P, not of $LAYOUT_BOARD"; fi
  done
  [ -n "$LAYOUT_BOARD" ] || die "set LAYOUT_BOARD: these folders do not record their board"
  if [ -z "$OUT" ]; then local i=1; while [ -e "$RUNS/judge$i" ]; do i=$((i+1)); done; OUT=$RUNS/judge$i; fi
  [ -e "$OUT" ] && die "$OUT exists: take a new folder"
  mkdir -p "$OUT/runs" && OUT=$(cd "$OUT" && pwd) || exit 1
  export RUNS=$OUT/runs LAYOUT_RUNS=$OUT/runs; unset LAYOUT_RUN BOARD
  local bad=0 R B0="" f
  for a in "${N[@]}"; do
    R=$OUT/runs/$a
    if [ -z "$B0" ]; then bash "$L" init "$a" > "$OUT/init.log" 2>&1; [ -s "$R/base.e.json" ] || { tail -5 "$OUT/init.log"; die "no start board dump, see $OUT/init.log"; }; B0=$R
    else mkdir "$R"; for f in base.e.json board.path; do cp "$B0/$f" "$R/"; done; fi
    cp "${SRC[$a]}" "$R/moves.txt"; D=$(dirname "${SRC[$a]}"); [ -f "$D/NOTES.md" ] && cp "$D/NOTES.md" "$R/"
    rm -f "$R/placecheck.json"; bash "$L" moves "$a" > "$R/moves.out" 2>&1
    if grep -q '^PLACECHECK fail 0 ' "$R/moves.out"; then echo "$a: placed, no FAIL"
    else bad=1; echo "$a: does not pass the placement check (${SRC[$a]})"; { grep -h '^FAIL' "$R/placecheck.txt" 2>/dev/null || tail -4 "$R/moves.out"; } | head -12; fi
  done
  [ $bad = 0 ] || { rm -rf "$OUT"; die "cure the FAIL lines or leave the run out; nothing was made"; }
  boardenv; python3 "$HERE/plan.py" "$OUT" "$J" "$first" "${N[@]}"
}

merge() {
  [ $# = 2 ] || usage
  local J=$1 NEW=$2 r; [[ $J == */* || -d $J ]] || J=$RUNS/$J; [ -f "$J/key.json" ] || die "no judge plan in $J"
  J=$(cd "$J" && pwd); [[ $NEW == */* ]] || NEW=$RUNS/$NEW; [ -e "$NEW" ] && die "$NEW exists: take a new name"
  python3 "$HERE/rank.py" "$J" > "$J/rank.txt" || { cat "$J/rank.txt"; exit 1; }
  export RUNS=$J/runs LAYOUT_RUNS=$J/runs; unset LAYOUT_BOARD LAYOUT_RUN BOARD
  for r in "$J"/runs/*/; do r=$(basename "$r")
    [ -f "$RUNS/$r/look_place/parts.png" ] || bash "$L" look "$r" --place > "$RUNS/$r/look.log" 2>&1
    [ -f "$RUNS/$r/nets.png" ] && [ -f "$RUNS/$r/nets.txt" ] || bash "$L" nets "$r" > "$RUNS/$r/nets.log" 2>&1
  done
  export LAYOUT_BOARD=$(cat "$J/runs/$r/board.path"); boardenv; python3 "$HERE/merge.py" "$J" "$NEW"
}

case "$1 $2" in
  "judge plan") shift 2; plan "$@";;
  "judge rank") [ $# = 3 ] || usage; D=$3; [[ $D == */* || -d $D ]] || D=$RUNS/$D; exec python3 "$HERE/rank.py" "$D";;
  merge*) shift; merge "$@";;
  *) usage;;
esac
