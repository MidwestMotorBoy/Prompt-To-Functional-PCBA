# Routing and power-copper traps, with evidence

Each rule, then the number that proved it and where. The evidence was gathered on Monolith (6 layers, PACK_P sheet on
In2, two USB-PD ports): the part refs and net names are Monolith's, the rules are general. Paths: team notes on branches `layout-team-<X>`
(`docs/layout-teams/<X>/SKILL-NOTES.md`, `REPORT.md`), cleanup `docs/layout-cleanup/REPORT.md`, grading
`/mnt/project-files/layout-grading/REPORT.md`. The files named as sources are in the full repository, its team branches or the owner's project files; a bench
checkout carries none of them and nothing here needs them: the rule and its number are on this page.

## Power copper

1. **Power first, pinned, width from current.** Leaving power joins to the signal router: 0.85 W became 2.5 W.
   Power pass widths: 0.4 mm to 1 A, 0.8 mm to 2 A, else 1.2 mm. (E notes 2)
2. **The planner pours to every pad of a net** unless told which carry current: a 28 mm PPHV corridor to a sense pin
   and a VBUS tree through the CC escape channel. Fix with planner-only terminal overrides (`PLAN_C`), not by
   editing the scoring constraints. (E notes 16)
3. **Capacitors are not scored terminals.** The shunt and the left bulk capacitor column were off the input FET
   drain on both ports and the score said nothing; hand copper closed it (0.03 W per port). (E notes 15)
4. **Zones with several outlines lose all but the first on re-save.** VBUS F.Cu went from 51 to 2.4 mm2 and PACK_P
   F.Cu from 104 to 1.2 mm2 silently after a router refill. Write one zone per outline; compare pour areas before
   and after a route. (D notes, routing traps)
5. **Give a bus copy full width where the source's vias land.** A 1.2 mm neck of the In4 PACK_P copy beside the pack
   switch's via group carried 8 A/mm: 0.92 W became 1.39 W. Read `peak_A_per_mm`, not only the total. (E notes 3;
   board.sh `BUS4` box)
6. **The high-current path must be a solid trunk, not straps on a thin inner layer.** In2 straps kept PACK_P joined
   at 15.6 mohm; a 5 mm B.Cu trunk took it to 2.1 mohm and routed loss from 2.2-2.9 W to about 1.2 W. Keep the trunk
   one width with straight edges: a 26-width snake was the main cleanliness mark-down. (B REPORT, What worked 1;
   grading report)

## Pours and signals

7. **A signal on a pour layer cuts the pour.** In2 signals cut the PACK_P sheet into islands; PACK_P read open at the
   pack connector (D), 2.85 W routed (B phase 1). A walled pour shows no open item, only higher loss. (D notes;
   B REPORT)
8. **Soft pours that carry current need a crossing price.** 824 of 2047 mm of track went onto the free In2 sheet.
   `--softpen=PACK_P:2:1.0` left 418 mm there: routed loss 1.27 W to 1.14 W (PACK_P 0.38 to 0.23 W). Price 2.0
   leaves SDA open in every pass. Side effect: the 3V3 sheet on In3 needs ~15 short joins, some 0.15 mm wide, and
   the scorecard then flags 3V3 at L201 although KiCad shows it connected. (E notes 4, REPORT)
9. **Generated pours are not walls.** 40 of 43 unreachable pins on the hand board were walled in by pours; letting
   tracks cross at a depth price took open signal connections from 50 to 20. (E notes 1)
10. **Touching is not connected.** A pour that only meets a pad along its edge is open in KiCad; the raster said
    joined for three passes. Erode pours one cell before labelling; read real fills between passes. (E notes 5)
11. **Join pour pieces through hard copper** (via-to-via, pad-to-via); a pour-to-pour link is cut again by the next
    refill. Two overlapping zones of one net are not connected. (D notes; F traps)
12. **"Zone to zone" DRC items print zone corners**, not the gap. List the filled islands that hold no via of the
    net. (D notes; F traps)
13. **A via that nicks a pour edge is legal after refill** (KiCad clears round it); never across a pour's only neck.
    (D notes)
14. **A tap via inside its own net's pour is not a tap**: the amplifier senses the pour. Void every tap via (0.52 mm,
    all layers) and keep the pour off the filter resistor pad. (E notes 13-14)

## Getting out of fine-pitch parts

15. **Pin-access price**: open connections after pass 1 fell from 24 to 14. (E notes 6)
16. **No two-pad part in front of a pin row** unless its pads are those pins' nets: a REGN capacitor 0.6 mm above
    four gate-drive pins trapped all four. (E notes 7)
17. **Pull-up rows 2.5 mm from the pin row**: at 1.5 mm two vias fit, four were needed. (E notes 8)
18. **Keep the IC-to-capacitor channel for the signals' vias**: a VBUS B.Cu track along it shut every CC via site.
    (E notes 9)
19. **Compute via windows**: a 0.05 mm window (Port 2 CC2) is below the router's grid; Port 1, 0.07 mm different,
    had 0.12 mm and routed. Window = (track edge + rule + via radius) to (pad edge - rule - via radius). (E notes 12)
20. **Three pins to three targets in reverse order** have one planar solution; lay it by hand. (E notes 11)
21. **Knots are an ordering problem**: pull the local nets and lay them in every order (60 s cap). (E notes 10)
22. **A row of ground vias 0.8 mm apart is a wall on every layer**: leave 1.2 mm gaps for inner tracks. (F traps)

## Finishing

23. **End tracks on centres.** A set-to-set route that ends on a via rim reads open in KiCad. (F traps)
24. **Read warnings, not only errors**: four same-net via pairs drilled into each other, one dead via, one stub on a
    0-error board. `unvia` the planner via; `etidy` trims stubs (test ends with the width/2 cap, not the centre
    point, or ~350 good ends read dangling). Plane nets are left out. (E notes 18-19)
25. **Cleanup keeps copper the solvers scored**: pour nets, switch nodes and RF untouched, Kelvin and gate drive
    only within 0.35 mm. On E's board loss rose 0.010 W from KiCad's refill alone; on A, B, D, F it went down; 0 DRC
    and 0 unconnected kept on all five; 0-2 chains put back by DRC (17 on F). (cleanup REPORT)
26. **Protect what a repair put there.** A tidier route of an enable net took coupling from 1.7 to 18 mV per edge and
    a capacitor loop from 0.95 to 1.11 nH; it went back. Re-check solvers after any cleanup. (older
    pcb-scripted-routing skill, section 7)
27. **KiCad for truth, python for search**: steer with your own clearance model, accept only on KiCad's DRC of the
    saved file. (older pcb-scripted-routing skill, section 2)
28. **Run-to-run noise**: two routes of the same copper differ by about 4 connections; 1-3 is no result. Compare
    losses at 0.01 W. (B notes)
29. **The stub trim must not part a net.** A via tested by a dot at its centre, or a track end on a pad rim, read as
    dangling: the trim dropped it and then took the net apart piece by piece (2 to 5 new opens per route in both
    bench runs on the second placement, after the router had reached 0 unconnected). `etidy.py` now tests a via
    with its own disc and puts back all routes of any net whose pads or pours it would part. (bench tier 1)
30. **Hand track ends must sit on centres.** Ends 0.025 mm short of a pad: joined for the router, open for KiCad;
    one route lost. (bench tier 1, run 1)
31. **The power pass joins connector VBUS pad pairs through the CC channel** unless they are joined by hand on B.Cu
    first; a net without a current in the constraints (5 V buck switch nodes) gets no power copper at all.
    (bench tier 1, both runs)
32. **Bottom-side parts under a shunt block the tap via**; a planner via can sit in the tap site. Look at the
    bottom layer before placing tap vias. (bench tier 1, both runs)
