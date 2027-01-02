# Bring-up stage (`tools/bringup`)

Plans the first power-up of a design-as-code board and keeps what was measured on the built board next to what the
design and the solvers predicted. It works for any board in `designs/` that has `out/netlist.json`,
`out/constraints.json`, `limits/` and drawn sheets in `out/sheets` (the pin names come from the symbols embedded in
the sheets, so no KiCad install is needed). **No instrument is driven from here**: the person at the bench reads the
meters and records the values. A guarded instrument layer is a separate, later piece (research note 12, R2).

```
python3 tools/bringup/bringup.py plan designs/usbdev [--grade <layout grade dir>]   # bringup/plan.json, plan.md, log.csv
python3 tools/bringup/bringup.py gate designs/usbdev                                # exit 1 on errors
python3 tools/bringup/bringup.py record designs/usbdev --board SN1 S2VBUS.V.3V3 3.29
python3 tools/bringup/bringup.py record designs/hbridge --board SN1 S5.RING.HL_HB_A --ring 182e6,121e6,330
python3 tools/bringup/bringup.py import designs/usbdev --board SN1 filled_log.csv
python3 tools/bringup/bringup.py compare designs/usbdev
python3 tools/bringup/bringup.py calib                                              # all boards, per model
python3 tools/bringup/bringup.py all                                                # plan + gate every design
```

## What the plan holds and where each number comes from

| Part of the plan | Worked out from |
|---|---|
| **Sources** and their safe limits: nominal voltage, first-power current limit (50 mA, 100 mA above 1 A declared), OVP setting, *ceiling* (the lowest of: recommended maximum, clamp working voltage (TVS; from a limits `standoff` row, a `*_VRWM` fact, or an SMxJ part number) and declared `max_v` on every net the source reaches with no regulator running and every switch on; 0.95 x the lowest absolute maximum or capacitor rating; and pins behind resistors, scaled by the divider fraction (a high-impedance pin behind a series resistor sees the full supply). No diode drop is credited. The design's own `waive("absmax: REF.PIN", ...)` and hints `ceiling_waive` remove a row and say so), *never above* (lowest absolute maximum or capacitor rating) | connector rails in `constraints.json`; `limits/*.json` rows (abs_max, rec_max, tested_max, standoff) matched to the symbol pin names; capacitor voltage ratings in the part values; diode drops on the way |
| **Power states**: each rail's voltage with each input alone and all together, blank firmware, and any state from the hints (programmed, PD contract, enabled output) | a DC propagation through conductors (inductors, fuses, ferrites, sub-ohm resistors), diodes, FET body diodes and channels (gate voltage from the resistor network against the gate threshold), and regulators. A regulator turns on when its enable pins are high enough (pin sense from the name: EN, ~CE, SHDN, ~SHDN, SHDN/UVLO; threshold from the limits facts, else 1.2 V) and regulates to: the hints, then the `expect` entry that names its rail, then a limits fact (VOUT), then a fixed-output part name (`-3.3`), then `normal_v`, then the net name. LDOs in dropout and bucks below regulation are shown as such |
| **S0 inspect**: polarity and pin-1 lists | part roles from the netlist |
| **S1 unpowered**: resistance from every rail and current-carrying switch node to ground, with the resistor-only value as an upper bound (a reading well above it means a resistor is open or missing); input to output of every regulator; switch node to input; diode-mode drops | the resistor network (nodal solve) and capacitance per net |
| **S2 first power**, per input: half-voltage current check, idle current window (lower bound from LEDs and resistor networks), every rail in power-up order with a tolerance, rails that must stay off and why, enable-pin voltages, every divider / pull-up / feedback node the resistor network sets with blank firmware, as a 10 Mohm meter reads it, LEDs lit or dark | the power state plus a nodal solve with the live rails fixed |
| **S3 program**: per MCU | MCU parts (MCU_ library or SWD pins); hints for the method |
| **S4 hint states** | `hints.json` states, propagated the same way |
| **S5 load, switching, heat** (the model-calibration records): switching frequency (FSW fact), hot-loop ringing with and without a known C_add (gives loop L and C_par), rail at declared load, copper drop per terminal, temperature rise per heat source, HV discharge time | `hot_loops`, `heat`, `current_a` in the constraints; the layout grade's `hot.json` (PEEC nH), `dc.json` (copper mV) and `thermal.json` (K) when `--grade` is given, else theta-JA facts |
| **S6 functional** | hints |
| **Hazards**: supply limits, fuse-less inputs, nets above 60 V (measure only, never enabled by an agent), discharge time from bleeder R and C, debug-probe back-powering, spring-tip grounds on fast switch nodes | constraints and the analysis |

Each check carries `feeds`: the design or firmware decision it informs (a measurement without a decision attached tends
not to get done), and `model` where it calibrates something: `netlist` (the DC analysis here), `peec_loop`,
`dc_copper`, `thermal`, `theta_ja`.

What the netlist cannot tell is assumed and said so (diode drops 0.4 V Schottky / 0.7 V silicon, LED Vf by colour,
1.2 V enable threshold, 2 V gate threshold, GPIOs high-impedance with blank firmware, ICs' quiescent current not
modelled). Put better facts in the hints.

## The gate

`bringup.py gate` fails on: a plan made from another netlist, constraints or hints than the design has now; a source
nominal or OVP above its ceiling; a rail with no unpowered check or no powered voltage check; a net above 60 V
measured in a check not marked hazardous, or no hazardous-voltage rule; an error finding of the analysis. It warns on
checks that feed no decision, enables that float with blank firmware, ceilings that rest on UNVERIFIED limits, and a
design without hints.

## `bringup/hints.json`

`sources[].assume` `{"Q6": false}` fixes a switch in that state when a transistor the analysis does not follow (a bipolar holding a gate) decides it. `regulators.<ref>.back_diode: true` lets a synchronous buck that is fed from its output leak to its input. Any part named in `program` gets a programming step.

Facts from datasheets and the design intent that a netlist cannot carry. Every entry should say why, with the
datasheet page or "UNVERIFIED from memory". All keys are optional.

```json
{
 "_doc": "what this file is for",
 "sources": [
  {"id": "usb", "name": "USB-C from a 5 V port", "net": "VBUS", "kind": "usb", "v": 5.0, "connector": "J101",
   "i_first_a": 0.1, "why": "..."}
 ],
 "rails": {"VBUS": {"expect_v": 5.0, "tol": 0.05, "why": "blank CH224K asks for 5 V until ..."}},
 "regulators": {
  "U201": {"assume": {"blank": false}, "why": "EN is the PWM input of a motor driver, not a regulator enable"},
  "U301": {"assume": true, "why": "EN has an internal pull-up (datasheet p.5)"},
  "U105": {"out": "VDD5", "in": ["VIN"], "kind": "linear", "why": "the symbol does not mark the output pin power_out"}
 },
 "fets": {"Q301": {"assume": {"blank": false}, "why": "..."}},
 "program": {"U201": {"how": "BOOTSEL held at power-up: USB mass storage, drag the .uf2", "ok": "RPI-RP2 drive appears",
                      "idle_max_a": 0.03}},
 "states": [
  {"id": "pd20", "name": "PD charger, 20 V contract", "sources": {"VBUS": 20.0}, "firmware": "programmed",
   "assume": {"U402": true}, "setup": "...", "note": "...", "stop_if": ["..."],
   "checks": [{"id": "PDO", "kind": "v", "what": "...", "measure": "...", "expect": {"value": 20, "min": 19, "max": 21, "unit": "V"},
               "basis": "...", "feeds": "...", "model": null, "hazardous": false}]}
 ],
 "functional": [{"id": "I2C.scan", "kind": "text", "what": "I2C scan finds the SHT40 at 0x44", "measure": "firmware",
                 "expect": {"ok": "0x44 answers"}, "basis": "SHT40 datasheet", "feeds": "I2C pull-ups and address"}],
 "hazards": [{"rule": "...", "why": "..."}]
}
```

Other keys (added after the 2026-12-26 review rounds):

| Key | What it does |
|---|---|
| `sources[].ceiling_v`, `ceiling_why` | a lower ceiling than the computed one |
| `sources[].i_idle_a` | `[min, max]` idle-current window for first power (the computed lower bound only counts LEDs and resistors) |
| `ceiling_waive` | `{"U101.VDD": "why"}` removes a rating row from every ceiling (for a pin the datasheet feeds through a resistor and clamps inside) |
| `ceiling_waive` with `"constraints max_v of 4V"` | the same for a net the source reaches through a diode, which keeps the rest of the volts |
| `functional_groups` | `{"order": {"title": "Before any order", "setup": "..."}, "first": ...}` and a `group` in each `functional` entry: one table for each group, in that order, so that nobody does 130 checks on every board |
| `skip_checks` | `{"S5.VLOAD.DVDD": "why"}` leaves a generated check out; the gate warns with the count |
| `regulators.<ref>.fsw_hz`, `fsw_tol`, `sw_net` | switching frequency, its window (default 0.15) and the node to probe for a controller with no SW pin |
| `states[].rails` | `{net: {expect_v, tol, why}}`: a set-point the board holds in this state (a regulator's output), propagated like a source; checked against the net's ceiling |
| `states[].over_ceiling_ok` | reason a set-point is above its ceiling on purpose (an over-voltage test) |
| `states[].after` | where the stage goes: `S1`, `S2`, an exact first-power stage id such as `S2USB5`, `S3` (default) or `S5` |
| `states[].human_only` | a person does this state by hand; required (gate error) when any net in the state is above 60 V |
| `states[].network` | `true` to repeat the divider / pull-up checks in this state (off by default: they are made once, at first power) |
| `states[].checks[].net`, `hazardous` | the net a hand-written check probes; on a board with nets above 60 V a check with no net is taken as hazardous |

- `sources` replaces the automatic choice (connector rails that no other input powers). A source's `v` is the
  nominal; `ovp_v`, `i_first_a`, `i_full_a` can be set by hand.
- `regulators.<ref>.assume`: `true` / `false` for every state, or `{"blank": .., "programmed": ..}`. The `assume` of
  a state wins over both.
- `rails.<net>.expect_v` overrides the target of the regulator that makes the net (or the net itself).
- State `checks` and `functional` entries are copied into the plan as given.

## The measurement store

`designs/<board>/bringup/measurements/<rev>-<serial>.jsonl`, one JSON object per reading:
`check, value, unit, at (UTC), plan (netlist hash the plan was made from), instrument, conditions, note, by`, and for a
ring record `ring: {f1_hz, f2_hz, cadd_pf, L_nH, Cpar_pF}` (L = (1/f2^2 - 1/f1^2) / (4 pi^2 C_add),
C_par = C_add / ((f1/f2)^2 - 1)). Readings are appended, never edited; the latest reading of a check wins in
`compare`. `compare` gives a verdict per check (pass, fail, warn, recorded) and the ratio of measured to predicted;
`calib` pools every model-tagged reading across all boards into a ratio per model, which is the first ground truth
the solvers have had. Commit the measurement files: they are the record of the built boards.

## Limits of this version

- DC only. No transient, inrush or soft-start prediction; no AC ripple prediction.
- IC quiescent currents are not modelled (the idle-current window has a lower bound from passives only).
- A regulator's output voltage below its input's UVLO is not known (shown as "below regulation"); give UVLO in hints.
- Bidirectional and analog IC pins are taken as high-impedance with blank firmware; a pin with an internal pull or
  a strap driven by the chip at reset needs a hint.
- The resistance-to-ground upper bound ignores ESD diodes and IC paths that a DMM's test voltage can forward-bias.
- A design `standoff:` waiver (leakage accepted in use) does not lift the bench ceiling: a bench supply held above a TVS working voltage at a high current limit heats the TVS.
- When the ceiling equals the nominal (a 5 V board with a 5 V ESD array), the OVP equals the set-point.
- Open-drain outputs and NTCs are taken at their idle state and 25 C; a state where a chip pulls a line low needs a hand-written check and a skip.
- Reverse-polarity states only check that rails stay within 0.3 V of zero; reverse ratings are not analysed.
- Monolith is not covered: its build needs the KiCad libraries (no drawn sheets in the repo).
