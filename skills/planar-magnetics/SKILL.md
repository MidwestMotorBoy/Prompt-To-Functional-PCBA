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

Do this first and write the answer down, with the price of a bought part that has the same inductance, current and resistance.
From a sweep of 320 buck points and 48 V transformers (`tools/planar/payoff/README.md`; all calculated, and the high-frequency wire loss of bought ferrite inductors was estimated,
which could move 45 of the 320 verdicts towards the board):

| Situation | Choose |
|---|---|
| Inductor, by default; always at 2 MHz and up; only 4 layers | Buy. A cheaper part usually loses no more. |
| Inductor of about 10 to 60 A at 200 to 500 kHz, 12 or 24 V to 3.3 or 5 V, 6 layers of 2 oz | Board can gain 0.2 to 0.9 points |
| Nothing taller than the core (3 to 8 mm) allowed, below about 700 kHz | Board |
| Transformer to about 60 to 100 W | Level on loss with catalogue planar parts, a third of the cost, more area |
| Transformer above about 100 to 150 W | Board |
| Resonant inductor (full swing, no DC) | Board, never a moulded powder part |
| Dozens of turns, or under 100 kHz | Buy or wind |

## 1. Write down what the magnetic part must do

From the converter design, before touching copper: inductance (magnetising and, for a resonant part, leakage or series), turns
ratio, volt-seconds per cycle, the current waveform of every winding at the worst operating point, highest peak current including
the chip's current limit at its upper tolerance, isolation need, ambient, height. Formulas per topology: `references/waveforms.md`.
Work out the worst point for copper (lowest input, full load) and the worst for flux separately. They are often different points.

## 2. Core, turns, gap

1. Turns from flux swing: `dB (peak to peak, T) = volt-seconds / (N x Ae)`. Start near dB = 0.2 T at 100 to 200 kHz for a
   3C95-type ferrite, 0.1 T at 500 kHz, 0.05 T above 1 MHz with 3F4. Too few turns heats the core, too many heats the copper. In a flyback or buck choke step 2 usually decides instead.
   The output winding sets the volts per turn, and every other winding is a whole multiple of it: with 5 V per turn a 12 V bias comes out as 10 or 15.
2. Peak flux: `B = L x Ipeak / (N x Amin)`, under 80 % of `Bmax_T` (already the 100 C value), at the current limit and not only at full load. `Bmax_T` is at 1200 A/m; many sets are guaranteed for only 0.32 to 0.33 T at 250 A/m, so treat 0.33 T as the wall.
   Set the limit so that its lowest value is still 10 % above the full-load peak. Forward and bridge types carry mostly load current, which makes no flux: there, check one
   full pulse of the largest duty from zero flux at highest input (`dmax` in the operating point). It often saturates; then the controller needs a volt-second limit or soft start (`vs_max`), and
   that goes in the report as a requirement. Their gap is chosen for the DC offset to be tolerated, not for an inductance; a series capacitor or peak-current control helps.
3. Window: whole board thickness + 0.03 mm mask + tolerance must go into `window_h`. `wind.py` refuses if it does not.
4. Gap: `gap = u0 x N^2 x Ae / L - le / u_i` as a start, then adjust to what `solve` reports. A film under all three legs
   counts double (two gaps in series) against a gap ground in the centre leg only. Standard film is 0.025, 0.05, 0.075, 0.127 mm.
   Film works with stock ungapped cores. Its thickness tolerance is the inductance tolerance. Keep copper away from the gap: 0.3 mm or more.
5. Only choose cores you have seen in stock, both halves and the clamp. `cores.json` has E14, E18, E22 and E32 (E32: cut-out is our estimate and no clamp was found in stock). To add one, see `references/adding-a-core.md`.

Take 3 to 5 candidates (turns, layers, gap) through steps 3 and 4 with `loss --quick` (about 25 s each) and one operating-point file for all of them. Compare total watts. Do not polish the first idea.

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
- **A bias winding** of little current needs no layer of its own: `"BIAS": {"with": "P", "width": 0.25, "pins": ["5", "6"]}` runs beside the turns of P, which must be one spiral
  pair. It gets one turn fewer than P (3 beside 2 + 2). Spacing to P comes from an `insulation` entry, otherwise 0.25 mm. **Every other winding must then have one turn per layer**,
  and P at most about 2 or 3 turns a layer. How to rectify it over a wide input range: `references/waveforms.md`.
- **One spiral pair in series per winding.** Four layers of 2 turns in series cannot be drawn: use 4 + 4 on two layers, doubled in parallel.
- **One turn per layer** starts and ends outside the core: easiest, lowest resistance, use it for the high-current winding.
- **Two or more turns per layer** end inside, next to the centre leg, so spirals come in pairs: in on one layer, out on another.
  An odd count is a pair of different sizes: 2 in, then 1 out = 3. `"to": "in"` lets a single turn end inside.
- **Interleave**: primary and secondary layers next to each other (P S S P, or P S P S). It cuts leakage and AC loss, and raises the
  capacitance between windings, which carries switching noise across the barrier. `solve` prints both; choose knowingly.
- **Put parallel layers of one winding in like positions** (mirror-image places in the stack). If one lies nearer the other winding it takes
  most of the high-frequency current. `solve` prints the share each layer takes when one winding feeds another; far from equal means you paid for copper that idles.
- **Primary terminals on one end, secondary on the other.** The ferrite counts as a conductor that both windings sit next to.
- **Copper thickness**: at 200 kHz 2 oz (0.07 mm) is well below skin depth (0.15 mm). Above 1 MHz more thickness buys little AC resistance. Inner layers are usually 1 oz or thinner unless you pay for more: put the real values in `cu`.
- **Via current**: about 1 A per 0.3 mm via as a start. `check` prints the count at every joint. Inside joints have the fewest: `"rules": {"inner_cols": 4}` gives more, `2` gives wider turns.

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

- `op.json` names the converter, one line per point; waveforms are made from the solved inductance, so the same file fits every candidate:
  `{"points": [{"name": "18 V", "topology": "flyback", "f": 250e3, "vin": 18, "vout": 5.1, "iout": 5, "bias": ["BIAS", 0.05], "ilim": 5.3}, {"name": "32 V", ...}]}`.
  Ready pairs of spec and operating points: `tools/planar/examples`.
  Buck, boost, flyback, forward, bridge and llc are known; give both ends of the input range, because the worst point for core loss is often high input. `vout` includes the drops.
  Any other converter: enter waveforms by hand, `references/waveforms.md`. **Never ignore a warning** about flux or volts that disagree.
- `Rac_over_Rdc_as_transformer` is the number that counts for a transformer. `..._alone` is for an inductor, where the ratio can be 20 or
  more at 2 MHz and still not matter if the ripple is small: loss = Idc^2 x Rdc + sum of harmonics.
- **Leakage from `solve` is the turns alone and far too low.** The tabs, vias and layer steps add several times as much: on three finished boards 46 became 110 nH, 40 became 189, 89 became 434, 76 became 123.
  Allow 1.6 to 5 times, most with tight interleaving and a one-turn secondary, for the first snubber or clamp estimate, then use `drawn.sh` on the board (section 5).
- `core_W_limit` is the maker's guaranteed limit, about twice typical. `heat` uses it at the worst point; so should you.
- `heat` is a bare board with nothing but the winding: it reads high. planarllc's transformer gave 113 C this way at 42 V with typical core loss, and 87 C on its real
  board with pours. Under about 110 C is a good sign; over 130 C change the design. Plan for under 100 C on ordinary FR4 on the real board, at the highest ambient.

How far to trust them: inductance within 6 % of the maker for nine gapped E18 and E22 cores, high at small gaps; `drawn.sh` reads up to 8 % higher than `solve` with thin film; film of 0.05 mm or less makes 5 um at a joint count for 10 % of L; resistance follows the drawn copper but
assumes nominal plating; core loss exponents for 3C95 are taken from a sister grade; temperature good to about 20 %.

## 5. On the board

**First a coupon:** `python3 coupon.py spec.json out_folder` (1 to 2 min) makes a small checked KiCad board of the part alone: pours, stack-up, project file, rules, KiCad's rule check,
shorted-turn and as-drawn checks, picture. It gives the real leakage before the converter board exists, and its `.kicad_pro` and `.kicad_dru` are the ones to copy from. Then, on the converter board:

1. `python3 wind.py footprint spec.json <board>.pretty/<name>.kicad_mod`. Pads on both outer sides carry the pin numbers of the spec. The symbol needs exactly those
   pins; pads named J1, J2 are inner joints and get no net. Put the rule it prints into the board's `.kicad_dru`, or each inner joint gives false hole errors. The winding is a net-tie footprint: KiCad's rule check cannot see a short in it.
2. Pour from the pads straight outwards, never beside or past them; the footprint's keep-out opens only that way. KiCad's y axis points down, so the board shows `wind.py`'s picture upside down. The switching pour of planarllc ran 0.3 mm past its tab, bridged the slit to the next turn, and
   shorted it. KiCad passed; the owner saw it in the picture.
3. After every change of copper run on the finished board, and make the board script stop on failure:
   `python3 wind.py job spec.json job.json --part=T1` once, then `./drawn.sh board.kicad_pcb job.json` (1 to 2 min a part, 2 GB, needs Docker). It looks for shorted turns, works out turns,
   inductance, leakage and resistance from the copper as it lies there, and fails if they are off the design. Put its leakage into the converter simulation.
4. Look: `copper_items.py board.kicad_pcb items.json` (KiCad's python, in `kicad/kicad:10.0`), then `python3 look.py items.json out.png`. Follow the slit of every turn past the tabs on every layer.
5. Set the board's copper-to-edge rule to 0.25 mm or less (`min_copper_edge_clearance` in the `.kicad_pro`; the default 0.5 flags every turn, and a board saved from a script has no `.kicad_pro` until you write one). Give primary and secondary nets a clearance rule of their own. Routed slots need 0.2 mm or more at JLC.
6. Plate and clamp stand 2 to 3 mm below the board: standoffs, no bottom parts under them. Order wants: copper weight per layer, stack-up as in the spec, routed slots.
7. Final heat: `heat3d.py` on the finished board (`copper_dump.py` first). In the job a core made by `wind.py` is `{"ref": "T1", "x": .., "y": .., "angle": KiCad orientation in degrees, "spec": "path/spec.json", "core_W": .., "turns": [["1", "2", watts], ...]}`.
   `designs/planarllc/layout/heat.sh` and `heat_job.py` show the use.
8. In simulations use the solved inductance, leakage and resistance, not the target values. Simulate a cold start from 0 V output with every supply fed as it is wired:
   planarllc and planarllc8 both had 50 to 65 A start-up pulses that a fixed 12 V supply in the simulation hid (`designs/planarllc/sim/start.py`).
9. **If the loss is too high**, in this order (calculated on planarllc against planarllc8, 48 V to 12 V, 120 W, 95.0 to 96.3 %): a larger core, more 2 oz layers, better interleaving.
   Lower-resistance FETs and another frequency between 110 and 170 kHz gained nothing. 1 oz inner layers lose most of the gain.

## 6. Isolation

State the class. "Functional" means it is not a safety barrier and must not be fed from mains or touched. For functional distances over 30 V see
`tools/spacing` (IEC 60664-1, the owner's choice; values provisional). It refuses basic and reinforced insulation: take those from the standard itself and have the owner confirm. Put the distances in `insulation`: `copper_mm` between copper on one layer, vias included, and `layer_mm` through the
laminate. The core is a conductor: the way from primary to core plus core to secondary counts. `check` prints `to_core_mm` for each winding (0.03 for one on an outer layer: only solder mask); a `core_mm` in the `insulation` entry makes the sum a requirement.
Bias to primary carries the full primary voltage at the far end of the winding: give it an entry too. Safety standards also ask for a
minimum thickness or number of laminate layers for reinforced insulation; read the one that applies.

## 7. Hand over

Report: spec file, picture, core order numbers with stock and date, table of L, leakage, resistance, loss and temperature at the worst points, what was assumed,
and the bench list: measure inductance and leakage before applying power, trim with film, then ringing, efficiency, temperature.

`references/traps.md` lists the mistakes already made. Worked boards: `designs/planarbuck` (4 layers, E14, 2.1 MHz), `designs/planarllc` (6 layers, E22, 48 V to 12 V).
