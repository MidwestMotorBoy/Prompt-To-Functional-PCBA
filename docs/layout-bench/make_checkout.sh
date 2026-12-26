#!/bin/bash
# make_checkout.sh <dest dir> [git ref] [--board=<pack>]      a bench checkout for the clean-start placement test:
# the skills, the layout kit, one board pack (default monolith-clean; it becomes the checkout's default pack) and
# exactly the files that pack and the kit call, with nothing that holds an earlier placement of a movable part (no
# hand board, no examples, no team files, no older tools or skills, no designs/<x>/layout or fab). Then leakscan.py
# checks the result.
#   The pack's files outside tools/layout come from the $REPO/... paths its board.sh names (and the board.sh files it
#   sources): for a design pack designs/<x>/out/constraints.json and netlist.json, plus designs/<x>/limits, README.md, mech.json (fixed parts only) and
#   designs/<x>/limitsmap.json beside them (the hot-loop gate's part limits).
set -e
HERE=$(cd "$(dirname "$0")" && pwd); REPO=$(cd "$HERE/../.." && pwd)
D=""; REF=HEAD; PACK=monolith-clean
for a in "$@"; do case $a in --board=*) PACK=${a#*=};; *) if [ -z "$D" ]; then D=$a; else REF=$a; fi;; esac; done
[ -n "$D" ] && [ ! -e "$D/repo" ] || { echo "usage: make_checkout.sh <new dest dir> [ref] [--board=<pack>]"; exit 1; }
git -C "$REPO" cat-file -e "$REF:tools/layout/boards/$PACK/board.sh" 2>/dev/null || { echo "no board pack tools/layout/boards/$PACK at $REF"; exit 1; }
# the packs this pack sources (monolith-clean sources monolith) and every $REPO/... path their board.sh files name
PACKS=$PACK; P=$PACK
while :; do
  N=$(git -C "$REPO" show "$REF:tools/layout/boards/$P/board.sh" | grep -o 'boards/[A-Za-z0-9_-]*/board\.sh' | sed 's|boards/||; s|/board.sh||' | grep -vx "$P" | head -1)
  [ -n "$N" ] && ! echo " $PACKS " | grep -q " $N " || break; PACKS="$PACKS $N"; P=$N; done
EXTRA=""
for p in $PACKS; do
  for f in $(git -C "$REPO" show "$REF:tools/layout/boards/$p/board.sh" | grep -v '^\s*#' | grep -o '\$REPO/[A-Za-z0-9_./-]*' | sed 's|^\$REPO/||; s|/$||'); do
    case $f in designs/*/layout*|designs/*/fab*) continue;; esac
    git -C "$REPO" cat-file -e "$REF:$f" 2>/dev/null && EXTRA="$EXTRA $f"
    case $f in */limits) git -C "$REPO" cat-file -e "$REF:${f}map.json" 2>/dev/null && EXTRA="$EXTRA ${f}map.json";; esac
    case $f in designs/*/out/constraints.json)
      x=${f%/out/constraints.json}
      for g in $x/limits $x/limitsmap.json $x/README.md $x/mech.json $x/budgets.json; do git -C "$REPO" cat-file -e "$REF:$g" 2>/dev/null && EXTRA="$EXTRA $g"; done;;
    esac
  done
done
mkdir -p "$D/repo" "$D/runs"
git -C "$REPO" archive "$REF" skills tools/layout tools/copper tools/cleanup tools/floorplan/hot_score.py tools/floorplan/power_gate.py tools/floorplan/hotpath.py \
    tools/battery-bank/groundup/compare .gitignore $(echo $EXTRA | tr ' ' '\n' | sort -u) | tar -x -C "$D/repo"
cd "$D/repo"
# one board pack (and the packs it sources); no examples of any pack
for b in tools/layout/boards/*/; do n=$(basename "$b"); echo " $PACKS " | grep -q " $n " || rm -rf "$b"; done
rm -rf tools/layout/boards/*/examples
rm -rf tools/layout/judge/tests                       # holds finished placements of the usbdev board
echo "$PACK" > tools/layout/boards/default.txt          # the checkout's default pack
# the Monolith hand board (template of the monolith pack, and the board a hand placement sits in) and its notes
rm -f tools/score/template/board.kicad_pcb tools/score/template/*.json
find tools/battery-bank/groundup/compare -type f ! -name '*.py' -delete
find tools/copper tools/cleanup -type f \( -name '*.kicad_pcb' -o -name '*.json' -o -name '*.png' -o -name '*.md' \) -delete
find . -name '*.md' -path './tools/*' ! -path './tools/layout/*' -delete
[ -d designs ] && find designs -name '*.kicad_pcb' -delete      # never a placed board of a design
# no rules placers (stopped 2026-12-13: Logan wants aids that make the agent place better, not tools that place for it)
rm -f tools/layout/place/passives.py tools/layout/place/intent.py tools/layout/place/intent_from_board.py tools/layout/place/repair.py
# no switch for bottom-side parts in a bench checkout (it exists for the examples older than the rule, which are not here)
sed -i "s/ && ! grep -q '^ALLOW_BOTTOM=1' \"\$R\/plan.env\" 2>\/dev\/null//" tools/layout/layout.sh
sed -i '/ALLOW_BOTTOM/d' tools/layout/README.md tools/layout/docs/place.md
if grep -rq ALLOW_BOTTOM .; then echo "ALLOW_BOTTOM still in the checkout"; exit 1; fi
git init -q . && git add -A && git -c user.name=bench -c user.email=bench@localhost commit -qm "bench checkout ($PACK)" && echo "checkout: $D/repo ($(git ls-files | wc -l) files), board pack $PACK (packs: $PACKS; files outside the kit:$EXTRA)"
