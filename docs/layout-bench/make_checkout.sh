#!/bin/bash
# make_checkout.sh <dest dir> [git ref]      a bench checkout for the clean-start placement test: the four skills, the
# layout kit and exactly the files the kit calls, with nothing that holds an earlier placement of a movable part
# (no hand board, no examples, no team files, no older tools or skills). Then leakscan.py checks the result.
set -e
HERE=$(cd "$(dirname "$0")" && pwd); REPO=$(cd "$HERE/../.." && pwd); D=$1; REF=${2:-HEAD}
[ -n "$D" ] && [ ! -e "$D/repo" ] || { echo "usage: make_checkout.sh <new dest dir> [ref]"; exit 1; }
mkdir -p "$D/repo" "$D/runs"
git -C "$REPO" archive "$REF" skills tools/layout tools/copper tools/cleanup tools/floorplan tools/score/template \
    tools/battery-bank/groundup/compare spikes/02-seeded-faults/limits spikes/02-seeded-faults/limitsmap.json .gitignore | tar -x -C "$D/repo"
cd "$D/repo"
rm -rf tools/layout/boards/*/examples
rm -f tools/score/template/board.kicad_pcb tools/score/template/*.json          # the hand board and its notes
find tools/floorplan -mindepth 1 -maxdepth 1 ! -name hot_score.py ! -name power_gate.py ! -name example -exec rm -rf {} +   # no older placers
find tools/floorplan/example -mindepth 1 -maxdepth 1 ! -name monolith -exec rm -rf {} +
find tools/floorplan/example/monolith -mindepth 1 ! -name constraints.json ! -name netlist.json -exec rm -rf {} +
find tools/battery-bank/groundup/compare -type f ! -name '*.py' -delete
find tools/copper tools/cleanup -type f \( -name '*.kicad_pcb' -o -name '*.json' -o -name '*.png' -o -name '*.md' \) -delete
find . -name '*.md' -path './tools/*' ! -path './tools/layout/*' -delete
# no rules placers (stopped 2026-12-13: Logan wants aids that make the agent place better, not tools that place for it)
rm -f tools/layout/place/passives.py tools/layout/place/intent.py tools/layout/place/intent_from_board.py tools/layout/place/repair.py
# no switch for bottom-side parts in a bench checkout (it exists for the examples older than the rule, which are not here)
sed -i "s/ && ! grep -q '^ALLOW_BOTTOM=1' \"\$R\/plan.env\" 2>\/dev\/null//" tools/layout/layout.sh
sed -i '/ALLOW_BOTTOM/d' tools/layout/README.md tools/layout/docs/place.md
if grep -rq ALLOW_BOTTOM .; then echo "ALLOW_BOTTOM still in the checkout"; exit 1; fi
# the clean pack is the default pack of this checkout
sed -i 's|boards/${LAYOUT_BOARD:-monolith}|boards/${LAYOUT_BOARD:-monolith-clean}|' tools/layout/env.sh
git init -q . && git add -A && git -c user.name=bench -c user.email=bench@localhost commit -qm "bench checkout" && echo "checkout: $D/repo ($(git ls-files | wc -l) files)"
