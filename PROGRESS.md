# usbdev test-set board: progress (agent notes; branch testset-usbdev)

Done
- designs/usbdev: top.py (53 parts, 54 nets), build.sh passes (intent gate no findings, sheets = code netlist, ERC 0 errors, PDF),
  limits/, limitsmap.json, mech.json, budgets.json, symbols/, make_start_board.sh
- tools/layout/boards/usbdev: board.sh, place_rules.json, grade_pairs.json, template (start board made, 46 parts parked)

Running
- smoke run under /home/smoke-usbdev (LAYOUT_RUNS=/home/smoke-usbdev/runs, LAYOUT_BOARD=usbdev)

Next
- README, make_checkout check, FINDINGS at /mnt/project-files/testset/usbdev/, tarball copy
