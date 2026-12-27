---
name: bringup-stage
description: Make and keep a board's bring-up plan with tools/bringup - safe supply limits, power states with blank firmware, staged checks with expected values, hazards - and record measured values against the predictions. Use after a design-as-code board's schematic passes its gate, before anyone powers a built board, and when bench readings come back.
---

# Bring-up stage

The method is the `bringup-planning` skill (power-state table first, stage the power, rules, checks that feed
decisions). This skill is how to do it with the tool on any board in `designs/`. Read `tools/bringup/README.md` for
what every number is computed from.

## 1. Generate and read the plan

```
python3 tools/bringup/bringup.py plan designs/<board> [--grade <layout grade dir>]
python3 tools/bringup/bringup.py gate designs/<board>
```

Open `designs/<board>/bringup/plan.md`. Read, in order:
1. **Findings.** Errors stop the plan. A source above its ceiling, a state above 60 V without `human_only`, a set-point
   above a net's ceiling. Warnings: ceilings that rest on UNVERIFIED limits, clamps with no rating row, enables that
   float with blank firmware.
2. **Sources and safe limits.** Is the input the right one? Never accept an output connector as an input. The ceiling
   names the part that sets it: check that part's limits row against the datasheet.
3. **Power states.** For each rail with blank firmware, ask what really powers it and what the chip's factory default
   does (PD controllers in safe mode, gauges with FETs off, drivers asleep, a boost that passes VIN through its
   inductor and diode while off). The tool knows only the netlist and the limits files.

## 2. Write `bringup/hints.json` for what the netlist cannot say

Datasheet facts with page numbers, or "UNVERIFIED from memory": sources (which input first, the first-power limit,
an idle-current window), regulators that are not regulators (a motor driver's EN), enables with internal pulls,
programming method, later states (programmed, PD contract, output on, full load) with their set-points as
`rails`, functional checks (bus scans, ADC readings against a meter, noise), board hazards. Put unpowered extras
`after: "S1"` and first-power extras `after: "S2"`. Use `skip_checks` with a reason for any generated check that is
wrong for the board, and say what replaces it. Regenerate and gate after every edit; `python3
tools/bringup/test_bringup.py` must still pass.

Rules that are not negotiable:
- A state with any net above 60 V is `human_only`. No agent or script enables it, and no instrument is driven from
  this tool.
- Never raise a supply or OVP above the ceiling to make a check pass. If the ceiling is wrong, fix the limits file
  (with its source), or waive the row with the datasheet reason.
- Never order anything.

## 3. Review

Have a different agent read `plan.md` line by line as a bring-up engineer for this kind of board. Ask it to
check expected values by hand (one divider, one ceiling, one LED current), the pin sense of every enable, and what
is missing. Feed tool bugs back into `tools/bringup`, board facts into the hints.

## 4. At the bench: record and compare

```
python3 tools/bringup/bringup.py record designs/<board> --board SN1 S2VIN.V.3V3 3.29
python3 tools/bringup/bringup.py record designs/<board> --board SN1 S5.RING.HL_BUCK --ring 182e6,121e6,330
python3 tools/bringup/bringup.py import designs/<board> --board SN1 filled_log.csv
python3 tools/bringup/bringup.py compare designs/<board>
python3 tools/bringup/bringup.py calib
```

Readings go to `designs/<board>/bringup/measurements/<rev>-<serial>.jsonl`; commit them. A failed check stops
the stage it is in; write what was found in the record's `--note`. `calib` gives the measured / predicted ratio per
model (netlist DC analysis, PEEC loop, DC copper, thermal): that is the ground truth the solvers get from built
boards.
