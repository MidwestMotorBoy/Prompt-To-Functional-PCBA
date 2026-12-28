---
name: circuit-sim
description: Run and extend the ngspice simulation gate (tools/sim) for a board designed as code - loop stability, start-up overshoot, tolerance spread, switch-node and hot-plug stress. Use after the schematic intent gate passes, when a regulator's compensation, a divider or a threshold changes, or when a sim result must be explained.
---

# Circuit simulation gate

Read `tools/sim/README.md` first (commands, checks, row format). This skill is the order of work.

1. `python3 tools/sim/sim.py selftest` must say every case passed. If not, stop: the tool is broken, not the design.
2. If the design has no `sim.json`, write one (README "Writing sim.json"). Copy the nearest board's entries:
   `designs/hvboost/sim.json` has all four kinds; the other boards have `spread` only.
3. If a regulator has no controller card in `tools/sim/cards/`, write it from the data sheet's electrical
   characteristics table: every number with its page. Values the sheet does not give: `assumed`, as corners.
4. `python3 tools/sim/sim.py gate designs/<board>`. Read the summary, then `out/sim/results.json` for the rows of
   any failing metric; each row names its corner and the deck it came from.
5. A failing row is a finding. Explain it in one line with numbers (which corner, how far from the limit, why).
   Try a fix with `--set REF=VALUE` (no edit). Propose the fix; edit `top.py` only if the owner of the design asked.
   Never widen a limit or drop a corner to make a check pass; a deliberate exception goes in the entry's `why`.
6. Exit 2 (BROKEN) is never a pass: open the deck in `out/sim/decks/`, its ngspice output is at the end.

## What the corners must include (lessons from HV Boost, 2026-12-26)

- The lightest load the board really has, not only full load. On HV Boost the first compensation had 47 deg at full
  load and 13-25 deg with both outputs off (only the 1 mA of on-board dividers): a DCM boost's output pole falls with load.
- Output capacitance DC-bias derated (high-voltage X7R keeps about a third at its working voltage).
- Controller constants from the data sheet itself. The research run used a guessed VC-to-sense gain (11.8 V/V);
  the sheet says 5.5 V/V, which doubles the modulator gain and moves every number.
- Typical-only controller values (gm, Ro) as spread corners, with the spread marked assumed.

## Pass rules (defaults)

PM >= 45 deg and GM >= 10 dB at every corner, crossover <= fs/10, Qp <= 2 at fs/2 (CCM current mode);
start-up peak below the net's declared `max_v`, and below the controller's over-voltage lockout as a warning;
every `expect()` inside its tolerance at worst case (Monte Carlo 3 sigma as a warning); switch-node and diode peaks
below 80 % of their ratings.
