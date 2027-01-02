---
name: circuit-as-code
description: Turn a signed requirements.yaml into a circuit written as Python (designs/<board>/top.py) with its limits, budgets and mechanics files, pass every circuit gate in order, and make the first start board for layout. Use when starting a new board, choosing parts for one, adding or changing a block, swapping a part, or when build.sh, the intent gate, sourcing, sim or ERC reports something.
---

# Circuit as code

The stage between `skills/requirements-dialogue` (what the board must do) and `skills/layout-flow` (copper). The
netlist, the KiCad sheets, the layout's hot loops, the bring-up plan and the simulations all come from `top.py` and
the files beside it, so **a wrong or missing declaration is a silent fault in every later stage**.

Numbers per kind of block (USB, bucks, bridges, CAN ...) are in `references/block-recipes.md`: read the block's
section before you draw it. Part choice in general: `.claude/skills/component-sourcing`. Power stage theory:
`.claude/skills/power-stage-design`. What a schematic reviewer looks for: `.claude/skills/schematic-design-review`.

## 1. The files

| File in `designs/<board>/` | What it holds | Copy the form from |
|---|---|---|
| `requirements.yaml` | signed answers; comes first, changes first | `skills/requirements-dialogue` |
| `top.py` | the circuit, one function per block | `designs/usbhub` (small), `designs/kvm` (large) |
| `limits/<part>.json` + `limitsmap.json` | ratings with page and quote; `"Lib:Symbol": "file name"` | `designs/pdtap/limits` |
| `budgets.json` | operating point, loss, loop nH, noise victims, pair and clearance rules | `tools/layout/docs/budgets.md` |
| `mech.json` | outline, holes, fixed connectors `{ref: [x, y, deg]}`, edges | `designs/usbhub/mech.json` |
| `sim.json` | which operating points and tolerances to simulate | `skills/circuit-sim`, `designs/usbdev` |
| `spacing.json` | creepage domains; for any board with a net above 30 V | `designs/hvboost`, `tools/spacing/README.md` |
| `symbols/`, `footprints/` | parts KiCad lacks, and supply-pin fixes | `designs/usbhub/symbols/make_symbols.py` |
| `sheets/` | the drawing: every page placed by hand so that a person can read it | `skills/schematic-drawing`, `designs/pdtap/sheets` |
| `build.sh` | the gates | `designs/pdtap` (its last step is `sheets.sh`) |
| `make_start_board.sh` | the first board | `designs/usbhub` |
| `README.md` | choices, waivers and open items, each with a reason | |

`python3 tools/requirements/req.py emit designs/<b>/requirements.yaml designs/<b>` writes the keys of `budgets.json`
and `mech.json` that the requirements own. Do not edit those by hand: change the requirement. An old KiCad sheet can be turned
into a block with `tools/import/sheet_to_block.py`.

## 2. Choose parts before writing code

1. **The order code is what gets built, not the MPN text.** Read the part behind the code: maker, value, voltage,
   package. Paid for by: usbhub's "24 MHz" code C9006 is a 25 MHz crystal (no USB at all); one 4.7 µF code had a
   16 V part behind a 6.3 V MPN in four designs; an "SHT40" code was a flip-flop (`docs/sourcing/`).
2. **Check a connector's gender and mating side in the maker's drawing**, never from the footprint name. usbhub's
   four "USB-A receptacles" (1001-011-01101) are male plugs: a blocking finding.
3. **Use ratings from the maker's table, not from a value string.** hvboost's inductor "2.6A" is 2.10 A in the
   maker's table while the current limit can reach 2.55 A.
4. **Start from the maker's reference circuit for your exact output voltage** and write down each departure. pdtap
   left out the 75 pF feed-forward capacitor that TI's 5 V row has.
5. **A pin-compatible substitute is a circuit change.** CH224K to CH224A changes two resistors, a capacitor and a
   pin rating. Redo the limits file: a limits file for the old MPN proves nothing.
6. **One table for repeated values** at the top of `top.py` (value, MPN, LCSC together; `R04` and `CAP` in kvm), so
   a code can't drift from its value.
7. **Draft limits from the PDF**, then check them by eye:
   `python3 tools/datasheet/ds_limits.py draft part.pdf --part X --symbol lib.kicad_sym:X --out draft.json`, then
   `check`, then `promote`. `python3 spikes/02-seeded-faults/intent_check.py verify <limits> <pdf dir>` proves each
   quote is on its page. A number without a page is written `UNVERIFIED`, and that word means "nobody checked".

## 3. Write `top.py`

```python
import sys
from kernel import *
gnd, vbus, v3v3 = Net("GND"), Net("VBUS"), Net("3V3")
volts(0, gnd)
declare(vbus, kind="power", current_a=0.5, max_v=5.5, normal_v=5.25)   # max_v: worst state, faults included
declare(v3v3, kind="power", current_a=0.12, max_v=3.6, normal_v=3.37)
def supply():
    with block("Supply"):                       # one placement group
        section("3.3 V LDO")                    # one group inside it
        u = part("Regulator_Linear", "AP7361C-33E", "U101", "AP7361C-33E", "Package_TO_SOT_SMD:SOT-223-3_TabPin2", LCSC="...", MPN="...")
        u["VI"] += vbus; u["VO"] += v3v3; u["GND"] += gnd
        C("C101", "10u 16V", "0805", vbus, gnd, serves="U101.VI", LCSC="...", MPN="...")
        C("C102", "10u 16V", "0805", v3v3, gnd, serves="U101.VO", LCSC="...", MPN="...")
supply()
if __name__ == "__main__":
    comps, nets = build(sys.argv[1] if len(sys.argv) > 1 else "out")
```

This runs as it is. Pin names must match the symbol (a wrong one is refused with the list of valid names). `u["VDD"]`
joins **every** pin of that name; `u[7]` is by number; unused pins get `+= NC`. An overbar name is `"~{RESET}"`.
Pass `Net` objects between functions: a name created twice is an error. Number blocks 1xx, 2xx, 3xx.

### Declare for the later stages

| Declare | Who uses it | If you forget it |
|---|---|---|
| `declare(net, current_a=)` or `kind="power"` | copper width, planes, loss, bring-up | the net is laid out as a signal; the switch node needs `current_a` too (pdtap's had none) |
| `kind="switching", swing_v=, edge_ns=` | noise solver, router | a clock or gate runs beside a sense line. SPI and PWM nets count |
| `kind="sensitive"` | noise solver | FB, COMP, RBIAS, bridge inputs, crystal nodes get no protection |
| `max_v`, `normal_v` / `volts(5.5, a, b, normal=5.0)` | intent gate (abs max / recommended), spacing | **the net is skipped with no message** |
| `across(v, "C105")`, `across(12, "Q201.G")` | cap rating on a floating node, gate-source | bootstrap caps, gates and clamps go unchecked |
| `serves="U1.VIN"`, `within_mm=` | placement | the bypass capacitor lands anywhere |
| `hot_loop(name, supply, ret, switch_pins, caps)` | loop nH, placement, ringing | the most important placement has no goal |
| `kelvin(name, "R207", pos, neg)` | sense routing | taps share the power copper |
| `heat("U201", 1.2, "why")` | thermal, via count | take the loss from the maker's efficiency curve, not a guess. A converter that loses about 1 W needs a thermal pad: on PD Tap a SOT-23-6 came to 74 K rise and an HSOIC-8 with pad to 46 K at the same loss, and the change cost a second layout |
| `expect(name, expr, target, tol, unit, at="U1.FB", VFB="PART.VFB", Rtop="R1", ...)` | intent gate, tolerance sim | nobody recomputes the divider after a swap |
| `draw_as("buck", "U201", ...)` | the machine draft only | nothing: people get the hand-placed pages |

- `max_v` is the highest voltage in **any** state: the TVS clamp level on the input, the open-loop level on an FB
  fault, a plugged-in cable on a connector pin. `normal_v` is the highest in normal use.
- Hot loop pins, closest capacitor first in `caps`: converter in one package `["U1.VIN","U1.GND"]`; buck with a catch
  diode `["U1.VIN","U1.SW","D1.K","D1.A"]`; half bridge with shunt `["Q1.D","Q1.S","Q2.D","Q2.S","R1.1","R1.2"]`.
  A **boost's** hot loop is on its **output**: `["D1.K","D1.A","Q1.D","Q1.S","R1.1","R1.2"]`.
- Write an `expect` for every divider, RT, RC delay, current-limit and crystal load. Set `tol` to the worst case of
  the parts you chose: a buck with 1 % resistors and the chip's VFB spread is about ±4 to 5 %, and ±2 % fails the
  sim gate later (pdtap, hbridge, sensor).
- `waive("rule: ref", "reason")` prints on every build. A waiver whose reason is "from memory" is an open item for
  the README.

### Rules that hold for every board

- **A board with blank firmware must be safe.** Every enable, chip select, gate and driver-enable pin has a pull to
  its safe state; one LED works with no firmware; configuration straps can be reached by jumper.
- **Every connector pin, button, LED and jumper gets a printed function**, polarity and voltage limit ("12 V ONLY").
  Put the text in the start board: sensor, usbdev and others were laid out with references only.
- **Test points** for every rail and signal the bring-up plan measures, and ground points beside them.
- **Close every budget with maxima, not typicals**: source minimum limit against load maximum plus one faulted port.
- **Space edge connectors by the mating plug's moulding, not the footprint** (kvm HDMI: 18 mm pitch, plugs read as
  20 to 20.6 mm wide in two makers' drawings). Put the footprint's "PCB edge" line on the board outline.
- **Two protections that share a pin are one protection.** hvboost's backup overvoltage path ended on the same FB
  pin whose short it was meant to survive.

## 4. Run the gates, in this order

Once per machine:
```
docker create --name ks kicad/kicad:10.0; docker cp ks:/usr/share/kicad/symbols /tmp/kisym; docker rm ks
export SYMBOL_DIRS=/tmp/kisym
bash tools/sourcing/fetch_data.sh                 # parts snapshot in ~/.cache/pcb-sourcing
apt-get update && apt-get install -y ngspice      # the sim gate needs it
```

| # | Gate | Command (from the repo root) | A failure means |
|---|---|---|---|
| 0 | Requirements | `python3 tools/requirements/req.py gate designs/<b>/requirements.yaml` (`--draft` before signing) | an answer is assumed and unsigned, or numbers conflict. Go back to the dialogue |
| 1 | Build | `bash designs/<b>/build.sh` (20 to 35 s) runs 1a to 1d | see below |
| 1a | Kernel | `python3 top.py out` | forgotten pin, one-pin net, `serves` that shares no net, broken hot loop. Fix the code; mark `NC` only if the datasheet allows it open |
| 1b | Intent | `intent_check.py check` | see the next table |
| 1c | Readable sheets = netlist | `tools/schematic/sheets.sh designs/<b>` (pages placed by hand: `skills/schematic-drawing`) | a page joins or splits a net, has overlaps, or is scattered pieces. Fix the page in `sheets/`. Then look at every page |
| 1d | ERC | `kicad-cli sch erc` in Docker | **read `out/sheets/erc.json`**: only hvboost's build stops on ERC errors |
| 2 | schcheck rules | below | levels, enables, buses, pull-ups, pin use |
| 3 | Order codes | `python3 tools/sourcing/gate.py designs/<b>/out/netlist.json --boards 5 --out /tmp/src_<b>` | missing code, no stock, or a code whose package or value differs |
| 4 | Limits match parts | `python3 tools/datasheet/second_source.py bom designs/<b>/top.py --pcbparts ~/.cache/pcb-sourcing/pcbparts` | `MISMATCH`: the code is another part. This caught the 25 MHz crystal |
| 5 | Simulation | `python3 tools/sim/sim.py gate designs/<b>` | tolerance, stability or start-up. Method: `skills/circuit-sim` |
| 6 | Spacing (over 30 V) | `python3 tools/spacing/spacing.py designs/<b>/spacing.json --constraints designs/<b>/out/constraints.json --check` | a net above 30 V has no domain. Distances are PROVISIONAL until someone checks the standard |
| 7 | Bring-up plan | `python3 tools/bringup/bringup.py plan designs/<b>`, then `gate` | `stale`: something changed since the plan. Regenerate after every change (`skills/bringup-stage`) |
| 8 | Design review | `skills/design-review` | gates cannot see a wrong connector or a wrong idea. Do it **before** layout |

Intent gate findings:

| Rule | Meaning, and the right fix |
|---|---|
| `cap` | capacitor rated under the net's `max_v`: raise the rating, do not lower `max_v` |
| `absmax`, `recmax`, `tested`, `ceiling` | net above a pin's rating: `max_v` against absolute, `normal_v` against recommended |
| `standoff`, `clamp` | TVS works below the steady voltage, or clamps above what sits behind it |
| `expect` | the value computed from real parts and datasheet facts misses the target |
| `capon` | the maker's minimum capacitance or its rating on a pin is not met |
| `exclusive`, `ground`, `stage`, `bus` | shared pin that must be alone, missing ground, bridge stage or bus wiring |
| `norow`, `nofacts` | a pin has no rating row, or a part of 3 or more pins has no limits file: write it |

**"no findings" is not "checked".** The gate says nothing, and passes, when (each tried on pdtap):
- a capacitor value has no voltage (`"10u"`): always write `"10u 25V"`;
- a net has no `max_v`. List them after each build; the answer should be empty:
  ```
  python3 -c "import json,sys;c=json.load(open(sys.argv[1]+'/constraints.json'))['nets'];n=json.load(open(sys.argv[1]+'/netlist.json'))['nets'];print([k for k in n if c.get(k,{}).get('max_v') is None])" designs/<b>/out
  ```
- a TVS value matches no `standoff` row in the limits file (a made-up `SMBJ99A` passed);
- a limits row is `UNVERIFIED`: it is used like a real one. `grep -rl UNVERIFIED designs/<b>/limits`; most files of
  the first seven boards are on that list.

Also: write `"4.7R"`, not `"4R7"` (read as 4); a `"DNP 24k"` part can't be used in an `expect`.

### schcheck

Add the board to `tools/schcheck/designs.json` first (kvm and usbhub are missing there, so they were never run), then:
```
python3 tools/schcheck/bench.py run --designs <b> --n 0 --out /tmp/sb0      # held-out boards: --with-held-out
python3 -c "import json;print(json.dumps(json.load(open('/tmp/sb0/<b>/results.json'))['base'],indent=1))"
```
Triage each one: fault, deliberate choice (waive with the reason), or false alarm. Typical false alarms: a `_Feed` symbol from
your own library is not recognised as a fuse, bead or FET; strap pins with a bus name read as a bus; nets between coupling
capacitors. The rules miss connector pinouts, resistor values and one missing cap of a bank (`tools/schcheck/README.md`):
that is what the review in step 8 is for.

### ERC

`power_pin_not_driven` means a supply reaches the chip through a fuse, bead, FET or connector. Do not learn to ignore it:
copy the stock symbol with that pin typed `power_out` (`_Feed`, see `designs/usbhub/symbols/make_symbols.py <KiCad symbols>`),
then make ERC a hard gate in `build.sh` as `designs/hvboost/build.sh` does. hbridge, pdtap and sensor still
carry 3 or 4 such errors, in which a real one would be hidden.

## 5. First start board

```
bash designs/<b>/make_start_board.sh /tmp/sb_<b>
```
It needs the board pack `tools/layout/boards/<b>/` (`board.sh`, `template/`, `place_rules.json`): follow "Checklist for a new board" in
`tools/layout/docs/board-pack.md`. It places the fixed parts of `mech.json`, parks the rest beside the outline, and
**overwrites the pack's `template/board.kicad_pcb`**. Check: part and hole counts equal the build's, connector mouths face out, plugs
clear each other. Then:
- fast pairs: write the `diff_pair` and `impedance` rules in `budgets.json` now, and follow `skills/high-speed-pairs`;
- layout: `skills/layout-flow`. Order files: `skills/fab-package`.

## 6. Changing a finished circuit

Requirement first, then `top.py`, limits, `expect`, build, gates 2 to 7, README, board. Swapping one part touches: LCSC,
MPN, value, footprint, limits file, `limitsmap.json`, `expect`, `sim.json`, bring-up plan. A new part must also be
placed on its page in `sheets/`. Older boards without a `sheets/` folder still build a machine draft: give them pages
before anyone is shown their schematic.

## Hard rules

- **A person only ever gets a schematic made by `skills/schematic-drawing`.** The owner should never have to ask for a
  readable one. The machine draft (`draw.py`) is not to be delivered, attached or shown.
- Never order anything, and never put a key or a personal detail in a design file.
- A number is from a datasheet page, a named web source, or a computation shown in the README. From memory means
  `UNVERIFIED`, and an open item.
- Never raise a limit, lower a `max_v` or widen a `tol` to make a gate pass. Fix the circuit, or waive with the reason.
- Report a failed or skipped gate as failed or skipped, with its output.
