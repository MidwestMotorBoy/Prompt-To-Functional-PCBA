# Gaps met in the usbhub run (h2*)
1. First `L place`: "Cannot connect to the Docker daemon". Docker was not running (machine, not kit). Started dockerd as the brief allows.
2. Planner GND vias are laid before hand copper is known, so they landed on the hand-drawn B.Cu pairs and 3V3 (11 shorting_items, 4 clearance on the second build). Worked round with `unvia GND` at each point plus own ground vias. A via planner that reads copper.txt first would remove this whole round.
3. The planner drew its own copper for nets fully drawn by hand (VDDA33, 3V3, VBUS_DNx). Worked round with nine whole-board `drop NET *` lines. An "I draw this net" keyword is missing.
4. `L hcheck` measures against the last `L place`, pads included. After a moves.txt change it reports against old pad spots, and it lists the previous build's own hand copper as "planned". The docs say it reads the last board; the output does not flag that it is stale.
5. `L pair` was not used: it needs a placed board first, and one generator script for all copper (gen_copper.py) was simpler. The router's own pair pass was not tested either (it saw the pairs as already laid), so this run says nothing about either.
6. budgets.json `pair_spacing` (0.76 mm) for the four downstream pairs: only U201's PADS are ignored, not the tracks and vias leaving its 0.5 mm pitch pins, so neighbouring pairs 1/2 and 3/4 fail at the pins. I found no way to meet it.
7. budgets.json: C212 within 3 mm of pin 34, R201 within 2.5 mm of pin 35 and both crystal pads within 5 mm compete for the same corner. I found no arrangement that meets all three; C212 gave way (4.12 mm).
8. `L look`: power links are drawn only for nets of 1 A or more. This board has none, so parts.png has no lines and question P1 cannot be judged from it.
9. The Noise line stays empty: the budgets name noise victims, but the constraints declare no aggressor, so no coupling is solved. `--hot` solves nothing either (no loops). Pickup is therefore UNCHECKED on this board.
10. The impedance rule ignores the ground pour beside a track (documented). The pack pours GND on B.Cu round the downstream pairs, so their real impedance is somewhat below the figure the rule uses.
11. The planner puts ground vias in the pads of 0402 parts. No check mentions via-in-pad.
12. `L route --keep` prints "not kept: 3V3 (joins nothing as the board stands)" when hand copper has replaced a route: harmless, reads like a fault.
13. The picture review wants a reviewer who did not lay the board out; the brief forbids sub-agents. Did a self-review and labelled it so in findings.json. The gate line passes on it.
