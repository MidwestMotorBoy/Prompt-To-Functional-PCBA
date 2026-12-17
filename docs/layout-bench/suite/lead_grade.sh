#!/bin/bash
# lead_grade.sh <suite dir> <round> <board>=<final run> ...     the lead's own grade of each subject's final board, with
# the full repository's kit (not the checkout's), and the picture packet for an outside reviewer:
# <suite>/<round>/<board>/lead_grade/ and lead_look/ (packet.md, pictures). One board at a time.
HERE=$(cd "$(dirname "$0")" && pwd); KIT=$HERE/../../../tools/layout; S=$1; RND=$2; shift 2
for a in "$@"; do b=${a%%=*}; r=${a#*=}; X=$S/$RND/$b; SRC=$X/runs/$r
  [ -f "$SRC/clean.kicad_pcb" ] || { echo "$b: no $SRC/clean.kicad_pcb"; continue; }
  rm -rf "$X/lead" "$X/lead_grade" "$X/lead_look"; mkdir -p "$X/lead/$r"
  cp "$SRC"/clean.kicad_* "$X/lead/$r/"; for f in board.path moves.txt copper.txt routes.txt; do [ -f "$SRC/$f" ] && cp "$SRC/$f" "$X/lead/$r/"; done
  echo "$KIT/boards/$b" > "$X/lead/$r/board.path"
  ( export LAYOUT_BOARD=$b RUNS=$X/lead LAYOUT_RUNS=$X/lead
    bash "$KIT/grade/grade.sh" "$X/lead/$r/clean.kicad_pcb" "$X/lead_grade" --hot --jobs ${LEAD_JOBS:-2} > "$X/lead_grade.log" 2>&1
    bash "$KIT/layout.sh" look "$r" clean > "$X/lead_look.log" 2>&1; [ -d "$X/lead/$r/look_clean" ] && ln -sfn "$X/lead/$r/look_clean" "$X/lead_look" )
  echo "$b $r: $(python3 -c "import json,sys; g=json.load(open(sys.argv[1])); print(g['gate'], g['failed'], g['not_run'])" "$X/lead_grade/gate.json" 2>&1 | tail -1); look: $(ls "$X/lead_look" 2>/dev/null | wc -l) files"
done
