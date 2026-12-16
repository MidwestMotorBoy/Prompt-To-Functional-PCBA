# hvboost test-set board: progress (agent notes; newest state on top)

## Done (2026-12-16)
- designs/hvboost: top.py (64 parts, 41 nets), limits/, limitsmap.json, build.sh passing (netlist equal, intent gate
  clean with 3 waivers, ERC 0 errors with "power pin not driven" lowered to a warning), mech.json (66 x 40 mm),
  make_board.sh, keepouts.py, budgets.json (21 rules), README.md (safety section, design numbers, open items)
- shared fix (own commit f95f054): spikes/01-blocks-as-code/design/draw.py ignores draw kinds without a template
- tools/layout/boards/hvboost: template board + .kicad_pro (HV 1.25 mm, HVmid 0.6 mm classes) + .kicad_dru, board.sh,
  place_rules.json, grade_pairs.json; no example
- smoke run (outside the repo, /home/smoke-hvboost/runs/s2): gate pass, 0 unconnected, 0 DRC, HL_BOOST 1.58 nH,
  loss 0.005 W, HV spacing 1.249 mm min. Needed all HV / HVmid nets routed by hand: the router has one clearance.
  Copies: /mnt/project-files/testset/hvboost/smoke/
- findings: /mnt/project-files/testset/hvboost/FINDINGS.md
- bench checkout checked: docs/layout-bench/make_checkout.sh <dest> HEAD --board=hvboost (194 files, leakscan 0 hits)
- tarball of designs/hvboost and the pack: /mnt/project-files/testset/hvboost/hvboost-design-pack.tgz

## Running
- nothing

## Next (not started)
- budgets.json has not been read by any grade (no budgets-aware grade in this worktree)
- router patch for per-class clearance (idea in FINDINGS.md, finding 1)
- picture review of a layout; the owner's safety review of the design (README, top)

## How to rebuild
- SYMBOL_DIRS=/home/kicad-symbols designs/hvboost/build.sh ; designs/hvboost/make_board.sh
