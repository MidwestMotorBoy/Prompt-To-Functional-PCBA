# High-speed pair experiments on the USB Hub test board (2026-12-27)

Logan asked for experiments with high-speed differential pairs, with a USB hub as the challenge on a prototype
board. Read as USB 2.0 High Speed (480 Mbit/s, 90 ohm pairs). Nothing was ordered or built.

## What was made

- **New test board `designs/usbhub`**: USB2514B four-port bus-powered hub, USB-C upstream, four USB-A ports along
  the top edge, USBLC6 ESD at every connector, TPS2054B port switches, AP7361C, TPS3839 reset, 24 MHz crystal.
  58 parts, 72 x 42 mm, 4 layers, five 90 ohm pairs. Circuit from Microchip's USB2514B QFN schematic checklist.
  Intent gate clean, sheets equal the code netlist, ERC 0 errors. `budgets.json`: 64 rules (19 hard), pair limits
  from TI SPRAAR7 (skew 1.27 mm soft / 3.8 mm hard, 2 vias soft / 4 hard, 90 ohm +-15 % along 60 % hard / 80 % soft).
  Layout pack `tools/layout/boards/usbhub` (clean start: only connectors and holes fixed).
- **Pair router (`tools/layout/route/pairs.py`)**: runs may change layer through a via pair with a ground stitch via
  beside it (multi-layer band search, `EROUTE_PAIR_VIAS=1`, on for the usbhub pack only), square skew bumps on the
  shorter line after a run (0.25 mm target), retry with failed pairs first, the pieces outside the coupled run at
  the class track width (set to the 45 ohm single line), a high via price for pair nets in the signal pass, ports
  chosen away from the connector side of an ESD array, a price for running over another net's pour on the layer
  under B.Cu, and hand-drawn pair copper left alone. Six unit tests.
- **Loss model (`tools/copper/roles.py`)**: ferrite beads are series parts; with `IC_PASS_TERMINALS=1` (usbhub
  pack) a chip pin that carries current between power nets (the port switch, the LDO) counts as a series terminal.
  The bench board read 0.001 W before this; the real figure is about 0.07 W.

## Results

| Board | Who drew the pairs | Hard rules | Soft rules | Pair skew (mm) UP / DN1 / DN2 / DN3 / DN4 |
|---|---|---|---|---|
| h1b, Opus 5.5 bench (1 h 10) | Opus, by hand, router pair pass off | **19 / 19** | **35 / 45** | 0.83 / 0.04-0.12 on all four |
| p1 first route (h1b placement, router pairs) | router | 17 / 19 | 24 / 45 | 1.82 / 0.45 / 0.84 / 0.95 / 0.18 |
| p1 second route (after fixes) | router | 16 / 19 | 19 / 45 | 0.71 / 2.52 / 0.71 / 8.68 / 1.76 |

| p1 third route (pad-to-pad pass, crossover, see below) | router | 13 / 19 | 23 / 45 | 1.79 / (grader 20.7, see below) / 0.12 / 0.58 / 4.58 |

Opus drawing the pairs by hand still beats the router on this board. The router experiments show where:

1. **The hub's pin order is a real layout puzzle.** The USB2514B's pairs come out in the mirror order of the
   connectors, so a direct run needs a crossover. Opus found the trick a person uses: leave the chip away from the
   ports and U-turn on B.Cu, which swaps the lines' sides with no crossover. The first pair pass had no vias and so
   could never do this; with via pairs the router now finds the same U-turn on its own (all five pairs laid on the
   first route, four of five on the second).
2. **B.Cu needs a ground reference under it.** In2 carries 5V and GND pours; a pair on B.Cu over the 5V strip or a
   gap failed the hard "plane under every track" check twice on the first route. Pricing other nets' pours on In2
   fixed it: zero plane failures on the second route. A board pack with pairs on B.Cu should pour GND on In2.
3. **The coupled run is not the whole pair.** The router tunes skew to 0.00-0.10 mm on the run it lays, but the
   grader measures pad to pad, and the signal pass then adds the connector-to-ESD links and chip-end pieces with
   their own vias and lengths. That is where the skew comes back (DN1 1.8 mm left after bumps, 2.5 mm graded) and
   where the extra vias come from (DN2: 5 vias on one line, a hard fail). Next step: lay the whole pad-to-pad path
   of a pair in the pair pass (ESD links included) and tune skew on that, not on the run alone.
4. **The router is not stable from run to run on this board.** The second route left DN3 uncoupled ("no breakout
   from U201.6": its neighbours took the escape), so the signal pass drew it as two loose lines: 8.7 mm skew and
   0 % at 90 ohm, both hard fails. With 0.5 mm pitch the escape order decides everything; the pass needs to reserve
   each pair's breakout before laying any run, or rip a neighbour when one fails.
5. **Rules that are wrong, not the boards.** The 0.76 mm pair-to-pair spacing (SPRAAR7) fails at every 0.5 mm
   pitch fan-out on both the hand and router boards: it needs an exemption near the chip. 0.15 mm uncoupled stubs
   under the flow-through ESD arrays read as 148 ohm; they are a few tenths of a mm and should not count against
   the share.
6. **Grader and kit gaps found by the bench agent**: pair pass laid duplicate copper over hand-drawn pairs (fixed:
   hand pairs are left alone), `ROUTE_LAYERS` undocumented (now in the skill), loss model blind to the port switch
   path (fixed), duplicate hand tracks not flagged, a traceback on `L pads U301` (open).

## Follow-up: each pair laid pad to pad as one piece (same day)

Asked next: route each pair from pad to pad as one piece and compare on the same hard rules. What was added to
`route/pairs.py` (all off unless a pack turns it on; the usbhub pack does):

- **Links first** (`EROUTE_PAIR_LINKS=1`): the connector-to-ESD links and the link under each flow-through array are
  laid by the pair pass on F.Cu with no via, and their length counts in the skew the bumps remove. Result: the ESD
  flow-through check (`esd_path`) now passes on all four downstream ports (it failed with 2.5 mm stubs and vias
  before).
- **Crossover** (`EROUTE_PAIR_SWAP`, with via pairs): with the links fixed, a run must leave the ESD array away from
  the connector, and the hub's mirrored pin order then needs a crossover. Opus's hand board shows how: the pair runs
  on B.Cu past the pin row, and each line comes up through its own via, one line's F.Cu breakout crossing the other
  line on B.Cu. The router now does the same: the run may end on the other layer, beside the pins and heading away
  from them, and each line gets a short splayed stub to a via and an F.Cu breakout to its pad.
- **Start on the other layer**: when a pad's breakout is fenced off on its own layer (here a VBUS pour between the
  ESD pins), the run starts on B.Cu with a via next to each pad.

Each of the five pairs now lays this way **on its own** (skew 0.0-0.2 mm pad to pad, 2 vias per line). DN2 on the
full board graded as the best router pair so far: skew 0.12 mm, 2 vias each, 71 % at 90 ohm. But **together only
three of five fit**: DN1, DN2 and UP were laid, DN3 and DN4 fell to the signal pass and failed the hard rules
(uncoupled, up to 6 vias), the B.Cu runs under the chip blocked other signals (6 nets left open against 3), and the
board fell to 13 of 19 hard rules. DN1's skew of 20.7 mm is a grader reading of a pair that is laid whole (the
grader's track graph breaks where a breakout ends inside the run's copper instead of at its end point; to fix).

Why Opus wins here, from its board (`runs/h1b_opus_usb_pairs.png`): it planned the **four downstream pairs as one
bus**. They leave the ESD arrays, turn down, run side by side under the hub on B.Cu, and end in one row of eight
vias just below the pins, each pair crossing over in that row. The router plans one pair at a time: the first pairs
take the room under the chip and the last ones find none, in any order tried. **Next step: a bus planner that lays
the pairs sharing a chip edge as one nested group into a via row**, then each pair's links and skew. Until then, a
board like this one is better served by the agent drawing the pairs and the router leaving them alone (which it
does).

## Bus step (same day): stopped, falls short

Asked next: lay the four downstream pairs as a bus, and stop if it still falls short of the hand board. What was
tried (`EROUTE_PAIR_BUS=1`, off by default): while a pair is laid, every pair not yet laid into the same chip has a
priced corridor (its column across the chip on B.Cu and its via row in front of its pins, as wide as its band), plus
a priced straight line from its far end to that column. Four settings (corridor price 30 and 1000, crossover end
0.5 and 0.85 mm beside the pins, with and without the straight lines) all gave **3 of 5 pairs together**, the same
count as without the step, so no full route was run. Picture: `runs/bus_try_router_pairs.png`. Why it fails: the
pairs are still laid one at a time, and whichever goes first takes the cheap way (DN4 runs along the bottom of the
chip on B.Cu, right through where DN2 and DN3 need their via rows). Prices only nudge it. Opus's board solves it as
one plan: a nesting order (the pair whose pins are nearest the corner runs outermost), one column per pair, and one
row of eight vias.

**Recommendation for the kit default on boards with several pairs into one chip edge: the agent draws the pairs
(as the Opus bench did, 19 of 19 hard rules), the router leaves hand-drawn pairs alone (it does), and the rules grade
them.** Keep the router's pair pass for pairs that do not crowd each other (a single upstream pair, USB Dev), with via
pairs, links-first and crossovers opt-in per pack. Two cheaper things would help the agent more than more router
work: (1) a pair-drawing helper (`L pair`): the agent gives a centre line, layers and via spots, and the tool writes
both lines at the class width and gap, the staggered crossover vias and the ground stitch vias, and reports skew; (2)
fixing the grader's track graph (the DN1 20.7 mm reading). A real bus router (global nesting order, column and via
row assignment, then per-pair runs) is possible but is days of work with an uncertain result; it is Logan's call
whether that is worth it.

## Pair-drawing helper and grader fix (adopted default, 2026-12-27)

Chosen as the kit default for crowded pairs: the agent draws them, with a helper. Two changes, both opt-in or
behaviour-neutral:

- **`L pair <run> <spec> [--write] [--tune]`** (`tools/layout/helpers/pairdraw.py`). The agent writes one line per pair:
  the two nets, the P/N pads at each end, and the pair's centre line with its layers. The tool writes both lines at
  the net class width and gap (45 degree corners), a via pair at each layer change, vias lined up under the pads when
  an end is off the pads' layer, the staggered crossover vias when the pads come in the mirror order of the lines,
  optional ground stitch vias and skew bumps, into `copper.txt` between `# pairdraw` markers, and prints each line's
  length, the skew and the vias. Then `L hcheck`, `L place`, route as usual.
- **Grader length fix** (`grade/rules_check.py`): two track ends on one layer whose round end caps overlap now join.
  The router board's DN1 skew now reads 0.88 mm (was a false 20.7 mm); UP reads its true 4.6 mm.

Test on the hub: Opus's four downstream pairs rewritten as four centre lines (`runs/pairdraw_spec.txt`, 4 lines in place
of 40 copper lines), everything else on the board unchanged, both boards built and routed on today's kit with the
same kept routes:

| board | hard | soft | DRC / open | DN skews (mm) | vias per line |
|---|---|---|---|---|---|
| Opus's hand-drawn pairs (`runs/pf0_opus_today_kit_rules.txt`) | 19/19 | 35/45 | 0 / 0 | 0.12, 0.04, 0.12, 0.12 | 2 |
| helper-drawn pairs (`runs/pf3_pairdraw_rules.txt`, `runs/pairdraw_board_B.png`) | 19/19 | 36/45 | 0 / 0 | 0.12, 0.04, 0.12, 0.12 | 2 |

Two kit regressions turned up on the way and are fixed: (1) my earlier change that made ferrite beads supply
terminals gave 3V3 a sixth terminal, so the planner poured it on In2 under the B.Cu pairs (both boards fell to 15/19);
it is now opt-in (`FB_SERIES=1`, no pack sets it). (2) Routed again from scratch, the router put 3V3 and OCS_N3/N4 on
In2 under DN2-4 (16/19): the usbhub pack now sets `ROUTE_LAYERS=0,3`, as the skill already advised for boards whose
inner layers must stay unbroken. With both, both boards are back at the bench's 19/19.

## Opus 5.6 from a clean start (2026-12-27)

Logan asked for Opus 5.6 on everything; the runs above were Opus 5.5. Same brief and caps, clean checkout of commit
b31ae97 (this branch merged with main) with the hub-specific hints taken out, leak scan 0 hits. Both boards regraded
on that commit:

| | Opus 5.6 (h2e) | Opus 5.5 (h1b) |
|---|---|---|
| hard / soft | 19/19, 40/45 | 19/19, 35/45 |
| automatic points | 50.8 of 55 | 51.1 of 55 |
| DRC / open | 0 / 0 | 0 / 0 |
| skew up; DN1-4 (mm) | 1.256; 0.73, 0.04, 0.04, 0.73 | 0.83; 0.12, 0.04, 0.12, 0.12 |
| vias per line, up / down | 0 / 2 | 2 / 2 |
| track length | 877 mm | 1066 mm |
| R/C pads with a via centred in them | 26 | 34 |
| wall time | 39 min | 1 h 10 |

One run each, and 5.6 had the newer kit, so this is not a clean model comparison. The loss figures (0.017 against
0.001 W) do not compare: the 5.5 board's plan predates the loss model seeing the port switch. 5.6 turned the hub so the
downstream pairs fan out symmetrically from the middle, kept the upstream pair on one layer and gave port power short wide
copper. It used neither `L pair` nor the router's pair pass, so it is no evidence for them. Its picture review was a
self-review. Soft misses: pair spacing at the pin fan-out (4), C212 distance.

Kit gaps it reported (`runs/h2e_gaps.md`): planner ground vias ignore hand copper and short hand-drawn pairs; no way to
say "I draw this net"; `hcheck` does not say its board is stale; nothing checks for vias in pads. Pictures:
`runs/pairs_56_vs_55.png`, `runs/all_tracks_56_vs_55.png`.

## Vias in small pads (2026-12-27)

The kit's planner put most ground vias inside the pads they serve. An open hole in a small pad drains the solder paste.
`layout.sh viapad <run>` (helpers/viapad.py) now lists every via whose hole is in, or within 0.05 mm of, an SMD pad
under 4 mm2; the grade prints the count as a report line, not a gate. The planner step `copper/viaout.py` moves those
vias beside the pad with a short track. It was opt-in at first; since the evening of 2026-12-27 it is on for every
board (`SPEC_STEPS` in env.sh; `SPEC_STEPS=` in a pack or a plan.env turns it off).

On the 5.6 hub board (run h2g, from h2e): 42 vias in 44 small pads -> 0. The step moved 40 without hand work; C101 and
R201 were done in copper.txt, and R201 and C212 went 0.25 mm south to make room at C211. R201's ground pad now shares
C204's via. Grade unchanged: 19/19 hard, 40/45 soft, 0 DRC, 0 open, 50.9 of 55. C212 is 4.36 mm from its pin (was 4.12,
limit 3). Picture `runs/vias_before_after.png`. The same check on the latest boards of the other packs (Opus 5.6, round
r4): usbdev 51 vias, sensor 46, pdtap 46, hbridge 54, hvboost 41; the 5.5 hub board 53.

## What the default kit changes for other boards

Off unless a pack asks: via pairs (`EROUTE_PAIR_VIAS`), crossovers and starts on the other layer (need via pairs), links first (`EROUTE_PAIR_LINKS`), the bus corridors (`EROUTE_PAIR_BUS`, no gain found), `IC_PASS_TERMINALS`, ferrite beads as series parts (`FB_SERIES`), the `L pair` helper. On for every board with pairs: skew
bumps, retry order, class-width uncoupled pieces, pair-net via price, port choice away from connectors, the In2
reference price. USB Dev and the
sensor board were not re-routed after these changes.

## Where things are

- Design and checks: `designs/usbhub` (README has the open items before anyone builds it).
- Pack: `tools/layout/boards/usbhub`. Bench board and router runs were in the session container only
  (`/home/bench/hub1/runs/h1b`, `/home/runs/p1`); rules outputs copied next to this file.
