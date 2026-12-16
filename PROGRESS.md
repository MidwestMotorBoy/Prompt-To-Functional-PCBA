# PROGRESS (testset-sensor): mixed-signal precision sensor board
Done: designs/sensor (top.py, build.sh passing, limits, mech.json, budgets.json, README, make_start_board.sh);
pack tools/layout/boards/sensor (start board, rules, pairs, coup_groups); importer fix for NC pads (own commit);
smoke run s3 under /home/smoke-sensor/runs: gate pass, copied to /mnt/project-files/testset/sensor/smoke/;
make_checkout --board=sensor checked (ships budgets.json through BOARD_BUDGETS in board.sh).
FINDINGS written at /mnt/project-files/testset/sensor/FINDINGS.md; tarball sensor-design-pack.tgz there too.
Running: nothing. Next: nothing (report handed back).
