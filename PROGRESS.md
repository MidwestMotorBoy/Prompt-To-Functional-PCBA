# hvboost test-set board: progress (agent notes; newest state on top)

## Done
- designs/hvboost: top.py (64 parts, 41 nets), limits/, limitsmap.json, build.sh passing, mech.json (66 x 40 mm), make_board.sh, keepouts.py
- shared fix (own commit): spikes/01-blocks-as-code/design/draw.py ignores draw kinds without a template
- tools/layout/boards/hvboost: template board + .kicad_pro (HV, HVmid classes) + .kicad_dru, board.sh, place_rules.json, grade_pairs.json

## Running / next
- smoke run under /home/smoke-hvboost (runs in /home/smoke-hvboost/runs): init, moves, place, route, clean, grade --hot
- budgets.json, README.md, FINDINGS.md (/mnt/project-files/testset/hvboost/), make_checkout check, tarball

## How to rebuild
- SYMBOL_DIRS=/home/kicad-symbols designs/hvboost/build.sh ; designs/hvboost/make_board.sh
