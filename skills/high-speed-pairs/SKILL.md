---
name: high-speed-pairs
description: Lay out USB 2.0, USB 3 and HDMI class differential pairs with the layout kit, from the schematic to the graded board - chip rotation and channel or port assignment so nothing crosses, allowed P/N swaps, stack-up and width/gap from the field solver, net classes, pair rules in budgets.json and which of them cannot be met, the U-turn and the crossover, drawing pairs with `L pair` or by script or leaving them to the router, ESD arrays, coupling capacitors, via pairs and ground vias, reference planes, skew, and checking. Use on any board with 90 or 100 ohm pairs, before placement and again before routing.
---

# High-speed pairs: schematic to graded board

Order of work: connectors and pin order, stack and net class, rules, placement, pairs, then everything else. The pairs
decide the placement, and the router comes after them. Commands run from the repo root; `L` is
`tools/layout/layout.sh`, `$R` the runs folder (`$LAYOUT_RUNS`).

Where a number comes from: **[maker]** a maker's document as this repo records it, **[solver]** our 2-D field solver,
**[board]** measured on our board files, **[choice]** a limit the design set for itself, **[memory]** not checked.
No board here has been built: "worked" means it passed the rules, not that a link came up.

| Board | Speed | What it teaches |
|---|---|---|
| `designs/usbdev` | USB 2.0 full speed, 1 pair, 4 layers | when little of this matters |
| `designs/usbhub` | 480 Mbit/s, 5 pairs into one QFN, 4 layers | the U-turn, several pairs as one plan. Its USB-A parts are plugs, not sockets: never copy its connector side |
| `designs/kvm` | USB 3 and HDMI, 38 stretches, 6 layers | pin order first, pairs by script |

## 1. Connectors and pin order, before any placement

**Settle the connectors first: right part, gender, pitch. A later change redraws every pair.**
- Read the footprint's description and its "PCB Edge" line. A plug and a socket share a symbol but have mirrored pads.
  (usbhub: four male USB-A parts; a female one swaps the D+/D- and VBUS/GND sides, so the pairs must be redone.)
- Set the pitch from the mating **plug's** body, not the socket's courtyard. (kvm: HDMI sockets at 18 mm; plug bodies
  read as 20 to 20.6 mm from two cable makers' drawings, so three cables do not fit. The review asked for 22 mm.)
- Check a hand-drawn footprint's pin row against the maker's drawing, component side. A mirrored USB 3 row swaps TX
  with RX, and no polarity setting repairs that.

**Then turn the chip until its pairs come out in the connector's order.** Read both ends along the same board axis
(west to east for connectors on a north or south edge):

| The chip's pin row | Same order? | Result |
|---|---|---|
| faces the connector | yes | direct, one layer, no via: the best case (kvm: 8 HDMI input pairs, 15.6 to 16.3 mm, 0 vias) |
| faces away | yes | U-turn: leave the chip, one via pair just past the pins, back **under** the chip on the other outer layer. 2 vias per line, no crossover (usbhub, four ports) |
| either | no | turn the chip 180 degrees and read again; else reassign ports or channels; a crossover comes last |
| is on a side edge | nest them | the pin nearest the connector takes the inside of the bend, the farthest the outside |

After `L moves <run> $R/<run>/moves.txt`, in seconds:
```
L nets <run> | sed -n '/^CHIP EDGES/,/^FAR/p'
```
Bring `N swaps` to 0 for the pair nets of a chip edge. usbhub's hub with its pins towards the ports reads `28 swaps`.
Turned by 180 degrees it reads `on the wrong side of the chip: every partner`, and that is the good one: the order is
right and the U-turn fits. The kit prints no order in that case, so compare it yourself; the two lines must be equal:
```
python3 - $R/<run> U201 U312,U322,U332,U342 x <<'E'
import json, sys; sys.path.insert(0, "tools/layout/place"); import plib
run, chip, far, ax = sys.argv[1], sys.argv[2], sys.argv[3].split(","), sys.argv[4]   # far: connectors or ESD arrays
B = plib.Board(run + "/base.e.json"); B.set(json.load(open(run + "/placement.json")))
f = {p["net"]: p[ax] for r in far for p in B.pads(r)}
c = {p["net"]: p[ax] for p in B.pads(chip) if p["net"] in f and p["net"][-1:] in tuple("PNM+-")}
print(*sorted(c, key=c.get)); print(*sorted(c, key=f.get))
E
```

**What may be swapped.** Do it in the circuit code with the reason as a comment, then run the circuit checks again.

| Swap | Allowed? |
|---|---|
| P with N, SuperSpeed | yes at the TUSB8041 [maker, TI]: the link finds the polarity in training. Look it up for any other chip. kvm swaps both upstream pairs at the hub on purpose |
| D+ with D-, USB 2.0 | no. (The USB2514B can undo it in a register, but only over SMBus or EEPROM, not by a strap.) |
| P with N, HDMI | treat as no [memory] |
| channels of a passive switch (HD3SS6126, TS3DV642) | yes, if the same map holds on every side of the switch. kvm: channels 0 to 3 = D2, D1, D0, clock, the connector's own order |
| hub downstream ports | yes, if power enable, over-current pin and printed port number move along |
| channels of an ESD array | yes when they are equal (USBLC6, TPD4E02B04) |
| TX with RX | never. A hub transmits to pads 8/9 of a Type-A socket and receives from 5/6; on its Type-B, 5/6 carry the hub's transmit |

## 2. Stack-up, width and gap

**Give every layer that carries pairs a whole ground plane right beside it, then let the solver pick the width.**
- 6 layers: ground on In1 and In4, supplies on In2 and In3, pairs on F.Cu and B.Cu (kvm: no pair crosses a split).
- 4 layers: B.Cu pairs refer to In2, so pour In2 as ground (`box GND In2.Cu 40 x0,y0,x1,y1` in `copper.txt`) and put
  supplies on the outer layers. A pair that stays on F.Cu over a whole In1 does not need this.
- Check that the layer names match the copper on them (kvm's In2 and In3 are named the wrong way round).
```
python3 tools/layout/si/zcalc.py <board.kicad_pcb> --diff 90 --se 45 --layers F.Cu,B.Cu   # widths for a target
python3 tools/layout/si/zcalc.py <board.kicad_pcb> --check 0.15/0.16 --layers F.Cu        # impedance of a width/gap
python3 tools/layout/si/zcalc.py <board.kicad_pcb> --diff 90 --gap 0.16 --layers F.Cu --write-pro --class USB
```

| Stack | Pair, width / gap in mm [solver] | One line alone at 45 ohm |
|---|---|---|
| 4 layers, 7628 prepreg 0.2104 mm | 0.25 / 0.15 = 91.3 ohm | 0.435 mm |
| 6 layers, 3313 prepreg 0.0994 mm | 0.15 / 0.16 = 90.0 ohm; 0.13 / 0.22 = 100.6 ohm | 0.197 mm |

Both stacks are **unverified**: compare with the fab's table and order impedance control. Ground poured 0.2 mm beside
the pair takes 91.3 to 88.9 ohm on 7628, and 90.0 to 89.3 on 3313 [solver].

**One net class per impedance** (`USB`, `HDMI`), with every net of the pairs in it, both sides of each coupling
capacitor too. The router sees a pair only in a class other than Default, GND, Power, HighCurrent, GateDrive or Kelvin,
with names that differ by `_P`/`_N`, `P`/`N`, `DP`/`DM` or `+`/`-`. The class `track_width` is what it gives the pieces
where the two lines run apart: set it to the single-line width when those pieces are long (0.435 on usbhub).
`--write-pro` overwrites `track_width` with the coupled width: put yours back afterwards.

## 3. Pair rules in budgets.json

Write one block per stretch (a coupling capacitor or series resistor ends a net). Copy the shape from
`designs/kvm/budgets.json`: hard `diff_pair` and `impedance` at what the link needs, the same two soft at good practice,
soft `return_path`, `plane_cut` and `esd_path`. Keys and blind spots: `tools/layout/docs/budgets.md`.

| Limit | USB 2.0, 480 Mbit/s | USB 3, 5 Gbit/s | HDMI, 6 Gbit/s |
|---|---|---|---|
| skew hard / soft, mm | 3.8 [choice] / 1.27 [maker, SPRAAR7] | 0.6 [choice] / 0.127 [maker, SLLSEE4] | 1.0 / 0.25 [choice] |
| vias per line hard / soft | 4 [maker, SPRAAR7] / 2 [choice] | 4 / 2 [choice] | 4 / 2 [choice] |
| impedance band hard / soft | 90 ohm, 15 % / 15 % | 90 ohm, 15 % / 10 % [maker, SLLSEE4] | 100 ohm, 15 % / 10 % [choice] |
| share of length in band [choice] | 0.6 / 0.8 | 0.5 / 0.7 | 0.5 / 0.7 |

Full speed (12 Mbit/s) needs almost none of it: usbdev has 69 % of its length in band, which is harmless there.

**Known too strict: accept the FAIL, name it in the report, do not bend the layout for it.**
- Pair-to-pair `clearance` of 0.76 mm (SPRAAR7) between pairs that share a 0.5 mm pitch chip edge. `ignore` leaves out
  the chip's pads but not the tracks and vias at them: at least four of five usbhub pairs failed on the hand, helper and
  router boards alike. On a new design ask it only between pairs that do not share a chip edge.
- `coupled_share_min` on a stretch of a few mm, where the pin fan-ins are most of it (kvm: 49 % of 2.2 mm and 42 % of
  3.4 mm, against 50 %). Leave `gap_mm` out for stretches under 5 mm.
- `via_return_mm_max` 1.5 mm is a rule of thumb. Try for it; a miss of a few tenths is a note in the report.

**Not too strict, though it looks so: the impedance share.** Lines that run apart at the coupled width read about
120 ohm (0.25 mm on 7628). At the single-line width they count as in band. (usbhub upstream pair: 66 % with thin links,
89 % on the redraw with 0.435 mm links.) The rule does not see ground poured beside the pair, so it prints a little high.

## 4. Placement for pairs

- Connector, ESD array, coupling capacitors (if any), chip, each in line with the one before. Array 2.5 to 4 mm from the
  connector pins [board], turned so that the lines run straight through it. Series resistors stand at the chip.
- Coupling capacitors go only in the pairs **this board transmits**; the far end has its own. Two 0402 100 nF side by
  side and level, equal tracks into both. They split the net in two (`HD1_TX` before, `P1_TX` after).
- Keep one via row's depth clear past the pins of a U-turn chip, or stand the pins' capacitors between the via pairs.
- Thermal vias under that chip and the pairs on B.Cu want the same room. Fix the via columns first and leave lanes
  (usbhub: columns 1.5 mm apart, one pair per lane). Moving a via there later can short a pair.
- A slow pin between two pairs (select, enable, supply): bring it out by hand to its own via before the router runs.

## 5. Who draws the pairs

| Case | Do this |
|---|---|
| one pair, or pairs that do not crowd each other | the router's pair pass; if it must change layer, `EROUTE_PAIR_VIAS=1` and `EROUTE_PAIR_LINKS=1` in the pack's `board.sh` (as usbhub) |
| a few pairs, several into one chip edge | `L pair`, one line per pair |
| many, or runs through arrays, capacitors, switches and connector pins | a script: copy `designs/kvm/layout/pairs.py`, write your own `routes.py` |

The router plans one pair at a time. With four pairs into one chip edge it coupled the runs but left bad ends, or laid
only 3 of 5 pairs pad to pad: 13 to 17 of 19 hard rules, against 19 of 19 for pairs an agent drew [board]. Do not spend
routes on it again. It leaves drawn pairs alone (`joined already ... no run laid`). Set `ROUTE_LAYERS=0,3` in the pack of a 4-layer board, or its slow
signals cut In2 under your pairs (19 of 19 fell to 16).

**`L pair`** needs a placed board (`L place` once). Spec file, one line per pair; the points are its centre line:
```
pair USB_DN2_DP USB_DN2_DM from=U322.6/U322.4 to=U201.4/U201.3 stitch=0 B.Cu 130,126.2 130,127.4 133.5,127.4 136.7,130.6 136.7,138.0
```
```
L pair <run> pairs.spec                    # prints lines, lengths, skew, vias; --write --tune puts them in copper.txt
L hcheck <run>                             # clearances: L pair checks none
```
- A second layer name between two points puts a via pair there. An end off the pads' layer gets its own vias. If the
  lines arrive mirrored it draws a staggered crossover; the centre line must then end on the other layer, a little past
  the pins. `stitch=0` leaves out its ground vias: use it in a packed row and place them yourself.
- Several pairs into one edge are **one plan**: pins nearest the corner run outermost, a column per pair, one row of
  via pairs past the pins. Its via pairs are 1.25 mm wide, so space the columns 1.6 mm at that row, or stagger the rows:
  at the pins' own 1 mm spacing `hcheck` found 8 faults. Worked spec: `docs/usbhub/runs/pairdraw_spec.txt`.
- It draws one width: write the wide-apart links (connector to array) as `track` lines at the single-line width.
- `hcheck` compares with the **last** `L place`: after a change in `moves.txt`, place again before you believe it.

**The script**: a `Chain` is one stretch, pad to pad: `link` (straight, 45 degrees, straight), `start(p, n)`,
`go(points, tune=True)`, `vias(layer, swap=...)`, `corner`, `to(p, n)`, `tail` (each line its own way), `through(array)`.
Pads come from the placement, so a moved part redraws itself. In your copy change `CLR`, `USB`, `HD` (width, gap), the
reference names in the ground-via part, and `power.txt`, the hand power copper it keeps clear of.
```
L moves <run> $R/<run>/moves.txt
python3 designs/<board>/layout/pairs.py $R/<run> > /tmp/lines.txt     # lengths, skew, vias, faults on stderr
cat designs/<board>/layout/power.txt /tmp/lines.txt > $R/<run>/copper.txt
```
Go on at `0 clearance faults` and no `WARN ... no room`; `NOGND` names a via pair with no ground via near it. (kvm: 38
chains in under a minute, then 0 `hcheck` problems and 0 DRC errors on the first place.) Worth copying from `routes.py`:
- **Corner with a layer change**: the via pair sits in a 90 degree turn, and you choose which line takes the outer via, so
  the pair keeps or swaps its sides at no cost (the four HDMI output pairs).
- **Through connector pins**: one line in each gap beside a pin, together again behind it. **Stacked connector**: upper
  socket on F.Cu, lower one on B.Cu between the upper one's pins.
- **USB-C** (A6/B6 and A7/B7 interleave; not in kvm): one line loops outside the pad row, the other inside, all on F.Cu;
  or one line takes two vias. The inside loop lies under the metal shell: a risk until the maker's drawing shows a gap.

## 6. Vias, ground, skew

- Equal vias on both lines, as few as the pin order allows. At a layer change put a ground via within 1.5 mm of each
  signal via (usbhub: 1.07 mm at most) that joins the planes of **both** layers. If the two planes are different nets,
  the return has to cross through a capacitor: ground on both is the better board.
- The planner lays its ground vias before it reads your pairs, and some land on them (`shorting_items` after `L place`).
  Add `unvia GND x,y` for each and a via of your own beside the pair. For a supply drawn entirely by hand add
  `drop <NET> * x0,y0,x1,y1`, or the planner's copy of it stays.
- ESD array: the track runs over its pads, never to it on a branch; its ground pad gets a via within 1 mm.
- **Skew is judged pad to pad.** A run tuned to 0.1 mm with its links left to the signal pass graded 2.5 mm. Draw the
  links too, make both ends alike, then bump the shorter line on its longest straight (`--tune`). kvm: 0.08 mm at most.
- Via barrels add no length in our numbers; equal via counts keep them out of the skew. HDMI lanes also differ from each
  other (5.5 mm on kvm's output), and no rule judges that: report it.

## 7. Check, in this order

```
L hcheck <run>                                          # problems 0, on a fresh place
L place <run> $R/<run>/moves.txt                        # SCORE cu: drc_errors 0
L rules <run> cu --stage routed --only diff_pair,impedance,return_path,plane_cut    # drawn pairs, before any route
L route <run>                                           # the slow nets
L rules <run> rt --only diff_pair,impedance,return_path,plane_cut,esd_path
L clean <run>; L rules <run> clean
L view <run> x0 y0 x1 y1 USB_ --board=clean --layers=B.Cu    # look at every via row
```
- `--stage routed` on `cu` is the cheap one: on kvm it gave every pair failure of the finished board before a route.
- `python3 tools/layout/route/pairdrc.py <board.kicad_pcb>` runs KiCad's own pair checks (`.kicad_pro` and `.kicad_dru`
  beside the board). **Its count is not a score**: usbhub with 19 of 19 hard rules gives 35 violations, kvm with 99 of 99
  gives 230, mostly fan-outs and links. Read its `uncoupled` and `skew` lines, and look for a gap fault in mid-run.
- By line: `skew`: the links first, then bumps. `plane`: a hole in the pour of the layer it names. `vias` over the
  limit: the signal pass finished a pair that you did not draw to its end. Then the gate, `skills/layout-verify-and-grade`.

## 8. Traps

- **A supply on the plane layer under the pairs.** One kit setting poured 3V3 on In2 and hard rules fell from 19 to 15.
  Run the rules after every rebuild, not only DRC.
- **A pair the router did not couple.** `not coupled (why)` in `route1.log` means the signal pass drew two loose lines
  (8.7 mm of skew once). Draw it.
- **A skew far off what the picture shows.** A track that ended inside other copper, not on its end point, once read as
  20.7 mm. End every track on a pad, via or track-end centre.
- **Text files rebuild the pairs, not the slow routes.** The same usbhub files gave the pairs back but left one slow
  net open. Keep `rt.routes.json` and route with `--keep`.
- **No aggressor declared means coupling was not solved**, not that it is zero. Say "unchecked".

Report: where the stack comes from, solver figures, per pair length, skew, vias and share in band, each soft FAIL (known
or not), and what only a bench can tell (eye, loss through a switch, cable length).
