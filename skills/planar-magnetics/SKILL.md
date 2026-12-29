---
name: planar-magnetics
description: Design an inductor or transformer whose windings are the board's own copper around a bought planar ferrite core - pick core, turns and gap, draw the winding from a short JSON spec, compute inductance, leakage, AC copper loss, core loss and temperature with tools/planar, put it on a KiCad board and prove no turn is shorted. Use when a converter needs a transformer or inductor and board windings are wanted or being weighed against a bought part, or when reviewing a board that has windings drawn in copper.
---

# Inductors and transformers in the board's copper

The board carries the turns, a bought E half and plate go through cut-outs in it. `tools/planar/wind.py` draws and solves
any such part from one JSON spec; you choose the core, the turns, the layers and the gap. Nothing made this way has been
measured yet: call every number "calculated", and list what the first board must measure.

Run everything from `tools/planar`. Setup: `apt-get install libglu1-mesa libxrender1 libxcursor1 libxft2 libxinerama1`, then
`pip install numpy scipy shapely gmsh scikit-fem pyamg matplotlib`. `python3 wind.py selftest` (1 min) must say pass before you trust a result.

## 0. Is it worth it?

Do this first and write the answer down. Price a bought part with the same inductance, current and resistance.
A 1 uH 6 A buck choke costs about $0.12; the board version needed about $2.70 of core parts, 2 oz copper and more area, and was
no better. Board windings make sense when the part is a transformer (exact repeatable leakage, easy interleaving), when height
is limited, when the current is high and turns are few (1 to about 8 per winding), or when the board has 6 or more layers anyway.
They fit badly when a winding needs dozens of turns, or below about 100 kHz.

## 1. Write down what the magnetic part must do

From the converter design, before touching copper: inductance (magnetising and, for a resonant part, leakage or series), turns
ratio, volt-seconds per cycle, the current waveform of every winding at the worst operating point, highest peak current including
the chip's current limit at its upper tolerance, isolation need, ambient, height. Formulas per topology: `references/waveforms.md`.
Work out the worst point for copper (lowest input, full load) and the worst for flux separately. They are often different points.

## 2. Core, turns, gap

1. Turns from flux swing: `dB (peak to peak, T) = volt-seconds / (N x Ae)`. Start near dB = 0.2 T at 100 to 200 kHz for a
   3C95-type ferrite, 0.1 T at 500 kHz, 0.05 T above 1 MHz with 3F4. Too few turns heats the core, too many heats the copper. Aim for copper loss somewhat above core loss at full load.
2. Peak flux: `B = L x Ipeak / (N x Amin)`, under 80 % of `Bmax_T` (already the 100 C value), at the current limit and not only at full load.
3. Window: whole board thickness + 0.03 mm mask + tolerance must go into `window_h`. `wind.py` refuses if it does not.
4. Gap: `gap = u0 x N^2 x Ae / L - le / u_i` as a start, then adjust to what `solve` reports. A film under all three legs
   counts double (two gaps in series) against a gap ground in the centre leg only. Standard film is 0.025, 0.05, 0.075, 0.127 mm.
   Film works with stock ungapped cores. Its thickness tolerance is the inductance tolerance. Keep copper away from the gap: 0.3 mm or more.
5. Only choose cores you have seen in stock, both halves and the clamp. Two are in `cores.json` (E14, E22). To add one, see `references/adding-a-core.md`.

Take 3 to 5 candidates (turns, layers, gap) through step 3 and 4 with `--quick` (about 20 s each) and compare total watts. Do not polish the first idea.

## 3. Write the winding spec

Header of `wind.py` has the full format. Example, 4 turns to 2 + 2 with a centre tap on 6 layers:

```json
{"name": "T_X", "what": "4 : 2+2", "core": "E22/PLT22-3C95", "spacer": 0.127, "temp": 80,
 "cu": [0.07, 0.07, 0.07, 0.07, 0.07, 0.07], "dielectric": [0.104, 0.434, 0.104, 0.434, 0.104],
 "windings": {
  "P": {"end": "+y", "sections": [{"layers": ["F.Cu"], "turns": 2}, {"layers": ["B.Cu"], "turns": 2}], "pins": ["1", null, "2"]},
  "S": {"end": "-y", "sections": [{"layers": ["In1.Cu"], "turns": 1}, {"layers": ["In3.Cu"], "turns": 1},
        {"layers": ["In2.Cu"], "turns": 1}, {"layers": ["In4.Cu"], "turns": 1}], "pins": ["3", null, "4", null, "5"]}},
 "insulation": [{"between": ["P", "S"], "copper_mm": 0.25, "layer_mm": 0.1}]}
```

Rules that decide how good it is:

- **One layer holds one section.** Parallel layers are one section with several layers in its list, joined only at the tabs.
- **One turn per layer** starts and ends outside the core: easiest, lowest resistance, use it for the high-current winding.
- **Two or more turns per layer** end inside, next to the centre leg, so spirals come in pairs: in on one layer, out on another.
  An odd count is a pair of different sizes (2 in, 1 out = 3).
- **Interleave**: primary and secondary layers next to each other (P S S P, or P S P S). It cuts leakage and AC loss, and raises the
  capacitance between windings, which carries switching noise across the barrier. `solve` prints both; choose knowingly.
- **Put parallel layers of one winding in like positions** (mirror-image places in the stack). If one lies nearer the other winding it takes
  most of the high-frequency current. `solve` prints the share of each; far from equal means you paid for copper that idles.
- **Primary terminals on one end, secondary on the other.** The ferrite counts as a conductor that both windings sit next to.
- **Copper thickness**: at 200 kHz 2 oz (0.07 mm) is well below skin depth (0.15 mm). Above 1 MHz more thickness buys little AC resistance. Inner layers are usually 1 oz or thinner unless you pay for more: put the real values in `cu`.
- **Via current**: about 1 A per 0.3 mm via as a start. `check` prints the count at every joint. Inside joints have the fewest.

## 4. Check, look, solve

```
python3 wind.py check   spec.json                 # must pass; prints winding names, narrowest copper, vias
python3 wind.py picture spec.json out.png         # open it and look
python3 wind.py solve   spec.json out.json        # ohms, inductance, leakage, AC ratio, capacitance (1 min; --quick 20 s)
python3 wind.py loss    spec.json op.json         # watts at one operating point
python3 wind.py heat    spec.json op.json --board=60x50 --ta=25
```

In the picture follow each winding with your finger from first pin to last: one way round the centre leg throughout, no turn
closed on itself, white vias only where layers must join.

- `op.json` holds the current of every winding over one period and the volt-seconds. **Currents are positive into the first pin.**
  Test: the sum of turns x current over all windings at any moment is the magnetising ampere-turns, which is small in a transformer
  and never jumps in a flyback. `loss` warns when flux from the currents and flux from the volt-seconds disagree by over 20 %: fix the waveforms, do not ignore it.
- `Rac_over_Rdc_as_transformer` is the number that counts for a transformer. `..._alone` is for an inductor, where the ratio can be 20 or
  more at 2 MHz and still not matter if the ripple is small: loss = Idc^2 x Rdc + sum of harmonics.
- `core_W_limit` is the maker's guaranteed limit, about twice typical. Size the cooling for it.
- `heat` is a bare board with nothing but the windings: it reads high. planarllc's transformer gave 113 C this way at 42 V and 87 C on its real
  board with pours. Under about 110 C here is a good sign; over 130 C change the design. A winding above 100 C on ordinary FR4 is too hot in the end.

How far to trust them: inductance +2 to +8 % against the maker for five gapped E22 cores, always high; resistance follows the drawn copper but
trusts nominal plating; core loss exponents are assumed; temperature good to about 20 %.

## 5. On the board

1. `python3 wind.py footprint spec.json <board>.pretty/<name>.kicad_mod`. Pads on both outer sides carry the pin numbers of the spec. The symbol needs exactly those
   pins; pads named J1, J2 are inner joints and get no net. The winding is a net-tie footprint: KiCad's rule check cannot see a short in it.
2. Pour from the pads outwards, never beside or past them. The switching pour of planarllc ran 0.3 mm past its tab, bridged the slit to the next turn, and
   shorted it. KiCad passed; the owner saw it in the picture.
3. After every change of copper run both on the finished board, and make the board script stop on failure:
   `copper_items.py board.kicad_pcb items.json` (KiCad's python, `docker run kicad/kicad:10.0`), then `python3 short_check.py items.json`.
4. Zoom into every winding terminal on every layer in a render.
5. Set the board's copper-to-edge rule to 0.25 mm or less (default 0.5 flags every turn). Routed slots need 0.2 mm or more at JLC.
6. Plate and clamp stand 2 to 3 mm below the board: standoffs, no bottom parts under them. Order wants: copper weight per layer, stack-up as in the spec, routed slots.
7. Final heat: `heat3d.py` on the finished board (`copper_dump.py` first). In the job a core made by `wind.py` carries `"spec": "path/spec.json"` in place of `"kind"`.
   `designs/planarllc/layout/heat.sh` and `heat_job.py` show the use.
8. In simulations use the solved inductance, leakage and resistance, not the target values.

## 6. Isolation

State the class. "Functional" means it is not a safety barrier and must not be fed from mains or touched. For anything else take the distances from
`tools/spacing` (IEC 60664-1, the owner's choice) and put them in `insulation`: `copper_mm` between copper on one layer, vias included, and `layer_mm` through the
laminate. The core is a conductor: distance from primary to core plus core to secondary counts, and `wind.py` does not check that sum. Safety standards also ask for a
minimum thickness or number of laminate layers for reinforced insulation; read the one that applies.

## 7. Hand over

Report: spec file, picture, core order numbers with stock and date, table of L, leakage, resistance, loss and temperature at the worst points, what was assumed,
and the bench list: measure inductance and leakage before applying power, trim with film, then ringing, efficiency, temperature.

`references/traps.md` lists the mistakes already made. Worked boards: `designs/planarbuck` (4 layers, E14, 2.1 MHz), `designs/planarllc` (6 layers, E22, 48 V to 12 V).
