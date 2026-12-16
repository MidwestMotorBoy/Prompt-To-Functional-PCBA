# usbdev test-set board: progress (agent notes; branch testset-usbdev)

Done
- designs/usbdev: top.py (53 parts, 54 nets), build.sh passes (intent gate no findings, sheets = code netlist, ERC 0 errors, PDF),
  limits/, limitsmap.json, mech.json (55 x 30 mm), budgets.json (31 rules), symbols/, make_start_board.sh, README.md
- tools/layout/boards/usbdev: board.sh, place_rules.json, grade_pairs.json, template (7 fixed parts + 4 holes, 46 parked)
- kit fix in its own commit: tools/copper/roles.py, return net on a board with no hot loops
- smoke runs s1, s2, s3 under /home/smoke-usbdev/runs (gate pass each); copies in /mnt/project-files/testset/usbdev/smoke/
- make_checkout.sh --board=usbdev checked (README, mech.json, budgets.json, pack; leak scan 0 hits)
- findings: /mnt/project-files/testset/usbdev/FINDINGS.md

Running
- nothing

Next
- nothing owed; open design items are in designs/usbdev/README.md
